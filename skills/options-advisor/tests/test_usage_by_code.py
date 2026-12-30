"""Usage events written by the engine, not by the model (audit 2026-11-24).

Doctrine under test: the model used to append a usage event at the end of
almost every interaction (84% of turns, in front of the answer). Which
workflow ran is a fact the engine already knows, so the engine's entry points
write that line themselves and the model is left with one job: a `friction`
event when something failed.

What must hold:
  - a code-written event is marked `source="code"` and carries fixed
    vocabulary only — no free text, so no private figure can ride in on it;
  - writing one never raises into a scan, an ingest or a readout;
  - the suite and an eval workspace never write to the real tracked log: with
    no path given the helper is off under pytest and inside an eval workspace;
  - one engine call writes at most one event, however many entry points it
    passes through on the way;
  - `summarize` counts an INTERACTION once whether the engine, the model or
    both wrote about it.
All fixtures synthetic.
"""
import inspect
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import evalrun
import ingest
import premarket
import screener
import usagelog
from usagelog import engine_entry, engine_event, log_event, read_events, summarize

SCRIPTS = Path(usagelog.__file__).resolve().parent
TODAY = "2026-11-24"          # a Tuesday


@pytest.fixture(autouse=True)
def _fresh_process_state(monkeypatch):
    """Each test is its own "process": no remembered events, no path override."""
    usagelog._reset_engine_state()
    monkeypatch.delenv(usagelog.USAGE_DIR_ENV, raising=False)
    yield
    usagelog._reset_engine_state()


def _lines(usage_dir):
    p = Path(usage_dir) / usagelog.LOG_FILE
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _git(cwd, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="Synthetic Person", GIT_AUTHOR_EMAIL="s@example.invalid",
               GIT_COMMITTER_NAME="Synthetic Person", GIT_COMMITTER_EMAIL="s@example.invalid")
    return subprocess.run(["git", *args], cwd=str(cwd), env=env, capture_output=True, text=True, check=True)


def _repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "usage").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Synthetic Person")
    (repo / "f.txt").write_text("1\n")
    _git(repo, "add", "f.txt")
    _git(repo, "commit", "-q", "-m", "one")
    return repo


# --- the helper ---------------------------------------------------------------

def test_engine_event_is_marked_as_written_by_code(tmp_path):
    rec = engine_event("discover", "scan", usage_dir=tmp_path, script="screener",
                       ts="2026-11-24T14:00:00+00:00")
    assert rec["source"] == "code"
    [stored] = _lines(tmp_path)
    assert stored == rec
    assert (stored["workflow"], stored["intent"], stored["outcome"]) == ("discover", "scan", "ok")
    assert stored["scripts_used"] == ["screener"]
    assert stored["friction"] == "" and stored["notes"] == "" and stored["handled"] == ""


def test_a_model_event_carries_no_code_marker(tmp_path):
    rec = log_event(tmp_path, user="owner", workflow="learn", intent="pref",
                    ts="2026-11-24T14:00:00+00:00")
    assert rec.get("source") != "code"


def test_an_advise_event_from_code_needs_no_handled_tag(tmp_path):
    """`handled` is the model's judgment of how the ask was served; code has none."""
    assert engine_event("advise", "find-trades", usage_dir=tmp_path) is not None
    assert _lines(tmp_path)[0]["handled"] == ""


@pytest.mark.parametrize("field,value", [
    ("intent", "what she asked about this morning"),
    ("intent", "Find Trades"),
    ("outcome", "stored and pushed"),
    ("outcome", "ValueError: the feed returned no rows"),
])
def test_free_text_is_refused_not_written(tmp_path, field, value):
    """Fixed vocabulary only: an exception message or a sentence never lands."""
    kw = {"intent": "scan", "outcome": "ok"}
    kw[field] = value
    assert engine_event("discover", kw["intent"], outcome=kw["outcome"], usage_dir=tmp_path) is None
    assert _lines(tmp_path) == []


