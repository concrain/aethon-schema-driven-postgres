---
module: infra/db/schema-driven
type: subsystem
owner: god-node
depends: [infra/db/postgres]
consumers: [infra/sidecar/chassis]
related: [rules:rule:test-coverage-gates, rules:rule:pinned-runtimes]
last-verified: 2026-12-21T12:15:27Z
---

# aethon-schema-driven-postgres

Schema-driven Postgres connection, migration, and query library built on psycopg3.
Derives column lists and conflict targets from `information_schema` and `pg_index`
at runtime -- no hand-written SQL. Connection pooling with optional Vault credential
rotation and auth-retry on checkout.

Part of `aethon/infra/db/`. Distributed as a versioned wheel on the GitLab Package
Registry per ADR-024. ADR-038 is the architecture decision record.

---

## Install

This package is part of the aethon sidecar family. Clone it beside the other packages with the one-command bootstrap in the [aethon-chassis README](https://github.com/concrain/aethon-chassis#workspace-layout), then add it to your `pixi.toml` as a path dependency:

```toml
[pypi-dependencies]
aethon-schema-driven-postgres = { path = "../../db/schema-driven", editable = true }
```

Or take it through the chassis, which re-exports every sidecar from one install:

```toml
[pypi-dependencies]
aethon-chassis = { path = "../chassis", editable = true }
```

Source: https://github.com/concrain/aethon-schema-driven-postgres

## 1. What breaks without this?

Every service that writes Postgres rows today hand-rolls
`INSERT INTO schema.table (col1, col2, ...) VALUES (%s, %s, ...)` inline.
Two structural problems follow:

**INSERT SQL drift.** Each copy of "the list of insertable columns" must be
kept in sync with the live schema. Miss one during a migration and the service
crashes on a constraint violation that no unit test caught.

**Upsert conflict-target inconsistency.** `ON CONFLICT (col_a) DO NOTHING`
requires knowing which `UNIQUE` constraint to target. Hard-coded targets break
silently when the constraint is renamed or a new one is added.

This package fixes both at the `aethon/infra/` SSOT level: the column list and
the conflict target are derived from one query each time the process starts.

---

## 2. Minimal working example

```python
from aethon_schema_driven_postgres import (
    PoolConfig,
    PoolManager,
    SchemaDrivenTable,
    startup,
    shutdown,
)

# --- 1. Bootstrap with lifecycle (recommended) ---
config = PoolConfig(
    host="localhost",
    port=5432,
    dbname="mydb",
    user="app",
    password="secret",
    sslmode="disable",  # default is verify-full for production mTLS
)
pm = startup(config, migrations_dir=None)

# --- 2. Define your table subclass (per-service) ---
class TradesTable(SchemaDrivenTable):
    def schema_tag(self) -> str:
        return "trading"

    def table_tag(self) -> str:
        return "trades"

    def foreign_key_field(self) -> str | None:
        return "account_id"

# --- 3. Wire table to pool manager ---
trades = TradesTable(get_connection=pm.connection)

# --- 4. Use ---
row = {"account_id": "acct-1", "symbol": "AAPL", "quantity": 10, "price": 182.5}

# INSERT (plain, no conflict handling):
sql = trades.insert_query()
with pm.connection() as conn:
    conn.execute(sql, [row[c] for c in trades.insertable_columns()])
    conn.commit()

# UPSERT (ON CONFLICT ... DO NOTHING, conflict target auto-detected):
sql = trades.upsert_query()
with pm.connection() as conn:
    conn.execute(sql, [row[c] for c in trades.insertable_columns()])
    conn.commit()

# --- 5. Shutdown ---
shutdown(pm)
```

### Vault credential rotation (production)

```python
from aethon_schema_driven_postgres import PoolManager, PoolConfig

def get_vault_creds() -> tuple[PoolConfig, str, int]:
    """Fetch dynamic DB credentials from Vault."""
    # Your Vault integration here
    config = PoolConfig(host="db", port=5432, dbname="prod", user="v-app", password="rotated")
    return config, "lease-abc", 3600

pm = PoolManager.with_vault(
    get_vault_creds,
    on_refresh=[trades.clear_cache],  # invalidate cached schema metadata
    enable_timer=True,                # proactive renewal at 2/3 TTL
)
```

---

## 3. How does it work?

```mermaid
graph LR
    subgraph Lifecycle
        S[startup] -->|create_pool + retry| PM[PoolManager]
        S -->|migrate| M[migrate engine]
    end

    subgraph PoolManager
        PM -->|connection| POOL[ConnectionPool]
        PM -->|auth-retry| ROT[credential rotation]
        ROT -->|RefreshGuard| POOL
    end

    subgraph SchemaDrivenTable
        T[Table subclass] -->|get_connection| PM
        T -->|load_constraints| IS[information_schema.columns]
        T -->|upsert_conflict_columns| PG[pg_index UNIQUE constraints]
        IS -->|insertable_columns| Q[insert_query / upsert_query]
        PG -->|conflict target| Q
    end

    Q -->|parameterized SQL| DB[Postgres]
    POOL -->|connections| DB

    subgraph Healthcheck
        HC[healthcheck] -->|SELECT 1| DB
        HC -->|get_connection| PM
        HC -->|pool stats| POOL
    end
```

### Key design decisions

- **Constructor injection (Gap 29):** `SchemaDrivenTable` takes a `get_connection` callable,
  not a global singleton. Wire with `pm.connection` for auth-retry on every checkout.

- **Instance-level caching (Gap 10/37):** Column metadata and conflict columns are cached per
  instance. Call `clear_cache()` on credential rotation via `on_refresh` callback.

- **Auth-retry on checkout (Gap 39):** `PoolManager.connection()` catches auth errors during
  pool checkout and triggers credential rotation + retry. Errors during caller operations
  (after checkout) are NOT retried.

- **Concurrent-safe rotation (Gap 43/50):** `RefreshGuard` uses a generation counter + lock.
  Only one thread performs rotation; others see the generation advance and skip.

---

## Error handling

| Exception | When raised | Resolution |
|-----------|-------------|------------|
| `SchemaPostgresError` | Base exception for all package errors | Catch-all for package errors |
| `PoolCreationError` | `create_pool()` or TLS path validation fails | Check DSN, TLS paths, Postgres availability |
| `CredentialRefreshError` | Credential rotation fails (no provider, or provider raises) | Check Vault connectivity and credential_provider |
| `MigrationError` | Migration lock acquisition fails | Check Redis connectivity; another process may hold the lock |
| `IntrospectionError` | `load_constraints()` finds no columns, or `upsert_conflict_columns()` finds zero or multiple unique indexes | Verify table exists; add UNIQUE constraint or override `upsert_conflict_columns()` |
| `HealthCheckError` | Health check probe fails unexpectedly | Check Postgres connectivity |

---

## Configuration

### PoolConfig

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `host` | `str` | required | Postgres hostname |
| `port` | `int` | required | Postgres port |
| `dbname` | `str` | required | Database name |
| `user` | `str` | required | Database user |
| `password` | `str` | required | Database password |
| `min_size` | `int` | `1` | Minimum pooled connections |
| `max_size` | `int` | `10` | Maximum pooled connections |
| `connect_timeout` | `int` | `5` | Connection timeout (seconds) |
| `sslmode` | `str` | `verify-full` | TLS mode (libpq sslmode) |
| `sslcert` | `Path \| None` | `None` | Client certificate path |
| `sslkey` | `Path \| None` | `None` | Client private key path |
| `sslrootcert` | `Path \| None` | `None` | CA certificate path |

### Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SDP_POOL_DRAIN_TIMEOUT_S` | `30.0` | Timeout for draining old pool on rotation |
| `SDP_POOL_MAX_RETRIES` | `5` | Max `create_pool` retries on startup |
| `SDP_POOL_BASE_DELAY_S` | `1.0` | Initial backoff delay for pool retry |
| `SDP_POOL_MAX_DELAY_S` | `30.0` | Maximum backoff delay for pool retry |
| `SDP_MIGRATE_LOCK_TTL_S` | `300` | Redis migration lock TTL (seconds) |

---

## graphify

Dependency graph: `graphify-out/GRAPH_REPORT.md`

---

## References

- ADR-038 -- Schema-driven DB tables (`brain/architecture/decisions/ADR-038-schema-driven-db-tables.md`)
- ADR-024 -- Package distribution model
- §22 SSOT -- second-consumer extraction rule


Last verified: 2026-08-08

## License

MIT. See [LICENSE](LICENSE).
