"""
DatabaseManager — connection-pool wrapper for Postgres.

Provides get_connection(), execute(), fetch_all(), fetch_all_dict(), and
fetch_one(). All query execution is centralised here so SchemaDrivenTable
subclasses never touch psycopg2 directly.

Configuration:
  dsn      — Postgres DSN string (e.g. "host=... dbname=... user=... password=...")
  min_conn — minimum pool connections (default: 1)
  max_conn — maximum pool connections (default: 10)
"""

from __future__ import annotations

import contextlib
import logging
from typing import Any

import psycopg2
import psycopg2.extras
from psycopg2.pool import ThreadedConnectionPool

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Thread-safe Postgres connection pool wrapper."""

    def __init__(self, dsn: str, min_conn: int = 1, max_conn: int = 10) -> None:
        self._pool = ThreadedConnectionPool(min_conn, max_conn, dsn=dsn)
        logger.info("DatabaseManager pool initialised (min=%d max=%d)", min_conn, max_conn)

    @contextlib.contextmanager
    def get_connection(self):  # type: ignore[return]
        """Context manager that checks out a connection and returns it to the pool."""
        conn = self._pool.getconn()
        try:
            yield conn
        finally:
            self._pool.putconn(conn)

    def execute(self, conn: Any, sql: str, params: tuple | list = ()) -> None:
        """Execute a write statement inside an existing connection. Caller commits."""
        with conn.cursor() as cur:
            cur.execute(sql, params)

    def fetch_all(self, conn: Any, sql: str, params: tuple | list = ()) -> list[tuple]:
        """Fetch all rows as plain tuples."""
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def fetch_all_dict(self, conn: Any, sql: str, params: tuple | list = ()) -> list[dict]:
        """Fetch all rows as dicts keyed by column name (positional-order-independent)."""
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]

    def fetch_one(self, conn: Any, sql: str, params: tuple | list = ()) -> tuple | None:
        """Fetch at most one row as a plain tuple, or None."""
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    def close(self) -> None:
        """Release all pooled connections. Call at process shutdown."""
        self._pool.closeall()
        logger.info("DatabaseManager pool closed")
