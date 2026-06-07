"""aethon-schema-driven-postgres: Schema-driven Postgres library (psycopg3)."""

from aethon_schema_driven_postgres.healthcheck import healthcheck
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

__version__ = "0.1.0"

__all__ = [
    "HealthResult",
    "MigrationRecord",
    "MigrationReport",
    "MigrationResult",
    "PoolConfig",
    "PoolStatus",
    "close_pool",
    "create_pool",
    "discover_migrations",
    "healthcheck",
    "migrate",
]
