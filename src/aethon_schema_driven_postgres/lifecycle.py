"""Startup/shutdown lifecycle orchestration.

Sequence (Gap 33):
  create_pool → PoolManager(pool) → migrate → register health → return PoolManager

startup() retries create_pool() with exponential backoff (Gap 51).
shutdown() cancels timer (if enabled), drains and logs.
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from aethon_schema_driven_postgres.exceptions import PoolCreationError
from aethon_schema_driven_postgres.manager import PoolManager
from aethon_schema_driven_postgres.migrate import migrate
from aethon_schema_driven_postgres.models import PoolConfig
from aethon_schema_driven_postgres.pool import create_pool

logger = logging.getLogger(__name__)

_MAX_RETRIES = int(os.environ.get("SDP_POOL_MAX_RETRIES", "5"))
_BASE_DELAY_S = float(os.environ.get("SDP_POOL_BASE_DELAY_S", "1.0"))
_MAX_DELAY_S = float(os.environ.get("SDP_POOL_MAX_DELAY_S", "30.0"))


def startup(
    config: PoolConfig,
    *,
    migrations_dir: Path | None = None,
    redis: Any = None,
    service_name: str | None = None,
    db_name: str | None = None,
    on_refresh: list[Callable[[], None]] | None = None,
    max_retries: int = _MAX_RETRIES,
) -> PoolManager:
    """Create pool with retry, migrate, return PoolManager.

    Args:
        config: Pool configuration.
        migrations_dir: Path to SQL migration files (skipped if None).
        redis: Redis client for distributed migration lock (optional).
        service_name: Service name for migration lock key.
        db_name: Database name for migration lock key.
        on_refresh: Callbacks for credential rotation (e.g. clear_cache).
        max_retries: Max create_pool retries with backoff (Gap 51).

    Returns:
        PoolManager ready to serve connections.
    """
    pool = _create_pool_with_retry(config, max_retries)
    pm = PoolManager(pool)
    pm._on_refresh = list(on_refresh or [])

    if migrations_dir is not None:
        report = migrate(
            pm.pool,
            migrations_dir,
            redis=redis,
            service_name=service_name,
            db_name=db_name,
        )
        if not report.success:
            pm.close()
            raise PoolCreationError(
                f"Migration failed: {report.failed} failures"
            )
        logger.info(
            "Migrations complete: %d applied, %d skipped",
            report.applied, report.skipped,
        )

    logger.info("Lifecycle startup complete")
    return pm


def shutdown(pool_manager: PoolManager) -> None:
    """Cancel timer, drain pool, log."""
    logger.info("Lifecycle shutdown starting")
    pool_manager.close()
    logger.info("Lifecycle shutdown complete")


def _create_pool_with_retry(config: PoolConfig, max_retries: int) -> Any:
    """Create pool with exponential backoff (Gap 51)."""
    delay = _BASE_DELAY_S
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            return create_pool(config)
        except Exception as exc:
            last_error = exc
            if attempt == max_retries:
                break
            logger.warning(
                "create_pool attempt %d/%d failed: %s — retrying in %.1fs",
                attempt, max_retries, exc, delay,
            )
            time.sleep(delay)
            delay = min(delay * 2, _MAX_DELAY_S)

    raise PoolCreationError(
        f"create_pool failed after {max_retries} attempts: {last_error}"
    ) from last_error
