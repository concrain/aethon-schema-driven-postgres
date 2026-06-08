"""Tests for lifecycle.py — startup/shutdown."""

from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest

from aethon_schema_driven_postgres.exceptions import PoolCreationError
from aethon_schema_driven_postgres.lifecycle import shutdown, startup
from aethon_schema_driven_postgres.models import PoolConfig


def _cfg():
    return PoolConfig(host="db", port=5432, dbname="test", user="u", password="p")


class TestStartup:
    @patch("aethon_schema_driven_postgres.lifecycle.create_pool")
    def test_returns_pool_manager(self, mock_create):
        mock_create.return_value = MagicMock()
        pm = startup(_cfg())
        assert pm.pool is mock_create.return_value

    @patch("aethon_schema_driven_postgres.lifecycle.create_pool")
    def test_with_migrations(self, mock_create, tmp_path):
        pool = MagicMock()

        @contextmanager
        def conn():
            c = MagicMock()
            c.execute.return_value.fetchone.return_value = None
            yield c

        pool.connection = conn
        mock_create.return_value = pool

        (tmp_path / "001.sql").write_text("CREATE TABLE t (id INT);")
        pm = startup(_cfg(), migrations_dir=tmp_path)
        assert pm.pool is pool

    @patch("aethon_schema_driven_postgres.lifecycle.create_pool")
    def test_on_refresh_passed(self, mock_create):
        mock_create.return_value = MagicMock()
        cb = MagicMock()
        pm = startup(_cfg(), on_refresh=[cb])
        assert cb in pm._on_refresh

    @patch("aethon_schema_driven_postgres.lifecycle.create_pool")
    @patch("aethon_schema_driven_postgres.lifecycle.time")
    def test_retry_with_backoff(self, mock_time, mock_create):
        mock_time.sleep = MagicMock()
        mock_create.side_effect = [
            ConnectionError("fail1"),
            ConnectionError("fail2"),
            MagicMock(),
        ]
        pm = startup(_cfg(), max_retries=3)
        assert mock_create.call_count == 3
        assert mock_time.sleep.call_count == 2

    @patch("aethon_schema_driven_postgres.lifecycle.create_pool")
    @patch("aethon_schema_driven_postgres.lifecycle.time")
    def test_all_retries_exhausted_raises(self, mock_time, mock_create):
        mock_time.sleep = MagicMock()
        mock_create.side_effect = ConnectionError("always fails")
        with pytest.raises(PoolCreationError, match="failed after 3 attempts"):
            startup(_cfg(), max_retries=3)


class TestShutdown:
    def test_calls_close(self):
        pm = MagicMock()
        shutdown(pm)
        pm.close.assert_called_once()
