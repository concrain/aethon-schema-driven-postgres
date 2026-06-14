# Changelog

All notable changes to `aethon-schema-driven-postgres` are documented here.
This project follows [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-06-14

Full rewrite from `aethon-schema-driven-db` (psycopg2) to
`aethon-schema-driven-postgres` (psycopg3). Breaking API changes throughout.

### Added
- `PoolManager` with concurrent-safe credential rotation (`RefreshGuard` + generation counter)
- `PoolManager.with_vault()` constructor for production Vault integration
- `PoolManager.connection()` context manager with auth-retry on checkout (Gap 39)
- `VaultRenewer` with lease renewal at 2/3 TTL and fallback to full rotation (Gap 48)
- `startup()` / `shutdown()` lifecycle functions with exponential backoff retry (Gap 51)
- `migrate()` with Redis SETNX distributed lock and Lua owner-verified release (Gap 17)
- `SchemaDrivenTable` ABC with constructor injection (`get_connection` callable, Gap 29)
- Instance-level caching with `MappingProxyType` and `clear_cache()` (Gaps 10, 37)
- `PoolConfig` dataclass with TLS fields (`sslcert`, `sslkey`, `sslrootcert`) and `verify-full` default
- TLS file path validation before pool creation (Gap 55)
- `healthcheck()` function with `SELECT 1` probe, latency measurement, and pool stats
- Custom exception hierarchy: `SchemaPostgresError` base with 5 concrete subtypes
- Bounded pool drain timeout via `SDP_POOL_DRAIN_TIMEOUT_S` env var (Gap 60)
- Environment variables for all tunables: retry counts, delays, lock TTL
- Temp-table staging: `create_temp_table_query()`, `insert_from_temp_query()` (Gap 40)
- Integration tests for failure modes and security (TLS, auth)

### Changed
- Package renamed from `aethon-schema-driven-db` to `aethon-schema-driven-postgres`
- Import path changed from `aethon.schema_driven_db` to `aethon_schema_driven_postgres`
- `SchemaDrivenTable` changed from classmethod-based singleton to instance with constructor injection
- Connection management moved from `DatabaseManager` to `PoolManager`
- psycopg2 replaced with psycopg3 (`psycopg[binary,pool]>=3.1`)

### Removed
- `DatabaseManager` class (replaced by `PoolManager`)
- `set_context()` classmethod (replaced by constructor injection)
- Class-level caching (replaced by instance-level caching)
- `psycopg2` dependency

## [0.3.0] - 2026-06

### Added
- `PoolManager` with Vault credential rotation (initial implementation)
- `CredentialRefreshError` exception
- `on_refresh` callbacks for cache invalidation on rotation

## [0.2.0] - 2026-06

### Added
- `PoolConfig` dataclass with password-required validation and TLS fields
- `PoolCreationError` exception
- Security integration test fixtures

## [0.1.0] - 2026-05

### Added
- Initial implementation as `aethon-schema-driven-db` (psycopg2)
- `SchemaDrivenTable` ABC with `set_context()` classmethod pattern
- `DatabaseManager` for connection management
- Schema introspection from `information_schema.columns` and `pg_index`
- `insert_query()`, `upsert_query()` SQL generation
- Serial PK detection and exclusion from insertable columns
