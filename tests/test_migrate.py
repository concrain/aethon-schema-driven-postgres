"""Tests for migrate.py — discover_migrations, migrate with Redis lock."""

from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest

from aethon_schema_driven_postgres.exceptions import MigrationError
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
        assert files[2].name == "003_alter.sql"

    def test_empty_directory(self, tmp_path):
        assert discover_migrations(tmp_path) == []

    def test_nonexistent_directory(self, tmp_path):
        assert discover_migrations(tmp_path / "nope") == []

    def test_ignores_non_sql(self, tmp_path):
        (tmp_path / "notes.md").write_text("# notes")
        (tmp_path / "001.sql").write_text("SELECT 1;")
        assert len(discover_migrations(tmp_path)) == 1


def _make_pool(*, applied_files=None, fail_on=None):
    """Build a mock pool with controllable behavior."""
    applied = set(applied_files or [])
    pool = MagicMock()

    @contextmanager
    def connection():
        conn = MagicMock()

        def execute(query, params=None):
            if fail_on and isinstance(query, bytes) and fail_on.encode() in query:
                raise RuntimeError(f"syntax error in {fail_on}")
            result = MagicMock()
            if params:
                filename = params[0]
                result.fetchone.return_value = (1,) if filename in applied else None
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
        report = migrate(_make_pool(), tmp_path)
        assert report.success is True
        assert report.applied == 0

    def test_apply_single(self, tmp_path):
        (tmp_path / "001.sql").write_text("CREATE TABLE t (id INT);")
        report = migrate(_make_pool(), tmp_path)
        assert report.applied == 1
        assert report.records[0].result == MigrationResult.APPLIED

    def test_skip_already_applied(self, tmp_path):
        (tmp_path / "001.sql").write_text("CREATE TABLE;")
        report = migrate(_make_pool(applied_files={"001.sql"}), tmp_path)
        assert report.skipped == 1
        assert report.records[0].result == MigrationResult.SKIPPED

    def test_mixed_apply_and_skip(self, tmp_path):
        (tmp_path / "001.sql").write_text("CREATE TABLE;")
        (tmp_path / "002.sql").write_text("ALTER TABLE;")
        report = migrate(_make_pool(applied_files={"001.sql"}), tmp_path)
        assert report.skipped == 1
        assert report.applied == 1

    def test_failure_stops_execution(self, tmp_path):
        (tmp_path / "001.sql").write_text("-- 001.sql\nBAD SQL;")
        (tmp_path / "002.sql").write_text("SELECT 1;")
        report = migrate(_make_pool(fail_on="001.sql"), tmp_path)
        assert report.failed == 1
        assert report.success is False
        assert len(report.records) == 1

    def test_dry_run(self, tmp_path):
        (tmp_path / "001.sql").write_text("CREATE TABLE t (id INT);")
        report = migrate(_make_pool(), tmp_path, dry_run=True)
        assert report.dry_run is True
        assert report.applied == 1

    def test_multiple_applies_in_order(self, tmp_path):
        for i in range(1, 4):
            (tmp_path / f"00{i}.sql").write_text(f"CREATE TABLE t{i} (id INT);")
        report = migrate(_make_pool(), tmp_path)
        assert report.applied == 3
        assert [r.filename for r in report.records] == ["001.sql", "002.sql", "003.sql"]


class TestMigrateWithRedis:
    """Gap 17: Redis SETNX distributed lock."""

    def test_acquires_and_releases_lock(self, tmp_path):
        redis_mock = MagicMock()
        redis_mock.set.return_value = True
        redis_mock.eval.return_value = 1
        (tmp_path / "001.sql").write_text("SELECT 1;")
        report = migrate(
            _make_pool(), tmp_path,
            redis=redis_mock, service_name="test-svc", db_name="test_db",
        )
        assert report.success is True
        redis_mock.set.assert_called_once()
        redis_mock.eval.assert_called_once()

    def test_lock_denied_raises(self, tmp_path):
        redis_mock = MagicMock()
        redis_mock.set.return_value = False  # lock held by another
        (tmp_path / "001.sql").write_text("SELECT 1;")
        with pytest.raises(MigrationError, match="Could not acquire"):
            migrate(
                _make_pool(), tmp_path,
                redis=redis_mock, service_name="svc", db_name="db",
            )

    def test_lock_released_on_failure(self, tmp_path):
        redis_mock = MagicMock()
        redis_mock.set.return_value = True
        redis_mock.eval.return_value = 1
        (tmp_path / "001.sql").write_text("-- 001.sql\nBAD;")
        report = migrate(
            _make_pool(fail_on="001.sql"), tmp_path,
            redis=redis_mock, service_name="svc", db_name="db",
        )
        assert report.failed == 1
        redis_mock.eval.assert_called_once()  # lock released

    def test_no_redis_warns(self, tmp_path):
        """Gap 34: redis=None logs WARNING but proceeds."""
        (tmp_path / "001.sql").write_text("SELECT 1;")
        report = migrate(_make_pool(), tmp_path, redis=None)
        assert report.success is True
