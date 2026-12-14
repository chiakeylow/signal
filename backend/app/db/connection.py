"""SQLite connection lifecycle and schema initialization."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from ..config import settings
from .schema import SCHEMA_SQL


@contextmanager
def get_connection():
    Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.database_path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    from .migrations import migrate_existing_database
    from ..topic_service import legacy_topic_backfill

    with get_connection() as connection:
        connection.executescript(SCHEMA_SQL)
        migrate_existing_database(connection)
    legacy_topic_backfill()