def test_symbols_are_tickers_only_and_upper_cased(tmp_path):
    rec = engine_event("advise", "find-trades", usage_dir=tmp_path,
                       symbols=["nvda", "BRK.B", "not a ticker", 42, "TOOLONGNAME"])
    assert rec["symbols"] == ["NVDA", "BRK.B"]


def test_a_logging_failure_never_reaches_the_caller(tmp_path):
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("x")
    assert engine_event("discover", "scan", usage_dir=blocker / "usage") is None      # cannot mkdir
    assert engine_event("discover", "scan", usage_dir=tmp_path, symbols=object()) is None
    assert engine_event(None, None, usage_dir=tmp_path) is None


def test_unknown_workflow_is_filed_under_other(tmp_path):
    assert engine_event("bogus", "scan", usage_dir=tmp_path)["workflow"] == "other"


# --- where it writes ------------------------------------------------------------

def test_off_under_pytest_when_no_path_is_given(tmp_path, monkeypatch):
    (tmp_path / "usage").mkdir()
    monkeypatch.chdir(tmp_path)
    assert engine_event("discover", "scan") is None
    assert engine_event("discover", "scan", store_dir=tmp_path / "store") is None
    assert _lines(tmp_path / "usage") == []


def test_the_suite_cannot_reach_the_real_tracked_log():
    """Run from the repo root with nothing given: the real file must not move."""
    real = SCRIPTS.parents[2] / "usage" / usagelog.LOG_FILE
    before = real.read_bytes() if real.exists() else None
    assert engine_event("discover", "scan") is None
    assert engine_event("discover", "scan", store_dir=SCRIPTS.parents[2] / "store") is None
    assert (real.read_bytes() if real.exists() else None) == before


def test_env_path_override_is_an_explicit_path(tmp_path, monkeypatch):
    monkeypatch.setenv(usagelog.USAGE_DIR_ENV, str(tmp_path / "elsewhere"))
    assert engine_event("discover", "scan") is not None
    assert len(_lines(tmp_path / "elsewhere")) == 1


def test_env_off_switch_disables_the_default_but_not_an_explicit_path(tmp_path, monkeypatch):
    monkeypatch.setattr(usagelog, "_in_test", lambda: False)
    monkeypatch.setenv(usagelog.USAGE_DIR_ENV, "off")
    (tmp_path / "usage").mkdir()
    assert engine_event("discover", "scan", store_dir=tmp_path / "store") is None
    assert engine_event("discover", "readout", usage_dir=tmp_path / "usage") is not None


def test_default_is_the_usage_folder_beside_the_store(tmp_path, monkeypatch):
    """Outside a test run the event lands next to the data the call worked on,
    so a copy of the repo (an eval workspace) can never write to the original."""
    monkeypatch.setattr(usagelog, "_in_test", lambda: False)
    (tmp_path / "usage").mkdir()
    assert engine_event("discover", "scan", store_dir=tmp_path / "store") is not None
    assert len(_lines(tmp_path / "usage")) == 1


def test_default_never_creates_a_usage_folder(tmp_path, monkeypatch):
    """A scratch store somewhere else has no usage log; do not start one."""
    monkeypatch.setattr(usagelog, "_in_test", lambda: False)
    assert engine_event("discover", "scan", store_dir=tmp_path / "store") is None
    assert not (tmp_path / "usage").exists()


def test_off_inside_an_eval_workspace_unless_a_path_is_given(tmp_path, monkeypatch):
    monkeypatch.setattr(usagelog, "_in_test", lambda: False)
    (tmp_path / "usage").mkdir()
    (tmp_path / usagelog.EVAL_MARKER).write_text("{}\n")
    assert engine_event("discover", "scan", store_dir=tmp_path / "store") is None
    assert _lines(tmp_path / "usage") == []
    monkeypatch.setenv(usagelog.USAGE_DIR_ENV, str(tmp_path / "usage"))
    assert engine_event("discover", "scan", store_dir=tmp_path / "store") is not None
    assert len(_lines(tmp_path / "usage")) == 1


