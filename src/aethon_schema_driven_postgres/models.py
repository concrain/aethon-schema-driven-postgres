"""Data models for aethon-schema-driven-postgres."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


@dataclass(frozen=True)
class PoolConfig:
    """Configuration for a psycopg3 ConnectionPool.

    Security: ``password`` is required (no passwordless connections).
    TLS: ``sslmode`` defaults to ``verify-full`` for mTLS.
    """

    host: str
    port: int
    dbname: str
    user: str
    password: str
    min_size: int = 1
    max_size: int = 10
    connect_timeout: int = 5
    sslmode: str = "verify-full"
    sslcert: Path | None = None
    sslkey: Path | None = None
    sslrootcert: Path | None = None

    @property
    def conninfo(self) -> str:
        """Build a libpq connection string."""
        parts = [
            f"host={self.host}",
            f"port={self.port}",
            f"dbname={self.dbname}",
            f"user={self.user}",
            f"password={self.password}",
            f"connect_timeout={self.connect_timeout}",
            f"sslmode={self.sslmode}",
        ]
        if self.sslcert:
            parts.append(f"sslcert={self.sslcert}")
        if self.sslkey:
            parts.append(f"sslkey={self.sslkey}")
        if self.sslrootcert:
            parts.append(f"sslrootcert={self.sslrootcert}")
        return " ".join(parts)


class PoolStatus(Enum):
    """Connection pool health status."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass(frozen=True)
class HealthResult:
    """Result of a pool health check."""

    status: PoolStatus
    latency_ms: float
    pool_size: int
    pool_available: int
    error: str | None = None


class MigrationResult(Enum):
    """Outcome of a single migration file."""

    APPLIED = "applied"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True)
class MigrationRecord:
    """Record of a single migration file execution."""

    filename: str
    result: MigrationResult
    error: str | None = None


@dataclass(frozen=True)
class MigrationReport:
    """Aggregate result of a migration run."""

    applied: int = 0
    skipped: int = 0
    failed: int = 0
    records: list[MigrationRecord] = field(default_factory=list)
    dry_run: bool = False

    @property
    def success(self) -> bool:
        """True if no migrations failed."""
        return self.failed == 0
