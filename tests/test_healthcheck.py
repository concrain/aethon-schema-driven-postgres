"""Tests for healthcheck.py — healthcheck."""

from unittest.mock import MagicMock, patch

from aethon_schema_driven_postgres.healthcheck import healthcheck
from aethon_schema_driven_postgres.models import PoolStatus


def _mock_pool(*, fail=False, stats=None):
    """Build a mock pool for healthcheck tests."""
    pool = MagicMock()
    default_stats = {"pool_size": 5, "pool_available": 3}
    pool.get_stats.return_value = stats or default_stats

    conn = MagicMock()
    if fail:
        conn.execute.side_effect = ConnectionError("refused")
    else:
        conn.execute.return_value = None

    cm = MagicMock()
    cm.__enter__ = MagicMock(return_value=conn)
    cm.__exit__ = MagicMock(return_value=False)
    pool.connection.return_value = cm
    return pool


class TestHealthcheck:
    def test_healthy(self):
        pool = _mock_pool()
        result = healthcheck(pool)
        assert result.status == PoolStatus.HEALTHY
        assert result.latency_ms >= 0
        assert result.pool_size == 5
        assert result.pool_available == 3
        assert result.error is None

    def test_unhealthy_on_error(self):
        pool = _mock_pool(fail=True)
        result = healthcheck(pool)
        assert result.status == PoolStatus.UNHEALTHY
        assert result.error is not None
        assert "refused" in result.error

    def test_pool_stats_populated(self):
        pool = _mock_pool(stats={"pool_size": 10, "pool_available": 7})
        result = healthcheck(pool)
        assert result.pool_size == 10
        assert result.pool_available == 7

    def test_latency_is_positive(self):
        pool = _mock_pool()
        result = healthcheck(pool)
        assert result.latency_ms >= 0

    @patch("aethon_schema_driven_postgres.healthcheck.time")
    def test_degraded_on_slow_response(self, mock_time):
        # Simulate 600ms latency
        mock_time.monotonic.side_effect = [0.0, 0.6]
        pool = _mock_pool()
        result = healthcheck(pool)
        assert result.status == PoolStatus.DEGRADED

    def test_missing_stats_keys_uses_defaults(self):
        pool = MagicMock()
        pool.get_stats.return_value = {}
        conn = MagicMock()
        cm = MagicMock()
        cm.__enter__ = MagicMock(return_value=conn)
        cm.__exit__ = MagicMock(return_value=False)
        pool.connection.return_value = cm
        result = healthcheck(pool)
        assert result.pool_size == 0
        assert result.pool_available == 0
        assert result.status == PoolStatus.HEALTHY
