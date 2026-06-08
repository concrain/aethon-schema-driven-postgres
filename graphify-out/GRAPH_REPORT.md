# Graph Report - schema-driven  (2026-06-07)

## Corpus Check
- 25 files · ~8,731 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 421 nodes · 752 edges · 26 communities (15 shown, 11 thin omitted)
- Extraction: 68% EXTRACTED · 32% INFERRED · 0% AMBIGUOUS · INFERRED: 243 edges (avg confidence: 0.63)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `5fa4490f`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 11|Community 11]]
- [[_COMMUNITY_Community 12|Community 12]]
- [[_COMMUNITY_Community 13|Community 13]]
- [[_COMMUNITY_Community 14|Community 14]]
- [[_COMMUNITY_Community 16|Community 16]]
- [[_COMMUNITY_Community 17|Community 17]]
- [[_COMMUNITY_Community 19|Community 19]]
- [[_COMMUNITY_Community 20|Community 20]]
- [[_COMMUNITY_Community 21|Community 21]]
- [[_COMMUNITY_Community 22|Community 22]]
- [[_COMMUNITY_Community 23|Community 23]]
- [[_COMMUNITY_Community 24|Community 24]]
- [[_COMMUNITY_Community 25|Community 25]]

## God Nodes (most connected - your core abstractions)
1. `PoolConfig` - 49 edges
2. `SchemaDrivenTable` - 34 edges
3. `_make_table()` - 28 edges
4. `PoolManager` - 27 edges
5. `TestExports` - 24 edges
6. `migrate()` - 19 edges
7. `VaultRenewer` - 19 edges
8. `RefreshGuard` - 18 edges
9. `TestExceptionHierarchy` - 17 edges
10. `IntrospectionError` - 15 edges

## Surprising Connections (you probably didn't know these)
- `_cfg()` --calls--> `PoolConfig`  [INFERRED]
  tests/test_lifecycle.py → src/aethon_schema_driven_postgres/models.py
- `TestStartup` --uses--> `PoolCreationError`  [INFERRED]
  tests/test_lifecycle.py → src/aethon_schema_driven_postgres/exceptions.py
- `TestStartup` --uses--> `PoolConfig`  [INFERRED]
  tests/test_lifecycle.py → src/aethon_schema_driven_postgres/models.py
- `TestShutdown` --uses--> `PoolCreationError`  [INFERRED]
  tests/test_lifecycle.py → src/aethon_schema_driven_postgres/exceptions.py
- `TestShutdown` --uses--> `PoolConfig`  [INFERRED]
  tests/test_lifecycle.py → src/aethon_schema_driven_postgres/models.py

## Communities (26 total, 11 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.05
Nodes (39): CredentialRefreshError, Raised when credential rotation or renewal fails., connection(), _drain_pool(), _is_auth_error(), PoolManager, PoolManager — credential refresh with concurrent-safety guarantees.  Decomposed, Schedule renewal at 2/3 of TTL (Gap 30: opt-in). (+31 more)

### Community 1 - "Community 1"
Cohesion: 0.06
Nodes (28): HealthCheckError, MigrationError, PoolCreationError, Custom exception hierarchy for aethon-schema-driven-postgres., Raised when a migration operation fails., Raised when a health check probe fails unexpectedly., Base exception for all aethon-schema-driven-postgres errors., Raised when a connection pool cannot be created. (+20 more)

### Community 2 - "Community 2"
Cohesion: 0.09
Nodes (13): IntrospectionError, Raised when schema introspection fails (information_schema / pg_index)., _make_table(), Tests for table.py — SchemaDrivenTable ABC., Create a concrete subclass with mocked connection., TestAbstractContract, TestClearCache, TestInfrastructureColumns (+5 more)

### Community 3 - "Community 3"
Cohesion: 0.1
Nodes (19): _acquire_lock(), discover_migrations(), migrate(), SQL migration engine with tracking table and distributed lock., Acquire Redis SETNX lock with TTL (Gap 17)., Release lock with Lua owner-verified delete (Gap 17)., Core migration logic (extracted for lock wrapping)., Find SQL migration files, sorted by filename (ascending).      Files must match (+11 more)

