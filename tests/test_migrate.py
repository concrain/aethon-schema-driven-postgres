"""Tests for migrate.py — discover_migrations, migrate."""

from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock

from aethon_schema_driven_postgres.migrate import discover_migrations, migrate
from aethon_schema_driven_postgres.models import MigrationResult


class TestDiscoverMigrations:
    def test_finds_sql_files_sorted(self, tmp_path):
        (tmp_path / "002_add_index.sql").write_text("CREATE INDEX;")
        (tmp_path / "001_create_table.sql").write_text("CREATE TABLE;")
        (tmp_path / "003_alter.sql").write_text("ALTER TABLE;")
        (tmp_path / "readme.txt").write_text("not sql")
        files = discover_migrations(tmp_path)
        assert len(files) == 3
        assert files[0].name == "001_create_table.sql"
        assert files[1].name == "002_add_index.sql"
        assert files[2].name == "003_alter.sql"

    def test_empty_directory(self, tmp_path):
        files = discover_migrations(tmp_path)
        assert files == []

    def test_nonexistent_directory(self, tmp_path):
        files = discover_migrations(tmp_path / "nope")
        assert files == []

    def test_ignores_non_sql(self, tmp_path):
        (tmp_path / "notes.md").write_text("# notes")
        (tmp_path / "001.sql").write_text("SELECT 1;")
        files = discover_migrations(tmp_path)
        assert len(files) == 1


def _make_pool(*, applied_files=None, fail_on=None):
    """Build a mock pool with controllable behavior.

    Args:
        applied_files: Set of filenames already applied (will be skipped).
        fail_on: Filename that triggers an exception on execute.
    """
    applied = set(applied_files or [])
    pool = MagicMock()

    @contextmanager
    def connection():
        conn = MagicMock()

        def execute(query, params=None):
            # If executing a migration file that should fail
            if fail_on and isinstance(query, bytes) and fail_on.encode() in query:
                raise RuntimeError(f"syntax error in {fail_on}")

            result = MagicMock()
            # Check applied query — params is a tuple with (filename,)
            if params:
                filename = params[0]
                if filename in applied:
                    result.fetchone.return_value = (1,)
                else:
                    result.fetchone.return_value = None
            else:
                result.fetchone.return_value = None
            return result

        conn.execute.side_effect = execute
        conn.commit = MagicMock()
        yield conn

    pool.connection = connection
    return pool


class TestMigrate:
    def test_no_migrations(self, tmp_path):
        pool = _make_pool()
        report = migrate(pool, tmp_path)
        assert report.applied == 0
        assert report.skipped == 0
        assert report.failed == 0
        assert report.success is True

    def test_apply_single_migration(self, tmp_path):
        (tmp_path / "001.sql").write_text("CREATE TABLE t (id INT);")
        pool = _make_pool()
        report = migrate(pool, tmp_path)
        assert report.applied == 1
        assert report.skipped == 0
        assert report.failed == 0
        assert report.success is True
        assert report.records[0].result == MigrationResult.APPLIED

    def test_skip_already_applied(self, tmp_path):
        (tmp_path / "001.sql").write_text("CREATE TABLE t (id INT);")
        pool = _make_pool(applied_files={"001.sql"})
        report = migrate(pool, tmp_path)
        assert report.applied == 0
        assert report.skipped == 1
        assert report.records[0].result == MigrationResult.SKIPPED

    def test_mixed_apply_and_skip(self, tmp_path):
        (tmp_path / "001.sql").write_text("CREATE TABLE;")
        (tmp_path / "002.sql").write_text("ALTER TABLE;")
        pool = _make_pool(applied_files={"001.sql"})
        report = migrate(pool, tmp_path)
        assert report.skipped == 1
        assert report.applied == 1
        assert report.records[0].filename == "001.sql"
        assert report.records[0].result == MigrationResult.SKIPPED
        assert report.records[1].filename == "002.sql"
        assert report.records[1].result == MigrationResult.APPLIED

    def test_failure_stops_execution(self, tmp_path):
        (tmp_path / "001.sql").write_text("-- 001.sql\nBAD SQL;")
        (tmp_path / "002.sql").write_text("SELECT 1;")
        pool = _make_pool(fail_on="001.sql")
        report = migrate(pool, tmp_path)
        assert report.failed == 1
        assert report.applied == 0
        assert report.success is False
        assert len(report.records) == 1
        assert report.records[0].result == MigrationResult.FAILED
        assert report.records[0].error is not None

    def test_dry_run(self, tmp_path):
        (tmp_path / "001.sql").write_text("CREATE TABLE t (id INT);")
        pool = _make_pool()
        report = migrate(pool, tmp_path, dry_run=True)
        assert report.dry_run is True
        assert report.applied == 1

    def test_nonexistent_dir(self, tmp_path):
        pool = _make_pool()
        report = migrate(pool, tmp_path / "nope")
        assert report.applied == 0
        assert report.success is True

    def test_report_records_populated(self, tmp_path):
        (tmp_path / "001.sql").write_text("SELECT 1;")
        (tmp_path / "002.sql").write_text("SELECT 2;")
        pool = _make_pool()
        report = migrate(pool, tmp_path)
        assert len(report.records) == 2
        assert report.records[0].filename == "001.sql"
        assert report.records[1].filename == "002.sql"

    def test_multiple_applies_in_order(self, tmp_path):
        (tmp_path / "001.sql").write_text("CREATE TABLE a (id INT);")
        (tmp_path / "002.sql").write_text("CREATE TABLE b (id INT);")
        (tmp_path / "003.sql").write_text("CREATE TABLE c (id INT);")
        pool = _make_pool()
        report = migrate(pool, tmp_path)
        assert report.applied == 3
        assert report.failed == 0
        filenames = [r.filename for r in report.records]
        assert filenames == ["001.sql", "002.sql", "003.sql"]
