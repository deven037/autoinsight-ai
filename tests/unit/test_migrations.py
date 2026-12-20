"""Unit tests for the migration runner's file and history checks (no database needed)."""

import pytest

from autoinsight.db.migrations import (
    Migration,
    MigrationError,
    discover_migrations,
    pending_migrations,
)


def write(tmp_path, name, sql="SELECT 1;"):
    (tmp_path / name).write_text(sql, encoding="utf-8")


def test_discovers_in_number_order(tmp_path):
    write(tmp_path, "002_core_dimensions.sql")
    write(tmp_path, "001_create_schemas.sql")
    write(tmp_path, "010_later.sql")
    assert [m.filename for m in discover_migrations(tmp_path)] == [
        "001_create_schemas.sql",
        "002_core_dimensions.sql",
        "010_later.sql",
    ]


def test_ignores_non_sql_files(tmp_path):
    write(tmp_path, "001_create_schemas.sql")
    write(tmp_path, "README.md")
    assert len(discover_migrations(tmp_path)) == 1


@pytest.mark.parametrize("bad_name", ["1_schemas.sql", "001-schemas.sql", "001_Schemas.sql"])
def test_rejects_badly_named_files(tmp_path, bad_name):
    write(tmp_path, bad_name)
    with pytest.raises(MigrationError, match="001_description.sql"):
        discover_migrations(tmp_path)


def test_rejects_duplicate_numbers(tmp_path):
    write(tmp_path, "001_a.sql")
    write(tmp_path, "001_b.sql")
    with pytest.raises(MigrationError, match="share number 001"):
        discover_migrations(tmp_path)


def test_rejects_file_with_only_comments(tmp_path):
    write(tmp_path, "001_a.sql", "-- TODO: write this\n/* later */\n")
    with pytest.raises(MigrationError, match="no SQL statements"):
        discover_migrations(tmp_path)


def test_accepts_sql_with_comments(tmp_path):
    write(tmp_path, "001_a.sql", "-- schemas\nCREATE SCHEMA demo;  -- inline\n")
    assert len(discover_migrations(tmp_path)) == 1


def _m(number, name, sql="SELECT 1;"):
    return Migration(number, name, sql)


def test_pending_skips_applied():
    one, two = _m(1, "001_a.sql"), _m(2, "002_b.sql")
    assert pending_migrations([one, two], {one.filename: one.checksum}) == [two]


def test_pending_rejects_edited_migration():
    edited = _m(1, "001_a.sql", "SELECT 2;")
    original_checksum = _m(1, "001_a.sql", "SELECT 1;").checksum
    with pytest.raises(MigrationError, match="edited after it was applied"):
        pending_migrations([edited], {"001_a.sql": original_checksum})


def test_pending_rejects_missing_applied_file():
    with pytest.raises(MigrationError, match="file is missing"):
        pending_migrations([], {"001_a.sql": "abc"})
