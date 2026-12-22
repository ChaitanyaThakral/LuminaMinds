"""
Behaviour rules for the SIMULATED Lumina Mind usage data.

Everything here is an input: a probability or an average that drives how one
fake user behaves. No outcome (retention, drop-off, A/B lift) is set here.
Those are measured later by the pipeline.
"""

from dataclasses import dataclass

import pandas as pd

# A fixed date, not "today", so the same seed always gives the same data.
WINDOW_START = pd.Timestamp("2026-09-28")  # a Monday
WINDOW_DAYS = 12 * 7

DEFAULT_USERS = 3200
DEFAULT_SEED = 42


@dataclass(frozen=True)
class Segment:
    share: float           # fraction of signups
    mean_messages: float   # average messages per session (minimum is 1)
    return_logit: float    # baseline tendency to come back (log-odds, week 0)
    risk_alpha: float      # Beta(alpha, beta) for a user's baseline risk score
    risk_beta: float
    usual_hour: float      # typical time of day; 23.5 is 11:30pm


SEGMENTS = {
    "student": Segment(0.35, 3.9, -0.80, 2.0, 6.0, 16.0),
    "professional": Segment(0.30, 3.4, -1.00, 2.0, 7.0, 19.0),
    "night_owl": Segment(0.20, 4.8, -0.70, 2.6, 5.0, 23.5),
    # People who had an account before and signed up again.
    "returning": Segment(0.15, 4.8, -0.20, 2.0, 6.5, 13.0),
}

# --- Onboarding and the A/B test -------------------------------------------
# Chance of finishing each step, given the previous step was finished.
ONBOARDING_PASS_PROB = [0.92, 0.88, 0.80, 0.88]
# Variant B simplifies step 3 only. +7 points on that one step works out to
# about +5 points on finishing all four (0.92 * 0.88 * 0.07 * 0.88).
VARIANT_B_STEP = 3
VARIANT_B_STEP_LIFT = 0.07

# --- Coming back ------------------------------------------------------------
# Each week a user returns with probability sigmoid(
#   segment.return_logit
#   + MESSAGE_EFFECT * (first-session messages - MESSAGE_CENTER)
#   - WEEKLY_DECAY * weeks since signup)
# The message effect is smooth on purpose: nothing special happens at 5
# messages, so the "5+ messages" comparison is measured, not built in.
MESSAGE_EFFECT = 0.22
MESSAGE_CENTER = 4
MESSAGE_CAP = 12           # beyond this, extra messages add nothing
WEEKLY_DECAY = 0.42
EXTRA_SESSIONS_MEAN = 0.4  # sessions beyond the first in an active week

# --- Risk -------------------------------------------------------------------
# Same cut-off the app uses to label a message "Suicidal" (see README).
RISK_THRESHOLD = 0.5
RISK_SESSION_NOISE = 0.1   # how much a user's score moves between sessions
HELP_CLICK_PROB_FLAGGED = 0.25
HELP_CLICK_PROB_NORMAL = 0.02

# --- Data quality -----------------------------------------------------------
# Real trackers sometimes deliver an event twice. We copy that behaviour so
# the dbt staging layer has real duplicates to remove.
DUPLICATE_EVENT_PROB = 0.005