def _child(cwd, env_extra=None, drop=("PYTEST_CURRENT_TEST",)):
    env = {k: v for k, v in os.environ.items() if k not in drop and k != usagelog.USAGE_DIR_ENV}
    env["PYTHONPATH"] = str(SCRIPTS)
    env.update(env_extra or {})
    code = ("import usagelog; "
            "print(bool(usagelog.engine_event('discover', 'scan', store_dir='store', user='synthetic')))")
    return subprocess.run([sys.executable, "-c", code], cwd=str(cwd), env=env,
                          capture_output=True, text=True, timeout=60)


def test_a_real_process_writes_beside_its_own_store(tmp_path):
    (tmp_path / "usage").mkdir()
    p = _child(tmp_path)
    assert p.stdout.strip() == "True", p.stderr
    assert [e["source"] for e in _lines(tmp_path / "usage")] == ["code"]


def test_a_child_of_the_test_run_stays_off(tmp_path):
    (tmp_path / "usage").mkdir()
    p = _child(tmp_path, env_extra={"PYTEST_CURRENT_TEST": "x::y (call)"}, drop=())
    assert p.stdout.strip() == "False", p.stderr
    assert _lines(tmp_path / "usage") == []


def test_eval_runs_point_engine_events_at_their_own_workspace(tmp_path):
    """evalrun gives each case's child the workspace's own usage folder, so an
    engine event there is graded with the workspace and never reaches the repo."""
    cli = evalrun.ClaudeCLI.__new__(evalrun.ClaudeCLI)
    cli.repo, cli.live_data = tmp_path, False
    ws = tmp_path / "case-0"
    assert cli._env(ws)[usagelog.USAGE_DIR_ENV] == str(ws / "usage")
    assert usagelog.USAGE_DIR_ENV not in cli._env()          # the judge runs no engine code


# --- who, and which turn ------------------------------------------------------------

def test_user_defaults_to_the_git_identity_of_the_repo(tmp_path):
    repo = _repo(tmp_path)
    assert engine_event("discover", "scan", usage_dir=repo / "usage")["user"] == "synthetic-person"
    assert engine_event("discover", "readout", usage_dir=repo / "usage", user="Scheduled Task")["user"] == "scheduled-task"


def test_events_carry_the_checkpoint_they_were_written_after(tmp_path):
    """The Stop hook commits the log after every interaction, so the commit an
    event was written on top of is the same for one interaction's events and
    different for the next one's. Both writers stamp it."""
    repo = _repo(tmp_path)
    a = engine_event("discover", "scan", usage_dir=repo / "usage")
    m = log_event(repo / "usage", user="v", workflow="learn", intent="pref")
    assert a["turn"] and a["turn"] == m["turn"]
    _git(repo, "add", "usage/events.jsonl")
    _git(repo, "commit", "-q", "-m", "checkpoint")
    b = engine_event("discover", "readout", usage_dir=repo / "usage")
    assert b["turn"] and b["turn"] != a["turn"]


def test_no_turn_stamp_outside_a_git_repo(tmp_path):
    assert "turn" not in engine_event("discover", "scan", usage_dir=tmp_path)
    assert "turn" not in log_event(tmp_path, user="v", workflow="learn", intent="pref")


# --- one event per engine call ----------------------------------------------------

def test_a_repeat_of_the_same_call_in_one_process_is_dropped(tmp_path):
    assert engine_event("discover", "scan", usage_dir=tmp_path) is not None
    assert engine_event("discover", "scan", usage_dir=tmp_path) is None
    assert engine_event("discover", "readout", usage_dir=tmp_path) is not None
    assert [e["intent"] for e in _lines(tmp_path)] == ["scan", "readout"]


