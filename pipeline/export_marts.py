"""
Copy the marts the dashboard needs from Postgres to Parquet files (SIMULATED data).

    make export-marts

The dashboard reads these files, so it can be hosted for free with no database.
"""

from decimal import Decimal
from pathlib import Path

import pandas as pd

from pipeline.load.load_raw import ROOT, connect

OUTPUT_DIR = ROOT / "dashboard" / "data"

# Each mart with the columns that give it a fixed row order.
MARTS = {
    "fct_daily_engagement": "activity_date, segment",
    "fct_weekly_engagement": "activity_week, segment",
    "mart_onboarding_funnel": "onboarding_variant, segment, step",
    "mart_retention_cohorts": "cohort_week, weeks_since_signup",
    "ab_test_results": "users_a",
    "dim_users": "user_id",
}


def read_mart(conn, name: str, order_by: str) -> pd.DataFrame:
    result = conn.execute(f"SELECT * FROM analytics.{name} ORDER BY {order_by}")
    columns = [column.name for column in result.description]
    # Postgres numerics arrive as Decimal, which charts cannot use.
    rows = [[float(v) if isinstance(v, Decimal) else v for v in row] for row in result]
    return pd.DataFrame(rows, columns=columns)


def write_if_changed(table: pd.DataFrame, path: Path) -> bool:
    """
    Write the file only if its data is different.

    Parquet bytes vary between library versions, so comparing the data avoids
    a new commit from CI when nothing really changed.
    """
    new_file = path.with_suffix(".new")
    table.to_parquet(new_file, index=False)
    if path.exists() and pd.read_parquet(path).equals(pd.read_parquet(new_file)):
        new_file.unlink()
        return False
    new_file.replace(path)
    return True


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        for name, order_by in MARTS.items():
            table = read_mart(conn, name, order_by)
            changed = write_if_changed(table, OUTPUT_DIR / f"{name}.parquet")
            print(f"  {name}: {len(table):,} rows, {'updated' if changed else 'unchanged'}")


if __name__ == "__main__":
    main()
