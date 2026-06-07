"""Connection pool factory for psycopg3."""

from __future__ import annotations

import logging
from typing import Any

from psycopg_pool import ConnectionPool

from aethon_schema_driven_postgres.exceptions import PoolCreationError
from aethon_schema_driven_postgres.models import PoolConfig

logger = logging.getLogger(__name__)


def _validate_tls_paths(config: PoolConfig) -> None:
    """Raise PoolCreationError if TLS file paths are set but missing."""
    for field_name in ("sslcert", "sslkey", "sslrootcert"):
        path = getattr(config, field_name)
        if path is not None and not path.exists():
            raise PoolCreationError(
                f"TLS file not found: {field_name}={path}"
            )


def create_pool(config: PoolConfig) -> ConnectionPool[Any]:
    """Create a psycopg3 ConnectionPool from config.

    Validates TLS file paths before passing to libpq (Gap 55).
    The pool is opened (ready to serve connections) before returning.
    """
    _validate_tls_paths(config)
    logger.info(
        "Creating connection pool: host=%s port=%d dbname=%s min=%d max=%d",
        config.host,
        config.port,
        config.dbname,
        config.min_size,
        config.max_size,
    )
    pool = ConnectionPool(
        conninfo=config.conninfo,
        min_size=config.min_size,
        max_size=config.max_size,
        open=True,
    )
    return pool


def close_pool(pool: ConnectionPool[Any]) -> None:
    """Close a connection pool, draining active connections."""
    logger.info("Closing connection pool")
    pool.close()
