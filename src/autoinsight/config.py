"""Application configuration, read from environment variables.

Settings come from the environment (or a local ``.env`` file), never from code,
so credentials stay out of Git. See ``.env.example`` for the variables.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parents[2]

REQUIRED_DB_VARS = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class DatabaseSettings:
    """Connection settings for PostgreSQL."""

    host: str
    port: int
    name: str
    user: str
    # repr=False keeps the password out of logs, error messages and tracebacks.
    password: str = field(repr=False)

    @property
    def url(self) -> URL:
        """SQLAlchemy connection URL using the psycopg (v3) driver.

        ``URL.create`` escapes special characters in the password safely,
        which plain string formatting would not.
        """
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.user,
            password=self.password,
            host=self.host,
            port=self.port,
            database=self.name,
        )


def load_database_settings(env: Mapping[str, str] | None = None) -> DatabaseSettings:
    """Build database settings from environment variables.

    Args:
        env: Variables to read. Defaults to the process environment, after
            loading ``.env`` from the project root. Tests pass a dict instead.

    Raises:
        ConfigError: If a variable is missing or DB_PORT is not a valid port.
    """
    if env is None:
        load_dotenv(PROJECT_ROOT / ".env")
        env = os.environ

    missing = [name for name in REQUIRED_DB_VARS if not env.get(name)]
    if missing:
        raise ConfigError(
            f"Missing database settings: {', '.join(missing)}. "
            "Copy .env.example to .env and fill in the values."
        )

    try:
        port = int(env["DB_PORT"])
    except ValueError as exc:
        raise ConfigError(f"DB_PORT must be a whole number, got {env['DB_PORT']!r}.") from exc
    if not 1 <= port <= 65535:
        raise ConfigError(f"DB_PORT must be between 1 and 65535, got {port}.")

    return DatabaseSettings(
        host=env["DB_HOST"],
        port=port,
        name=env["DB_NAME"],
        user=env["DB_USER"],
        password=env["DB_PASSWORD"],
    )
