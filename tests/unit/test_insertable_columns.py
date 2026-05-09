"""Unit tests for SchemaDrivenTable.insertable_columns()."""

from unittest.mock import MagicMock, patch

import pytest

from aethon.schema_driven_db.table import SchemaDrivenTable


class _FakeTable(SchemaDrivenTable):
    _constraints = None
    _conflict_cols_cache = None

    @classmethod
    def schema_tag(cls) -> str:
        return "public"

    @classmethod
    def table_tag(cls) -> str:
        return "fake_table"

    @classmethod
    def foreign_key_field(cls) -> str | None:
        return None


@pytest.fixture(autouse=True)
def reset_cache():
    """Reset per-subclass caches before each test."""
    _FakeTable._constraints = None
    _FakeTable._conflict_cols_cache = None
    yield
    _FakeTable._constraints = None
    _FakeTable._conflict_cols_cache = None


def _make_col(name: str, is_serial: bool = False) -> dict:
    return {
        "type": "integer" if is_serial else "text",
        "domain_schema": None,
        "domain": None,
        "udt_schema": "pg_catalog",
        "udt_name": "int4" if is_serial else "text",
        "max_length": None,
        "precision": None,
        "scale": 0,
        "nullable": False,
        "is_serial": is_serial,
    }


def test_insertable_columns_excludes_serial_pk():
    """Serial PK column is excluded from insertable_columns."""
    _FakeTable._constraints = {
        "id": _make_col("id", is_serial=True),
        "name": _make_col("name"),
        "value": _make_col("value"),
    }
    result = _FakeTable.insertable_columns()
    assert "id" not in result
    assert "name" in result
    assert "value" in result


def test_insertable_columns_preserves_order():
    """insertable_columns() preserves dict insertion (ordinal) order."""
    _FakeTable._constraints = {
        "id": _make_col("id", is_serial=True),
        "alpha": _make_col("alpha"),
        "beta": _make_col("beta"),
        "gamma": _make_col("gamma"),
    }
    result = _FakeTable.insertable_columns()
    assert result == ("alpha", "beta", "gamma")


def test_insertable_columns_all_non_serial():
    """When no serial PK exists all columns are returned."""
    _FakeTable._constraints = {
        "ticker": _make_col("ticker"),
        "price": _make_col("price"),
    }
    result = _FakeTable.insertable_columns()
    assert result == ("ticker", "price")


def test_load_constraints_caches_result():
    """load_constraints() calls _fetch_column_constraints only once."""
    mock_db = MagicMock()
    mock_db.get_connection.return_value.__enter__ = lambda s: MagicMock()
    mock_db.get_connection.return_value.__exit__ = MagicMock(return_value=False)
    mock_db.fetch_all_dict.return_value = [
        {
            "column_name": "id",
            "data_type": "integer",
            "domain_schema": None,
            "domain_name": None,
            "udt_schema": "pg_catalog",
            "udt_name": "int4",
            "character_maximum_length": None,
            "numeric_precision": 32,
            "numeric_scale": None,
            "is_nullable": "NO",
            "ordinal_position": 1,
        }
    ]
    _FakeTable._thread_ctx.db_manager = mock_db

    _ = _FakeTable.load_constraints()
    _ = _FakeTable.load_constraints()

    assert mock_db.fetch_all_dict.call_count == 1
