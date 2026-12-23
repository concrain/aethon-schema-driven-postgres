# aethon-schema-driven-postgres

A stateless Postgres layer on psycopg 3: a connection pool with credential rotation and auth-retry, forward-only migrations behind a lock, a health check, and tables that derive their own `INSERT` / `UPSERT` from `information_schema` and `pg_index` at runtime instead of hand-written column lists.

![Python 3.13](https://img.shields.io/badge/python-3.13-blue) ![pixi](https://img.shields.io/badge/built%20with-pixi-yellow) ![MIT](https://img.shields.io/badge/license-MIT-green)

## What this solves

Two bugs show up in every service that writes rows by hand. The column list in `INSERT INTO t (a, b, c)` drifts from the live table after a migration and the service dies on a constraint no unit test saw. And `ON CONFLICT (a)` hard-codes which unique constraint to target, which breaks quietly when the constraint is renamed. Reading both from the catalog when the process starts removes the drift. Around that, the pool handles the operational half: rotated credentials, auth failures on checkout, pool creation retries, and a migration lock so only one replica migrates.

## Install

```toml
# pixi.toml
[pypi-dependencies]
aethon-schema-driven-postgres = { path = "../../db/schema-driven", editable = true }
```

Part of the [aethon sidecar family](https://github.com/concrain/aethon-chassis); the chassis README has a one-command bootstrap that clones every package into the expected layout. Depends on `psycopg[pool]` 3 and [aethon-resilience](https://github.com/concrain/aethon-resilience); the migration lock uses Redis.

## Quick start

```python
from aethon_schema_driven_postgres import PoolConfig, SchemaDrivenTable, startup, shutdown

pm = startup(
    PoolConfig(host="localhost", port=5432, dbname="shop", user="app", password="…", sslmode="disable"),
    migrations_dir="migrations/",         # or None
)

class Orders(SchemaDrivenTable):
    def schema_tag(self) -> str: return "public"
    def table_tag(self) -> str:  return "orders"
    def foreign_key_field(self) -> str | None: return "customer_id"

orders = Orders(get_connection=pm.connection)
row = {"customer_id": "c-1", "sku": "A-42", "qty": 2}

with pm.connection() as conn:
    conn.execute(orders.upsert_query(), [row[c] for c in orders.insertable_columns()])
    conn.commit()

shutdown(pm)
```

Rotating credentials, for a provider such as Vault:

```python
from aethon_schema_driven_postgres import PoolManager

def creds() -> tuple[PoolConfig, str, int]:     # (config, lease id, ttl seconds)
    ...

pm = PoolManager.with_vault(creds, on_refresh=[orders.clear_cache], enable_timer=True)
```

## How it works

```mermaid
flowchart TD
    start["startup(config, migrations_dir)"] --> pool["create_pool · retries with backoff"]
    start --> mig["migrate · Redis lock · forward-only SQL files"]
    pool --> pm[PoolManager]
    pm --> co["connection()"]
    co -- auth error on checkout --> rot["rotate credentials · one thread, generation counter"] --> co
    co --> conn[(Postgres)]
    tbl["SchemaDrivenTable.insert_query / upsert_query"] --> cat["information_schema.columns · pg_index UNIQUE"]
    cat --> sql[parameterised SQL, cached per instance]
    sql --> conn
```

The table caches what it reads from the catalog; `clear_cache()` (wired to `on_refresh`) drops it after a rotation or a migration. Auth errors are retried only at checkout, never inside your transaction. `upsert_query()` requires exactly one unique index to target; zero or several raise `IntrospectionError` so you decide explicitly.

## API

| Symbol | Kind | Notes |
|---|---|---|
| `PoolConfig` | dataclass | host, port, dbname, user, password, `min_size=1`, `max_size=10`, `connect_timeout=5`, `sslmode="verify-full"`, `sslcert`, `sslkey`, `sslrootcert` |
| `startup(config, migrations_dir)` / `shutdown(pm)` | functions | pool + migrations in one call; drain on shutdown |
| `PoolManager` | class | `connection()` context manager; `with_vault(provider, on_refresh, enable_timer)`; `status() -> PoolStatus` |
| `create_pool` / `close_pool` | functions | the pool without the manager |
| `SchemaDrivenTable` | ABC | implement `schema_tag`, `table_tag`, `foreign_key_field`; get `insertable_columns()`, `insert_query()`, `upsert_query()`, `clear_cache()` |
| `migrate(pm, dir)` / `discover_migrations(dir)` | functions | `MigrationReport` of `MigrationResult`s |
| `healthcheck(pm)` | function | `HealthResult(healthy, latency_ms, details)` with pool stats |
| exceptions | | `PoolCreationError`, `CredentialRefreshError`, `MigrationError`, `IntrospectionError`, `HealthCheckError`, all under `SchemaPostgresError` |

## Configuration

| Env var | Default | Meaning |
|---|---|---|
| `SDP_POOL_MAX_RETRIES` | `5` | `create_pool` attempts at startup |
| `SDP_POOL_BASE_DELAY_S` / `SDP_POOL_MAX_DELAY_S` | `1.0` / `30.0` | backoff bounds |
| `SDP_POOL_DRAIN_TIMEOUT_S` | `30.0` | how long to drain the old pool on rotation |
| `SDP_MIGRATE_LOCK_TTL_S` | `300` | migration lock TTL in Redis |

## Development

```bash
pixi install
pixi run test                  # unit tests
pixi run test -- -m integration   # needs Postgres and Redis
pixi run lint && pixi run typecheck
```

## License

MIT. See [LICENSE](LICENSE).
