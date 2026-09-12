"""Tests for the A/B statistics, using made-up counts with known answers."""

from math import sqrt

import pytest

from analysis.ab_test import analyse, required_users_per_variant, to_markdown


def test_sample_size_matches_the_textbook_answer():
    # 50% vs 60% at alpha 0.05 and power 0.8 needs about 387 per group.
    assert required_users_per_variant(0.5, 0.6) == pytest.approx(387, abs=2)


def test_smaller_effects_need_more_users():
    assert required_users_per_variant(0.5, 0.52) > required_users_per_variant(0.5, 0.6)


def test_result_matches_hand_calculation():
    result = analyse(1000, 500, 1000, 560, required=1)
    z_by_hand = 0.06 / sqrt(0.53 * 0.47 * (2 / 1000))
    margin_by_hand = 1.96 * sqrt(0.5 * 0.5 / 1000 + 0.56 * 0.44 / 1000)
    assert result.absolute_lift == pytest.approx(0.06)
    assert result.relative_lift == pytest.approx(0.12)
    assert result.z_statistic == pytest.approx(z_by_hand)
    assert result.ci_low == pytest.approx(0.06 - margin_by_hand, abs=1e-4)
    assert result.ci_high == pytest.approx(0.06 + margin_by_hand, abs=1e-4)
    assert result.is_significant


@pytest.mark.parametrize("conversions_b, expected", [
    (560, "more often"), (440, "less often"), (505, "Not statistically significant")])
def test_summary_wording_follows_the_result(conversions_b, expected):
    result = analyse(1000, 500, 1000, conversions_b, required=1)
    assert expected in to_markdown(result, 0.5, 0.55)
