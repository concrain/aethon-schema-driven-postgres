"""Tests for healthcheck.py — healthcheck with callable interface (Gap 44)."""

from contextlib import contextmanager
from unittest.mock import MagicMock, patch

from aethon_schema_driven_postgres.healthcheck import healthcheck
from aethon_schema_driven_postgres.models import PoolStatus


def _mock_get_connection(*, fail=False):
    """Build a mock get_connection callable."""
    conn = MagicMock()
    if fail:
        conn.execute.side_effect = ConnectionError("refused")

    @contextmanager
    def get_connection():
        yield conn

    return get_connection


def _mock_pool(stats=None):
    pool = MagicMock()
    pool.get_stats.return_value = stats or {"pool_size": 5, "pool_available": 3}
    return pool


class TestHealthcheck:
    def test_healthy(self):
        result = healthcheck(_mock_get_connection(), pool=_mock_pool())
        assert result.status == PoolStatus.HEALTHY
        assert result.latency_ms >= 0
        assert result.pool_size == 5
        assert result.pool_available == 3
        assert result.error is None

    def test_unhealthy_on_error(self):
        result = healthcheck(_mock_get_connection(fail=True), pool=_mock_pool())
        assert result.status == PoolStatus.UNHEALTHY
        assert result.error is not None
        assert "refused" in result.error

    def test_pool_stats_populated(self):
        pool = _mock_pool(stats={"pool_size": 10, "pool_available": 7})
        result = healthcheck(_mock_get_connection(), pool=pool)
        assert result.pool_size == 10
        assert result.pool_available == 7

    def test_latency_is_positive(self):
        result = healthcheck(_mock_get_connection())
        assert result.latency_ms >= 0

    @patch("aethon_schema_driven_postgres.healthcheck.time")
    def test_degraded_on_slow_response(self, mock_time):
        mock_time.monotonic.side_effect = [0.0, 0.6]
        result = healthcheck(_mock_get_connection())
        assert result.status == PoolStatus.DEGRADED

    def test_no_pool_stats_default_zero(self):
        result = healthcheck(_mock_get_connection())
        assert result.pool_size == 0
        assert result.pool_available == 0
        assert result.status == PoolStatus.HEALTHY
