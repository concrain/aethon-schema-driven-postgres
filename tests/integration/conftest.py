"""Vault dev server + PG17 test fixtures for integration tests.

Run integration tests with: RUN_INTEGRATION=1 pixi run -e dev test

Prerequisites:
- Docker running (for PG17 container)
- `vault` CLI available (for Vault dev server)

The Vault dev fixture (Gap 54) starts a dev server in-memory,
configures the database secrets engine, and provides credentials.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

# Skip all integration tests unless RUN_INTEGRATION=1
pytestmark = pytest.mark.integration


def _vault_available() -> bool:
    """Check if vault CLI is on PATH."""
    return shutil.which("vault") is not None


def _docker_available() -> bool:
    """Check if docker is available."""
    return shutil.which("docker") is not None


@pytest.fixture(scope="session")
def vault_dev_server():
    """Start a Vault dev server for the test session.

    Yields (addr, token) tuple. Server is killed after tests.
    """
    if not _vault_available():
        pytest.skip("vault CLI not available")

    token = "test-root-token"
    addr = "http://127.0.0.1:18200"

    proc = subprocess.Popen(  # deliberate-suppress: long-running dev server, managed by fixture
        [
            "vault", "server", "-dev",
            "-dev-root-token-id", token,
            "-dev-listen-address", "127.0.0.1:18200",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    # Wait for server to be ready
    for _ in range(30):
        try:
            result = subprocess.run(  # deliberate-suppress: returncode checked explicitly
                ["vault", "status"],
                env={**os.environ, "VAULT_ADDR": addr, "VAULT_TOKEN": token},
                capture_output=True,
                timeout=2,
            )
            if result.returncode == 0:
                break
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        time.sleep(0.2)
    else:
        proc.kill()
        pytest.fail("Vault dev server failed to start")

    yield addr, token

    proc.terminate()
    proc.wait(timeout=5)


@pytest.fixture(scope="session")
def pg17_container():
    """Start PG17+TimescaleDB container for integration tests.

    Yields (host, port, password) tuple. Container is removed after tests.
    """
    if not _docker_available():
        pytest.skip("docker not available")

    container_name = "aethon-pg17-integration-test"
    password = "integration_test_pw"
    port = 15433

    # Remove stale container if exists
    subprocess.run(  # deliberate-suppress: best-effort stale container removal
        ["docker", "rm", "-f", container_name],
        capture_output=True,
    )

    # Start container (no TLS for unit integration — TLS tested separately)
    subprocess.run(  # deliberate-suppress: check=True raises CalledProcessError
        [
            "docker", "run", "-d",
            "--name", container_name,
            "-e", f"POSTGRES_PASSWORD={password}",
            "-p", f"{port}:5432",
            "aethon-postgres:17-timescaledb",
            "postgres",
            "-c", "hba_file=/etc/postgresql/pg_hba.conf",
            "-c", "config_file=/etc/postgresql/postgresql.conf",
            "-c", "ssl=off",  # Disable SSL for basic integration tests
        ],
        check=True,
        capture_output=True,
    )

    # Wait for ready
    for _ in range(30):
        result = subprocess.run(  # deliberate-suppress: returncode checked explicitly
            ["docker", "exec", container_name, "pg_isready", "-U", "postgres"],
            capture_output=True,
        )
        if result.returncode == 0:
            break
        time.sleep(0.5)
    else:
        subprocess.run(["docker", "rm", "-f", container_name], capture_output=True)  # deliberate-suppress: best-effort cleanup before fail
        pytest.fail("PG17 container failed to start")

    yield "127.0.0.1", port, password

    subprocess.run(["docker", "rm", "-f", container_name], capture_output=True)  # deliberate-suppress: best-effort fixture teardown
