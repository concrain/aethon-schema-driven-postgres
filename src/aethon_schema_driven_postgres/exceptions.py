"""Custom exception hierarchy for aethon-schema-driven-postgres."""


class SchemaPostgresError(Exception):
    """Base exception for all aethon-schema-driven-postgres errors."""


class PoolCreationError(SchemaPostgresError):
    """Raised when a connection pool cannot be created."""


class CredentialRefreshError(SchemaPostgresError):
    """Raised when credential rotation or renewal fails."""


class MigrationError(SchemaPostgresError):
    """Raised when a migration operation fails."""


class IntrospectionError(SchemaPostgresError):
    """Raised when schema introspection fails (information_schema / pg_index)."""


class HealthCheckError(SchemaPostgresError):
    """Raised when a health check probe fails unexpectedly."""
