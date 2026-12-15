"""Check that Python can reach the project database.

Usage (from the project folder, with the virtual environment active):
    python scripts/check_db_connection.py
"""

from __future__ import annotations

import sys

from sqlalchemy.exc import OperationalError

from autoinsight.config import ConfigError, load_database_settings
from autoinsight.db.connection import check_connection, create_engine_for


def main() -> int:
    try:
        settings = load_database_settings()
    except ConfigError as exc:
        print(f"Configuration problem: {exc}")
        return 1

    print(f"Connecting to {settings.name} on {settings.host}:{settings.port} "
          f"as {settings.user} ...")
    try:
        version = check_connection(create_engine_for(settings))
    except OperationalError as exc:
        # Show only the database's own message: the full error can be long.
        print(f"Connection failed: {exc.orig}")
        return 1

    print(f"Connected. PostgreSQL server version: {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
