"""Tests for table.py — SchemaDrivenTable ABC."""

from contextlib import contextmanager
from types import MappingProxyType
from unittest.mock import MagicMock

import pytest

from aethon_schema_driven_postgres.exceptions import IntrospectionError
from aethon_schema_driven_postgres.table import SchemaDrivenTable


# -- Test subclass --

def _make_table(columns_rows=None, index_rows=None):
    """Create a concrete subclass with mocked connection."""
    conn = MagicMock()

    call_count = [0]

    def execute_side_effect(sql, params=None):
        result = MagicMock()
        call_count[0] += 1
        if "information_schema.columns" in sql:
            result.fetchall.return_value = columns_rows or []
        elif "pg_index" in sql:
            result.fetchall.return_value = index_rows or []
        else:
            result.fetchall.return_value = []
        return result

    conn.execute.side_effect = execute_side_effect

    @contextmanager
    def get_connection():
        yield conn

    class TestTable(SchemaDrivenTable):
        def schema_tag(self):
            return "public"

        def table_tag(self):
            return "widgets"

        def foreign_key_field(self):
            return "category_id"

    return TestTable(get_connection), conn


# Standard column rows for a typical table
_COLUMNS = [
    ("id", "integer", None, None, "pg_catalog", "int4", None, 32, 0, "NO", 1),
    ("name", "character varying", None, None, "pg_catalog", "varchar", 100, None, None, "NO", 2),
    ("value", "numeric", None, None, "pg_catalog", "numeric", None, 10, 2, "YES", 3),
    ("category_id", "integer", None, None, "pg_catalog", "int4", None, 32, 0, "NO", 4),
]

# Single unique index (PK on id)
_INDEX_ONE = [
    ("widgets_pkey", "id", 1),
]

# Multiple unique indexes
_INDEX_MULTI = [
    ("widgets_pkey", "id", 1),
    ("widgets_name_key", "name", 1),
]


class TestAbstractContract:
    def test_cannot_instantiate_abc(self):
        with pytest.raises(TypeError):
            SchemaDrivenTable(MagicMock())  # type: ignore[abstract]

    def test_subclass_methods(self):
        table, _ = _make_table(_COLUMNS)
        assert table.schema_tag() == "public"
        assert table.table_tag() == "widgets"
        assert table.foreign_key_field() == "category_id"


class TestLoadConstraints:
    def test_caches_result(self):
        table, conn = _make_table(_COLUMNS)
        result1 = table.load_constraints()
        result2 = table.load_constraints()
        assert result1 is result2
        # Only one call to execute (cached)
        assert conn.execute.call_count == 1

    def test_returns_mapping_proxy(self):
        table, _ = _make_table(_COLUMNS)
        result = table.load_constraints()
        assert isinstance(result, MappingProxyType)

    def test_empty_table_raises(self):
        table, _ = _make_table([])
        with pytest.raises(IntrospectionError, match="No columns found"):
            table.load_constraints()

    def test_column_metadata(self):
        table, _ = _make_table(_COLUMNS)
        constraints = table.load_constraints()
        assert "id" in constraints
        assert constraints["id"]["is_serial"] is True
        assert constraints["name"]["type"] == "character varying"
        assert constraints["name"]["max_length"] == 100
        assert constraints["value"]["precision"] == 10
        assert constraints["value"]["scale"] == 2


class TestClearCache:
    def test_clears_constraints(self):
        table, conn = _make_table(_COLUMNS)
        table.load_constraints()
        table.clear_cache()
        assert table._constraints is None
        assert table._conflict_cols_cache is None

    def test_reload_after_clear(self):
        table, conn = _make_table(_COLUMNS)
        table.load_constraints()
        table.clear_cache()
        table.load_constraints()
        assert conn.execute.call_count == 2


class TestInsertableColumns:
    def test_excludes_serial_pk(self):
        table, _ = _make_table(_COLUMNS)
        cols = table.insertable_columns()
        assert "id" not in cols
        assert "name" in cols
        assert "value" in cols
        assert "category_id" in cols

    def test_ordinal_order(self):
        table, _ = _make_table(_COLUMNS)
        cols = table.insertable_columns()
        assert cols == ("name", "value", "category_id")


