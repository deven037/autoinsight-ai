"""Unit tests for autoinsight.config (no database needed)."""

import pytest

from autoinsight.config import ConfigError, load_database_settings

VALID_ENV = {
    "DB_HOST": "localhost",
    "DB_PORT": "5432",
    "DB_NAME": "autoinsight",
    "DB_USER": "autoinsight_owner",
    "DB_PASSWORD": "p@ss:w/rd#1",  # special characters on purpose
}


def test_valid_settings_are_loaded():
    settings = load_database_settings(VALID_ENV)

    assert settings.host == "localhost"
    assert settings.port == 5432  # converted from text to int
    assert settings.name == "autoinsight"


def test_url_uses_psycopg_driver_and_escapes_password():
    url = load_database_settings(VALID_ENV).url

    assert url.drivername == "postgresql+psycopg"
    assert url.password == "p@ss:w/rd#1"
    # When rendered, the special characters must be escaped, not raw.
    assert "p@ss:w/rd#1" not in url.render_as_string(hide_password=False)


def test_password_is_hidden_from_repr():
    settings = load_database_settings(VALID_ENV)

    assert "p@ss" not in repr(settings)


@pytest.mark.parametrize("missing", ["DB_HOST", "DB_NAME", "DB_PASSWORD"])
def test_missing_variable_raises_clear_error(missing):
    env = {k: v for k, v in VALID_ENV.items() if k != missing}

    with pytest.raises(ConfigError, match=missing):
        load_database_settings(env)


def test_empty_variable_counts_as_missing():
    env = {**VALID_ENV, "DB_USER": ""}

    with pytest.raises(ConfigError, match="DB_USER"):
        load_database_settings(env)


@pytest.mark.parametrize("bad_port", ["abc", "0", "70000"])
def test_invalid_port_raises(bad_port):
    env = {**VALID_ENV, "DB_PORT": bad_port}

    with pytest.raises(ConfigError, match="DB_PORT"):
        load_database_settings(env)
