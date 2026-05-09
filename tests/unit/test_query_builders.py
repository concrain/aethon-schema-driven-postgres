"""Unit tests for SchemaDrivenTable query builder methods."""

from unittest.mock import MagicMock

import pytest

from aethon.schema_driven_db.table import SchemaDrivenTable


class _TradesTable(SchemaDrivenTable):
    _constraints = None
    _conflict_cols_cache = None

    @classmethod
    def schema_tag(cls) -> str:
        return "trading"

    @classmethod
    def table_tag(cls) -> str:
        return "trades"

    @classmethod
    def foreign_key_field(cls) -> str | None:
        return "account_id"


@pytest.fixture(autouse=True)
def reset_cache():
    _TradesTable._constraints = None
    _TradesTable._conflict_cols_cache = None
    yield
    _TradesTable._constraints = None
    _TradesTable._conflict_cols_cache = None


def _seed_constraints(cols: list[str]) -> None:
    """Populate _constraints with non-serial columns."""
    _TradesTable._constraints = {
        col: {
            "type": "text",
            "domain_schema": None,
            "domain": None,
            "udt_schema": "pg_catalog",
            "udt_name": "text",
            "max_length": None,
            "precision": None,
            "scale": 0,
            "nullable": False,
            "is_serial": False,
        }
        for col in cols
    }


def _seed_conflict(cols: tuple[str, ...]) -> None:
    _TradesTable._conflict_cols_cache = cols


def test_insert_query_contains_column_names():
    """insert_query() embeds all insertable column names."""
    _seed_constraints(["account_id", "symbol", "quantity"])
    sql = _TradesTable.insert_query()
    assert "trading.trades" in sql
    assert "account_id" in sql
    assert "symbol" in sql
    assert "quantity" in sql


def test_insert_query_placeholder_count_matches_column_count():
    """insert_query() has exactly as many %s placeholders as columns."""
    cols = ["account_id", "symbol", "quantity"]
    _seed_constraints(cols)
    sql = _TradesTable.insert_query()
    assert sql.count("%s") == len(cols)


def test_upsert_query_contains_on_conflict_clause():
    """upsert_query() includes ON CONFLICT ... DO NOTHING."""
    _seed_constraints(["account_id", "symbol", "quantity"])
    _seed_conflict(("symbol",))
    sql = _TradesTable.upsert_query()
    assert "ON CONFLICT" in sql
    assert "DO NOTHING" in sql
    assert "symbol" in sql


def test_upsert_query_conflict_cols_from_cache():
    """upsert_query() uses the conflict column cache, not a fresh DB call."""
    _seed_constraints(["account_id", "symbol"])
    _seed_conflict(("account_id",))
    sql = _TradesTable.upsert_query()
    assert "ON CONFLICT (account_id)" in sql


def test_insert_query_excludes_serial_pk():
    """Serial PK column is absent from insert_query()."""
    _TradesTable._constraints = {
        "id": {
            "type": "integer",
            "domain_schema": None,
            "domain": None,
            "udt_schema": "pg_catalog",
            "udt_name": "int4",
            "max_length": None,
            "precision": None,
            "scale": 0,
            "nullable": False,
            "is_serial": True,
        },
        "symbol": {
            "type": "text",
            "domain_schema": None,
            "domain": None,
            "udt_schema": "pg_catalog",
            "udt_name": "text",
            "max_length": None,
            "precision": None,
            "scale": 0,
            "nullable": False,
            "is_serial": False,
        },
    }
    sql = _TradesTable.insert_query()
    assert "id" not in sql.split("(")[1].split(")")[0]
    assert "symbol" in sql