class TestInfrastructureColumns:
    def test_includes_id_and_fk(self):
        table, _ = _make_table(_COLUMNS)
        infra = table.infrastructure_columns()
        assert "id" in infra
        assert "category_id" in infra

    def test_no_fk(self):
        @contextmanager
        def get_conn():
            yield MagicMock()

        class NoFKTable(SchemaDrivenTable):
            def schema_tag(self): return "public"
            def table_tag(self): return "t"
            def foreign_key_field(self): return None

        table = NoFKTable(get_conn)
        assert table.infrastructure_columns() == {"id"}


class TestUpsertConflictColumns:
    def test_single_index(self):
        table, _ = _make_table(_COLUMNS, _INDEX_ONE)
        cols = table.upsert_conflict_columns()
        assert cols == ("id",)

    def test_caches_result(self):
        table, conn = _make_table(_COLUMNS, _INDEX_ONE)
        table.upsert_conflict_columns()
        calls_after_first = conn.execute.call_count
        table.upsert_conflict_columns()
        # Second call should not trigger another execute
        assert conn.execute.call_count == calls_after_first

    def test_zero_indexes_raises(self):
        table, _ = _make_table(_COLUMNS, [])
        with pytest.raises(IntrospectionError, match="No unique indexes"):
            table.upsert_conflict_columns()

    def test_multiple_indexes_raises(self):
        table, _ = _make_table(_COLUMNS, _INDEX_MULTI)
        with pytest.raises(IntrospectionError, match="Multiple unique indexes"):
            table.upsert_conflict_columns()


class TestQueryBuilders:
    def test_insert_query(self):
        table, _ = _make_table(_COLUMNS)
        q = table.insert_query()
        assert "INSERT INTO public.widgets" in q
        assert "(name, value, category_id)" in q
        assert "(%s, %s, %s)" in q

    def test_upsert_query(self):
        table, _ = _make_table(_COLUMNS, _INDEX_ONE)
        q = table.upsert_query()
        assert "ON CONFLICT (id) DO NOTHING" in q

    def test_create_temp_table_query(self):
        table, _ = _make_table(_COLUMNS)
        q = table.create_temp_table_query()
        assert "CREATE TEMP TABLE widgets_tmp" in q
        assert "ON COMMIT DROP" in q
        assert "name character varying(100) NOT NULL" in q
        assert "value numeric(10,2)" in q
        # Serial id should NOT be in temp table
        assert "    id " not in q

    def test_insert_from_temp_query(self):
        table, _ = _make_table(_COLUMNS)
        q = table.insert_from_temp_query()
        assert "INSERT INTO public.widgets (name, value, category_id)" in q
        assert "SELECT name, value, category_id FROM widgets_tmp" in q

    def test_temp_table_name(self):
        table, _ = _make_table(_COLUMNS)
        assert table.temp_table_name() == "widgets_tmp"


class TestRenderColumnType:
    def test_domain_type(self):
        table, _ = _make_table(_COLUMNS)
        meta = {"type": "USER-DEFINED", "domain_schema": "public", "domain": "my_domain"}
        assert table._render_column_type(meta) == "public.my_domain"

    def test_user_defined_enum(self):
        table, _ = _make_table(_COLUMNS)
        meta = {"type": "USER-DEFINED", "udt_schema": "public", "udt_name": "status_enum"}
        assert table._render_column_type(meta) == "public.status_enum"

    def test_varchar_with_length(self):
        table, _ = _make_table(_COLUMNS)
        meta = {"type": "character varying", "max_length": 255}
        assert table._render_column_type(meta) == "character varying(255)"

    def test_varchar_without_length(self):
        table, _ = _make_table(_COLUMNS)
        meta = {"type": "character varying", "max_length": None}
        assert table._render_column_type(meta) == "character varying"

    def test_numeric_with_precision(self):
        table, _ = _make_table(_COLUMNS)
        meta = {"type": "numeric", "precision": 8, "scale": 3}
        assert table._render_column_type(meta) == "numeric(8,3)"

    def test_numeric_without_precision(self):
        table, _ = _make_table(_COLUMNS)
        meta = {"type": "numeric", "precision": None}
        assert table._render_column_type(meta) == "numeric"

    def test_plain_type(self):
        table, _ = _make_table(_COLUMNS)
        meta = {"type": "boolean"}
        assert table._render_column_type(meta) == "boolean"
