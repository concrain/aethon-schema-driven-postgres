"""
Integration tests for aethon-schema-driven-db against a real Postgres instance.

Requires testcontainers. Skipped unless RUN_INTEGRATION=1 is set.

Run with:
    RUN_INTEGRATION=1 pytest tests/integration/ -v -m integration
"""

import os

import pytest

INTEGRATION = os.getenv("RUN_INTEGRATION", "0") == "1"

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def postgres_dsn():
    """Spin up a transient Postgres container and yield its DSN."""
    if not INTEGRATION:
        pytest.skip("Set RUN_INTEGRATION=1 to run integration tests")

    from testcontainers.postgres import PostgresContainer

    with PostgresContainer("postgres:16") as pg:
        yield pg.get_connection_url().replace("postgresql+psycopg2://", "postgresql://")


@pytest.fixture(scope="module")
def db_manager(postgres_dsn):
    from aethon.schema_driven_db import DatabaseManager

    mgr = DatabaseManager(dsn=postgres_dsn)
    yield mgr
    mgr.close()


@pytest.fixture(scope="module")
def setup_schema(db_manager):
    """Create a test table with a UNIQUE constraint."""
    ddl = """
        CREATE TABLE IF NOT EXISTS public.test_market_data (
            ticker   TEXT        NOT NULL,
            exchange TEXT        NOT NULL,
            price    NUMERIC     NOT NULL,
            UNIQUE (ticker, exchange)
        )
    """
    with db_manager.get_connection() as conn:
        db_manager.execute(conn, ddl)
        conn.commit()
    yield
    with db_manager.get_connection() as conn:
        db_manager.execute(conn, "DROP TABLE IF EXISTS public.test_market_data")
        conn.commit()


def test_insert_row(db_manager, setup_schema):
    """insert_query() produces valid SQL that inserts a row."""
    from aethon.schema_driven_db import SchemaDrivenTable

    class MarketData(SchemaDrivenTable):
        _constraints = None
        _conflict_cols_cache = None

        @classmethod
        def schema_tag(cls) -> str:
            return "public"

        @classmethod
        def table_tag(cls) -> str:
            return "test_market_data"

        @classmethod
        def foreign_key_field(cls) -> str | None:
            return None

    SchemaDrivenTable.set_context(db_manager=db_manager, metrics=None)

    sql = MarketData.insert_query()
    cols = MarketData.insertable_columns()
    row = dict(zip(cols, ["AAPL", "NASDAQ", 182.5]))

    with db_manager.get_connection() as conn:
        db_manager.execute(conn, sql, [row[c] for c in cols])
        conn.commit()

    with db_manager.get_connection() as conn:
        result = db_manager.fetch_one(
            conn,
            "SELECT ticker, exchange FROM public.test_market_data WHERE ticker = %s",
            ("AAPL",),
        )
    assert result is not None
    assert result[0] == "AAPL"


def test_upsert_row_deduplicates(db_manager, setup_schema):
    """upsert_query() with ON CONFLICT DO NOTHING does not raise on duplicate."""
    from aethon.schema_driven_db import SchemaDrivenTable

    class MarketData(SchemaDrivenTable):
        _constraints = None
        _conflict_cols_cache = None

        @classmethod
        def schema_tag(cls) -> str:
            return "public"

        @classmethod
        def table_tag(cls) -> str:
            return "test_market_data"

        @classmethod
        def foreign_key_field(cls) -> str | None:
            return None

    SchemaDrivenTable.set_context(db_manager=db_manager, metrics=None)

    sql = MarketData.upsert_query()
    cols = MarketData.insertable_columns()
    row_vals = [row[c] for c in cols for row in [dict(zip(cols, ["TSLA", "NASDAQ", 250.0]))]]

    with db_manager.get_connection() as conn:
        db_manager.execute(conn, sql, row_vals)
        db_manager.execute(conn, sql, row_vals)  # duplicate — must not raise
        conn.commit()

    with db_manager.get_connection() as conn:
        result = db_manager.fetch_all(
            conn,
            "SELECT COUNT(*) FROM public.test_market_data WHERE ticker = %s",
            ("TSLA",),
        )
    assert result[0][0] == 1
