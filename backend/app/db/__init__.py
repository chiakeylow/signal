"""Database access layer. Services should use these table modules, not SQL."""

from .connection import get_connection, init_db

__all__ = ["get_connection", "init_db"]
