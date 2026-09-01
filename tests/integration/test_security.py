"""Integration tests — security model verification.

Phase 7 (Gap 54): Vault dev fixture + reject tests.
Run with: RUN_INTEGRATION=1 pixi run -e dev test
"""

from __future__ import annotations

import subprocess

import pytest

pytestmark = [pytest.mark.integration]


class TestRejectUnauthorized:
    """Verify pg_hba.conf rejects unauthorized connections."""

    def test_no_password_rejected(self, pg17_container):
        """Connection without password is rejected."""
        host, port, _ = pg17_container
        result = subprocess.run(  # deliberate-suppress: returncode asserted below
            [
                "docker", "exec", "aethon-pg17-integration-test",
                "psql", "-h", "127.0.0.1", "-U", "postgres",
                "-c", "SELECT 1;",
            ],
            capture_output=True,
            text=True,
            env={"PGCONNECT_TIMEOUT": "5"},
        )
        assert result.returncode != 0
        assert "password" in result.stderr.lower() or "authentication" in result.stderr.lower()

    def test_wrong_password_rejected(self, pg17_container):
        """Connection with wrong password is rejected."""
        host, port, _ = pg17_container
        result = subprocess.run(  # deliberate-suppress: returncode asserted below
            [
                "docker", "exec",
                "-e", "PGPASSWORD=wrong_password",
                "aethon-pg17-integration-test",
                "psql", "-h", "127.0.0.1", "-U", "postgres",
                "-c", "SELECT 1;",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0

    def test_correct_password_accepted(self, pg17_container):
        """Connection with correct password succeeds (via local socket)."""
        _, _, password = pg17_container
        result = subprocess.run(  # deliberate-suppress: returncode asserted below
            [
                "docker", "exec",
                "-e", f"PGPASSWORD={password}",
                "aethon-pg17-integration-test",
                "psql", "-U", "postgres",
                "-c", "SELECT 1;",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "1" in result.stdout


class TestOnRefreshCallback:
    """Gap 47 L1: mock-level on_refresh callback test."""

    def test_on_refresh_fires_on_rotation(self):
        """Verify on_refresh callbacks fire during credential rotation."""
        from unittest.mock import MagicMock, patch

        from aethon_schema_driven_postgres.manager import PoolManager
        from aethon_schema_driven_postgres.models import PoolConfig

        def cfg(pw):
            return PoolConfig(host="db", port=5432, dbname="t", user="u", password=pw)

        callback_log = []
        with patch("aethon_schema_driven_postgres.manager.create_pool") as mock_cp:
            mock_cp.side_effect = [MagicMock(), MagicMock()]
            provider = MagicMock(side_effect=[
                (cfg("p1"), "l1", 3600),
                (cfg("p2"), "l2", 3600),
            ])
            pm = PoolManager.with_vault(
                provider,
                on_refresh=[lambda: callback_log.append("refreshed")],
            )
            pm.refresh()

        assert callback_log == ["refreshed"]
