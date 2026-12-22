"""
Measure every number in the README results table and write the table into README.md.

Run "make results", which prepares the database first. All data is SIMULATED.
"""

import json

from pipeline.load.load_raw import ROOT, connect

README = ROOT / "README.md"
MANIFEST = ROOT / "dbt" / "target" / "manifest.json"
START, END = "<!-- results:start -->", "<!-- results:end -->"
SEGMENT_NAMES = {"night_owl": "Night-time users", "student": "Students",
                 "professional": "Professionals", "returning": "Returning users"}


def collect(conn) -> list[tuple[str, str]]:
    def row(query: str) -> tuple:
        return conn.execute(query).fetchone()

    nodes = json.loads(MANIFEST.read_text())["nodes"].values()
    models = sum(node["resource_type"] == "model" for node in nodes)
    tests = sum(node["resource_type"] == "test" for node in nodes)

    raw_events, = row("SELECT count(*) FROM raw.events")
    events, = row("SELECT count(*) FROM staging.stg_events")
    users, sessions = row("SELECT count(*), sum(session_count) FROM analytics.dim_users")
    observed, no_return, never = row("""
        SELECT count(*), avg((NOT returned_within_window)::int), avg((session_count = 1)::int)
        FROM analytics.dim_users WHERE returned_within_window IS NOT NULL""")
    long_rate, short_rate = row("""
        SELECT avg(returned_within_window::int) FILTER (WHERE first_session_has_5_plus_messages),
               avg(returned_within_window::int) FILTER (WHERE NOT first_session_has_5_plus_messages)
        FROM analytics.dim_users""")
    n_a, n_b, needed, lift, relative, low, high, p_value, significant = row("""
        SELECT users_a, users_b, required_users_per_variant, absolute_lift, relative_lift,
               ci_low, ci_high, p_value, is_significant
        FROM analytics.ab_test_results""")
    segment, risk = row("""
        SELECT segment, sum(high_risk_session_count)::numeric / count(*) AS per_user
        FROM analytics.dim_users GROUP BY segment ORDER BY per_user DESC LIMIT 1""")

    def rows_processed(run_type: str) -> int:
        return row(f"""
            SELECT rows_processed FROM analytics.pipeline_run_log
            WHERE model = 'stg_events' AND run_type = '{run_type}'
            ORDER BY run_at DESC LIMIT 1""")[0]

    full, incremental = rows_processed("full"), rows_processed("incremental")

    return [
        ("Events", f"{raw_events:,} delivered, {events:,} after removing duplicates"),
        ("Users", f"{users:,}"),
        ("Sessions", f"{sessions:,}"),
        ("dbt models / data tests", f"{models} / {tests}"),
        ("No return within 14 days of first session", f"{no_return:.1%} of {observed:,} users"),
        ("No return by the end of the data", f"{never:.1%} of the same users"),
        ("14-day return rate, 5+ vs 1-4 first-session messages",
         f"{long_rate:.1%} vs {short_rate:.1%} ({long_rate / short_rate:.2f}x)"),
        ("A/B test users", f"{n_a + n_b:,} ({n_a:,} in A, {n_b:,} in B; {needed:,} needed in each)"),
        ("A/B lift in onboarding completion", f"{lift * 100:+.1f} points ({relative:+.1%} relative)"),
        ("A/B 95% confidence interval", f"{low * 100:+.1f} to {high * 100:+.1f} points"),
        ("A/B p-value", f"{p_value:.3f} ({'significant' if significant else 'not significant'} at 0.05)"),
        ("Highest-risk segment", f"{SEGMENT_NAMES[segment]}, {risk:.2f} high-risk sessions per user"),
        ("Rows processed by the event model, full run", f"{full:,}"),
        ("Rows processed by the event model, one new day",
         f"{incremental:,} ({1 - incremental / full:.0%} fewer)"),
    ]


def main() -> None:
    with connect() as conn:
        results = collect(conn)
    table = "\n".join(["| Measure | Result |", "|---|---|", *(f"| {k} | {v} |" for k, v in results)])
    before, rest = README.read_text().split(START)
    _, after = rest.split(END)
    README.write_text(f"{before}{START}\n{table}\n{END}{after}")
    for name, value in results:
        print(f"- {name}: {value}")


if __name__ == "__main__":
    main()
