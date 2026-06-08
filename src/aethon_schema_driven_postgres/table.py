"""SchemaDrivenTable ABC — introspection-driven SQL generation.

Adapted from py-wrapper reference (6 changes per HANDOFF-07 Phase 2b):
  1. Constructor injection: get_connection callable (Gap 29)
  2. Direct psycopg3: conn.execute().fetchall() — no Protocol (Gap 12)
  3. Instance-level cache + MappingProxyType + clear_cache() (Gaps 10, 37)
  4. metrics removed (OTel post-Phase 2)
  5. %s placeholders — no change (psycopg3 also uses %s)
  6. threading.local() removed — constructor injection (Gap 29)

Postgres-only (pg_index, ::regclass, ON CONFLICT, ON COMMIT DROP).
Sync-only — callers use asyncio.to_thread() (Gap 36).
Temp-table: single-connection-single-transaction (Gap 40).
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable
from contextlib import AbstractContextManager
from types import MappingProxyType
from typing import Any

from psycopg import Connection

from aethon_schema_driven_postgres.exceptions import IntrospectionError

logger = logging.getLogger(__name__)

# Type for the connection provider (Gap 29)
GetConnection = Callable[[], AbstractContextManager[Connection[Any]]]


class SchemaDrivenTable(ABC):
    """Abstract base for schema-driven Postgres tables.

    Generates SQL at runtime by introspecting information_schema and pg_index.
    The Python model and DB schema can't drift because queries are built from
    the live catalog.

    Subclass contract (3 abstract methods):
        schema_tag() -> DB schema name
        table_tag() -> DB table name
        foreign_key_field() -> FK column name or None
    """

    def __init__(self, get_connection: GetConnection) -> None:
        """Construct with connection provider (Gap 29).

        Args:
            get_connection: Callable returning a context manager that yields
                a psycopg3 Connection. Use PoolManager.connection for auth-retry.
        """
        self._get_connection = get_connection
        self._constraints: MappingProxyType[str, dict[str, Any]] | None = None
        self._conflict_cols_cache: tuple[str, ...] | None = None

    # -- Abstract contract --

    @abstractmethod
    def schema_tag(self) -> str:
        """DB schema name (e.g. 'public')."""
        ...

    @abstractmethod
    def table_tag(self) -> str:
        """DB table name (e.g. 'maintenance_records')."""
        ...

    @abstractmethod
    def foreign_key_field(self) -> str | None:
        """FK column name, or None if no FK."""
        ...

    # -- Cache management (Gap 10/37) --

    def clear_cache(self) -> None:
        """Invalidate cached metadata. Wire as on_refresh callback (Gap 37)."""
        self._constraints = None
        self._conflict_cols_cache = None

    # -- Column policy --

    def infrastructure_columns(self) -> set[str]:
        """Columns in DB but not user-inserted (id + FK)."""
        cols = {"id"}
        fk = self.foreign_key_field()
        if fk:
            cols.add(fk)
        return cols

    def insertable_columns(self) -> tuple[str, ...]:
        """Columns to INSERT, ordinal order, excluding serial PKs."""
        return tuple(
            col for col, meta in self.load_constraints().items()
            if not meta.get("is_serial", False)
        )

    # -- Schema introspection --

    def load_constraints(self) -> MappingProxyType[str, dict[str, Any]]:
        """Load and cache column constraints from information_schema."""
        if self._constraints is None:
            raw = self._get_column_constraints()
            self._constraints = MappingProxyType(raw)
            logger.info(
                "schema-driven — constraints cached [%s.%s]",
                self.schema_tag(), self.table_tag(),
            )
        return self._constraints

    def _get_column_constraints(self) -> dict[str, dict[str, Any]]:
        """Query information_schema.columns for column metadata."""
        schema = self.schema_tag()
        table = self.table_tag()
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT column_name,
                       data_type,
                       domain_schema,
                       domain_name,
                       udt_schema,
                       udt_name,
                       character_maximum_length,
                       numeric_precision,
                       numeric_scale,
                       is_nullable,
                       ordinal_position
                FROM   information_schema.columns
                WHERE  table_schema = %s
                  AND  table_name   = %s
                ORDER  BY ordinal_position
                """,
                (schema, table),
            ).fetchall()

        if not rows:
            raise IntrospectionError(
                f"No columns found for {schema}.{table} — table may not exist"
            )

        return {
            col: {
                "type": dtype,
                "domain_schema": dom_schema,
                "domain": dom_name,
                "udt_schema": udt_schema,
                "udt_name": udt_name,
                "max_length": char_len,
                "precision": prec,
                "scale": scale or 0,
                "nullable": nullable == "YES",
                "is_serial": dtype == "integer" and col == "id",
            }
            for col, dtype, dom_schema, dom_name, udt_schema, udt_name,
            char_len, prec, scale, nullable, _ in rows
        }

    def upsert_conflict_columns(self) -> tuple[str, ...]:
        """Auto-detect conflict target from pg_index unique indexes.

        Policy (exactly-one):
        - Zero unique indexes -> raises IntrospectionError
        - Exactly one -> returns its columns
        - More than one -> raises IntrospectionError (subclass must override)

        PK IS a valid conflict target (docstring fixed per Gap coupling #5).
        """
        if self._conflict_cols_cache is not None:
            return self._conflict_cols_cache

        qualified = f"{self.schema_tag()}.{self.table_tag()}"

        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT i.indexrelid::regclass::text  AS index_name,
                       a.attname                     AS column_name,
                       array_position(i.indkey, a.attnum) AS col_order
                FROM   pg_index   i
                JOIN   pg_attribute a
                       ON  a.attrelid = i.indrelid
                       AND a.attnum   = ANY (i.indkey)
                WHERE  i.indrelid     = %s::regclass
                  AND  i.indisunique
                ORDER  BY i.indexrelid, array_position(i.indkey, a.attnum)
                """,
                (qualified,),
            ).fetchall()

        # Group columns by index
        indexes: dict[str, list[tuple[int, str]]] = {}
        for index_name, col_name, col_order in rows:
            indexes.setdefault(index_name, []).append((col_order, col_name))

        if len(indexes) == 0:
            raise IntrospectionError(
                f"No unique indexes found on {qualified} — table is not "
                f"upsert-capable. Add a UNIQUE constraint or override "
                f"upsert_conflict_columns()."
            )

        if len(indexes) > 1:
            names = sorted(indexes.keys())
            raise IntrospectionError(
                f"Multiple unique indexes found on {qualified}: {names} — "
                f"ambiguous conflict target. Override upsert_conflict_columns()."
            )

        # Exactly one — extract columns in index-key order
        only_index_cols = next(iter(indexes.values()))
        only_index_cols.sort(key=lambda pair: pair[0])
        cols = tuple(col_name for _, col_name in only_index_cols)
        self._conflict_cols_cache = cols
        logger.info(
            "schema-driven — upsert conflict cols [%s.%s] -> %s",
            self.schema_tag(), self.table_tag(), cols,
        )
        return cols

    # -- Query builders --

    def insert_query(self) -> str:
        """Parameterized INSERT from information_schema column order."""
        cols = self.insertable_columns()
        fields = ", ".join(cols)
        placeholders = ", ".join(["%s"] * len(cols))
        return (
            f"INSERT INTO {self.schema_tag()}.{self.table_tag()} "
            f"({fields}) VALUES ({placeholders})"
        )

    def upsert_query(self) -> str:
        """INSERT ... ON CONFLICT (...) DO NOTHING."""
        cols = self.insertable_columns()
        fields = ", ".join(cols)
        placeholders = ", ".join(["%s"] * len(cols))
        conflict_cols = ", ".join(self.upsert_conflict_columns())
        return (
            f"INSERT INTO {self.schema_tag()}.{self.table_tag()} "
            f"({fields}) VALUES ({placeholders}) "
            f"ON CONFLICT ({conflict_cols}) DO NOTHING"
        )

    # -- Temp-table staging (Gap 40: single-connection-single-transaction) --

    def temp_table_name(self) -> str:
        """Temp table name (no schema prefix — lives in pg_temp)."""
        return f"{self.table_tag()}_tmp"

    def _render_column_type(self, meta: dict[str, Any]) -> str:
        """Reconstruct Postgres type expression for CREATE TEMP TABLE."""
        dtype = str(meta.get("type", ""))

        if meta.get("domain"):
            return f"{meta['domain_schema']}.{meta['domain']}"

        if dtype == "USER-DEFINED":
            return f"{meta['udt_schema']}.{meta['udt_name']}"

        if dtype in ("character varying", "character"):
            max_len = meta.get("max_length")
            return f"{dtype}({max_len})" if max_len else dtype

        if dtype == "numeric":
            prec = meta.get("precision")
            if prec:
                scale = meta.get("scale", 0) or 0
                return f"numeric({prec},{scale})"
            return "numeric"

        return dtype

    def create_temp_table_query(self) -> str:
        """CREATE TEMP TABLE mirroring main-table layout (ON COMMIT DROP)."""
        lines: list[str] = []
        for col, meta in self.load_constraints().items():
            if meta.get("is_serial"):
                continue
            type_expr = self._render_column_type(meta)
            line = f"    {col} {type_expr}"
            if not meta.get("nullable", True):
                line += " NOT NULL"
            lines.append(line)

        body = ",\n".join(lines)
        return (
            f"CREATE TEMP TABLE {self.temp_table_name()} (\n"
            f"{body}\n"
            f") ON COMMIT DROP"
        )

    def insert_from_temp_query(self) -> str:
        """INSERT INTO main SELECT FROM temp (promote staged rows)."""
        cols = self.insertable_columns()
        fields = ", ".join(cols)
        return (
            f"INSERT INTO {self.schema_tag()}.{self.table_tag()} ({fields}) "
            f"SELECT {fields} FROM {self.temp_table_name()}"
        )
