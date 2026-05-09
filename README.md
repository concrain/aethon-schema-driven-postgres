# aethon-schema-driven-db

Schema-driven Postgres INSERT/UPSERT library. Derives column lists and conflict targets
from `information_schema` and `pg_index` at runtime — no hand-written SQL.

Part of `aethon/infra/db/`. Distributed as a versioned wheel on the GitLab Package Registry
per ADR-024. ADR-038 is the architecture decision record.

---

## 1. What breaks without this?

Every service that writes Postgres rows today hand-rolls `INSERT INTO schema.table (col1, col2, ...)
VALUES (%s, %s, ...)` inline. Two structural problems follow:

**INSERT SQL drift.** Each copy of "the list of insertable columns" must be kept in sync with the
live schema. Miss one during a migration and the service crashes on a constraint violation that no
unit test caught.

**Upsert conflict-target inconsistency.** `ON CONFLICT (col_a) DO NOTHING` requires knowing which
`UNIQUE` constraint to target. Hard-coded targets break silently when the constraint is renamed or
a new one is added.

This package fixes both at the `aethon/infra/` SSOT level: the column list and the conflict target
are derived from one query each time the process starts. Every consuming service extends an ABC and
supplies only `schema_tag()`, `table_tag()`, and `foreign_key_field()`.

---

## 2. Minimal working example

```python
from aethon.schema_driven_db import DatabaseManager, SchemaDrivenTable

# --- 1. Bootstrap once at startup ---
db = DatabaseManager(dsn="host=localhost dbname=mydb user=app password=secret")
SchemaDrivenTable.set_context(db_manager=db, metrics=None)

# --- 2. Define your table subclass (per-service) ---
class TradesTable(SchemaDrivenTable):
    @classmethod
    def schema_tag(cls) -> str:
        return "trading"

    @classmethod
    def table_tag(cls) -> str:
        return "trades"

    @classmethod
    def foreign_key_field(cls) -> str | None:
        return "account_id"

# --- 3. Use ---
row = {"account_id": "acct-1", "symbol": "AAPL", "quantity": 10, "price": 182.5}

# INSERT (plain, no conflict handling):
sql = TradesTable.insert_query()
with db.get_connection() as conn:
    db.execute(conn, sql, [row[c] for c in TradesTable.insertable_columns()])
    conn.commit()

# UPSERT (ON CONFLICT ... DO NOTHING, conflict target auto-detected):
sql = TradesTable.upsert_query()
with db.get_connection() as conn:
    db.execute(conn, sql, [row[c] for c in TradesTable.insertable_columns()])
    conn.commit()
```

---

## 3. How does it work?

```mermaid
graph LR
    A[SchemaDrivenTable subclass] -->|set_context| B[DatabaseManager]
    A -->|load_constraints| C[information_schema.columns]
    A -->|upsert_conflict_columns| D[pg_index UNIQUE constraints]
    C -->|insertable_columns| E[insert_query / upsert_query]
    D -->|conflict target| E
    E -->|parameterised SQL| F[Postgres]

    B -->|get_connection| F
    B -->|fetch_all_dict| C
    B -->|fetch_all| D
```

**Caching:** `load_constraints()` and `upsert_conflict_columns()` both cache their results on the
concrete subclass. Each query runs at most once per process lifetime.

**`_fetch_column_constraints`** uses `psycopg2.extras.RealDictCursor` (dict-keyed rows) rather
than positional tuple unpacking — reordering `SELECT` columns cannot silently break the mapping.

**Serial PK detection:** columns where `data_type = 'integer'` and `column_name = 'id'` are
flagged `is_serial = True` and excluded from `insertable_columns()`. Tables with natural PKs
(non-integer or non-`id`) are treated as fully insertable; serial detection is deliberate and
conservative.

---

## Error handling

| Exception | When raised | Resolution |
|-----------|-------------|------------|
| `UpsertNotCapableError` | `upsert_conflict_columns()` finds zero unique indexes | Add a `PRIMARY KEY` or `UNIQUE` constraint, or override `upsert_conflict_columns()` on the subclass |
| `AmbiguousConflictError` | `upsert_conflict_columns()` finds more than one unique index | Override `upsert_conflict_columns()` in the subclass and return the target explicitly |

---

## Configuration

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `dsn` | `str` | required | Postgres DSN string |
| `min_conn` | `int` | `1` | Minimum pooled connections |
| `max_conn` | `int` | `10` | Maximum pooled connections |

---

## graphify

Dependency graph: `graphify-out/GRAPH_REPORT.md`

---

## References

- ADR-038 — Schema-driven DB tables (`brain/architecture/decisions/ADR-038-schema-driven-db-tables.md`)
- ADR-024 — Package distribution model
- §22 SSOT — second-consumer extraction rule
