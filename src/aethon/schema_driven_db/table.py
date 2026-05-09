"""
Abstract base for any DB table whose SQL is derived at runtime from
information_schema.

Concrete subclasses supply only:
  - schema_tag()        DB schema
  - table_tag()         DB table
  - foreign_key_field() FK column name or None

Provides (public contract — v1):
  - load_constraints()         column metadata cached from information_schema
  - insertable_columns()       columns to INSERT (excludes serial PK), ordinal order
  - upsert_conflict_columns()  non-PK unique-constraint columns (auto-detected)
  - insert_query()             plain INSERT ... VALUES (%s, ...)
  - upsert_query()             INSERT ... ON CONFLICT (...) DO NOTHING

Auto-detection policy for upsert conflict targets
-------------------------------------------------
upsert_conflict_columns() queries pg_index for unique indexes (including PK):
  - exactly one      → returns its columns
  - zero             → raises UpsertNotCapableError
  - more than one    → raises AmbiguousConflictError
                       (subclass must override upsert_conflict_columns())
"""

from __future__ import annotations

import logging
import threading
from abc import ABC, abstractmethod

from aethon.schema_driven_db.exceptions import (
    AmbiguousConflictError,
    UpsertNotCapableError,
)
from aethon.schema_driven_db.manager import DatabaseManager

logger = logging.getLogger(__name__)


