"""SQL migration engine with tracking table."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from psycopg import sql
from psycopg_pool import ConnectionPool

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
    dry_run: bool = False,
) -> MigrationReport:
    """Apply unapplied SQL migrations in order.

    Each migration runs in its own transaction. The tracking table
    ``_migrations`` records which files have been applied.
    """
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
            break  # stop on first failure

    return MigrationReport(
        applied=applied,
        skipped=skipped,
        failed=failed,
        records=records,
        dry_run=dry_run,
    )
