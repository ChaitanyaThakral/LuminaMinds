"""
Load the SIMULATED CSV files into the Postgres "raw" schema.

    python -m pipeline.load.load_raw           # add rows that are not there yet
    python -m pipeline.load.load_raw --reset   # empty the raw tables first

Raw columns are plain text, exactly as they appear in the files. Casting types
and removing duplicates is dbt's job, so the raw layer stays a faithful copy.
"""

import argparse
import csv
import os
from itertools import batched
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = ROOT / "data" / "raw"
BATCH_SIZE = 5_000

# The first column of each table is its key.
TABLES = {
    "users": ["user_id", "signup_ts", "segment", "onboarding_variant"],
    "sessions": ["session_id", "user_id", "session_start_ts", "session_end_ts", "risk_score"],
    "events": ["event_id", "user_id", "session_id", "event_type", "event_ts", "properties"],
}


def connect() -> psycopg.Connection:
    """Connect using .env. Variables already set (as in CI) take priority."""
    load_dotenv(ROOT / ".env")
    return psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
    )


def create_table(cur, schema: str, table: str, columns: list[str]) -> None:
    cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
    cur.execute(
        sql.SQL("CREATE TABLE IF NOT EXISTS {}.{} ({}, _loaded_at timestamptz NOT NULL)").format(
            sql.Identifier(schema), sql.Identifier(table),
            sql.SQL(", ").join(sql.SQL("{} text").format(sql.Identifier(c)) for c in columns),
        )
    )
    # Not a unique index: the files contain repeated events and raw keeps them.
    cur.execute(
        sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {}.{} ({})").format(
            sql.Identifier(f"{table}_key_idx"), sql.Identifier(schema),
            sql.Identifier(table), sql.Identifier(columns[0]),
        )
    )


def copy_file_to_temp_table(cur, path: Path, table: str, columns: list[str]) -> int:
    """Insert the whole file into a temporary table, one batch at a time."""
    temp = sql.Identifier(f"incoming_{table}")
    cur.execute(
        sql.SQL("CREATE TEMP TABLE {} ({}) ON COMMIT DROP").format(
            temp, sql.SQL(", ").join(sql.SQL("{} text").format(sql.Identifier(c)) for c in columns)
        )
    )
    insert = sql.SQL("INSERT INTO {} VALUES ({})").format(
        temp, sql.SQL(", ").join([sql.Placeholder()] * len(columns))
    )
    rows_read = 0
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        header = next(reader, None)
        if header != columns:
            raise ValueError(f"{path.name}: expected columns {columns}, found {header}")
        for batch in batched(reader, BATCH_SIZE):
            cur.executemany(insert, batch)
            rows_read += len(batch)
    return rows_read


def check_no_conflicts(cur, schema: str, table: str, columns: list[str]) -> None:
    """
    Stop if a key is already loaded with different values.

    This happens after changing the seed: the ids repeat but the people differ.
    Skipping those rows silently would leave a mix of two simulations.
    """
    incoming = sql.SQL(", ").join(sql.Identifier("i", c) for c in columns)
    loaded = sql.SQL(", ").join(sql.Identifier("r", c) for c in columns)
    cur.execute(
        sql.SQL("SELECT count(*) FROM {} i JOIN {}.{} r USING ({}) "
                "WHERE ({}) IS DISTINCT FROM ({})").format(
            sql.Identifier(f"incoming_{table}"), sql.Identifier(schema), sql.Identifier(table),
            sql.Identifier(columns[0]), incoming, loaded,
        )
    )
    conflicts = cur.fetchone()[0]
    if conflicts:
        raise ValueError(
            f"{table}: {conflicts:,} rows are already loaded with different values. "
            "If you changed the seed or the rules, run: make reload"
        )


def insert_new_rows(cur, schema: str, table: str, columns: list[str]) -> int:
    """
    Add only rows whose key was not in the table before this load.

    Every row is compared with the table as it was when the statement started,
    so an event repeated inside one file keeps both copies, while loading the
    same file again adds nothing.
    """
    names = sql.SQL(", ").join(sql.Identifier(c) for c in columns)
    key = sql.Identifier(columns[0])
    cur.execute(
        sql.SQL("INSERT INTO {schema}.{table} ({names}, _loaded_at) "
                "SELECT {names}, now() FROM {temp} i "
                "WHERE NOT EXISTS (SELECT 1 FROM {schema}.{table} r WHERE r.{key} = i.{key})").format(
            schema=sql.Identifier(schema), table=sql.Identifier(table), names=names,
            temp=sql.Identifier(f"incoming_{table}"), key=key,
        )
    )
    return cur.rowcount


def load_all(conn, input_dir: Path = DEFAULT_INPUT, schema: str = "raw",
             reset: bool = False) -> dict[str, tuple[int, int]]:
    """Load every table and return {table: (rows in file, rows added)}."""
    results = {}
    # One transaction: either all three tables load or none of them change.
    with conn.transaction(), conn.cursor() as cur:
        for table, columns in TABLES.items():
            create_table(cur, schema, table, columns)
            if reset:
                cur.execute(sql.SQL("TRUNCATE {}.{}").format(
                    sql.Identifier(schema), sql.Identifier(table)))
            rows_read = copy_file_to_temp_table(cur, input_dir / f"{table}.csv", table, columns)
            check_no_conflicts(cur, schema, table, columns)
            results[table] = (rows_read, insert_new_rows(cur, schema, table, columns))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Load SIMULATED data into Postgres.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--reset", action="store_true", help="empty the raw tables first")
    args = parser.parse_args()

    with connect() as conn:
        try:
            results = load_all(conn, args.input, reset=args.reset)
        except (ValueError, FileNotFoundError) as error:
            raise SystemExit(f"Load failed, nothing was changed. {error}")
    for table, (rows_read, added) in results.items():
        print(f"  raw.{table}: {rows_read:,} rows in file, {added:,} added")


if __name__ == "__main__":
    main()
