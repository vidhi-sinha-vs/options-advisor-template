"""Tests for usage telemetry (scripts/usagelog.py).

Pattern-level, append-only event log used to improve the advisor — never stores
raw financial numbers (that's a convention, enforced in reference/USAGE-TRACKING.md).
"""
import pytest
from pathlib import Path

from usagelog import log_event, read_events, summarize, wrap_is_stale


def test_log_event_appends_and_reads_back(tmp_path):
    log_event(tmp_path, user="owner-name-xy", workflow="advise",
              intent="covered-call", symbols=["msft"], scripts_used=["filter", "regime"],
              outcome="recommended", friction="", ts="2026-06-19T10:00:00+00:00", handled="full")
    events = read_events(tmp_path)
    assert len(events) == 1
    e = events[0]
    assert e["user"] == "owner-name-xy"
    assert e["workflow"] == "advise"
    assert e["symbols"] == ["MSFT"]              # normalized upper-case
    assert e["outcome"] == "recommended"


def test_appends_multiple_in_order(tmp_path):
    log_event(tmp_path, user="owner", workflow="ingest", intent="screenshot", ts="2026-06-19T09:00:00+00:00")
    log_event(tmp_path, user="owner", workflow="advise", intent="roll", ts="2026-06-19T11:00:00+00:00", handled="full")
    events = read_events(tmp_path, user="owner")
    assert [e["intent"] for e in events] == ["screenshot", "roll"]


def test_unknown_workflow_falls_back_to_other(tmp_path):
    e = log_event(tmp_path, user="x", workflow="bogus", intent="?", ts="2026-06-19T00:00:00+00:00")
    assert e["workflow"] == "other"


def test_all_events_land_in_one_file(tmp_path):
    # Same human under different raw identities must not fragment into parallel
    # files — everything goes to a single events.jsonl (the `user` is a field).
    log_event(tmp_path, user="Owner", workflow="learn", intent="a", ts="2026-06-19T00:00:00+00:00")
    log_event(tmp_path, user="owner", workflow="learn", intent="b", ts="2026-06-19T00:01:00+00:00")
    log_event(tmp_path, user="cowork", workflow="learn", intent="c", ts="2026-06-19T00:02:00+00:00")
    jsonl = list(tmp_path.glob("*.jsonl"))
    assert jsonl == [tmp_path / "events.jsonl"]
    assert len(read_events(tmp_path)) == 3


def test_user_field_is_slugged_and_case_folded(tmp_path):
    e = log_event(tmp_path, user="Some Person <v@e.com>", workflow="learn", intent="pref", ts="2026-06-19T00:00:00+00:00")
    assert e["user"] == "some-person-v-e.com"


def test_owner_aliases_fold_to_one_canonical_user(tmp_path):
    # The single owner's raw session identities (case variants, "cowork" fallback,
    # email slug) all collapse to one bucket so by-user counts stay unified.
    for raw in ("Owner", "owner", "cowork", "owner.name-example.com"):
        log_event(tmp_path, user=raw, workflow="advise", intent="x", ts="2026-06-19T00:00:00+00:00", handled="full")
    s = summarize(tmp_path)
    assert s["by_user"] == {"owner": 4}


def test_read_events_filters_by_user_field(tmp_path):
    # Owner aliases fold together; a genuinely different identity stays separate.
    log_event(tmp_path, user="Owner", workflow="advise", intent="x", handled="full", ts="2026-06-19T00:00:00+00:00")
    log_event(tmp_path, user="cowork", workflow="advise", intent="y", handled="full", ts="2026-06-19T00:01:00+00:00")
    log_event(tmp_path, user="guest", workflow="advise", intent="z", handled="full", ts="2026-06-19T00:02:00+00:00")
    assert [e["intent"] for e in read_events(tmp_path, user="owner")] == ["x", "y"]
    assert [e["intent"] for e in read_events(tmp_path, user="guest")] == ["z"]