def test_only_the_outermost_entry_point_writes(tmp_path):
    @engine_entry("discover", "scan")
    def inner(store_dir, usage_dir=None):
        return {"ok": True}

    @engine_entry("discover", "premarket")
    def outer(store_dir, usage_dir=None):
        inner(store_dir, usage_dir=usage_dir)
        inner(store_dir, usage_dir=usage_dir)
        return {"ok": True}

    outer("store", usage_dir=tmp_path)
    assert [(e["intent"], e["scripts_used"]) for e in _lines(tmp_path)] == [("premarket", [__name__])]
    inner("store", usage_dir=tmp_path)                    # called on its own, it does write
    assert [e["intent"] for e in _lines(tmp_path)] == ["premarket", "scan"]


def test_a_raising_entry_point_is_recorded_and_still_raises(tmp_path):
    @engine_entry("ingest", "apply")
    def boom(usage_dir=None):
        raise ValueError("the feed refused: a line of detail")

    with pytest.raises(ValueError, match="refused"):
        boom(usage_dir=tmp_path)
    [e] = _lines(tmp_path)
    assert e["outcome"] == "error"
    assert "detail" not in json.dumps(e)                  # the message never rides along

    @engine_entry("ingest", "plan")
    def fine(usage_dir=None):
        return 1

    assert fine(usage_dir=tmp_path) == 1                  # the nesting count was restored
    assert [x["intent"] for x in _lines(tmp_path)] == ["apply", "plan"]


def test_outcome_can_be_read_from_the_result_and_none_writes_nothing(tmp_path):
    @engine_entry("discover", "premarket", outcome=lambda out: None if out.get("skipped") else "degraded")
    def job(skipped, usage_dir=None):
        return {"skipped": skipped}

    job(True, usage_dir=tmp_path)
    assert _lines(tmp_path) == []
    job(False, usage_dir=tmp_path)
    assert [e["outcome"] for e in _lines(tmp_path)] == ["degraded"]


def test_entry_point_reads_store_dir_and_symbols_from_the_call(tmp_path, monkeypatch):
    monkeypatch.setattr(usagelog, "_in_test", lambda: False)
    (tmp_path / "usage").mkdir()

    @engine_entry("advise", "find-trades", symbols="symbols")
    def find(symbols, structure, *, store_dir="store"):
        return []

    find(["nvda"], "csp", store_dir=str(tmp_path / "store"))
    [e] = _lines(tmp_path / "usage")
    assert e["symbols"] == ["NVDA"] and e["workflow"] == "advise"


def test_the_wrapper_keeps_the_signature_and_never_breaks_the_call(tmp_path, monkeypatch):
    @engine_entry("discover", "scan")
    def scan(symbols, store_dir="store", today=None):
        """doc"""
        return symbols

    assert list(inspect.signature(scan).parameters) == ["symbols", "store_dir", "today"]
    assert scan.__doc__ == "doc"

    def explode(*a, **k):
        raise RuntimeError("logging is broken")
    monkeypatch.setattr(usagelog, "engine_event", explode)
    assert scan(["AAA"]) == ["AAA"]


# --- the engine's own entry points ---------------------------------------------------

def _scan_result(**over):
    r = {"as_of": TODAY, "requested": 3, "fetched": 3, "degraded": False,
         "lens_status": {"up": 13, "total": 13, "unavailable": []},
         "loss_triggers": {"available": True, "multiple": 1.5, "fired": [], "quote_fired": [],
                           "watch": [], "unevaluable": []},
         "price_levels": {"available": True, "fired": [], "watch": [], "manual": [], "unevaluable": []},
         "dated_plans": {"available": True, "overdue": [], "due_today": [], "upcoming": [], "manual": []}}
    r.update(over)
    return r


def _ctx(symbol):
    return {"symbol": symbol, "as_of": "2026-07-06", "spot": 100.0, "price_regime": "sideways",
            "iv_regime": "high", "chain_liquid": True, "atm_iv": 0.40, "realized_vol": 0.30,
            "realized_vol_12m": 0.30}


