"""Tests for the raw loader. They need Postgres (make db) and use their own schema."""

import os

import psycopg
import pytest

from pipeline.load.load_raw import connect, load_all
from pipeline.simulate.generate import simulate, write_csv

SCHEMA = "raw_test"


@pytest.fixture
def conn():
    try:
        connection = connect()
    except (psycopg.OperationalError, KeyError):
        if os.environ.get("CI"):
            raise  # in CI a missing database is a failure, not a reason to skip
        pytest.skip("Postgres is not running (start it with: make db)")
    connection.autocommit = True
    connection.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
    yield connection
    connection.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
    connection.close()


@pytest.fixture
def files(tmp_path):
    write_csv(simulate(100), tmp_path)
    return tmp_path


def rows(conn, table):
    return conn.execute(f"SELECT * FROM {SCHEMA}.{table} ORDER BY 1").fetchall()


def test_first_load_copies_every_row_including_duplicates(conn, files):
    results = load_all(conn, files, SCHEMA)
    for table, (in_file, added) in results.items():
        assert in_file == added == len(rows(conn, table))
    total, distinct = conn.execute(
        f"SELECT count(*), count(DISTINCT event_id) FROM {SCHEMA}.events").fetchone()
    assert total > distinct


def test_loading_twice_changes_nothing(conn, files):
    load_all(conn, files, SCHEMA)
    before = {t: rows(conn, t) for t in ("users", "sessions", "events")}
    results = load_all(conn, files, SCHEMA)
    assert all(added == 0 for _, added in results.values())
    assert before == {t: rows(conn, t) for t in before}  # _loaded_at included


def test_only_new_rows_are_added(conn, files):
    load_all(conn, files, SCHEMA)
    write_csv(simulate(120), files)
    assert load_all(conn, files, SCHEMA)["users"] == (120, 20)


def test_changed_data_is_refused_and_reset_replaces_it(conn, files):
    load_all(conn, files, SCHEMA)
    before = rows(conn, "events")
    write_csv(simulate(100, seed=7), files)
    with pytest.raises(ValueError, match="different values"):
        load_all(conn, files, SCHEMA)
    assert rows(conn, "events") == before

    results = load_all(conn, files, SCHEMA, reset=True)
    assert len(rows(conn, "events")) == results["events"][0]


def test_failure_part_way_rolls_everything_back(conn, files):
    (files / "events.csv").write_text("wrong,header\n1,2\n")
    with pytest.raises(ValueError, match="expected columns"):
        load_all(conn, files, SCHEMA)
    exists = conn.execute("SELECT to_regclass(%s)", [f"{SCHEMA}.users"]).fetchone()[0]
    assert exists is None  # users loaded first, then was undone
