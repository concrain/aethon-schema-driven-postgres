"""Connection pool factory for psycopg3."""

from __future__ import annotations

import logging
from typing import Any

from psycopg_pool import ConnectionPool

from aethon_schema_driven_postgres.models import PoolConfig

logger = logging.getLogger(__name__)


def create_pool(config: PoolConfig) -> ConnectionPool[Any]:
    """Create a psycopg3 ConnectionPool from config.

    The pool is opened (ready to serve connections) before returning.
    """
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
