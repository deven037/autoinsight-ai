"""Create and test connections to the project's PostgreSQL database."""

from __future__ import annotations

import logging
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from autoinsight.config import DatabaseSettings, load_database_settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the shared SQLAlchemy engine, created once per process.

    An engine manages a pool of connections, so the whole application
    should reuse one engine rather than creating a new one per query.
    """
    return create_engine_for(load_database_settings())


def create_engine_for(settings: DatabaseSettings) -> Engine:
    """Create an engine for the given settings.

    ``pool_pre_ping`` checks a pooled connection is still alive before
    using it, which avoids errors after the database restarts.
    """
    logger.debug("Creating engine for %s@%s:%s/%s",
                 settings.user, settings.host, settings.port, settings.name)
    return create_engine(settings.url, pool_pre_ping=True)


def check_connection(engine: Engine | None = None) -> str:
    """Connect, run a trivial query and return the PostgreSQL server version.

    Raises:
        sqlalchemy.exc.OperationalError: If the database cannot be reached
            or the login is rejected.
    """
    engine = engine or get_engine()
    with engine.connect() as conn:
        return conn.execute(text("SHOW server_version")).scalar_one()
