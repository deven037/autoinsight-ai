"""Integration test: needs PostgreSQL running and configured in .env.

Skipped (not failed) when .env is not set up yet, so the unit tests can run
on any machine. Once .env exists, a connection failure is a real failure.
"""

import pytest

from autoinsight.config import ConfigError, load_database_settings
from autoinsight.db.connection import check_connection, create_engine_for

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def settings():
    try:
        return load_database_settings()
    except ConfigError as exc:
        pytest.skip(f"Database not configured: {exc}")


def test_can_connect_and_read_server_version(settings):
    version = check_connection(create_engine_for(settings))

    major = int(version.split(".")[0])
    assert major >= 16, f"Expected PostgreSQL 16 or newer, got {version}"
