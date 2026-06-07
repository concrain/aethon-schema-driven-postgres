"""Tests for __init__.py — public API exports."""

import aethon_schema_driven_postgres as pkg


class TestExports:
    def test_version(self):
        assert pkg.__version__ == "0.1.0"

    def test_pool_config_exported(self):
        assert hasattr(pkg, "PoolConfig")

    def test_create_pool_exported(self):
        assert callable(pkg.create_pool)

    def test_close_pool_exported(self):
        assert callable(pkg.close_pool)

    def test_migrate_exported(self):
        assert callable(pkg.migrate)

    def test_discover_migrations_exported(self):
        assert callable(pkg.discover_migrations)

    def test_healthcheck_exported(self):
        assert callable(pkg.healthcheck)

    def test_health_result_exported(self):
        assert hasattr(pkg, "HealthResult")

    def test_pool_status_exported(self):
        assert hasattr(pkg, "PoolStatus")

    def test_migration_report_exported(self):
        assert hasattr(pkg, "MigrationReport")

    def test_migration_result_exported(self):
        assert hasattr(pkg, "MigrationResult")

    def test_migration_record_exported(self):
        assert hasattr(pkg, "MigrationRecord")

    def test_all_contains_expected(self):
        expected = {
            "PoolConfig",
            "PoolStatus",
            "HealthResult",
            "MigrationRecord",
            "MigrationReport",
            "MigrationResult",
            "create_pool",
            "close_pool",
            "discover_migrations",
            "healthcheck",
            "migrate",
        }
        assert expected == set(pkg.__all__)