### Community 4 - "Community 4"
Cohesion: 0.1
Nodes (20): ABC, foreign_key_field(), SchemaDrivenTable ABC — introspection-driven SQL generation.  Adapted from py-wr, Load and cache column constraints from information_schema., Query information_schema.columns for column metadata., Auto-detect conflict target from pg_index unique indexes.          Policy (exact, Parameterized INSERT from information_schema column order., INSERT ... ON CONFLICT (...) DO NOTHING. (+12 more)

### Community 5 - "Community 5"
Cohesion: 0.13
Nodes (18): HealthResult, MigrationRecord, MigrationReport, MigrationResult, PoolStatus, Data models for aethon-schema-driven-postgres., Connection pool health status., Result of a pool health check. (+10 more)

### Community 6 - "Community 6"
Cohesion: 0.11
Nodes (20): PoolConfig, Configuration for a psycopg3 ConnectionPool.      Security: ``password`` is requ, close_pool(), create_pool(), Connection pool factory for psycopg3., Raise PoolCreationError if TLS file paths are set but missing., Create a psycopg3 ConnectionPool from config.      Validates TLS file paths befo, Close a connection pool, draining active connections. (+12 more)

### Community 8 - "Community 8"
Cohesion: 0.17
Nodes (16): _create_pool_with_retry(), Startup/shutdown lifecycle orchestration.  Sequence (Gap 33):   create_pool → Po, Create pool with retry, migrate, return PoolManager.      Args:         config:, Cancel timer, drain pool, log., Create pool with exponential backoff (Gap 51)., shutdown(), startup(), _cfg() (+8 more)

### Community 9 - "Community 9"
Cohesion: 0.16
Nodes (12): _cfg(), _make_pool_and_table(), Tests for ABC + PoolManager wiring (Phase 9).  Verifies: - SchemaDrivenTable use, Gap 37: clear_cache registered as on_refresh callback., Create a PoolManager + SchemaDrivenTable wired together., Gap 33: PoolManager owns pool, ABC acquires connections through it., Gap 10: MappingProxyType cache, atomic swap., test_clear_cache_fires_on_credential_rotation() (+4 more)

### Community 10 - "Community 10"
Cohesion: 0.27
Nodes (8): healthcheck(), Probe with SELECT 1, return status + latency.      Args:         get_connection:, _mock_get_connection(), _mock_pool(), Tests for healthcheck.py — healthcheck with callable interface (Gap 44)., Build a mock get_connection callable., test_degraded_on_slow_response(), TestHealthcheck

### Community 11 - "Community 11"
Cohesion: 0.14
Nodes (9): Integration tests — security model verification.  Phase 7 (Gap 54): Vault dev fi, Verify pg_hba.conf rejects unauthorized connections., Connection without password is rejected., Connection with wrong password is rejected., Connection with correct password succeeds (via local socket)., Gap 47 L1: mock-level on_refresh callback test., Verify on_refresh callbacks fire during credential rotation., TestOnRefreshCallback (+1 more)

### Community 12 - "Community 12"
Cohesion: 0.18
Nodes (10): 1. What breaks without this?, 2. Minimal working example, 3. How does it work?, aethon-schema-driven-db, code:python (from aethon.schema_driven_db import DatabaseManager, SchemaD), code:mermaid (graph LR), Configuration, Error handling (+2 more)

### Community 13 - "Community 13"
Cohesion: 0.24
Nodes (9): _docker_available(), pg17_container(), Vault dev server + PG17 test fixtures for integration tests.  Run integration te, Check if vault CLI is on PATH., Check if docker is available., Start a Vault dev server for the test session.      Yields (addr, token) tuple., Start PG17+TimescaleDB container for integration tests.      Yields (host, port,, _vault_available() (+1 more)

## Knowledge Gaps
- **119 isolated node(s):** `Tests for lifecycle.py — startup/shutdown.`, `Tests for healthcheck.py — healthcheck with callable interface (Gap 44).`, `Build a mock get_connection callable.`, `Tests for table.py — SchemaDrivenTable ABC.`, `Create a concrete subclass with mocked connection.` (+114 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **11 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `PoolConfig` connect `Community 6` to `Community 0`, `Community 1`, `Community 5`, `Community 8`, `Community 9`, `Community 11`?**
  _High betweenness centrality (0.289) - this node is a cross-community bridge._
- **Why does `SchemaDrivenTable` connect `Community 4` to `Community 9`, `Community 2`, `Community 1`?**
  _High betweenness centrality (0.231) - this node is a cross-community bridge._
- **Why does `PoolManager` connect `Community 0` to `Community 1`, `Community 6`, `Community 8`, `Community 9`, `Community 11`?**
  _High betweenness centrality (0.146) - this node is a cross-community bridge._
- **Are the 47 inferred relationships involving `PoolConfig` (e.g. with `TestStartup` and `TestShutdown`) actually correct?**
  _`PoolConfig` has 47 INFERRED edges - model-reasoned connections that need verification._
- **Are the 18 inferred relationships involving `SchemaDrivenTable` (e.g. with `TestAbstractContract` and `TestLoadConstraints`) actually correct?**
  _`SchemaDrivenTable` has 18 INFERRED edges - model-reasoned connections that need verification._
- **Are the 21 inferred relationships involving `PoolManager` (e.g. with `TestPoolManagerAsConnectionProvider` and `TestImmutableSwapCache`) actually correct?**
  _`PoolManager` has 21 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Tests for lifecycle.py — startup/shutdown.`, `Tests for healthcheck.py — healthcheck with callable interface (Gap 44).`, `Build a mock get_connection callable.` to the rest of the system?**
  _119 weakly-connected nodes found - possible documentation gaps or missing edges._