"""aethon-schema-driven-postgres: Schema-driven Postgres library (psycopg3)."""

from aethon_schema_driven_postgres.exceptions import (
    CredentialRefreshError,
    HealthCheckError,
    IntrospectionError,
    MigrationError,
    PoolCreationError,
    SchemaPostgresError,
)
from aethon_schema_driven_postgres.healthcheck import healthcheck
from aethon_schema_driven_postgres.lifecycle import shutdown, startup
from aethon_schema_driven_postgres.manager import PoolManager
from aethon_schema_driven_postgres.migrate import discover_migrations, migrate
from aethon_schema_driven_postgres.models import (
    HealthResult,
    MigrationRecord,
    MigrationReport,
    MigrationResult,
    PoolConfig,
    PoolStatus,
)
from aethon_schema_driven_postgres.pool import close_pool, create_pool
from aethon_schema_driven_postgres.table import SchemaDrivenTable

__version__ = "0.3.0"

__all__ = [
    "CredentialRefreshError",
    "HealthCheckError",
    "HealthResult",
    "IntrospectionError",
    "MigrationError",
    "MigrationRecord",
    "MigrationReport",
    "MigrationResult",
    "PoolConfig",
    "PoolCreationError",
    "PoolManager",
    "PoolStatus",
    "SchemaDrivenTable",
    "SchemaPostgresError",
    "close_pool",
    "create_pool",
    "discover_migrations",
    "healthcheck",
    "migrate",
    "shutdown",
    "startup",
]
