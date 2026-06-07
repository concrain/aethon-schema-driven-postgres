"""Tests for exceptions.py — custom exception hierarchy."""

import pytest

from aethon_schema_driven_postgres.exceptions import (
    CredentialRefreshError,
    HealthCheckError,
    IntrospectionError,
    MigrationError,
    PoolCreationError,
    SchemaPostgresError,
)


class TestExceptionHierarchy:
    def test_base_is_exception(self):
        assert issubclass(SchemaPostgresError, Exception)

    def test_pool_creation_inherits(self):
        assert issubclass(PoolCreationError, SchemaPostgresError)

    def test_credential_refresh_inherits(self):
        assert issubclass(CredentialRefreshError, SchemaPostgresError)

    def test_migration_inherits(self):
        assert issubclass(MigrationError, SchemaPostgresError)

    def test_introspection_inherits(self):
        assert issubclass(IntrospectionError, SchemaPostgresError)

    def test_healthcheck_inherits(self):
        assert issubclass(HealthCheckError, SchemaPostgresError)

    def test_catch_all_with_base(self):
        with pytest.raises(SchemaPostgresError):
            raise PoolCreationError("cannot connect")

    def test_catch_all_with_base_credential(self):
        with pytest.raises(SchemaPostgresError):
            raise CredentialRefreshError("vault timeout")

    def test_message_preserved(self):
        err = MigrationError("file 001.sql failed")
        assert str(err) == "file 001.sql failed"

    def test_all_five_concrete_types_distinct(self):
        types = {PoolCreationError, CredentialRefreshError, MigrationError,
                 IntrospectionError, HealthCheckError}
        assert len(types) == 5