def test_summarize_aggregates_patterns_and_friction(tmp_path):
    log_event(tmp_path, user="owner", workflow="advise", intent="covered-call", symbols=["MSFT"], handled="full", ts="2026-06-19T10:00:00+00:00")
    log_event(tmp_path, user="owner", workflow="advise", intent="covered-call", symbols=["MSFT", "NVDA"], handled="full", ts="2026-06-19T10:05:00+00:00")
    log_event(tmp_path, user="owner", workflow="advise", intent="assignment",
              friction="wanted tax-lot guidance; system has none", handled="partial", ts="2026-06-19T10:10:00+00:00")
    s = summarize(tmp_path)
    assert s["total"] == 3
    assert s["by_workflow"]["advise"] == 3
    assert s["by_intent"]["covered-call"] == 2
    assert s["top_symbols"]["MSFT"] == 2
    assert len(s["frictions"]) == 1
    assert "tax-lot" in s["frictions"][0]["friction"]


def test_read_events_empty_when_no_dir(tmp_path):
    assert read_events(tmp_path / "nope") == []


def test_handled_field_stored_and_validated(tmp_path):
    e = log_event(tmp_path, user="owner", workflow="advise", intent="csp-entry",
                  handled="full", ts="2026-07-03T10:00:00+00:00")
    assert e["handled"] == "full"
    # CONTRACT CHANGE 2026-07-29 (audit F-A7): this used to assert that an
    # unknown value coerced silently to "" — i.e. the test encoded the defect.
    # Silent coercion plus an optional kwarg is the whole explanation for 81
    # untagged events, each a call that violated a documented MUST and returned
    # success. Invalid values now raise.
    with pytest.raises(ValueError, match="handled"):
        log_event(tmp_path, user="owner", workflow="advise", intent="roll",
                  handled="bogus", ts="2026-07-03T11:00:00+00:00")


def test_clean_decision_rate_over_tagged_advise_events(tmp_path):
    log_event(tmp_path, user="v", workflow="advise", intent="a", handled="full", ts="2026-07-03T10:00:00+00:00")
    log_event(tmp_path, user="v", workflow="advise", intent="b", handled="full", ts="2026-07-03T11:00:00+00:00")
    log_event(tmp_path, user="v", workflow="advise", intent="c", handled="manual", ts="2026-07-03T12:00:00+00:00")
    log_event(tmp_path, user="v", workflow="learn", intent="d", handled="full", ts="2026-07-03T13:00:00+00:00")
    _write_legacy_untagged(tmp_path, "e", "2026-07-03T14:00:00+00:00")  # legacy, pre-field
    s = summarize(tmp_path)
    assert s["by_handled"] == {"full": 3, "manual": 1}
    assert s["clean_decision_rate"] == round(2 / 3, 3)   # advise-only, untagged excluded


def test_clean_decision_rate_none_when_untagged(tmp_path):
    _write_legacy_untagged(tmp_path, "a", "2026-07-03T10:00:00+00:00")
    assert summarize(tmp_path)["clean_decision_rate"] is None


def _write_legacy_untagged(usage_dir, intent, ts):
    """Append an untagged advise event the way history has them.

    log_event refuses to create one now (audit F-A7), but the real log carries 57
    from before the field existed, so summarize must keep handling them.
    """
    import json
    import usagelog
    p = Path(usage_dir) / usagelog.LOG_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as fh:
        fh.write(json.dumps({"ts": ts, "user": "v", "workflow": "advise",
                             "intent": intent, "symbols": [], "scripts_used": [],
                             "outcome": "", "friction": "", "notes": ""}) + "\n")


def test_wrap_is_stale_when_no_wrap_ever(tmp_path):
    # QF-029: absence of a wrap event is a miss, not a pass.
    res = wrap_is_stale(tmp_path, today="2026-08-27")
    assert res["stale"] is True and res["last_wrap"] is None


def test_wrap_is_stale_after_seven_days(tmp_path):
    log_event(tmp_path, user="v", workflow="advise",
                       intent="weekly premium wrap", symbols=[], scripts_used=[],
                       outcome="ok", friction=None, handled="full",
                       ts="2026-08-12T10:00:00+00:00")
    res = wrap_is_stale(tmp_path, today="2026-08-27")
    assert res["stale"] is True and res["last_wrap"] == "2026-08-12"
    assert res["days_since"] == 15


def test_wrap_fresh_within_window(tmp_path):
    log_event(tmp_path, user="v", workflow="advise",
                       intent="on-demand premium wrap (today + week)", symbols=[],
                       scripts_used=[], outcome="ok", friction=None,
                       handled="full", ts="2026-08-26T10:00:00+00:00")
    res = wrap_is_stale(tmp_path, today="2026-08-27")
    assert res["stale"] is False and res["days_since"] == 1
