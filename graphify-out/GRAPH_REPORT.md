# Graph Report - schema-driven  (2026-06-14)

## Corpus Check
- 26 files · ~9,874 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 470 nodes · 814 edges · 37 communities (21 shown, 16 thin omitted)
- Extraction: 69% EXTRACTED · 31% INFERRED · 0% AMBIGUOUS · INFERRED: 251 edges (avg confidence: 0.63)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `adb2097b`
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
- [[_COMMUNITY_Community 15|Community 15]]
- [[_COMMUNITY_Community 16|Community 16]]
- [[_COMMUNITY_Community 17|Community 17]]
- [[_COMMUNITY_Community 18|Community 18]]
- [[_COMMUNITY_Community 19|Community 19]]
- [[_COMMUNITY_Community 20|Community 20]]
- [[_COMMUNITY_Community 22|Community 22]]
- [[_COMMUNITY_Community 23|Community 23]]
- [[_COMMUNITY_Community 24|Community 24]]
- [[_COMMUNITY_Community 25|Community 25]]
- [[_COMMUNITY_Community 26|Community 26]]
- [[_COMMUNITY_Community 28|Community 28]]
- [[_COMMUNITY_Community 29|Community 29]]
- [[_COMMUNITY_Community 30|Community 30]]
- [[_COMMUNITY_Community 31|Community 31]]
- [[_COMMUNITY_Community 32|Community 32]]
- [[_COMMUNITY_Community 33|Community 33]]
- [[_COMMUNITY_Community 34|Community 34]]
- [[_COMMUNITY_Community 35|Community 35]]
- [[_COMMUNITY_Community 36|Community 36]]

## God Nodes (most connected - your core abstractions)
1. `PoolConfig` - 50 edges
2. `SchemaDrivenTable` - 34 edges
3. `PoolManager` - 30 edges
4. `_make_table()` - 28 edges
5. `TestExports` - 24 edges
6. `VaultRenewer` - 21 edges
7. `migrate()` - 20 edges
8. `RefreshGuard` - 20 edges
9. `TestExceptionHierarchy` - 17 edges
10. `IntrospectionError` - 15 edges

## Surprising Connections (you probably didn't know these)
- `_cfg()` --calls--> `PoolConfig`  [INFERRED]
  tests/test_lifecycle.py → src/aethon_schema_driven_postgres/models.py
- `TestStartup` --uses--> `PoolConfig`  [INFERRED]
  tests/test_lifecycle.py → src/aethon_schema_driven_postgres/models.py
- `TestShutdown` --uses--> `PoolConfig`  [INFERRED]
  tests/test_lifecycle.py → src/aethon_schema_driven_postgres/models.py
- `TestHealthcheck` --uses--> `PoolStatus`  [INFERRED]
  tests/test_healthcheck.py → src/aethon_schema_driven_postgres/models.py
- `TestLoadConstraints` --uses--> `IntrospectionError`  [INFERRED]
  tests/test_table.py → src/aethon_schema_driven_postgres/exceptions.py

## Communities (37 total, 16 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.07
Nodes (30): MigrationError, Raised when a migration operation fails., _acquire_lock(), discover_migrations(), migrate(), SQL migration engine with tracking table and distributed lock., Acquire Redis SETNX lock with TTL (Gap 17)., Acquire Redis SETNX lock with TTL (Gap 17). (+22 more)

### Community 1 - "Community 1"
Cohesion: 0.07
Nodes (27): CredentialRefreshError, HealthCheckError, PoolCreationError, Custom exception hierarchy for aethon-schema-driven-postgres., Raised when credential rotation or renewal fails., Raised when a health check probe fails unexpectedly., Base exception for all aethon-schema-driven-postgres errors., Raised when a connection pool cannot be created. (+19 more)

