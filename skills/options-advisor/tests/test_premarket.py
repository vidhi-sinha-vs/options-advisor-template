"""Pre-market job (audit 2026-11-24, F-C10; plan Phase 5, decision 5).

Doctrine under test: the system had no clock. Written levels and loss lines
fired unseen until she opened a session — one trigger sat for 13 sessions —
and her first question of the day waited 17-19 minutes on a scan. This job
runs the scan and renders the readout before she sits down, and raises a
desktop notification only for something NEW. It is deterministic code with no
model in it: it advises nobody, decides nothing and writes only under
store/dashboard (plus the scan's own stamp). A failed or incomplete scan must
say so loudly, never leave yesterday's file looking current.
All fixtures synthetic.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import ledger
import premarket

TODAY = "2026-11-24"          # a Tuesday


def scan(**over):
    r = {"as_of": TODAY, "requested": 3, "fetched": 3, "degraded": False,
         "lens_status": {"up": 13, "total": 13, "unavailable": []},
         "loss_triggers": {"available": True, "multiple": 1.5, "fired": [], "quote_fired": [],
                           "watch": [], "unevaluable": []},
         "price_levels": {"available": True, "fired": [], "watch": [], "manual": [], "unevaluable": []},
         "dated_plans": {"available": True, "overdue": [], "due_today": [], "upcoming": [], "manual": []}}
    r.update(over)
    return r


def leg(sym="NVDA", strike=250.0):
    return {"symbol": sym, "broker": "fidelity", "type": "call", "strike": strike,
            "expiration": "2026-12-19", "ratio": 1.6, "fired": True}


def level(sym, first):
    return {"symbol": sym, "level": 100.0, "dir": "below", "set": "2026-11-01", "note": "",
            "first_fired": first, "fired_count": 1, "last_close": 99.0, "last_close_date": TODAY}


def run(tmp_path, result, sent, **kw):
    return premarket.run(str(tmp_path / "store"), str(tmp_path / "memory"), today=TODAY,
                         scan_fn=(result if callable(result) else (lambda: result)),
                         notify=sent.append, **kw)


def test_writes_the_readout_and_reports_new_items(tmp_path):
    sent = []
    r = scan(loss_triggers=dict(scan()["loss_triggers"], fired=[leg()]),
             price_levels=dict(scan()["price_levels"], fired=[level("FN", TODAY), level("GLD", "2026-10-30")]),
             dated_plans=dict(scan()["dated_plans"], due_today=[
                 {"slug": "s", "due": TODAY, "action": "re-read the sizing note", "source": "x"}]))
    out = run(tmp_path, r, sent)
    dash = tmp_path / "store" / "dashboard"
    morning = (dash / "morning.md").read_text()
    assert "Needs a decision today" in morning and TODAY in morning.splitlines()[0]
    assert (dash / "morning-full.md").exists()
    kinds = sorted(a["kind"] for a in out["alerts"])
    assert kinds == ["level", "loss_line", "plan_due"]          # the level that fired weeks ago is not news
    assert out["code"] == 0
    assert len(sent) == 1
    assert "1 loss line" in sent[0] and "1 written level" in sent[0] and "1 plan due" in sent[0]


def test_the_same_items_do_not_notify_twice(tmp_path):
    sent = []
    r = scan(loss_triggers=dict(scan()["loss_triggers"], fired=[leg()]))
    run(tmp_path, r, sent)
    run(tmp_path, r, sent)
    assert len(sent) == 1
    r2 = scan(loss_triggers=dict(scan()["loss_triggers"], fired=[leg(), leg("AMD", 400.0)]))
    out = run(tmp_path, r2, sent)
    assert len(sent) == 2 and "1 loss line" in sent[1]          # only the new one
    assert len(out["alerts"]) == 2 and len(out["new_alerts"]) == 1


def test_a_quiet_morning_is_silent(tmp_path):
    sent = []
    out = run(tmp_path, scan(), sent)
    assert sent == [] and out["alerts"] == [] and out["code"] == 0
    assert (tmp_path / "store" / "dashboard" / "morning.md").exists()


def test_an_incomplete_scan_says_so_and_fails(tmp_path):
    sent = []
    out = run(tmp_path, scan(degraded=True, degraded_reason="only 1 of 3 names fetched", fetched=1), sent)
    morning = (tmp_path / "store" / "dashboard" / "morning.md").read_text()
    assert out["code"] == 1
    assert "incomplete" in morning.lower()
    assert len(sent) == 1 and "incomplete" in sent[0].lower()


def test_a_crashed_scan_replaces_the_file_with_the_failure(tmp_path):
    dash = tmp_path / "store" / "dashboard"
    dash.mkdir(parents=True)
    (dash / "morning.md").write_text("# yesterday's readout\n")
    sent = []

    def boom():
        raise RuntimeError("no POLYGON_API_KEY")
    out = run(tmp_path, boom, sent)
    morning = (dash / "morning.md").read_text()
    assert out["code"] == 1
    assert "yesterday" not in morning
    assert "did not run" in morning and "RuntimeError" in morning
    assert len(sent) == 1 and "did not run" in sent[0]


def test_weekends_do_nothing(tmp_path):
    sent = []
    called = []
    out = premarket.run(str(tmp_path / "store"), str(tmp_path / "memory"), today="2026-11-28",
                        scan_fn=lambda: called.append(1) or scan(), notify=sent.append)
    assert out["code"] == 0 and out["skipped"] == "weekend"
    assert called == [] and sent == []
    assert not (tmp_path / "store" / "dashboard").exists()


def test_writes_only_under_the_dashboard_folder(tmp_path):
    """…and, since the job also scores what came due, exactly one file more:
    the scorer's own `store/ledger/outcomes.jsonl`. Nothing else, anywhere."""
    (tmp_path / "usage").mkdir()
    _proposal(tmp_path)                                   # a frozen forecast whose expiry has passed
    before = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    run(tmp_path, scan(loss_triggers=dict(scan()["loss_triggers"], fired=[leg()])), [],
        close_on=lambda symbol, day: 105.0)
    after = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    written = sorted(k for k in after if after[k] != before.get(k))
    assert all(w.startswith("store/dashboard/") or w == "store/ledger/outcomes.jsonl"
               for w in written), written
    assert "store/ledger/outcomes.jsonl" in written
    assert set(before) <= set(after)                      # and nothing was removed

    quiet = tmp_path / "quiet"                            # nothing due: the ledger is not touched at all
    run(quiet, scan(), [])
    written = sorted(str(p.relative_to(quiet)) for p in quiet.rglob("*") if p.is_file())
    assert all(w.startswith("store/dashboard/") for w in written), written