def _premarket(tmp_path, scan_fn, today=TODAY):
    return premarket.run(str(tmp_path / "store"), str(tmp_path / "memory"), today=today,
                         scan_fn=scan_fn, notify=lambda _m: None)


def test_run_scan_writes_one_discover_event(tmp_path, monkeypatch):
    monkeypatch.setenv(usagelog.USAGE_DIR_ENV, str(tmp_path / "usage"))
    screener.run_scan(["AAA"], store_dir=str(tmp_path / "store"), context_fn=_ctx,
                      today="2026-09-04", memory_dir=str(tmp_path / "mem"))
    [e] = _lines(tmp_path / "usage")
    assert (e["source"], e["workflow"], e["intent"]) == ("code", "discover", "scan")
    assert e["scripts_used"] == ["screener"] and e["symbols"] == []
    assert e["outcome"] in ("ok", "degraded")


def test_premarket_writes_no_usage_line_and_silences_the_scan_it_runs(tmp_path, monkeypatch):
    """The job promised her that nothing leaves `store/`, and it runs outside a
    session, where a changed tracked file would sit uncommitted. So it writes no
    usage line — and the scan it runs must not write one in its place."""
    monkeypatch.setenv(usagelog.USAGE_DIR_ENV, str(tmp_path / "usage"))

    def real_scan():
        screener.run_scan(["AAA"], store_dir=str(tmp_path / "store"), context_fn=_ctx,
                          today=TODAY, memory_dir=str(tmp_path / "memory"))
        return _scan_result()

    assert _premarket(tmp_path, real_scan)["code"] == 0
    usagelog._reset_engine_state()                        # the next morning is another process

    def broken():
        raise RuntimeError("feed down: a line of detail")

    assert _premarket(tmp_path, broken)["code"] == 1
    usagelog._reset_engine_state()
    _premarket(tmp_path, lambda: _scan_result(degraded=True, degraded_reason="too few"))
    outside = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*")
                     if p.is_file() and "store" not in p.relative_to(tmp_path).parts
                     and "memory" not in p.relative_to(tmp_path).parts)
    assert outside == []


def _position(**over):
    rec = {"record_type": "position", "broker": "tradestation", "symbol": "MSFT",
           "instrument": "equity", "quantity": 100, "as_of": "2026-06-18"}
    rec.update(over)
    return rec


def test_ingest_plan_and_apply_each_write_one_event(tmp_path, monkeypatch):
    monkeypatch.setenv(usagelog.USAGE_DIR_ENV, str(tmp_path / "usage"))
    bad = _position()
    del bad["symbol"]
    ingest.plan_ingest([_position(), bad])
    usagelog._reset_engine_state()
    ingest.apply_ingest([_position()], tmp_path / "store")      # plans inside; one event, not two
    usagelog._reset_engine_state()
    with pytest.raises(ValueError):
        ingest.apply_ingest([bad], tmp_path / "store")
    events = _lines(tmp_path / "usage")
    assert [(e["workflow"], e["intent"], e["outcome"]) for e in events] == [
        ("ingest", "plan", "invalid"), ("ingest", "apply", "ok"), ("ingest", "apply", "error")]
    # her book is in the records; none of it is in the log
    assert all(e["symbols"] == [] for e in events)
    assert "MSFT" not in json.dumps(events) and "quantity" not in json.dumps(events)


