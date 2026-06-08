"""Tests for ABC + PoolManager wiring (Phase 9).

Verifies:
- SchemaDrivenTable uses PoolManager.connection() as get_connection (Gap 33)
- Cache uses MappingProxyType + atomic swap (Gap 10)
- clear_cache() wired as on_refresh callback invalidates on rotation (Gap 37)
"""

from contextlib import contextmanager
from types import MappingProxyType
from unittest.mock import MagicMock, patch

from aethon_schema_driven_postgres.manager import PoolManager
from aethon_schema_driven_postgres.models import PoolConfig
from aethon_schema_driven_postgres.table import SchemaDrivenTable


def _cfg(pw="p"):
    return PoolConfig(host="db", port=5432, dbname="test", user="u", password=pw)


# Standard column rows
_COLUMNS = [
    ("id", "integer", None, None, "pg_catalog", "int4", None, 32, 0, "NO", 1),
    ("name", "character varying", None, None, "pg_catalog", "varchar", 100, None, None, "NO", 2),
    ("value", "numeric", None, None, "pg_catalog", "numeric", None, 10, 2, "YES", 3),
]


def _make_pool_and_table():
    """Create a PoolManager + SchemaDrivenTable wired together."""
    conn = MagicMock()

    def execute_side_effect(sql, params=None):
        result = MagicMock()
        if "information_schema.columns" in sql:
            result.fetchall.return_value = _COLUMNS
        else:
            result.fetchall.return_value = []
        return result

    conn.execute.side_effect = execute_side_effect

    @contextmanager
    def mock_connection():
        yield conn

    pool = MagicMock()
    pool.connection = mock_connection

    pm = PoolManager(pool)

    class TestTable(SchemaDrivenTable):
        def schema_tag(self): return "public"
        def table_tag(self): return "widgets"
        def foreign_key_field(self): return None

    # Wire ABC to use PoolManager.connection as get_connection
    table = TestTable(pm.connection)
    return pm, table, conn


class TestPoolManagerAsConnectionProvider:
    """Gap 33: PoolManager owns pool, ABC acquires connections through it."""

    def test_table_uses_pool_manager_connection(self):
        pm, table, conn = _make_pool_and_table()
        constraints = table.load_constraints()
        assert "name" in constraints
        # Verify the connection was used (execute was called)
        assert conn.execute.call_count == 1

    def test_table_insert_query_via_pool_manager(self):
        pm, table, _ = _make_pool_and_table()
        q = table.insert_query()
        assert "INSERT INTO public.widgets" in q
        assert "(name, value)" in q


class TestImmutableSwapCache:
    """Gap 10: MappingProxyType cache, atomic swap."""

    def test_constraints_is_mapping_proxy(self):
        _, table, _ = _make_pool_and_table()
        constraints = table.load_constraints()
        assert isinstance(constraints, MappingProxyType)

    def test_cache_is_none_after_clear(self):
        _, table, _ = _make_pool_and_table()
        table.load_constraints()
        assert table._constraints is not None
        table.clear_cache()
        assert table._constraints is None
        assert table._conflict_cols_cache is None

    def test_cache_repopulates_after_clear(self):
        _, table, conn = _make_pool_and_table()
        table.load_constraints()
        table.clear_cache()
        table.load_constraints()
        # Two introspection calls (original + after clear)
        assert conn.execute.call_count == 2


class TestOnRefreshCallbackWiring:
    """Gap 37: clear_cache registered as on_refresh callback."""

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_clear_cache_fires_on_credential_rotation(self, mock_create):
        """End-to-end: rotate credentials → on_refresh fires → cache cleared."""
        first_pool = MagicMock()
        second_pool = MagicMock()

        # Mock pool.connection() to return a usable context manager
        conn = MagicMock()
        def execute_side_effect(sql, params=None):
            result = MagicMock()
            if "information_schema.columns" in sql:
                result.fetchall.return_value = _COLUMNS
            else:
                result.fetchall.return_value = []
            return result
        conn.execute.side_effect = execute_side_effect

        @contextmanager
        def mock_conn():
            yield conn

        first_pool.connection = mock_conn
        second_pool.connection = mock_conn
        mock_create.side_effect = [first_pool, second_pool]

        provider = MagicMock(side_effect=[
            (_cfg("p1"), "l1", 3600),
            (_cfg("p2"), "l2", 3600),
        ])

        # Create table FIRST so we can register its clear_cache
        class TestTable(SchemaDrivenTable):
            def schema_tag(self): return "public"
            def table_tag(self): return "widgets"
            def foreign_key_field(self): return None

        pm = PoolManager.with_vault(provider, on_refresh=[])
        table = TestTable(pm.connection)

        # Register clear_cache as on_refresh callback
        pm._on_refresh.append(table.clear_cache)

        # Populate cache
        table.load_constraints()
        assert table._constraints is not None

        # Rotate credentials
        pm.refresh()

        # Cache should be cleared by the on_refresh callback
        assert table._constraints is None

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_multiple_tables_all_cleared(self, mock_create):
        """Multiple tables registered — all caches cleared on rotation."""
        pool1 = MagicMock()
        pool2 = MagicMock()

        conn = MagicMock()
        def execute_side_effect(sql, params=None):
            result = MagicMock()
            result.fetchall.return_value = _COLUMNS
            return result
        conn.execute.side_effect = execute_side_effect

        @contextmanager
        def mock_conn():
            yield conn

        pool1.connection = mock_conn
        pool2.connection = mock_conn
        mock_create.side_effect = [pool1, pool2]

        provider = MagicMock(side_effect=[
            (_cfg("p1"), "l1", 3600),
            (_cfg("p2"), "l2", 3600),
        ])

        class TableA(SchemaDrivenTable):
            def schema_tag(self): return "public"
            def table_tag(self): return "table_a"
            def foreign_key_field(self): return None

        class TableB(SchemaDrivenTable):
            def schema_tag(self): return "public"
            def table_tag(self): return "table_b"
            def foreign_key_field(self): return None

        pm = PoolManager.with_vault(provider, on_refresh=[])
        a = TableA(pm.connection)
        b = TableB(pm.connection)

        pm._on_refresh.extend([a.clear_cache, b.clear_cache])

        a.load_constraints()
        b.load_constraints()
        assert a._constraints is not None
        assert b._constraints is not None

        pm.refresh()

        assert a._constraints is None
        assert b._constraints is None
