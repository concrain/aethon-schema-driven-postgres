"""PoolManager — credential refresh with concurrent-safety guarantees.

Decomposed into:
- RefreshGuard: gen counter + threading.Lock for safe pool swap (Gap 50)
- VaultRenewer: lease renewal before full rotation (Gap 48)
- PoolManager: orchestrates pool lifecycle with on_refresh callbacks

The library never imports Vault (Gaps 58/59). Credential provisioning
is injected via credential_provider callable.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
from collections.abc import Callable
from contextlib import contextmanager
from typing import Any

from psycopg_pool import ConnectionPool

from aethon_schema_driven_postgres.exceptions import CredentialRefreshError
from aethon_schema_driven_postgres.models import PoolConfig
from aethon_schema_driven_postgres.pool import close_pool, create_pool

logger = logging.getLogger(__name__)

# Type alias for credential_provider (Gap 59):
# Returns (config, lease_id, lease_ttl_seconds)
CredentialProvider = Callable[[], tuple[PoolConfig, str, int]]


class RefreshGuard:
    """Generation counter + lock for concurrent-safe pool swap (Gap 43/50).

    Lock wraps check-create-callback-swap. Drain happens outside the lock.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._generation: int = 0

    @property
    def generation(self) -> int:
        return self._generation

    def try_refresh(
        self,
        current_gen: int,
        create_fn: Callable[[], ConnectionPool[Any]],
        callbacks: list[Callable[[], None]],
    ) -> tuple[ConnectionPool[Any] | None, ConnectionPool[Any] | None]:
        """Attempt a pool refresh if generation hasn't advanced.

        Returns (new_pool, old_pool_to_drain) or (None, None) if another
        thread already refreshed.
        """
        with self._lock:
            if self._generation != current_gen:
                return None, None  # another thread already refreshed
            new_pool = create_fn()
            # Fire callbacks inside lock, before swap (Gap 52)
            for cb in callbacks:
                try:
                    cb()
                except Exception:
                    logger.exception("on_refresh callback failed")
            old_pool = self._pool
            self._pool = new_pool
            self._generation += 1
            return new_pool, old_pool

    def set_pool(self, pool: ConnectionPool[Any]) -> None:
        """Set initial pool (called once at construction)."""
        with self._lock:
            self._pool = pool

    @property
    def pool(self) -> ConnectionPool[Any]:
        return self._pool


class VaultRenewer:
    """Vault lease renewal before full credential rotation (Gap 48).

    Timer is opt-in, not default (Gap 30). When enabled, attempts lease
    renewal at 2/3 of TTL. Falls back to full rotation on renewal failure.
    """

    def __init__(
        self,
        credential_provider: CredentialProvider,
        *,
        renew_fn: Callable[[str], bool] | None = None,
    ) -> None:
        self._credential_provider = credential_provider
        self._renew_fn = renew_fn
        self._lease_id: str = ""
        self._lease_ttl: int = 0
        self._timer: threading.Timer | None = None

    def set_lease(self, lease_id: str, lease_ttl: int) -> None:
        self._lease_id = lease_id
        self._lease_ttl = lease_ttl

    def start_timer(self, on_rotate: Callable[[], None]) -> None:
        """Schedule renewal at 2/3 of TTL (Gap 30: opt-in)."""
        if self._lease_ttl <= 0:
            return
        delay = self._lease_ttl * 2 / 3
        self._timer = threading.Timer(delay, self._on_timer, args=(on_rotate,))
        self._timer.daemon = True
        self._timer.start()
        logger.info("Vault lease timer scheduled in %.0fs", delay)

    def cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _on_timer(self, on_rotate: Callable[[], None]) -> None:
        """Attempt renewal; fall back to full rotation."""
        if self._renew_fn and self._lease_id:
            try:
                if self._renew_fn(self._lease_id):
                    logger.info("Vault lease renewed: %s", self._lease_id)
                    self.start_timer(on_rotate)
                    return
            except Exception:
                logger.warning("Lease renewal failed, rotating credentials")
        on_rotate()

    def get_new_credentials(self) -> tuple[PoolConfig, str, int]:
        """Get fresh credentials from the provider."""
        return self._credential_provider()


# Bounded drain timeout (Gap 60)
_DRAIN_TIMEOUT_S = float(os.environ.get("SDP_POOL_DRAIN_TIMEOUT_S", "30.0"))