def test_scoreboard_command_line_writes_one_event_and_build_alone_does_not(tmp_path, monkeypatch):
    import scoreboard
    monkeypatch.setenv(usagelog.USAGE_DIR_ENV, str(tmp_path / "usage"))
    scoreboard.build(tmp_path / "store")                        # a library call is not an interaction
    assert _lines(tmp_path / "usage") == []
    p = subprocess.run([sys.executable, str(SCRIPTS / "scoreboard.py"), str(tmp_path / "store")],
                       env=dict(os.environ), capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr
    [e] = _lines(tmp_path / "usage")
    assert (e["source"], e["workflow"], e["intent"], e["scripts_used"]) == ("code", "other", "scoreboard", ["scoreboard"])


# --- counting interactions ------------------------------------------------------------

def _code(d, intent, ts, workflow="discover", user="owner", turn="", **kw):
    usagelog._reset_engine_state()
    rec = engine_event(workflow, intent, usage_dir=d, ts=ts, user=user, turn=turn, **kw)
    assert rec is not None
    return rec


def _model(d, intent, ts, workflow="advise", user="owner", turn="", **kw):
    kw.setdefault("handled", "full" if workflow == "advise" else "")
    return log_event(d, user=user, workflow=workflow, intent=intent, ts=ts, turn=turn, **kw)


def T(minute, hour=14):
    return "2026-11-24T{:02d}:{:02d}:00+00:00".format(hour + minute // 60, minute % 60)


def test_an_interaction_with_both_writers_counts_once(tmp_path):
    """The coexistence case: the engine wrote as it ran, then the model logged
    the same interaction the way the current skill still tells it to."""
    _code(tmp_path, "scan", T(0))
    _code(tmp_path, "find-trades", T(2), workflow="advise", symbols=["NVDA"])
    _model(tmp_path, "covered-call", T(4), symbols=["NVDA"])
    s = summarize(tmp_path)
    assert s["total"] == 1 and s["events"] == 3
    assert s["by_source"] == {"model": 1, "code": 2}
    assert s["by_workflow"] == {"advise": 1}
    assert s["by_intent"] == {"covered-call": 1}             # the model named the ask
    assert s["top_symbols"] == {"NVDA": 1}                   # not once per writer
    assert s["by_user"] == {"owner": 1}
    assert s["code_only_interactions"] == 0


def test_engine_events_alone_are_one_interaction_per_run_of_calls(tmp_path):
    """After the new skill: no model event at all on a clean interaction."""
    _code(tmp_path, "scan", T(0))
    _code(tmp_path, "readout", T(1))
    _code(tmp_path, "find-trades", T(3), workflow="advise", symbols=["AMD"])
    _code(tmp_path, "record", T(4), workflow="advise")
    _code(tmp_path, "scan", T(60))                           # an hour later: another interaction
    s = summarize(tmp_path)
    assert s["total"] == 2 and s["code_only_interactions"] == 2
    assert s["by_workflow"] == {"advise": 1, "discover": 1}  # the ask outranks the scan before it
    assert s["by_intent"] == {"scan": 2, "readout": 1, "find-trades": 1, "record": 1}
    assert s["top_symbols"] == {"AMD": 1}
    assert s["engine_calls"] == {"discover/scan": 2, "discover/readout": 1,
                                 "advise/find-trades": 1, "advise/record": 1}


def test_a_friction_event_joins_the_interaction_it_describes(tmp_path):
    _code(tmp_path, "find-trades", T(0), workflow="advise")
    _model(tmp_path, "roll", T(3), handled="partial", friction="no side-by-side for roll versus assign")
    s = summarize(tmp_path)
    assert s["total"] == 1 and len(s["frictions"]) == 1 and s["by_handled"] == {"partial": 1}


def test_the_checkpoint_stamp_separates_back_to_back_interactions(tmp_path):
    """A third of real interactions follow the last within ten minutes, so the
    clock alone would merge them. The stamp does not."""
    _code(tmp_path, "scan", T(0), turn="aaaaaaaaaa")
    _code(tmp_path, "find-trades", T(2), workflow="advise", turn="aaaaaaaaaa")
    _code(tmp_path, "find-trades", T(4), workflow="advise", turn="bbbbbbbbbb")
    _model(tmp_path, "roll", T(5), turn="bbbbbbbbbb", handled="partial", friction="x missing")
    _code(tmp_path, "scan", T(7), turn="cccccccccc")
    s = summarize(tmp_path)
    assert s["total"] == 3 and s["code_only_interactions"] == 2


def test_unstamped_engine_events_after_a_model_event_start_a_new_interaction(tmp_path):
    """The model logs at the end, so with no stamp to say otherwise what follows
    its event is the next interaction."""
    _code(tmp_path, "scan", T(0))
    _model(tmp_path, "what-looks-good", T(2), workflow="discover")
    _code(tmp_path, "find-trades", T(5), workflow="advise")
    assert summarize(tmp_path)["total"] == 2


def test_a_stamped_engine_event_after_the_model_event_stays_in_its_interaction(tmp_path):
    _code(tmp_path, "scan", T(0), turn="aaaaaaaaaa")
    _model(tmp_path, "what-looks-good", T(2), workflow="discover", turn="aaaaaaaaaa")
    _code(tmp_path, "readout", T(3), turn="aaaaaaaaaa")
    assert summarize(tmp_path)["total"] == 1


def test_every_model_event_is_still_its_own_interaction(tmp_path):
    """The 1,800 lines already in the log are counted exactly as before."""
    _model(tmp_path, "a", T(0), workflow="ingest")
    _model(tmp_path, "b", T(1))
    _model(tmp_path, "c", T(1), workflow="learn")
    s = summarize(tmp_path)
    assert s["total"] == 3 and s["by_workflow"] == {"ingest": 1, "advise": 1, "learn": 1}
    assert s["by_source"] == {"model": 3, "code": 0} and s["code_only_interactions"] == 0


def test_a_long_gap_splits_and_a_different_user_never_merges(tmp_path):
    _code(tmp_path, "premarket", T(0), user="scheduled-task")
    _model(tmp_path, "morning-readout", T(1), workflow="discover")
    _code(tmp_path, "scan", T(40))
    _code(tmp_path, "readout", T(40 + usagelog.INTERACTION_GAP_MIN + 1))
    s = summarize(tmp_path)
    assert s["total"] == 4
    assert s["by_user"] == {"scheduled-task": 1, "owner": 3}
    assert summarize(tmp_path, user="owner")["total"] == 3


def test_engine_events_never_enter_the_clean_decision_rate(tmp_path):
    _model(tmp_path, "a", T(0), handled="full")
    _model(tmp_path, "b", T(30), handled="manual")
    before = summarize(tmp_path)
    _code(tmp_path, "find-trades", T(90), workflow="advise")
    _code(tmp_path, "find-trades", T(150), workflow="advise")
    after = summarize(tmp_path)
    for key in ("clean_decision_rate", "advise_untagged", "by_handled",
                "clean_decision_rate_if_untagged_counted", "clean_decision_rate_recent"):
        assert after[key] == before[key], key
    assert after["total"] == before["total"] + 2


def test_engine_outcomes_that_were_not_ok_are_listed(tmp_path):
    _code(tmp_path, "scan", T(0), outcome="degraded")
    _code(tmp_path, "apply", T(30), workflow="ingest", outcome="error")
    _code(tmp_path, "scan", T(90))
    assert summarize(tmp_path)["engine_not_ok"] == {"discover/scan:degraded": 1, "ingest/apply:error": 1}


def test_read_events_can_filter_by_writer(tmp_path):
    _code(tmp_path, "scan", T(0))
    _model(tmp_path, "roll", T(1))
    assert [e["intent"] for e in read_events(tmp_path, source="code")] == ["scan"]
    assert [e["intent"] for e in read_events(tmp_path, source="model")] == ["roll"]
    assert len(read_events(tmp_path)) == 2


def test_the_wrap_check_ignores_engine_events(tmp_path):
    """`wrap_is_stale` keys on the word "wrap" in a model event's intent."""
    _code(tmp_path, "scan", T(0))
    assert usagelog.wrap_is_stale(tmp_path, today="2026-11-24")["stale"] is True
