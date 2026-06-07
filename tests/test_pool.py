"""Tests for pool.py — create_pool, close_pool."""

from unittest.mock import MagicMock, patch

from aethon_schema_driven_postgres.models import PoolConfig
from aethon_schema_driven_postgres.pool import close_pool, create_pool


class TestCreatePool:
    @patch("aethon_schema_driven_postgres.pool.ConnectionPool")
    def test_creates_pool_with_config(self, mock_pool_cls):
        cfg = PoolConfig(host="db", port=5432, dbname="test", user="u", password="p")
        pool = create_pool(cfg)
        mock_pool_cls.assert_called_once_with(
            conninfo=cfg.conninfo,
            min_size=1,
            max_size=10,
            open=True,
        )
        assert pool is mock_pool_cls.return_value

    @patch("aethon_schema_driven_postgres.pool.ConnectionPool")
    def test_custom_pool_sizes(self, mock_pool_cls):
        cfg = PoolConfig(host="db", port=5432, dbname="test", user="u", min_size=3, max_size=15)
        create_pool(cfg)
        _, kwargs = mock_pool_cls.call_args
        assert kwargs["min_size"] == 3
        assert kwargs["max_size"] == 15

    @patch("aethon_schema_driven_postgres.pool.ConnectionPool")
    def test_pool_opened_on_creation(self, mock_pool_cls):
        cfg = PoolConfig(host="db", port=5432, dbname="test", user="u")
        create_pool(cfg)
        _, kwargs = mock_pool_cls.call_args
        assert kwargs["open"] is True

    @patch("aethon_schema_driven_postgres.pool.ConnectionPool")
    def test_conninfo_passed(self, mock_pool_cls):
        cfg = PoolConfig(host="myhost", port=5433, dbname="mydb", user="myuser")
        create_pool(cfg)
        _, kwargs = mock_pool_cls.call_args
        assert "host=myhost" in kwargs["conninfo"]
        assert "port=5433" in kwargs["conninfo"]


class TestClosePool:
    def test_calls_close(self):
        pool = MagicMock()
        close_pool(pool)
        pool.close.assert_called_once()