# ---- pass 3 (review 2026-11-24): nothing called the scorer, so the scoreboard
# ---- never filled. The job that already runs every morning now does.

def _proposal(tmp_path, expiry="2026-11-20", made="2026-11-10T15:00:00Z"):
    return ledger.record_proposal(
        str(tmp_path / "store"), kind="proposal", symbol="NVDA", structure="covered_call",
        rows=[{"label": f"NVDA {expiry} 110C", "type": "call", "side": "short", "strike": 110.0,
               "expiry": expiry, "credit_est": 2.0, "credit_basis": "delayed"}],
        default_label=f"NVDA {expiry} 110C", made_at=made)


def test_the_job_scores_what_came_due_and_reports_the_count(tmp_path):
    _proposal(tmp_path)
    asked = []

    def close_on(symbol, day):
        asked.append((symbol, day))
        return 105.0
    out = run(tmp_path, scan(), [], close_on=close_on)
    assert out["code"] == 0 and out["scored"] == 1 and out["score_error"] is None
    assert asked == [("NVDA", "2026-11-20")]
    (o,) = ledger.read_outcomes(str(tmp_path / "store"))
    assert (o["S_T"], o["itm"], o["scored_on"]) == (105.0, False, TODAY)
    again = run(tmp_path, scan(), [], close_on=close_on)
    assert again["scored"] == 0 and len(ledger.read_outcomes(str(tmp_path / "store"))) == 1


def test_a_scorer_failure_is_one_line_in_the_result_and_never_fails_the_job(tmp_path):
    _proposal(tmp_path)

    def boom(symbol, day):
        raise RuntimeError("feed\ndown")
    out = run(tmp_path, scan(), [], close_on=boom)
    assert out["code"] == 0 and out["scored"] == 0
    assert "RuntimeError" in out["score_error"] and "\n" not in out["score_error"]
    assert (tmp_path / "store" / "dashboard" / "morning.md").exists()
    assert ledger.read_outcomes(str(tmp_path / "store")) == []


