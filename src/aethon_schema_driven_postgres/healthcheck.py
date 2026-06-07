"""Pool health probe."""

from __future__ import annotations

import logging
import time
from typing import Any

from psycopg_pool import ConnectionPool

from aethon_schema_driven_postgres.models import HealthResult, PoolStatus

logger = logging.getLogger(__name__)


def healthcheck(pool: ConnectionPool[Any]) -> HealthResult:
    """Probe a pool with SELECT 1, return status + latency."""
    stats = pool.get_stats()
    pool_size = stats.get("pool_size", 0)
    pool_available = stats.get("pool_available", 0)

    start = time.monotonic()
    try:
        with pool.connection() as conn:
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
