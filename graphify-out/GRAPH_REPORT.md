# GRAPH_REPORT.md — aethon-schema-driven-db

Generated: manually (no graphify hook in this repo yet)

## Module dependency graph

```
__init__.py
  → SchemaDrivenTable (table.py)
  → DatabaseManager (manager.py)
  → UpsertNotCapableError (exceptions.py)
  → AmbiguousConflictError (exceptions.py)

table.py (SchemaDrivenTable)
  → DatabaseManager (manager.py)
  → UpsertNotCapableError (exceptions.py)
  → AmbiguousConflictError (exceptions.py)

manager.py (DatabaseManager)
  → psycopg2.pool.ThreadedConnectionPool
  → psycopg2.extras.RealDictCursor

exceptions.py
  → (no internal dependencies)
```

## External dependencies

| Package | Use |
|---------|-----|
| `psycopg2-binary` | Postgres driver, connection pool, dict cursor |

## Public interface (v1 contract)

Exports via `__init__.py`:
- `SchemaDrivenTable` — ABC; subclasses supply `schema_tag`, `table_tag`, `foreign_key_field`
- `DatabaseManager` — connection-pool wrapper
- `UpsertNotCapableError` — raised when table has no UNIQUE constraints
- `AmbiguousConflictError` — raised when table has more than one UNIQUE constraint
