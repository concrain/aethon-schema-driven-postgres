"""Pool health probe."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

from psycopg_pool import ConnectionPool

from aethon_schema_driven_postgres.models import HealthResult, PoolStatus

logger = logging.getLogger(__name__)


def healthcheck(
    get_connection: Callable[[], AbstractContextManager[Any]],
    pool: ConnectionPool[Any] | None = None,
) -> HealthResult:
    """Probe with SELECT 1, return status + latency.

    Args:
        get_connection: Callable returning a connection context manager.
            Use PoolManager.connection for auth-retry (Gap 44).
        pool: Optional pool for stats. If None, stats report 0.
    """
    pool_size = 0
    pool_available = 0
    if pool is not None:
        stats = pool.get_stats()
        pool_size = stats.get("pool_size", 0)
        pool_available = stats.get("pool_available", 0)

    start = time.monotonic()
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1")
        latency_ms = (time.monotonic() - start) * 1000.0
    except Exception as exc:
        latency_ms = (time.monotonic() - start) * 1000.0
        logger.error("Health check failed: %s", exc)
        return HealthResult(
            status=PoolStatus.UNHEALTHY,
            latency_ms=latency_ms,
            pool_size=pool_size,
            pool_available=pool_available,
            error=str(exc),
        )

    status = PoolStatus.HEALTHY if latency_ms < 500.0 else PoolStatus.DEGRADED
    return HealthResult(
        status=status,
        latency_ms=latency_ms,
        pool_size=pool_size,
        pool_available=pool_available,
    )
