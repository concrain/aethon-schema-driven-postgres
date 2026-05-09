"""Unit tests for SchemaDrivenTable.upsert_conflict_columns()."""

from unittest.mock import MagicMock

import pytest

from aethon.schema_driven_db.exceptions import AmbiguousConflictError, UpsertNotCapableError
from aethon.schema_driven_db.table import SchemaDrivenTable


class _ConflictTable(SchemaDrivenTable):
    _constraints = None
    _conflict_cols_cache = None

    @classmethod
    def schema_tag(cls) -> str:
        return "public"

    @classmethod
    def table_tag(cls) -> str:
        return "conflict_table"

    @classmethod
    def foreign_key_field(cls) -> str | None:
        return None


@pytest.fixture(autouse=True)
def reset_cache():
    _ConflictTable._constraints = None
    _ConflictTable._conflict_cols_cache = None
    yield
    _ConflictTable._constraints = None
    _ConflictTable._conflict_cols_cache = None


def _make_mock_db(rows: list[tuple]) -> MagicMock:
    mock_db = MagicMock()
    ctx = MagicMock()
    ctx.__enter__ = MagicMock(return_value=MagicMock())
    ctx.__exit__ = MagicMock(return_value=False)
    mock_db.get_connection.return_value = ctx
    mock_db.fetch_all.return_value = rows
    return mock_db


def test_raises_upsert_not_capable_when_no_unique_index():
    """Zero unique indexes → UpsertNotCapableError."""
    mock_db = _make_mock_db([])
    _ConflictTable._thread_ctx.db_manager = mock_db

    with pytest.raises(UpsertNotCapableError, match="no unique constraints"):
        _ConflictTable.upsert_conflict_columns()


def test_returns_single_unique_index_columns():
    """Single unique index → its columns returned in attnum order."""
    rows = [
        ("public.conflict_table_ticker_key", "ticker", 1),
        ("public.conflict_table_ticker_key", "exchange", 2),
    ]
    mock_db = _make_mock_db(rows)
    _ConflictTable._thread_ctx.db_manager = mock_db

    result = _ConflictTable.upsert_conflict_columns()
    assert result == ("ticker", "exchange")


def test_raises_ambiguous_conflict_for_multiple_unique_indexes():
    """Multiple unique indexes → AmbiguousConflictError."""
    rows = [
        ("public.idx_a", "col_a", 1),
        ("public.idx_b", "col_b", 1),
    ]
    mock_db = _make_mock_db(rows)
    _ConflictTable._thread_ctx.db_manager = mock_db

    with pytest.raises(AmbiguousConflictError, match="multiple unique indexes"):
        _ConflictTable.upsert_conflict_columns()


def test_conflict_cols_cache_prevents_second_db_call():
    """upsert_conflict_columns() returns cached result on second call."""
    rows = [("public.idx_pk", "id", 1)]
    mock_db = _make_mock_db(rows)
    _ConflictTable._thread_ctx.db_manager = mock_db

    _ = _ConflictTable.upsert_conflict_columns()
    _ = _ConflictTable.upsert_conflict_columns()

    assert mock_db.fetch_all.call_count == 1
