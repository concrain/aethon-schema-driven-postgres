"""Tests for models.py — PoolConfig, HealthResult, MigrationReport, etc."""

from aethon_schema_driven_postgres.models import (
    HealthResult,
    MigrationRecord,
    MigrationReport,
    MigrationResult,
    PoolConfig,
    PoolStatus,
)


class TestPoolConfig:
    def test_conninfo_with_password(self):
        cfg = PoolConfig(host="db", port=5432, dbname="test", user="u", password="p")
        info = cfg.conninfo
        assert "host=db" in info
        assert "port=5432" in info
        assert "dbname=test" in info
        assert "user=u" in info
        assert "password=p" in info

    def test_conninfo_includes_sslmode(self):
        cfg = PoolConfig(host="db", port=5432, dbname="test", user="u", password="p")
        assert "sslmode=verify-full" in cfg.conninfo

    def test_conninfo_with_tls_paths(self):
        from pathlib import Path
        cfg = PoolConfig(
            host="db", port=5432, dbname="test", user="u", password="p",
            sslcert=Path("/certs/client.crt"),
            sslkey=Path("/certs/client.key"),
            sslrootcert=Path("/certs/ca.crt"),
        )
        info = cfg.conninfo
        assert "sslcert=/certs/client.crt" in info
        assert "sslkey=/certs/client.key" in info
        assert "sslrootcert=/certs/ca.crt" in info

    def test_defaults(self):
        cfg = PoolConfig(host="db", port=5432, dbname="test", user="u", password="p")
        assert cfg.min_size == 1
        assert cfg.max_size == 10
        assert cfg.connect_timeout == 5
        assert cfg.sslmode == "verify-full"
        assert cfg.sslcert is None
        assert cfg.sslkey is None
        assert cfg.sslrootcert is None

    def test_frozen(self):
        cfg = PoolConfig(host="db", port=5432, dbname="test", user="u", password="p")
        try:
            cfg.host = "other"  # type: ignore[misc]
            raise AssertionError("Should be frozen")
        except AttributeError:
            pass

    def test_custom_pool_size(self):
        cfg = PoolConfig(host="db", port=5432, dbname="test", user="u", password="p", min_size=5, max_size=20)
        assert cfg.min_size == 5
        assert cfg.max_size == 20

    def test_connect_timeout_in_conninfo(self):
        cfg = PoolConfig(host="db", port=5432, dbname="test", user="u", password="p", connect_timeout=30)
        assert "connect_timeout=30" in cfg.conninfo


class TestPoolStatus:
    def test_values(self):
        assert PoolStatus.HEALTHY.value == "healthy"
        assert PoolStatus.DEGRADED.value == "degraded"
        assert PoolStatus.UNHEALTHY.value == "unhealthy"


class TestHealthResult:
    def test_healthy(self):
        r = HealthResult(
            status=PoolStatus.HEALTHY, latency_ms=1.5, pool_size=5, pool_available=3
        )
        assert r.error is None
        assert r.status == PoolStatus.HEALTHY

    def test_unhealthy_with_error(self):
        r = HealthResult(
            status=PoolStatus.UNHEALTHY,
            latency_ms=5000.0,
            pool_size=5,
            pool_available=0,
            error="connection refused",
        )
        assert r.error == "connection refused"

    def test_frozen(self):
        r = HealthResult(
            status=PoolStatus.HEALTHY, latency_ms=1.0, pool_size=1, pool_available=1
        )
        try:
            r.status = PoolStatus.UNHEALTHY  # type: ignore[misc]
            raise AssertionError("Should be frozen")
        except AttributeError:
            pass


class TestMigrationResult:
    def test_values(self):
        assert MigrationResult.APPLIED.value == "applied"
        assert MigrationResult.SKIPPED.value == "skipped"
        assert MigrationResult.FAILED.value == "failed"


class TestMigrationRecord:
    def test_applied(self):
        rec = MigrationRecord(filename="001.sql", result=MigrationResult.APPLIED)
        assert rec.error is None

    def test_failed_with_error(self):
        rec = MigrationRecord(
            filename="002.sql", result=MigrationResult.FAILED, error="syntax error"
        )
        assert rec.error == "syntax error"


class TestMigrationReport:
    def test_success_when_no_failures(self):
        r = MigrationReport(applied=3, skipped=1, failed=0)
        assert r.success is True

    def test_failure_when_failed(self):
        r = MigrationReport(applied=1, skipped=0, failed=1)
        assert r.success is False

    def test_defaults(self):
        r = MigrationReport()
        assert r.applied == 0
        assert r.skipped == 0
        assert r.failed == 0
        assert r.records == []
        assert r.dry_run is False
        assert r.success is True

    def test_dry_run_flag(self):
        r = MigrationReport(applied=2, dry_run=True)
        assert r.dry_run is True
