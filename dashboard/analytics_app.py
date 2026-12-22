"""
Product analytics dashboard for Lumina Mind. All data is SIMULATED.

Reads the Parquet files in dashboard/data/, so it needs no database.

    streamlit run dashboard/analytics_app.py
"""

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent / "data"
SEGMENT_NAMES = {
    "student": "Students",
    "professional": "Professionals",
    "night_owl": "Night-time users",
    "returning": "Returning users",
}


@st.cache_data
def load(name: str, _modified: float) -> pd.DataFrame:
    return pd.read_parquet(DATA_DIR / f"{name}.parquet")


def mart(name: str) -> pd.DataFrame:
    # The file's modified time is part of the cache key, so new data shows up.
    return load(name, (DATA_DIR / f"{name}.parquet").stat().st_mtime)


def colors() -> dict:
    """Colour-blind-safe colours, with separate steps for light and dark mode."""
    if st.context.theme.type == "dark":
        return {"a": "#338ced", "b": "#e76624", "low": "#1c2b3f", "high": "#84b9f3", "ink": "#efefef"}
    return {"a": "#257de0", "b": "#f47230", "low": "#e6f1fe", "high": "#0f4a96", "ink": "#191919"}


def show_chart(chart, table: pd.DataFrame) -> None:
    """Draw a chart with its numbers available underneath."""
    st.altair_chart(chart, width="stretch")
    with st.expander("Show the numbers"):
        st.dataframe(table, hide_index=True, width="stretch")


def line_chart(data: pd.DataFrame, x: str, y: str, x_title: str, y_title: str, number_format: str):
    """A single line with a tooltip that follows the nearest point."""
    nearest = alt.selection_point(nearest=True, on="pointerover", fields=[x], empty=False)
    base = alt.Chart(data).encode(
        x=alt.X(f"{x}:T", title=None, axis=alt.Axis(format="%b %d", grid=False)),
        y=alt.Y(f"{y}:Q", title=None, scale=alt.Scale(zero=True), axis=alt.Axis(tickCount=4)),
        tooltip=[alt.Tooltip(f"{x}:T", title=x_title, format="%b %d, %Y"),
                 alt.Tooltip(f"{y}:Q", title=y_title, format=number_format)],
    )
    line = base.mark_line(color=colors()["a"], strokeWidth=2)
    # Invisible points catch the pointer. Only the nearest one is drawn.
    points = base.mark_point(color=colors()["a"], filled=True, size=80).encode(
        opacity=alt.condition(nearest, alt.value(1), alt.value(0))).add_params(nearest)
    return (line + points).properties(height=240)


# --- Page 1 -----------------------------------------------------------------
def engagement_page() -> None:
    st.title("Engagement overview")
    choice = st.selectbox(
        "Segment", ["All segments", *SEGMENT_NAMES], format_func=lambda s: SEGMENT_NAMES.get(s, s))

    daily, weekly, users = mart("fct_daily_engagement"), mart("fct_weekly_engagement"), mart("dim_users")
    if choice != "All segments":
        daily, weekly, users = (t[t["segment"] == choice] for t in (daily, weekly, users))

    # Add up the counts first, then divide. Averaging the segments' own ratios
    # would give a small segment the same weight as a large one.
    daily = daily.groupby("activity_date", as_index=False)["daily_active_users"].sum()
    weekly = weekly.groupby("activity_week", as_index=False)[
        ["weekly_active_users", "session_count", "message_count"]].sum()
    weekly["sessions_per_user"] = weekly["session_count"] / weekly["weekly_active_users"]
    weekly["messages_per_session"] = weekly["message_count"] / weekly["session_count"]

    observed = users["returned_within_window"].dropna().astype(bool)
    tiles = st.columns(4)
    tiles[0].metric("Users", f"{len(users):,}")
    tiles[1].metric("Sessions", f"{weekly['session_count'].sum():,}")
    tiles[2].metric("Average daily active users", f"{daily['daily_active_users'].mean():.0f}")
    tiles[3].metric("Came back within 14 days", f"{observed.mean():.0%}",
                    help=f"Out of {len(observed):,} users with at least 14 days of data.")

    st.subheader("Daily active users")
    show_chart(line_chart(daily, "activity_date", "daily_active_users", "Day", "Active users", ",d"), daily)
    left, right = st.columns(2)
    with left:
        st.subheader("Weekly sessions per user")
        show_chart(
            line_chart(weekly, "activity_week", "sessions_per_user", "Week of", "Sessions per user", ".2f"),
            weekly[["activity_week", "weekly_active_users", "session_count", "sessions_per_user"]])
    with right:
        st.subheader("Weekly messages per session")
        show_chart(
            line_chart(weekly, "activity_week", "messages_per_session", "Week of", "Messages per session", ".2f"),
            weekly[["activity_week", "session_count", "message_count", "messages_per_session"]])
    st.caption("Signups start from zero on day 1, so the early rise is the simulated app filling up.")


