"""Tests for the regime -> strike/DTE/coverage recommender (FRAMEWORK.md §Regime)."""
import pytest

from regime import recommend


def test_dte_target_is_30_with_21_45_range_across_regimes():
    # CL-6 (WEAKENED): target 30, allowed 21-45; 45 is not a co-equal optimum.
    for pr in ("strong_uptrend", "uptrend", "sideways"):
        r = recommend(pr, "normal")
        assert r["dte_target"] == 30
        assert r["dte_range"] == (21, 45)


def test_strong_uptrend_caps_delta_at_0_15():
    # CL-1 (WEAKENED): no-write is the default; if writing, ceiling 0.15, partial.
    r = recommend("strong_uptrend", "normal")
    lo, hi = r["delta_range"]
    assert hi <= 0.15
    assert r["coverage_range"][1] <= 0.50


def test_healthy_uptrend_band_widened():
    # CL-2 (WEAKENED): bands widened +/-0.05 to drop false precision.
    r = recommend("uptrend", "normal")
    assert r["delta_range"] == (0.18, 0.32)
    assert r["coverage_range"] == (1.0, 1.0)


def test_sideways_is_best_overwrite_environment():
    # CL-2 (WEAKENED): sideways band widened to (0.22, 0.37).
    r = recommend("sideways", "normal")
    assert r["delta_range"] == (0.22, 0.37)
    assert r["coverage_range"] == (1.0, 1.0)


def test_downtrend_recommends_no_new_income_overwrite():
    r = recommend("downtrend", "high")
    assert r["coverage_range"] == (0.0, 0.0)
    assert "reduce" in r["note"].lower() or "defensive" in r["note"].lower()


def test_low_iv_lightens_coverage_and_notes_stock_or_leap():
    r = recommend("sideways", "low")
    assert r["coverage_range"][1] <= 0.5
    assert "leap" in r["note"].lower() or "stock" in r["note"].lower()


def test_high_iv_is_acknowledged_in_the_note():
    # iv_regime must not be a dead argument: high IV surfaces guidance.
    r = recommend("sideways", "high")
    assert r["delta_range"] == (0.22, 0.37)  # structural default unchanged
    assert "iv" in r["note"].lower()


def test_high_iv_does_not_recommend_smaller_size_or_partial_only():
    # CL-7 (WEAKENED): high IV is NOT a reason to shrink size / force partial-only;
    # the geometric part that transfers is a wider strike (lower-delta end).
    note = recommend("sideways", "high")["note"].lower()
    assert "partial" not in note
    assert "wider" in note or "lower" in note


def test_unknown_regime_raises():
    with pytest.raises(ValueError):
        recommend("melt_up", "normal")


def test_unknown_iv_regime_raises():
    with pytest.raises(ValueError):
        recommend("sideways", "elevated")


def test_low_iv_note_says_size_down_on_12_month_basis_not_no_write():
    # FW-1.4 v2.10 (RESEARCH §4p): the note is a sizing hint, never "light or no overwrite".
    r = recommend("sideways", "low")
    note = r["note"].lower()
    assert "light or no overwrite" not in note
    assert "12-month" in note
    assert "size down" in note and "lighter delta" in note
    assert "not a no-write" in note
    assert "4p" in note
    assert r["coverage_range"][1] <= 0.5                   # existing clamp unchanged
