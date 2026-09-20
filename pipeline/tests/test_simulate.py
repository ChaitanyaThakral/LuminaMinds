"""Tests for the event simulator. They check the rules and data shape, never a hoped-for result."""

import json

import pandas as pd
import pytest

from pipeline.simulate import config as cfg
from pipeline.simulate.generate import (
    onboarding_pass_probs, return_probability, simulate, write_csv)

EVENT_TYPES = {
    "app_open", "onboarding_step_completed", "message_sent",
    "session_end", "risk_flag_raised", "help_resource_clicked",
}


@pytest.fixture(scope="module")
def tables():
    """The full default dataset, built once and shared by all tests."""
    return simulate()


def test_row_counts(tables):
    assert len(tables["users"]) == cfg.DEFAULT_USERS
    assert len(tables["sessions"]) >= cfg.DEFAULT_USERS  # everyone has a first session
    assert 40_000 <= len(tables["events"]) <= 60_000


def test_no_nulls(tables):
    for name, table in tables.items():
        assert not table.isna().any().any(), f"nulls in {name}"


def test_ids_are_unique(tables):
    assert tables["users"]["user_id"].is_unique
    assert tables["sessions"]["session_id"].is_unique


def test_repeated_events_are_exact_copies_and_rare(tables):
    events = tables["events"]
    assert events.drop_duplicates()["event_id"].is_unique
    assert 0 < events.duplicated().mean() < 0.01


def test_foreign_keys(tables):
    sessions, events = tables["sessions"], tables["events"]
    assert set(sessions["user_id"]) == set(tables["users"]["user_id"])
    pairs = events[["session_id", "user_id"]].drop_duplicates()
    known = sessions[["session_id", "user_id"]]
    assert len(pairs.merge(known)) == len(pairs) == len(known)


def test_timestamps_inside_window(tables):
    start = cfg.WINDOW_START
    end = start + pd.Timedelta(days=cfg.WINDOW_DAYS)
    for table, column in [("users", "signup_ts"), ("sessions", "session_start_ts"),
                          ("sessions", "session_end_ts"), ("events", "event_ts")]:
        assert tables[table][column].between(start, end, inclusive="left").all()


def test_a_users_sessions_never_overlap(tables):
    sessions = tables["sessions"].sort_values(["user_id", "session_start_ts"])
    previous_end = sessions.groupby("user_id")["session_end_ts"].shift()
    later = previous_end.notna()
    assert (sessions["session_start_ts"] > previous_end)[later].all()


def test_variant_split_is_about_even(tables):
    share_b = (tables["users"]["onboarding_variant"] == "B").mean()
    assert 0.47 < share_b < 0.53


def test_segment_shares_match_config(tables):
    shares = tables["users"]["segment"].value_counts(normalize=True)
    assert set(shares.index) == set(cfg.SEGMENTS)
    for name, segment in cfg.SEGMENTS.items():
        assert shares[name] == pytest.approx(segment.share, abs=0.03)


def test_event_types_and_json(tables):
    assert set(tables["events"]["event_type"]) == EVENT_TYPES
    assert all(isinstance(json.loads(p), dict) for p in tables["events"]["properties"])


def test_onboarding_steps_are_in_order_and_first_session_only(tables):
    steps = tables["events"].drop_duplicates("event_id")
    steps = steps[steps["event_type"] == "onboarding_step_completed"]
    assert steps["session_id"].str.endswith("_001").all()
    numbers = steps["properties"].map(lambda p: json.loads(p)["step"])
    for user_steps in numbers.groupby(steps["user_id"]).agg(list):
        assert user_steps == list(range(1, len(user_steps) + 1))


def test_risk_flag_matches_threshold(tables):
    sessions, events = tables["sessions"], tables["events"]
    flagged = set(events.loc[events["event_type"] == "risk_flag_raised", "session_id"])
    high = set(sessions.loc[sessions["risk_score"] >= cfg.RISK_THRESHOLD, "session_id"])
    assert flagged == high
    assert sessions["risk_score"].between(0, 1).all()


def test_variant_b_only_changes_its_own_step():
    a, b = onboarding_pass_probs("A"), onboarding_pass_probs("B")
    changed = [step for step, (pa, pb) in enumerate(zip(a, b), start=1) if pa != pb]
    assert changed == [cfg.VARIANT_B_STEP]


def test_return_probability_rules():
    student = cfg.SEGMENTS["student"]
    by_week = [return_probability(student, 5, week) for week in range(12)]
    assert by_week == sorted(by_week, reverse=True)  # decays over time
    by_messages = [return_probability(student, m, 0) for m in range(1, cfg.MESSAGE_CAP + 1)]
    assert by_messages == sorted(by_messages)  # longer first session, likelier return


def test_same_seed_repeats_and_new_seed_differs():
    first, again, other = simulate(50, seed=1), simulate(50, seed=1), simulate(50, seed=2)
    for name in first:
        pd.testing.assert_frame_equal(first[name], again[name])
    assert not first["users"].equals(other["users"])


def test_adding_users_keeps_existing_ones():
    small, large = simulate(50), simulate(80)
    pd.testing.assert_frame_equal(small["users"], large["users"].head(50))


def test_extra_day_only_adds_rows():
    base, longer = simulate(400), simulate(400, extra_days=1)
    window_end = cfg.WINDOW_START + pd.Timedelta(days=cfg.WINDOW_DAYS)
    for name, key in [("users", "user_id"), ("sessions", "session_id"), ("events", "event_id")]:
        kept = longer[name][longer[name][key].isin(base[name][key])]
        pd.testing.assert_frame_equal(
            kept.sort_values(key, kind="stable", ignore_index=True),
            base[name].sort_values(key, kind="stable", ignore_index=True))
        assert len(longer[name]) > len(base[name])
    # Everything new finished on the new day, even if it began just before midnight.
    new = longer["sessions"][~longer["sessions"]["session_id"].isin(base["sessions"]["session_id"])]
    assert new["session_end_ts"].between(
        window_end, window_end + pd.Timedelta(days=1), inclusive="left").all()


def test_csv_files_are_written(tmp_path):
    write_csv(simulate(20), tmp_path)
    assert {p.name for p in tmp_path.iterdir()} == {"users.csv", "sessions.csv", "events.csv"}
    assert len(pd.read_csv(tmp_path / "users.csv")) == 20