class SchemaDrivenTable(ABC):
    """Abstract base for schema-driven DB tables."""

    # Per-subclass caches — set on the concrete subclass via cls.<attr> = ...
    _constraints: dict[str, dict] | None = None
    _conflict_cols_cache: tuple[str, ...] | None = None

    # Process-scoped context — all subclasses share the same thread-local.
    _thread_ctx = threading.local()

    # ---------- context ----------

    @classmethod
    def set_context(cls, db_manager: DatabaseManager, metrics: object) -> None:
        """Inject the process-scoped DatabaseManager + metrics handle. Call once at startup."""
        cls._thread_ctx.db_manager = db_manager
        cls._thread_ctx.metrics = metrics

    @classmethod
    def db_manager(cls) -> DatabaseManager:
        """Return the injected DatabaseManager."""
        return cls._thread_ctx.db_manager

    @classmethod
    def metrics(cls) -> object:
        """Return the injected metrics handle."""
        return cls._thread_ctx.metrics

    # ---------- abstract contract ----------

    @classmethod
    @abstractmethod
    def schema_tag(cls) -> str:
        """Postgres schema name (e.g. 'public')."""

    @classmethod
    @abstractmethod
    def table_tag(cls) -> str:
        """Table name (e.g. 'market_data')."""

    @classmethod
    @abstractmethod
    def foreign_key_field(cls) -> str | None:
        """Primary FK field name, or None if not applicable."""

    # ---------- column policy ----------

    @classmethod
    def insertable_columns(cls) -> tuple[str, ...]:
        """DB columns to INSERT, in information_schema ordinal order, excluding serial PKs."""
        return tuple(
            col for col, meta in cls.load_constraints().items()
            if not meta.get("is_serial", False)
        )

    # ---------- introspection ----------

    @classmethod
    def load_constraints(cls) -> dict[str, dict]:
        """Load and cache column constraints once per concrete subclass."""
        if cls._constraints is None:
            cls._constraints = cls._fetch_column_constraints()
            logger.info(
                "schema-driven [constraints cached] %s.%s",
                cls.schema_tag(),
                cls.table_tag(),
            )
        return cls._constraints

    @classmethod
    def _fetch_column_constraints(cls) -> dict[str, dict]:
        """Query information_schema.columns for column metadata via dict-cursor."""
        db = cls.db_manager()
        with db.get_connection() as conn:
            rows = db.fetch_all_dict(
                conn,
                """
                SELECT column_name, data_type,
                       domain_schema, domain_name,
                       udt_schema, udt_name,
                       character_maximum_length, numeric_precision, numeric_scale,
                       is_nullable, ordinal_position
                FROM   information_schema.columns
                WHERE  table_schema = %s AND table_name = %s
                ORDER  BY ordinal_position
                """,
                (cls.schema_tag(), cls.table_tag()),
            )
        return {
            r["column_name"]: {
                "type": r["data_type"],
                "domain_schema": r["domain_schema"],
                "domain": r["domain_name"],
                "udt_schema": r["udt_schema"],
                "udt_name": r["udt_name"],
                "max_length": r["character_maximum_length"],
                "precision": r["numeric_precision"],
                "scale": r["numeric_scale"] or 0,
                "nullable": r["is_nullable"] == "YES",
                "is_serial": r["data_type"] == "integer" and r["column_name"] == "id",
            }
            for r in rows
        }

    @classmethod
    def upsert_conflict_columns(cls) -> tuple[str, ...]:
        """
        Return the columns of the single unique constraint on this table.

        Queries pg_index for unique indexes (including PRIMARY KEY).
        Tables with natural keys (e.g. PK on `type`) use the PK as conflict
        target since they have no separate UNIQUE constraint.
        """
        if cls._conflict_cols_cache is not None:
            return cls._conflict_cols_cache

        db = cls.db_manager()
        qualified = f"{cls.schema_tag()}.{cls.table_tag()}"

        with db.get_connection() as conn:
            rows = db.fetch_all(
                conn,
                """
                SELECT i.indexrelid::regclass::text  AS index_name,
                       a.attname                     AS column_name,
                       array_position(i.indkey, a.attnum) AS col_order
                FROM   pg_index i
                JOIN   pg_attribute a
                       ON  a.attrelid = i.indrelid
                       AND a.attnum   = ANY (i.indkey)
                WHERE  i.indrelid = %s::regclass
                  AND  i.indisunique
                ORDER  BY i.indexrelid, array_position(i.indkey, a.attnum)
                """,
                (qualified,),
            )

        indexes: dict[str, list[tuple[int, str]]] = {}
        for index_name, col_name, col_order in rows:
            indexes.setdefault(index_name, []).append((col_order, col_name))

        if not indexes:
            raise UpsertNotCapableError(
                f"{cls.__name__}: no unique constraints found on {qualified}. "
                "Add a PRIMARY KEY or UNIQUE constraint, or override upsert_conflict_columns()."
            )

        if len(indexes) > 1:
            raise AmbiguousConflictError(
                f"{cls.__name__}: multiple unique indexes on {qualified} "
                f"({sorted(indexes)}). Override upsert_conflict_columns() to disambiguate."
            )

        only_index_cols = next(iter(indexes.values()))
        only_index_cols.sort(key=lambda pair: pair[0])
        cols = tuple(col_name for _, col_name in only_index_cols)

        cls._conflict_cols_cache = cols
        logger.info(
            "schema-driven [upsert conflict cols] %s.%s -> %s",
            cls.schema_tag(),
            cls.table_tag(),
            cols,
        )
        return cols

    # ---------- query builders ----------

    @classmethod
    def insert_query(cls) -> str:
        """Build a parameterised INSERT statement for this table."""
        cols = cls.insertable_columns()
        fields = ", ".join(cols)
        placeholders = ", ".join(["%s"] * len(cols))
        return (
            f"INSERT INTO {cls.schema_tag()}.{cls.table_tag()} "
            f"({fields}) VALUES ({placeholders})"
        )

    @classmethod
    def upsert_query(cls) -> str:
        """Build a parameterised INSERT ... ON CONFLICT (...) DO NOTHING statement."""
        cols = cls.insertable_columns()
        fields = ", ".join(cols)
        placeholders = ", ".join(["%s"] * len(cols))
        conflict_cols = ", ".join(cls.upsert_conflict_columns())
        return (
            f"INSERT INTO {cls.schema_tag()}.{cls.table_tag()} "
            f"({fields}) VALUES ({placeholders}) "
            f"ON CONFLICT ({conflict_cols}) DO NOTHING"
        )