def test_scoring_does_not_wait_on_the_scan(tmp_path):
    _proposal(tmp_path)

    def boom():
        raise RuntimeError("no POLYGON_API_KEY")
    out = run(tmp_path, boom, [], close_on=lambda symbol, day: 105.0)
    assert out["code"] == 1 and out["scored"] == 1          # the scan failed; the outcome is still on file


def test_a_close_that_is_not_known_yet_stays_pending_and_says_how_many(tmp_path):
    _proposal(tmp_path)

    def close_on(symbol, day):
        return None
    close_on.errors = ["NVDA 2026-11-20: RuntimeError: feed down"]
    out = run(tmp_path, scan(), [], close_on=close_on)
    assert out["scored"] == 0 and out["code"] == 0
    assert "feed down" in out["score_error"] and "1 close" in out["score_error"]


def _bar(day, close):
    stamp = datetime.fromisoformat(day + "T05:00:00+00:00")      # the session's start, as the feed stamps it
    return {"t": int(stamp.timestamp() * 1000), "c": close}


class _Bars:
    def __init__(self, bars=(), fail=False):
        self.bars, self.fail, self.calls = list(bars), fail, []

    def daily_bars(self, ticker, start, end):
        self.calls.append((ticker, start, end))
        if self.fail:
            raise RuntimeError("feed down")
        return [b for b in self.bars if start <= premarket._bar_day(b) <= end]


def test_the_default_close_is_a_completed_daily_bar_never_todays_forming_one():
    client = _Bars([_bar("2026-11-20", 105.0), _bar(TODAY, 111.0)])
    before_open = datetime(2026, 11, 24, 13, 0, tzinfo=timezone.utc)         # 8am in New York
    close_on = premarket.default_close_on(today=TODAY, now=before_open, client=client)
    assert close_on("nvda", "2026-11-20") == 105.0
    assert client.calls == [("NVDA", "2026-11-20", "2026-11-20")]
    assert close_on("NVDA", TODAY) is None                  # today's bar is still forming
    assert close_on("NVDA", "2026-11-25") is None           # a day not reached yet
    assert len(client.calls) == 1                           # neither was even asked for
    assert close_on("NVDA", "2026-11-26") is None
    after_close = datetime(2026, 11, 24, 21, 30, tzinfo=timezone.utc)        # 4:30pm in New York
    assert premarket.default_close_on(today=TODAY, now=after_close, client=client)("NVDA", TODAY) == 111.0


def test_the_default_close_is_none_on_a_day_with_no_bar_or_a_dead_feed():
    close_on = premarket.default_close_on(today=TODAY, client=_Bars([_bar("2026-11-19", 99.0)]))
    assert close_on("NVDA", "2026-11-20") is None           # a holiday: no bar, nothing guessed from a neighbour
    dead = premarket.default_close_on(today=TODAY, client=_Bars(fail=True))
    assert dead("NVDA", "2026-11-20") is None               # stays pending; retried on the next run
    assert len(dead.errors) == 1 and "feed down" in dead.errors[0]


def test_a_notifier_that_fails_does_not_fail_the_job(tmp_path):
    def bad(_msg):
        raise OSError("no notification centre")
    out = premarket.run(str(tmp_path / "store"), str(tmp_path / "memory"), today=TODAY,
                        scan_fn=lambda: scan(loss_triggers=dict(scan()["loss_triggers"], fired=[leg()])),
                        notify=bad)
    assert out["code"] == 0 and out["notified"] is False


def test_the_module_calls_no_model_and_no_trade_path():
    src = Path(premarket.__file__).read_text()
    for banned in ("anthropic", "claude -p", "subprocess.run([\"claude", "place_order", "submit_order"):
        assert banned not in src


def test_a_quiet_trial_run_does_not_use_up_tomorrows_notification(tmp_path):
    # `--no-notify` is the documented way to try the job by hand. It showed
    # nothing, so it must not mark the items as already shown.
    sent = []
    r = scan(loss_triggers=dict(scan()["loss_triggers"], fired=[leg()]))
    out = run(tmp_path, r, sent, quiet=True)
    assert sent == [] and out["notified"] is False and len(out["new_alerts"]) == 1
    assert not (tmp_path / "store" / "dashboard" / ".alerts-seen.json").exists()
    assert (tmp_path / "store" / "dashboard" / "morning.md").exists()
    run(tmp_path, r, sent)
    assert len(sent) == 1
