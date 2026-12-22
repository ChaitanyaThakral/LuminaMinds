"""
Generate SIMULATED app usage for Lumina Mind: users, sessions and events.

No real people or conversations are involved, and no message text is created.

    python -m pipeline.simulate.generate --users 3200 --seed 42
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.simulate import config as cfg

DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "data" / "raw"


def onboarding_pass_probs(variant: str) -> list[float]:
    """Chance of passing each onboarding step for this variant."""
    probs = list(cfg.ONBOARDING_PASS_PROB)
    if variant == "B":
        probs[cfg.VARIANT_B_STEP - 1] += cfg.VARIANT_B_STEP_LIFT
    return probs


def return_probability(segment: cfg.Segment, first_messages: int, week: int) -> float:
    """Chance that a user is active in a given week after signing up."""
    messages = min(first_messages, cfg.MESSAGE_CAP)
    logit = (
        segment.return_logit
        + cfg.MESSAGE_EFFECT * (messages - cfg.MESSAGE_CENTER)
        - cfg.WEEKLY_DECAY * week
    )
    return 1 / (1 + np.exp(-logit))


def draw_message_count(rng, segment: cfg.Segment) -> int:
    """At least 1 message, with a long right tail: most sessions are short."""
    extra_mean = segment.mean_messages - 1
    return 1 + int(rng.negative_binomial(2, 2 / (2 + extra_mean)))


def draw_start(rng, segment: cfg.Segment, day: int) -> pd.Timestamp:
    """
    A session start near the segment's usual hour.

    Hours are kept within 3 of the usual one, so sessions on neighbouring days
    can never overlap. Night users may run past midnight, which is intended.
    """
    offset = np.clip(rng.normal(0, 1.5), -3, 3)
    seconds = int((segment.usual_hour + offset) * 3600)
    return cfg.WINDOW_START + pd.Timedelta(days=day, seconds=seconds)


def simulate_session(rng, user, session_number, start, n_messages, baseline_risk, steps_done):
    """Return one session row and its events, in time order."""
    session_id = f"s_{user['user_id'][2:]}_{session_number:03d}"
    risk_score = round(float(np.clip(
        baseline_risk + rng.normal(0, cfg.RISK_SESSION_NOISE), 0, 1)), 4)
    flagged = risk_score >= cfg.RISK_THRESHOLD

    # Decide what happens first, then give each action a timestamp.
    actions = [("app_open", {})]
    actions += [("onboarding_step_completed", {"step": s}) for s in range(1, steps_done + 1)]
    actions += [("message_sent", {"message_number": m}) for m in range(1, n_messages + 1)]
    if flagged:
        actions.append(("risk_flag_raised", {"risk_score": risk_score}))
    help_prob = cfg.HELP_CLICK_PROB_FLAGGED if flagged else cfg.HELP_CLICK_PROB_NORMAL
    if rng.random() < help_prob:
        actions.append(("help_resource_clicked", {}))
    actions.append(("session_end", {}))

    events = []
    event_ts = start
    for number, (event_type, properties) in enumerate(actions, start=1):
        if number > 1:
            event_ts += pd.Timedelta(seconds=int(rng.integers(10, 90)))
        event = {
            "event_id": f"e_{session_id[2:]}_{number:03d}",
            "user_id": user["user_id"],
            "session_id": session_id,
            "event_type": event_type,
            "event_ts": event_ts,
            "properties": json.dumps(properties),
        }
        events.append(event)
        if rng.random() < cfg.DUPLICATE_EVENT_PROB:
            events.append(event)  # exact copy, same event_id

    session = {
        "session_id": session_id,
        "user_id": user["user_id"],
        "session_start_ts": start,
        "session_end_ts": event_ts,
        "risk_score": risk_score,
    }
    return session, events


def simulate_user(user_number: int, seed: int):
    """
    Simulate one person from signup to the end of the window.

    Each user gets their own random stream from (seed, user_number), so adding
    more users never changes the ones already generated.
    """
    rng = np.random.default_rng([seed, user_number])
    window_end = cfg.WINDOW_START + pd.Timedelta(days=cfg.WINDOW_DAYS)

    names = list(cfg.SEGMENTS)
    segment_name = str(rng.choice(names, p=[cfg.SEGMENTS[n].share for n in names]))
    segment = cfg.SEGMENTS[segment_name]
    # A fair coin that ignores segment: this is what makes A and B comparable.
    variant = "A" if rng.random() < 0.5 else "B"

    signup_day = int(rng.integers(cfg.WINDOW_DAYS))
    signup_ts = draw_start(rng, segment, signup_day)
    if signup_ts + pd.Timedelta(hours=2) > window_end:
        # Too close to the end to fit a first session, so sign up a day earlier.
        signup_day -= 1
        signup_ts -= pd.Timedelta(days=1)

    user = {
        "user_id": f"u_{user_number:05d}",
        "signup_ts": signup_ts,
        "segment": segment_name,
        "onboarding_variant": variant,
    }
    baseline_risk = rng.beta(segment.risk_alpha, segment.risk_beta)

    # Onboarding happens in the first session and stops at the first failed step.
    # It is skippable, so people who abandon it can still chat.
    steps_done = 0
    for pass_prob in onboarding_pass_probs(variant):
        if rng.random() >= pass_prob:
            break
        steps_done += 1

    first_messages = draw_message_count(rng, segment)
    session, events = simulate_session(
        rng, user, 1, signup_ts, first_messages, baseline_risk, steps_done)
    sessions = [session]

    # Week 0 is days 1-7 after signup, week 1 is days 8-14, and so on.
    week = 0
    while signup_day + 7 * week + 1 < cfg.WINDOW_DAYS:
        if rng.random() < return_probability(segment, first_messages, week):
            n_sessions = min(1 + rng.poisson(cfg.EXTRA_SESSIONS_MEAN), 7)
            # At most one session a day, which also rules out overlaps.
            for offset in sorted(rng.choice(np.arange(1, 8), size=n_sessions, replace=False)):
                start = draw_start(rng, segment, signup_day + 7 * week + int(offset))
                session, new_events = simulate_session(
                    rng, user, len(sessions) + 1, start,
                    draw_message_count(rng, segment), baseline_risk, steps_done=0)
                if session["session_end_ts"] < window_end:
                    sessions.append(session)
                    events += new_events
        week += 1

    return user, sessions, events


def simulate(n_users: int = cfg.DEFAULT_USERS, seed: int = cfg.DEFAULT_SEED) -> dict[str, pd.DataFrame]:
    """Simulate every user and return the three raw tables."""
    users, sessions, events = [], [], []
    for user_number in range(1, n_users + 1):
        user, user_sessions, user_events = simulate_user(user_number, seed)
        users.append(user)
        sessions += user_sessions
        events += user_events
    return {
        "users": pd.DataFrame(users),
        "sessions": pd.DataFrame(sessions),
        "events": pd.DataFrame(events).sort_values("event_ts", kind="stable", ignore_index=True),
    }


def write_csv(tables: dict[str, pd.DataFrame], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(output_dir / f"{name}.csv", index=False)


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate SIMULATED Lumina Mind usage data.")
    parser.add_argument("--users", type=positive_int, default=cfg.DEFAULT_USERS)
    parser.add_argument("--seed", type=int, default=cfg.DEFAULT_SEED)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    tables = simulate(args.users, args.seed)
    write_csv(tables, args.output)
    print(f"SIMULATED data written to {args.output} (seed {args.seed})")
    for name, table in tables.items():
        print(f"  {name}: {len(table):,} rows")


if __name__ == "__main__":
    main()