class PoolManager:
    """Manages a connection pool with optional credential refresh.

    Simple usage (no Vault):
        pm = PoolManager(pool)

    Production usage (with Vault):
        pm = PoolManager.with_vault(credential_provider, on_refresh=[...])
    """

    def __init__(self, pool: ConnectionPool[Any]) -> None:
        """Simple constructor for non-Vault usage (Gap 61)."""
        self._guard = RefreshGuard()
        self._guard.set_pool(pool)
        self._on_refresh: list[Callable[[], None]] = []
        self._renewer: VaultRenewer | None = None

    @classmethod
    def with_vault(
        cls,
        credential_provider: CredentialProvider,
        *,
        on_refresh: list[Callable[[], None]] | None = None,
        renew_fn: Callable[[str], bool] | None = None,
        enable_timer: bool = False,
    ) -> PoolManager:
        """Production constructor with Vault credential rotation (Gap 61).

        Args:
            credential_provider: Returns (PoolConfig, lease_id, lease_ttl).
            on_refresh: Callbacks fired inside lock before pool swap (Gap 52).
            renew_fn: Optional lease renewal function (Gap 48).
            enable_timer: If True, schedule proactive renewal (Gap 30).
        """
        config, lease_id, lease_ttl = credential_provider()
        pool = create_pool(config)

        instance = cls(pool)
        instance._on_refresh = list(on_refresh or [])
        instance._renewer = VaultRenewer(
            credential_provider, renew_fn=renew_fn
        )
        instance._renewer.set_lease(lease_id, lease_ttl)

        if enable_timer:
            instance._renewer.start_timer(instance._rotate)

        return instance

    @property
    def pool(self) -> ConnectionPool[Any]:
        return self._guard.pool

    @contextmanager
    def connection(self) -> Any:
        """Get a connection with auth-retry on checkout (Gap 39).

        If checkout fails with an auth error, triggers a credential
        refresh and retries once. Auth errors during caller operations
        (after checkout succeeds) are NOT retried — only checkout
        failures trigger rotation.

        The checkout attempt is separated from the yield to avoid
        double-yield in a @contextmanager (which would crash with
        RuntimeError).
        """
        conn = None
        try:
            cm = self._guard.pool.connection()
            conn = cm.__enter__()
        except Exception as exc:
            if self._renewer and _is_auth_error(exc):
                logger.warning("Auth error on checkout, rotating: %s", exc)
                self._rotate()
                cm = self._guard.pool.connection()
                conn = cm.__enter__()
            else:
                raise
        try:
            yield conn
        except BaseException:
            cm.__exit__(*sys.exc_info())
            raise
        else:
            cm.__exit__(None, None, None)

    def refresh(self) -> None:
        """Manually trigger credential rotation."""
        self._rotate()

    def close(self) -> None:
        """Shutdown: cancel timer, close pool."""
        if self._renewer:
            self._renewer.cancel_timer()
        close_pool(self._guard.pool)

    def _rotate(self) -> None:
        """Perform credential rotation with concurrent-safety."""
        if self._renewer is None:
            raise CredentialRefreshError("No credential_provider configured")

        gen = self._guard.generation
        try:
            config, lease_id, lease_ttl = self._renewer.get_new_credentials()
        except Exception as exc:
            raise CredentialRefreshError(f"credential_provider failed: {exc}") from exc

        def create_fn() -> ConnectionPool[Any]:
            return create_pool(config)

        result = self._guard.try_refresh(gen, create_fn, self._on_refresh)
        new_pool, old_pool = result

        if new_pool is None:
            return  # another thread handled it

        self._renewer.set_lease(lease_id, lease_ttl)

        # Drain old pool outside lock (Gap 50/60)
        if old_pool is not None:
            _drain_pool(old_pool)


def _is_auth_error(exc: Exception) -> bool:
    """Check if an exception indicates an authentication failure."""
    msg = str(exc).lower()
    return "password authentication failed" in msg or "authentication failed" in msg


def _drain_pool(pool: ConnectionPool[Any]) -> None:
    """Drain old pool with bounded timeout (Gap 60)."""
    try:
        pool.close(timeout=_DRAIN_TIMEOUT_S)
    except Exception:
        logger.warning("Old pool drain timed out after %.0fs, force closing", _DRAIN_TIMEOUT_S)
