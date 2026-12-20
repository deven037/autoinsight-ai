"""Apply pending SQL migrations from database/migrations/ to the database in .env.

Usage:
    .\\.venv\\Scripts\\python.exe scripts\\apply_migrations.py           # apply pending
    .\\.venv\\Scripts\\python.exe scripts\\apply_migrations.py --status  # list only

Exit code 0 on success, 1 on any problem (nothing after a failed migration runs).
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy.exc import DBAPIError, OperationalError

from autoinsight.config import PROJECT_ROOT, ConfigError
from autoinsight.db import get_engine
from autoinsight.db.migrations import (
    MigrationError,
    apply_migration,
    discover_migrations,
    pending_migrations,
    read_applied,
)

MIGRATIONS_DIR = PROJECT_ROOT / "database" / "migrations"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--status", action="store_true", help="list migrations, apply nothing")
    args = parser.parse_args()

    try:
        engine = get_engine()
        discovered = discover_migrations(MIGRATIONS_DIR)
        applied = read_applied(engine)
        pending = pending_migrations(discovered, applied)
    except ConfigError as exc:
        print(f"Configuration problem: {exc}")
        return 1
    except OperationalError as exc:
        print(f"Could not connect to the database: {exc.orig}")
        return 1
    except MigrationError as exc:
        print(f"Migration problem: {exc}")
        return 1

    for m in discovered:
        state = "applied" if m.filename in applied else "PENDING"
        print(f"  {state:8} {m.filename}")
    if args.status or not pending:
        print("Nothing to apply." if not pending else f"{len(pending)} pending.")
        return 0

    for m in pending:
        print(f"Applying {m.filename} ...", flush=True)
        try:
            apply_migration(engine, m)
        except DBAPIError as exc:
            print(f"FAILED {m.filename}, rolled back. PostgreSQL said:\n  {exc.orig}")
            return 1
    print(f"Applied {len(pending)} migration(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
