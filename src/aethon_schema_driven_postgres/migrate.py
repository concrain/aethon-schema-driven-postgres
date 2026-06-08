"""SQL migration engine with tracking table and distributed lock."""

from __future__ import annotations

import logging
import os
import uuid
from pathlib import Path
from typing import Any

from psycopg import sql
from psycopg_pool import ConnectionPool

from aethon_schema_driven_postgres.exceptions import MigrationError
from aethon_schema_driven_postgres.models import (
    MigrationRecord,
    MigrationReport,
    MigrationResult,
)

logger = logging.getLogger(__name__)

_TRACKING_TABLE = sql.Identifier("_migrations")

_CREATE_TRACKING = sql.SQL(
    "CREATE TABLE IF NOT EXISTS {} ("
    "filename TEXT PRIMARY KEY, "
    "applied_at TIMESTAMPTZ NOT NULL DEFAULT now()"
    ")"
).format(_TRACKING_TABLE)

_CHECK_APPLIED = sql.SQL("SELECT 1 FROM {} WHERE filename = %s").format(_TRACKING_TABLE)

_RECORD_APPLIED = sql.SQL("INSERT INTO {} (filename) VALUES (%s)").format(_TRACKING_TABLE)

# Redis SETNX lock (Gap 17)
_LOCK_TTL_S = int(os.environ.get("SDP_MIGRATE_LOCK_TTL_S", "300"))
_LOCK_RELEASE_LUA = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""


def discover_migrations(migrations_dir: Path) -> list[Path]:
    """Find SQL migration files, sorted by filename (ascending).

    Files must match ``*.sql`` and are sorted lexicographically.
    Naming convention: ``001_create_table.sql``, ``002_add_index.sql``.
    """
    if not migrations_dir.is_dir():
        logger.warning("Migrations directory does not exist: %s", migrations_dir)
        return []
    files = sorted(migrations_dir.glob("*.sql"))
    logger.info("Discovered %d migration files in %s", len(files), migrations_dir)
    return files


def migrate(
    pool: ConnectionPool[Any],
    migrations_dir: Path,
    *,
    redis: Any = None,
    service_name: str | None = None,
    db_name: str | None = None,
    dry_run: bool = False,
) -> MigrationReport:
    """Apply unapplied SQL migrations in order (Gap 46 final signature).

    Each migration runs in its own transaction. The tracking table
    ``_migrations`` records which files have been applied.

    Args:
        pool: Connection pool to run migrations against.
        migrations_dir: Directory containing ``*.sql`` migration files.
        redis: Optional Redis client for distributed lock (Gap 17/34).
            If None, logs WARNING and skips distributed lock.
        service_name: Service name for lock key (required if redis set).
        db_name: Database name for lock key (required if redis set).
        dry_run: If True, report what would be applied without executing.
    """
    lock_owner = None
    lock_key = None

    if redis is not None:
        lock_key = f"migrate:lock:{service_name}:{db_name}"
        lock_owner = _acquire_lock(redis, lock_key)
        if lock_owner is None:
            raise MigrationError(
                f"Could not acquire migration lock: {lock_key}"
            )
    elif redis is None and not dry_run:
        logger.warning(
            "redis=None — skipping distributed migration lock. "
            "Concurrent migrations are NOT protected."
        )

    try:
        return _run_migrations(pool, migrations_dir, dry_run=dry_run)
    finally:
        if redis is not None and lock_key and lock_owner:
            _release_lock(redis, lock_key, lock_owner)


def _acquire_lock(redis: Any, key: str) -> str | None:
    """Acquire Redis SETNX lock with TTL (Gap 17)."""
    owner = str(uuid.uuid4())
    acquired = redis.set(key, owner, nx=True, ex=_LOCK_TTL_S)
    if acquired:
        logger.info("Migration lock acquired: %s (owner=%s)", key, owner[:8])
        return owner
    logger.warning("Migration lock held by another process: %s", key)
    return None


def _release_lock(redis: Any, key: str, owner: str) -> None:
    """Release lock with Lua owner-verified delete (Gap 17)."""
    released = redis.eval(_LOCK_RELEASE_LUA, 1, key, owner)
    if released:
        logger.info("Migration lock released: %s", key)
    else:
        logger.warning("Migration lock expired or stolen: %s", key)


def _run_migrations(
    pool: ConnectionPool[Any],
    migrations_dir: Path,
    *,
    dry_run: bool = False,
) -> MigrationReport:
    """Core migration logic (extracted for lock wrapping)."""
    files = discover_migrations(migrations_dir)
    records: list[MigrationRecord] = []
    applied = 0
    skipped = 0
    failed = 0

    with pool.connection() as conn:
        conn.execute(_CREATE_TRACKING)
        conn.commit()

    for sql_file in files:
        filename = sql_file.name

        with pool.connection() as conn:
            row = conn.execute(_CHECK_APPLIED, (filename,)).fetchone()
            if row is not None:
                records.append(MigrationRecord(filename=filename, result=MigrationResult.SKIPPED))
                skipped += 1
                continue

        if dry_run:
            logger.info("DRY RUN — would apply: %s", filename)
            records.append(MigrationRecord(filename=filename, result=MigrationResult.APPLIED))
            applied += 1
            continue

        sql_text = sql_file.read_text(encoding="utf-8")
        try:
            with pool.connection() as conn:
                conn.execute(sql_text.encode("utf-8"))
                conn.execute(_RECORD_APPLIED, (filename,))
                conn.commit()
            logger.info("Applied migration: %s", filename)
            records.append(MigrationRecord(filename=filename, result=MigrationResult.APPLIED))
            applied += 1
        except Exception as exc:
            logger.error("Migration failed: %s — %s", filename, exc)
            records.append(
                MigrationRecord(
                    filename=filename,
                    result=MigrationResult.FAILED,
                    error=str(exc),
                )
            )
            failed += 1
            break

    return MigrationReport(
        applied=applied,
        skipped=skipped,
        failed=failed,
        records=records,
        dry_run=dry_run,
    )
