"""North-star windowing + W6 telemetry (audit 2026-07-29, F-A7 / F-A17).

F-A7: `clean_decision_rate` is a LIFETIME cumulative average with no window
specified anywhere in METRICS.md, so a sustained recent regime of ~0.40-0.53
still reported 0.761. Measured on the real log at audit time: lifetime 0.761,
last 30 tagged 0.533, last 20 tagged 0.400. A metric nothing can see a
regression in cannot drive the loop it was built for.

F-A17: `WORKFLOWS` had no "discover" bucket, so an attempt to log the daily
screener silently coerced to "other" and 0 of 338 events identified a scan —
whether W6 ever fired was unmeasurable.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

import usagelog
from usagelog import log_event, summarize


def _advise(usage_dir, handled, ts, intent="t"):
    log_event(usage_dir, user="owner", workflow="advise", intent=intent,
              handled=handled, ts=ts)


# --- windowing ---------------------------------------------------------------

def test_recent_rate_diverges_from_lifetime(tmp_path):
    """The exact shape of the real regression: good history, bad recent run."""
    for i in range(20):
        _advise(tmp_path, "full", f"2026-06-{i + 1:02d}T12:00:00")
    for i in range(10):
        _advise(tmp_path, "manual", f"2026-07-{i + 1:02d}T12:00:00")
    s = summarize(tmp_path)
    assert s["clean_decision_rate"] == round(20 / 30, 3)
    assert s["clean_decision_rate_recent"] == 0.0
    assert s["recent_window"] == 10


def test_recent_window_is_none_with_too_few_events(tmp_path):
    _advise(tmp_path, "full", "2026-07-01T12:00:00")
    s = summarize(tmp_path)
    assert s["clean_decision_rate_recent"] is None


def test_regression_flag_fires_when_recent_is_materially_worse(tmp_path):
    for i in range(20):
        _advise(tmp_path, "full", f"2026-06-{i + 1:02d}T12:00:00")
    for i in range(10):
        _advise(tmp_path, "manual", f"2026-07-{i + 1:02d}T12:00:00")
    assert summarize(tmp_path)["clean_decision_regression"] is True


def test_no_regression_flag_when_steady(tmp_path):
    for i in range(28):
        _advise(tmp_path, "full", f"2026-06-{i + 1:02d}T12:00:00")
    assert summarize(tmp_path)["clean_decision_regression"] is False


def test_regression_baseline_is_trailing_never_lifetime(tmp_path):
    """Audit 2026-08-07, F-B9 — CONTRACT CHANGE, called out deliberately.

    The first flag compared the recent window against the lifetime rate
    INCLUDING that window, so a sustained bad regime dragged its own yardstick
    down and the flag self-extinguished (read True 7/29, False 8/07 while the
    regime worsened). New contract: baseline = the up-to-40 tagged events
    immediately BEFORE the window. Here: 40 clean then a 0.5 regime arrives —
    baseline (last 40 before the window: 35 full / 40 = 0.875) vs recent 0.5
    fires regardless of how much older history exists.
    """
    for i in range(40):
        _advise(tmp_path, "full", f"2026-05-{i // 24 + 1:02d}T{i % 24:02d}:00:00")
    # 20 alternating manual/full = a sustained 0.5 regime arriving
    for i in range(20):
        _advise(tmp_path, "full" if i % 2 else "manual",
                f"2026-07-{i // 24 + 1:02d}T{i % 24:02d}:00:00")
    assert summarize(tmp_path)["clean_decision_regression"] is True


def test_ancient_clean_history_cannot_mask_todays_level(tmp_path):
    """A 0.5 regime that has PERSISTED past the baseline window is the new
    steady state, not a fresh regression — the flag stays False and the level
    reads via clean_decision_rate_recent. This is the deliberate trade: the
    flag detects change, the windowed rate carries the level."""
    for i in range(30):
        _advise(tmp_path, "full", f"2026-04-{i // 24 + 1:02d}T{i % 24:02d}:00:00")
    for i in range(60):
        _advise(tmp_path, "full" if i % 2 else "manual",
                f"2026-06-{i // 24 + 1:02d}T{i % 24:02d}:00:00")
    s = summarize(tmp_path)
    assert s["clean_decision_regression"] is False
    assert s["clean_decision_rate_recent"] == 0.5


def test_regression_needs_a_baseline_twice_the_window(tmp_path):
    """15 baseline events (< 2x window) must not fire on noise."""
    for i in range(15):
        _advise(tmp_path, "full", f"2026-06-{i + 1:02d}T12:00:00")
    for i in range(10):
        _advise(tmp_path, "manual", f"2026-07-{i + 1:02d}T12:00:00")
    assert summarize(tmp_path)["clean_decision_regression"] is False


def test_untagged_count_is_reported_not_hidden(tmp_path):
    """Untagged events leave the denominator, so their count must be visible.

    New writes can no longer be untagged, but the real log carries 57 historical
    untagged advise events, so the gap must stay reportable. Written directly to
    the file, since log_event now refuses to create one.
    """
    import json
    _advise(tmp_path, "full", "2026-07-01T12:00:00")
    with open(tmp_path / usagelog.LOG_FILE, "a") as fh:
        fh.write(json.dumps({"ts": "2026-07-02T12:00:00", "user": "owner",
                             "workflow": "advise", "intent": "legacy"}) + "\n")
    s = summarize(tmp_path)
    assert s["advise_untagged"] == 1
    assert s["clean_decision_rate"] == 1.0
    assert s["clean_decision_rate_if_untagged_counted"] == 0.5


# --- F-A17: discover is measurable ------------------------------------------

def test_discover_is_a_real_workflow_bucket(tmp_path):
    log_event(tmp_path, user="owner", workflow="discover", intent="daily-scan",
              handled="full", ts="2026-07-29T12:00:00")
    assert summarize(tmp_path)["by_workflow"] == {"discover": 1}


def test_unknown_workflow_still_falls_back_to_other(tmp_path):
    log_event(tmp_path, user="owner", workflow="nonsense", intent="t",
              handled="full", ts="2026-07-29T12:00:00")
    assert summarize(tmp_path)["by_workflow"] == {"other": 1}


# --- handled is no longer silently optional ---------------------------------

def test_invalid_handled_value_raises_rather_than_coercing(tmp_path):
    """It used to coerce silently, which explains 81 untagged events."""
    with pytest.raises(ValueError, match="handled"):
        log_event(tmp_path, user="owner", workflow="advise", intent="t",
                  handled="mostly", ts="2026-07-29T12:00:00")


def test_omitting_handled_on_advise_raises(tmp_path):
    with pytest.raises(ValueError, match="handled"):
        log_event(tmp_path, user="owner", workflow="advise", intent="t",
                  ts="2026-07-29T12:00:00")


def test_omitting_handled_is_allowed_on_non_advise(tmp_path):
    """Only advise events feed the north star; don't force a meaningless tag."""
    log_event(tmp_path, user="owner", workflow="learn", intent="t",
              ts="2026-07-29T12:00:00")
    assert summarize(tmp_path)["total"] == 1
