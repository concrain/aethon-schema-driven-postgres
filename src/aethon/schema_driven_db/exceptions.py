"""
Named exceptions for aethon-schema-driven-db.

Callers catch these to distinguish structural table misconfiguration
from transient database errors.
"""


class UpsertNotCapableError(Exception):
    """Table has no UNIQUE constraints — upsert conflict target cannot be determined."""


class AmbiguousConflictError(Exception):
    """Table has multiple UNIQUE constraints — caller must specify which to use."""