# --- Page 2 -----------------------------------------------------------------
def retention_page() -> None:
    st.title("Retention and onboarding")

    st.subheader("Weekly retention by signup week")
    st.caption("Share of each signup group that was active again. Week 0 is always 100%, so it is left "
               "out. Newer groups have fewer weeks because they have not lived through them yet.")
    cohorts = mart("mart_retention_cohorts")
    cohorts = cohorts[cohorts["weeks_since_signup"] > 0].copy()
    cohorts["signup_week"] = pd.to_datetime(cohorts["cohort_week"]).dt.strftime("%b %d")
    palette = colors()
    highest = cohorts["retention_rate"].max()
    base = alt.Chart(cohorts).encode(
        x=alt.X("weeks_since_signup:O", title="Weeks since signup", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("signup_week:O", title="Signed up in week of", sort=alt.SortField("cohort_week")),
        tooltip=[alt.Tooltip("signup_week:N", title="Signup week"),
                 alt.Tooltip("weeks_since_signup:O", title="Weeks since signup"),
                 alt.Tooltip("retention_rate:Q", title="Active", format=".1%"),
                 alt.Tooltip("active_users:Q", title="Active users"),
                 alt.Tooltip("cohort_size:Q", title="Users who signed up")])
    cells = base.mark_rect(cornerRadius=3).encode(
        color=alt.Color("retention_rate:Q", title="Active", legend=alt.Legend(format=".0%"),
                        scale=alt.Scale(range=[palette["low"], palette["high"]], domain=[0, highest])))
    # Text flips colour halfway up the scale so it stays readable on every cell.
    on_strong_cell = "#0b0b0b" if palette["ink"] == "#efefef" else "#ffffff"
    labels = base.mark_text(fontSize=12).encode(
        text=alt.Text("retention_rate:Q", format=".0%"),
        color=alt.condition(alt.datum.retention_rate > highest / 2,
                            alt.value(on_strong_cell), alt.value(palette["ink"])))
    show_chart((cells + labels).properties(height=380),
               cohorts[["cohort_week", "weeks_since_signup", "cohort_size", "active_users", "retention_rate"]])

    st.subheader("Onboarding funnel by variant")
    st.caption("Share of everyone who signed up that finished each step.")
    funnel = mart("mart_onboarding_funnel").groupby(["onboarding_variant", "step"], as_index=False)[
        ["users_started", "users_reaching_step", "users_completed"]].sum()
    funnel["overall_rate"] = funnel["users_completed"] / funnel["users_started"]
    funnel["step_rate"] = funnel["users_completed"] / funnel["users_reaching_step"]
    funnel["step_name"] = "Step " + funnel["step"].astype(str)
    base = alt.Chart(funnel).encode(
        x=alt.X("step_name:N", title=None, axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("onboarding_variant:N", scale=alt.Scale(paddingInner=0.06)),
        y=alt.Y("overall_rate:Q", title=None, scale=alt.Scale(domain=[0, 1]),
                axis=alt.Axis(format=".0%", tickCount=5)),
        tooltip=[alt.Tooltip("onboarding_variant:N", title="Variant"),
                 alt.Tooltip("step_name:N", title="Step"),
                 alt.Tooltip("overall_rate:Q", title="Of everyone", format=".1%"),
                 alt.Tooltip("step_rate:Q", title="Of those who reached it", format=".1%"),
                 alt.Tooltip("users_completed:Q", title="Users", format=",")])
    bars = base.mark_bar(cornerRadiusEnd=4).encode(
        color=alt.Color("onboarding_variant:N", title="Variant", legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=["A", "B"], range=[palette["a"], palette["b"]])))
    labels = base.mark_text(dy=-8, fontSize=12, color=palette["ink"]).encode(
        text=alt.Text("overall_rate:Q", format=".0%"))
    show_chart((bars + labels).properties(height=320), funnel.drop(columns="step_name"))


# --- Page 3 -----------------------------------------------------------------
def experiment_page() -> None:
    st.title("A/B test and risk")
    result = mart("ab_test_results").iloc[0]

    st.subheader("Does onboarding variant B get more people through?")
    lift = f"{result.absolute_lift * 100:+.1f} points"
    if not result.is_significant:
        st.info(f"**Inconclusive.** B's lift of {lift} is not statistically significant "
                f"(p = {result.p_value:.2f}). A real effect is possible but not shown.", icon="⚖️")
    elif result.absolute_lift > 0:
        st.success(f"**B wins.** Lift of {lift} (p = {result.p_value:.3f}).", icon="✅")
    else:
        st.error(f"**B does worse.** Change of {lift} (p = {result.p_value:.3f}).", icon="⛔")

    tiles = st.columns(4)
    tiles[0].metric("Completion, A", f"{result.rate_a:.1%}")
    tiles[1].metric("Completion, B", f"{result.rate_b:.1%}")
    tiles[2].metric("p-value (cut-off 0.05)", f"{result.p_value:.3f}")
    tiles[3].metric("Users in smaller group", f"{min(result.users_a, result.users_b):,}",
                    help=f"The power analysis asked for {result.required_users_per_variant:,}.")
    st.caption(f"Sample size: {result.users_a:,} users in A and {result.users_b:,} in B, against "
               f"{result.required_users_per_variant:,} needed per variant.")

    interval = pd.DataFrame([{
        "low": result.ci_low * 100, "lift": result.absolute_lift * 100, "high": result.ci_high * 100}])
    palette = colors()
    base = alt.Chart(interval).encode(tooltip=[
        alt.Tooltip("lift:Q", title="Lift (points)", format="+.1f"),
        alt.Tooltip("low:Q", title="95% interval from", format="+.1f"),
        alt.Tooltip("high:Q", title="95% interval to", format="+.1f")])
    axis = alt.X("low:Q", title="Lift in completion rate, B minus A (percentage points)",
                 scale=alt.Scale(domain=[min(-2, interval["low"][0] - 1), max(2, interval["high"][0] + 1)]))
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(
        color=palette["ink"], strokeDash=[4, 4]).encode(x="x:Q")
    bar = base.mark_rule(color=palette["a"], strokeWidth=4).encode(x=axis, x2="high:Q")
    point = base.mark_point(color=palette["a"], filled=True, size=200, opacity=1).encode(x="lift:Q")
    st.markdown("**95% confidence interval.** If it includes the dashed line at 0, \"no difference\" is still possible.")
    show_chart((zero + bar + point).properties(height=110), interval)

    st.subheader("High-risk sessions per active user")
    st.caption("A session is high risk when its simulated risk score is 0.5 or more.")
    risk = mart("dim_users").groupby("segment", as_index=False).agg(
        active_users=("user_id", "count"), high_risk_sessions=("high_risk_session_count", "sum"))
    risk["per_user"] = risk["high_risk_sessions"] / risk["active_users"]
    risk["segment"] = risk["segment"].map(SEGMENT_NAMES)
    risk = risk.sort_values("per_user", ascending=False)
    base = alt.Chart(risk).encode(
        y=alt.Y("segment:N", title=None, sort="-x", axis=alt.Axis(labelLimit=200)),
        x=alt.X("per_user:Q", title=None, axis=alt.Axis(tickCount=5)),
        tooltip=[alt.Tooltip("segment:N", title="Segment"),
                 alt.Tooltip("per_user:Q", title="High-risk sessions per user", format=".2f"),
                 alt.Tooltip("high_risk_sessions:Q", title="High-risk sessions", format=","),
                 alt.Tooltip("active_users:Q", title="Active users", format=",")])
    bars = base.mark_bar(color=palette["a"], cornerRadiusEnd=4, size=26)
    labels = base.mark_text(align="left", dx=6, fontSize=12, color=palette["ink"]).encode(
        text=alt.Text("per_user:Q", format=".2f"))
    show_chart((bars + labels).properties(height=200), risk)


def main() -> None:
    st.set_page_config(page_title="Lumina Mind Analytics", page_icon="📊", layout="wide")
    page = st.navigation([
        st.Page(engagement_page, title="Engagement", icon="📈", default=True),
        st.Page(retention_page, title="Retention and onboarding", icon="🔁", url_path="retention"),
        st.Page(experiment_page, title="A/B test and risk", icon="🧪", url_path="experiment"),
    ])
    # Outside the pages, so it always shows.
    st.warning("**Data is simulated.** No real users or conversations are included.", icon="⚠️")
    page.run()


if __name__ == "__main__":
    main()
