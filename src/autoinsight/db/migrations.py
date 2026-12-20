"""Apply numbered SQL migration files to the database, each exactly once.

A *migration* is a SQL file that changes the database structure, e.g.
``001_create_schemas.sql``. Files run in number order. Each one runs inside a
transaction together with a row recording it in ``public.schema_migrations``,
so a migration either applies completely or not at all (PostgreSQL can roll
back CREATE TABLE and other structure changes).

Rules:
    * File names are ``NNN_description.sql`` (three digits, lowercase words).
    * Numbers must be unique.
    * A migration that has been applied must never be edited. To change the
      design afterwards, add a new migration. The runner stores a checksum of
      every applied file and stops if one has changed.
    * Files contain plain SQL only (no psql commands such as ``\\set``).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine, text

MIGRATION_NAME = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")
SQL_COMMENTS = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)

TRACKING_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS public.schema_migrations (
    filename   TEXT        PRIMARY KEY,
    checksum   TEXT        NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


class MigrationError(Exception):
    """Raised when migration files or the migration history are inconsistent."""


@dataclass(frozen=True)
class Migration:
    """One migration file."""

    number: int
    filename: str
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def discover_migrations(directory: Path) -> list[Migration]:
    """Return the migration files in ``directory``, sorted by number.

    Raises:
        MigrationError: If a .sql file has a badly formed name, two files
            share a number, or a file has no SQL statements (only comments).
    """
    migrations: list[Migration] = []
    seen: dict[int, str] = {}
    for path in sorted(directory.glob("*.sql")):
        match = MIGRATION_NAME.match(path.name)
        if match is None:
            raise MigrationError(
                f"{path.name}: migration names must look like 001_description.sql"
            )
        number = int(match.group(1))
        if number in seen:
            raise MigrationError(f"{path.name} and {seen[number]} share number {number:03d}")
        seen[number] = path.name
        sql = path.read_text(encoding="utf-8")
        if not SQL_COMMENTS.sub("", sql).strip(" \t\r\n;"):
            # An unfinished file would otherwise be recorded as applied and locked.
            raise MigrationError(f"{path.name} contains no SQL statements yet")
        migrations.append(Migration(number, path.name, sql))
    return sorted(migrations, key=lambda m: m.number)


def pending_migrations(
    discovered: list[Migration], applied: dict[str, str]
) -> list[Migration]:
    """Return the migrations not applied yet, after checking the history.

    Args:
        discovered: Migrations found on disk, in number order.
        applied: ``{filename: checksum}`` of migrations already applied.

    Raises:
        MigrationError: If an applied migration was edited or deleted.
    """
    on_disk = {m.filename: m for m in discovered}
    for filename, checksum in applied.items():
        if filename not in on_disk:
            raise MigrationError(f"{filename} was applied but its file is missing")
        if on_disk[filename].checksum != checksum:
            raise MigrationError(
                f"{filename} was edited after it was applied. "
                "Revert the edit and put the change in a new migration."
            )
    return [m for m in discovered if m.filename not in applied]


def read_applied(engine: Engine) -> dict[str, str]:
    """Return ``{filename: checksum}`` from the tracking table (creating it if needed)."""
    with engine.begin() as conn:
        conn.execute(text(TRACKING_TABLE_SQL))
        rows = conn.execute(text("SELECT filename, checksum FROM public.schema_migrations"))
        return {filename: checksum for filename, checksum in rows}


def apply_migration(engine: Engine, migration: Migration) -> None:
    """Run one migration and record it, in a single transaction."""
    with engine.begin() as conn:
        conn.exec_driver_sql(migration.sql)
        conn.execute(
            text("INSERT INTO public.schema_migrations (filename, checksum) VALUES (:f, :c)"),
            {"f": migration.filename, "c": migration.checksum},
        )
