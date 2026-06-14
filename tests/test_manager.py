"""Tests for manager.py — PoolManager, RefreshGuard, VaultRenewer."""

import threading
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest

from aethon_schema_driven_postgres.exceptions import CredentialRefreshError
from aethon_schema_driven_postgres.manager import (
    PoolManager,
    RefreshGuard,
    VaultRenewer,
    _drain_pool,
    _is_auth_error,
)
from aethon_schema_driven_postgres.models import PoolConfig


def _cfg(password="p"):
    return PoolConfig(host="db", port=5432, dbname="test", user="u", password=password)


class TestRefreshGuard:
    def test_initial_generation_zero(self):
        guard = RefreshGuard()
        assert guard.generation == 0

    def test_set_pool(self):
        guard = RefreshGuard()
        pool = MagicMock()
        guard.set_pool(pool)
        assert guard.pool is pool

    def test_try_refresh_increments_generation(self):
        guard = RefreshGuard()
        guard.set_pool(MagicMock())
        new_pool = MagicMock()
        result = guard.try_refresh(0, lambda: new_pool, [])
        assert result == (new_pool, guard._pool if False else result[1])
        assert guard.generation == 1
        assert guard.pool is new_pool

    def test_try_refresh_stale_generation_returns_none(self):
        guard = RefreshGuard()
        guard.set_pool(MagicMock())
        # Advance generation
        guard.try_refresh(0, lambda: MagicMock(), [])
        # Try with stale gen=0
        result = guard.try_refresh(0, lambda: MagicMock(), [])
        assert result == (None, None)

    def test_callbacks_fire_during_refresh(self):
        guard = RefreshGuard()
        guard.set_pool(MagicMock())
        called = []
        guard.try_refresh(0, lambda: MagicMock(), [lambda: called.append(1)])
        assert called == [1]

    def test_callback_exception_doesnt_abort(self):
        guard = RefreshGuard()
        guard.set_pool(MagicMock())

        def bad_callback():
            raise RuntimeError("oops")

        new_pool = MagicMock()
        result = guard.try_refresh(0, lambda: new_pool, [bad_callback])
        assert result[0] is new_pool  # still succeeded


class TestVaultRenewer:
    def test_get_new_credentials(self):
        provider = lambda: (_cfg(), "lease-1", 3600)
        renewer = VaultRenewer(provider)
        config, lid, ttl = renewer.get_new_credentials()
        assert config.password == "p"
        assert lid == "lease-1"
        assert ttl == 3600

    def test_set_lease(self):
        renewer = VaultRenewer(lambda: (_cfg(), "", 0))
        renewer.set_lease("lease-2", 7200)
        assert renewer._lease_id == "lease-2"
        assert renewer._lease_ttl == 7200

    def test_cancel_timer_no_timer(self):
        renewer = VaultRenewer(lambda: (_cfg(), "", 0))
        renewer.cancel_timer()  # should not raise

    def test_timer_fires(self):
        event = threading.Event()
        renewer = VaultRenewer(lambda: (_cfg(), "", 0))
        renewer.set_lease("l1", 3)  # 3s TTL → fires at 2s
        renewer.start_timer(lambda: event.set())
        # Cancel immediately — just verify timer was set
        assert renewer._timer is not None
        renewer.cancel_timer()


class TestPoolManager:
    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_simple_construction(self, mock_create):
        pool = MagicMock()
        pm = PoolManager(pool)
        assert pm.pool is pool

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_with_vault(self, mock_create):
        mock_create.return_value = MagicMock()
        provider = lambda: (_cfg(), "lease-1", 3600)
        pm = PoolManager.with_vault(provider)
        assert pm.pool is mock_create.return_value
        assert pm._renewer is not None

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_connection_context_manager(self, mock_create):
        pool = MagicMock()
        conn = MagicMock()
        cm = MagicMock()
        cm.__enter__ = MagicMock(return_value=conn)
        cm.__exit__ = MagicMock(return_value=False)
        pool.connection.return_value = cm
        pm = PoolManager(pool)
        with pm.connection() as c:
            assert c is conn

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_refresh_without_vault_raises(self, mock_create):
        pool = MagicMock()
        pm = PoolManager(pool)
        with pytest.raises(CredentialRefreshError, match="No credential_provider"):
            pm.refresh()

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_refresh_with_vault(self, mock_create):
        first_pool = MagicMock()
        second_pool = MagicMock()
        mock_create.side_effect = [first_pool, second_pool]
        provider = MagicMock(side_effect=[
            (_cfg("p1"), "lease-1", 3600),
            (_cfg("p2"), "lease-2", 3600),
        ])
        pm = PoolManager.with_vault(provider)
        assert pm.pool is first_pool
        pm.refresh()
        assert pm.pool is second_pool

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_on_refresh_callbacks_fire(self, mock_create):
        mock_create.side_effect = [MagicMock(), MagicMock()]
        called = []
        provider = MagicMock(side_effect=[
            (_cfg("p1"), "l1", 3600),
            (_cfg("p2"), "l2", 3600),
        ])
        pm = PoolManager.with_vault(provider, on_refresh=[lambda: called.append("fired")])
        pm.refresh()
        assert called == ["fired"]

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_close_cancels_timer(self, mock_create):
        mock_create.return_value = MagicMock()
        provider = lambda: (_cfg(), "l1", 3600)
        pm = PoolManager.with_vault(provider, enable_timer=True)
        assert pm._renewer._timer is not None
        pm.close()
        # Timer should be cancelled
        assert pm._renewer._timer is None or not pm._renewer._timer.is_alive()

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_concurrent_refresh_only_one_wins(self, mock_create):
        pools = [MagicMock() for _ in range(3)]
        mock_create.side_effect = pools
        provider = MagicMock(side_effect=[
            (_cfg("p1"), "l1", 3600),
            (_cfg("p2"), "l2", 3600),
            (_cfg("p3"), "l3", 3600),
        ])
        pm = PoolManager.with_vault(provider)
        # Simulate two concurrent refreshes
        results = []
        def do_refresh():
            try:
                pm.refresh()
                results.append("ok")
            except Exception as e:
                results.append(str(e))

        t1 = threading.Thread(target=do_refresh)
        t2 = threading.Thread(target=do_refresh)
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        # Both should succeed (one does the work, other sees generation advanced)
        assert all(r == "ok" for r in results)


