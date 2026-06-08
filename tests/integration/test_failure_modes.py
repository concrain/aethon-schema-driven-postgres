"""Failure-mode integration tests (Phase 13, Gaps 3/14/26).

Run with: RUN_INTEGRATION=1 pixi run -e dev test-integration

Requires:
- Docker running (PG17 container via pg17_container fixture)
- Redis NOT required for unit-level failure tests (mocked where needed)
"""

from __future__ import annotations

import threading
from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest

from aethon_schema_driven_postgres.exceptions import MigrationError
from aethon_schema_driven_postgres.migrate import migrate

pytestmark = [pytest.mark.integration]


class TestConcurrentMigrationLock:
    """Gap 17: Redis SETNX prevents concurrent migrations."""

    def test_second_migrator_blocked(self, tmp_path):
        """Two concurrent migrate() calls — only one acquires the lock."""
        (tmp_path / "001.sql").write_text("SELECT 1;")

        redis_mock = MagicMock()
        # First call acquires, second is denied
        redis_mock.set.side_effect = [True, False]
        redis_mock.eval.return_value = 1

        pool = MagicMock()

        @contextmanager
        def conn():
            c = MagicMock()
            c.execute.return_value.fetchone.return_value = None
            yield c

        pool.connection = conn

        results = []
        errors = []

        def run_migrate(idx):
            try:
                report = migrate(
                    pool, tmp_path,
                    redis=redis_mock, service_name="svc", db_name="db",
                )
                results.append(("ok", idx))
            except MigrationError as e:
                errors.append(("locked", idx))

        t1 = threading.Thread(target=run_migrate, args=(1,))
        t2 = threading.Thread(target=run_migrate, args=(2,))
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        assert len(results) == 1, "Exactly one migrator should succeed"
        assert len(errors) == 1, "Exactly one migrator should be blocked"

    def test_lock_released_after_failure(self, tmp_path):
        """Lock is released even if migration fails."""
        (tmp_path / "001.sql").write_text("-- 001.sql\nBAD SQL;")

        redis_mock = MagicMock()
        redis_mock.set.return_value = True
        redis_mock.eval.return_value = 1

        pool = MagicMock()

        @contextmanager
        def conn():
            c = MagicMock()

            def execute(query, params=None):
                if isinstance(query, bytes) and b"001.sql" in query:
                    raise RuntimeError("syntax error")
                result = MagicMock()
                result.fetchone.return_value = None
                return result

            c.execute.side_effect = execute
            c.commit = MagicMock()
            yield c

        pool.connection = conn

        report = migrate(
            pool, tmp_path,
            redis=redis_mock, service_name="svc", db_name="db",
        )
        assert report.failed == 1
        redis_mock.eval.assert_called_once()  # lock released


class TestPoolExhaustion:
    """Gap 14: Pool exhaustion behavior."""

    def test_pool_timeout_on_exhaustion(self):
        """When all connections are in use, next request gets an error."""
        from aethon_schema_driven_postgres.healthcheck import healthcheck

        @contextmanager
        def exhausted_connection():
            raise Exception("pool exhausted: all connections in use")
            yield  # unreachable  # noqa: E501

        result = healthcheck(exhausted_connection)
        assert result.error is not None
        assert "exhausted" in result.error


class TestCloseWithInflight:
    """Gap 14: close_pool with in-flight queries."""

    def test_close_pool_drains(self):
        """close_pool calls pool.close() for graceful drain."""
        from aethon_schema_driven_postgres.pool import close_pool

        pool = MagicMock()
        close_pool(pool)
        pool.close.assert_called_once()


class TestHealthcheckUnderSaturation:
    """Gap 14: Healthcheck when pool is saturated."""

    def test_healthcheck_reports_zero_available(self):
        """Healthcheck reports pool_available=0 when saturated."""
        from aethon_schema_driven_postgres.healthcheck import healthcheck

        conn = MagicMock()

        @contextmanager
        def get_conn():
            yield conn

        pool = MagicMock()
        pool.get_stats.return_value = {"pool_size": 10, "pool_available": 0}

        result = healthcheck(get_conn, pool=pool)
        assert result.pool_available == 0
        assert result.pool_size == 10


class TestStaleCacheAfterPoolSwap:
    """Gap 15: Stale cache after pool swap."""

    def test_cache_cleared_on_refresh(self):
        """After credential rotation, ABC cache must be invalidated."""
        from unittest.mock import patch

        from aethon_schema_driven_postgres.manager import PoolManager
        from aethon_schema_driven_postgres.models import PoolConfig
        from aethon_schema_driven_postgres.table import SchemaDrivenTable

        columns = [
            ("id", "integer", None, None, "pg_catalog", "int4", None, 32, 0, "NO", 1),
            ("name", "character varying", None, None, "pg_catalog", "varchar", 100, None, None, "NO", 2),
        ]

        conn = MagicMock()

        def execute_side_effect(sql, params=None):
            result = MagicMock()
            result.fetchall.return_value = columns
            return result

        conn.execute.side_effect = execute_side_effect

        @contextmanager
        def mock_conn():
            yield conn

        def cfg(pw):
            return PoolConfig(host="db", port=5432, dbname="t", user="u", password=pw)

        with patch("aethon_schema_driven_postgres.manager.create_pool") as mock_cp:
            mock_cp.side_effect = [MagicMock(), MagicMock()]
            for p in mock_cp.side_effect:
                p.connection = mock_conn

            provider = MagicMock(side_effect=[
                (cfg("p1"), "l1", 3600),
                (cfg("p2"), "l2", 3600),
            ])

            class T(SchemaDrivenTable):
                def schema_tag(self): return "public"
                def table_tag(self): return "t"
                def foreign_key_field(self): return None

            pm = PoolManager.with_vault(provider, on_refresh=[])
            table = T(pm.connection)
            pm._on_refresh.append(table.clear_cache)

            # Populate cache
            table.load_constraints()
            assert table._constraints is not None

            # Rotate
            pm.refresh()

            # Cache cleared — no stale data
            assert table._constraints is None