### Community 2 - "Community 2"
Cohesion: 0.09
Nodes (23): ABC, IntrospectionError, Raised when schema introspection fails (information_schema / pg_index)., foreign_key_field(), SchemaDrivenTable ABC — introspection-driven SQL generation.  Adapted from py-wr, Load and cache column constraints from information_schema., Query information_schema.columns for column metadata., Auto-detect conflict target from pg_index unique indexes.          Policy (exact (+15 more)

### Community 3 - "Community 3"
Cohesion: 0.09
Nodes (10): _make_table(), Tests for table.py — SchemaDrivenTable ABC., Create a concrete subclass with mocked connection., TestClearCache, TestInfrastructureColumns, TestInsertableColumns, TestLoadConstraints, TestQueryBuilders (+2 more)

### Community 4 - "Community 4"
Cohesion: 0.1
Nodes (23): PoolConfig, Configuration for a psycopg3 ConnectionPool.      Security: ``password`` is requ, close_pool(), create_pool(), Connection pool factory for psycopg3., Raise PoolCreationError if TLS file paths are set but missing., Create a psycopg3 ConnectionPool from config.      Validates TLS file paths befo, Close a connection pool, draining active connections. (+15 more)

### Community 5 - "Community 5"
Cohesion: 0.13
Nodes (18): HealthResult, MigrationRecord, MigrationReport, MigrationResult, PoolStatus, Data models for aethon-schema-driven-postgres., Connection pool health status., Result of a pool health check. (+10 more)

### Community 6 - "Community 6"
Cohesion: 0.11
Nodes (18): healthcheck(), Probe with SELECT 1, return status + latency.      Args:         get_connection:, Failure-mode integration tests (Phase 13, Gaps 3/14/26).  Run with: RUN_INTEGRAT, Gap 14: Pool exhaustion behavior., When all connections are in use, next request gets an error., Gap 14: Healthcheck when pool is saturated., Healthcheck reports pool_available=0 when saturated., Gap 15: Stale cache after pool swap. (+10 more)

### Community 8 - "Community 8"
Cohesion: 0.16
Nodes (12): _cfg(), _make_pool_and_table(), Tests for ABC + PoolManager wiring (Phase 9).  Verifies: - SchemaDrivenTable use, Gap 37: clear_cache registered as on_refresh callback., Create a PoolManager + SchemaDrivenTable wired together., Gap 33: PoolManager owns pool, ABC acquires connections through it., Gap 10: MappingProxyType cache, atomic swap., test_clear_cache_fires_on_credential_rotation() (+4 more)

### Community 9 - "Community 9"
Cohesion: 0.17
Nodes (9): Schedule renewal at 2/3 of TTL (Gap 30: opt-in)., Schedule renewal at 2/3 of TTL (Gap 30: opt-in)., Attempt renewal; fall back to full rotation., Attempt renewal; fall back to full rotation., Vault lease renewal before full credential rotation (Gap 48).      Timer is opt-, Vault lease renewal before full credential rotation (Gap 48).      Timer is opt-, VaultRenewer, with_vault() (+1 more)

### Community 10 - "Community 10"
Cohesion: 0.17
Nodes (8): Simple constructor for non-Vault usage (Gap 61)., Simple constructor for non-Vault usage (Gap 61)., Generation counter + lock for concurrent-safe pool swap (Gap 43/50).      Lock w, Generation counter + lock for concurrent-safe pool swap (Gap 43/50).      Lock w, Set initial pool (called once at construction)., Set initial pool (called once at construction)., RefreshGuard, TestRefreshGuard

### Community 11 - "Community 11"
Cohesion: 0.18
Nodes (15): 1. What breaks without this?, 2. Minimal working example, 3. How does it work?, aethon-schema-driven-db, aethon-schema-driven-postgres, code:python (from aethon_schema_driven_postgres import PoolManager, PoolC), code:mermaid (graph LR), Configuration (+7 more)

### Community 12 - "Community 12"
Cohesion: 0.14
Nodes (9): Integration tests — security model verification.  Phase 7 (Gap 54): Vault dev fi, Verify pg_hba.conf rejects unauthorized connections., Connection without password is rejected., Connection with wrong password is rejected., Connection with correct password succeeds (via local socket)., Gap 47 L1: mock-level on_refresh callback test., Verify on_refresh callbacks fire during credential rotation., TestOnRefreshCallback (+1 more)

### Community 13 - "Community 13"
Cohesion: 0.18
Nodes (7): _drain_pool(), Shutdown: cancel timer, close pool., Shutdown: cancel timer, close pool., Drain old pool with bounded timeout (Gap 60)., Drain old pool with bounded timeout (Gap 60)., Exception, TestHelpers

### Community 14 - "Community 14"
Cohesion: 0.17
Nodes (8): Get fresh credentials from the provider., Get fresh credentials from the provider., Manually trigger credential rotation., Perform credential rotation with concurrent-safety., Manually trigger credential rotation., Perform credential rotation with concurrent-safety., Attempt a pool refresh if generation hasn't advanced.          Returns (new_pool, Attempt a pool refresh if generation hasn't advanced.          Returns (new_pool

### Community 15 - "Community 15"
Cohesion: 0.17
Nodes (11): [0.1.0] - 2026-05, [0.2.0] - 2026-06, [0.3.0] - 2026-06, [1.0.0] - 2026-06-14, Added, Added, Added, Added (+3 more)

### Community 16 - "Community 16"
Cohesion: 0.2
Nodes (10): PoolManager, Manages a connection pool with optional credential refresh.      Simple usage (n, Manages a connection pool with optional credential refresh.      Simple usage (n, Regression tests for the auth-retry bug (Story 1.1).      The old implementation, Non-auth checkout errors propagate without rotation attempt., test_connection_context_manager(), test_refresh_without_vault_raises(), test_simple_construction() (+2 more)

### Community 17 - "Community 17"
Cohesion: 0.33
Nodes (10): _cfg(), Tests for manager.py — PoolManager, RefreshGuard, VaultRenewer., test_checkout_auth_error_triggers_rotation(), test_close_cancels_timer(), test_concurrent_refresh_only_one_wins(), test_mid_operation_error_not_retried(), test_no_double_yield_on_auth_error(), test_on_refresh_callbacks_fire() (+2 more)

### Community 18 - "Community 18"
Cohesion: 0.24
Nodes (9): _docker_available(), pg17_container(), Vault dev server + PG17 test fixtures for integration tests.  Run integration te, Check if vault CLI is on PATH., Check if docker is available., Start a Vault dev server for the test session.      Yields (addr, token) tuple., Start PG17+TimescaleDB container for integration tests.      Yields (host, port,, _vault_available() (+1 more)

### Community 19 - "Community 19"
Cohesion: 0.29
Nodes (5): connection(), _is_auth_error(), PoolManager — credential refresh with concurrent-safety guarantees.  Decomposed, Check if an exception indicates an authentication failure., Check if an exception indicates an authentication failure.

## Knowledge Gaps
- **148 isolated node(s):** `Tests for lifecycle.py — startup/shutdown.`, `Tests for healthcheck.py — healthcheck with callable interface (Gap 44).`, `Build a mock get_connection callable.`, `Tests for table.py — SchemaDrivenTable ABC.`, `Create a concrete subclass with mocked connection.` (+143 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `PoolConfig` connect `Community 4` to `Community 0`, `Community 1`, `Community 5`, `Community 6`, `Community 8`, `Community 9`, `Community 10`, `Community 12`, `Community 13`, `Community 16`, `Community 17`?**
  _High betweenness centrality (0.261) - this node is a cross-community bridge._
- **Why does `SchemaDrivenTable` connect `Community 2` to `Community 0`, `Community 3`, `Community 4`, `Community 6`, `Community 8`?**
  _High betweenness centrality (0.200) - this node is a cross-community bridge._
- **Why does `PoolManager` connect `Community 16` to `Community 0`, `Community 1`, `Community 4`, `Community 6`, `Community 8`, `Community 9`, `Community 10`, `Community 12`, `Community 13`, `Community 14`, `Community 19`?**
  _High betweenness centrality (0.151) - this node is a cross-community bridge._
- **Are the 48 inferred relationships involving `PoolConfig` (e.g. with `TestStartup` and `TestShutdown`) actually correct?**
  _`PoolConfig` has 48 INFERRED edges - model-reasoned connections that need verification._
- **Are the 18 inferred relationships involving `SchemaDrivenTable` (e.g. with `TestAbstractContract` and `TestLoadConstraints`) actually correct?**
  _`SchemaDrivenTable` has 18 INFERRED edges - model-reasoned connections that need verification._
- **Are the 23 inferred relationships involving `PoolManager` (e.g. with `TestPoolManagerAsConnectionProvider` and `TestImmutableSwapCache`) actually correct?**
  _`PoolManager` has 23 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Tests for lifecycle.py — startup/shutdown.`, `Tests for healthcheck.py — healthcheck with callable interface (Gap 44).`, `Build a mock get_connection callable.` to the rest of the system?**
  _148 weakly-connected nodes found - possible documentation gaps or missing edges._