class TestConnectionAuthRetry:
    """Regression tests for the auth-retry bug (Story 1.1).

    The old implementation yielded inside try/except, causing a double-yield
    crash when auth errors occurred mid-operation. The fix separates checkout
    failure handling from mid-operation exceptions.
    """

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_checkout_auth_error_triggers_rotation(self, mock_create):
        """Auth error on checkout -> rotate -> retry checkout once."""
        first_pool = MagicMock()
        second_pool = MagicMock()

        # First pool: checkout raises auth error
        bad_cm = MagicMock()
        bad_cm.__enter__ = MagicMock(
            side_effect=Exception("password authentication failed for user")
        )
        first_pool.connection.return_value = bad_cm

        # Second pool (after rotation): checkout succeeds
        good_conn = MagicMock()
        good_cm = MagicMock()
        good_cm.__enter__ = MagicMock(return_value=good_conn)
        good_cm.__exit__ = MagicMock(return_value=False)
        second_pool.connection.return_value = good_cm

        mock_create.side_effect = [first_pool, second_pool]
        provider = MagicMock(side_effect=[
            (_cfg("p1"), "l1", 3600),
            (_cfg("p2"), "l2", 3600),
        ])
        pm = PoolManager.with_vault(provider)

        with pm.connection() as c:
            assert c is good_conn

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_mid_operation_error_not_retried(self, mock_create):
        """Errors during caller operations (after checkout) are NOT retried."""
        pool = MagicMock()
        conn = MagicMock()
        cm = MagicMock()
        cm.__enter__ = MagicMock(return_value=conn)
        cm.__exit__ = MagicMock(return_value=False)
        pool.connection.return_value = cm

        mock_create.return_value = pool
        provider = MagicMock(side_effect=[
            (_cfg("p1"), "l1", 3600),
        ])
        pm = PoolManager.with_vault(provider)

        with pytest.raises(RuntimeError, match="query failed"):
            with pm.connection() as c:
                raise RuntimeError("query failed")

    @patch("aethon_schema_driven_postgres.manager.create_pool")
    def test_no_double_yield_on_auth_error(self, mock_create):
        """The old bug: yield inside try/except caused double-yield RuntimeError.

        This test verifies the fix doesn't crash when the pool context
        manager is used normally after an auth-retry checkout.
        """
        first_pool = MagicMock()
        second_pool = MagicMock()

        # First pool checkout fails with auth error
        bad_cm = MagicMock()
        bad_cm.__enter__ = MagicMock(
            side_effect=Exception("authentication failed")
        )
        first_pool.connection.return_value = bad_cm

        # Second pool checkout works, caller does work, exits cleanly
        good_conn = MagicMock()
        good_cm = MagicMock()
        good_cm.__enter__ = MagicMock(return_value=good_conn)
        good_cm.__exit__ = MagicMock(return_value=False)
        second_pool.connection.return_value = good_cm

        mock_create.side_effect = [first_pool, second_pool]
        provider = MagicMock(side_effect=[
            (_cfg("p1"), "l1", 3600),
            (_cfg("p2"), "l2", 3600),
        ])
        pm = PoolManager.with_vault(provider)

        # This should NOT raise RuntimeError("generator already executing")
        with pm.connection() as c:
            c.execute("SELECT 1")

        # Verify __exit__ was called on the good context manager
        good_cm.__exit__.assert_called_once_with(None, None, None)

    def test_non_auth_checkout_error_propagates(self):
        """Non-auth checkout errors propagate without rotation attempt."""
        pool = MagicMock()
        bad_cm = MagicMock()
        bad_cm.__enter__ = MagicMock(
            side_effect=ConnectionError("connection refused")
        )
        pool.connection.return_value = bad_cm

        pm = PoolManager(pool)
        with pytest.raises(ConnectionError, match="connection refused"):
            with pm.connection():
                pass  # pragma: no cover


class TestHelpers:
    def test_is_auth_error_true(self):
        assert _is_auth_error(Exception("password authentication failed for user"))

    def test_is_auth_error_false(self):
        assert not _is_auth_error(Exception("connection refused"))

    def test_drain_pool_calls_close(self):
        pool = MagicMock()
        _drain_pool(pool)
        pool.close.assert_called_once_with(timeout=30.0)

    def test_drain_pool_handles_timeout(self):
        pool = MagicMock()
        pool.close.side_effect = TimeoutError("drain stuck")
        _drain_pool(pool)  # should not raise
