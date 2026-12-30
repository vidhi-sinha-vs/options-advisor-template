"""Session measurements (audit 2026-11-24, F-C2/F-C12).

Doctrine under test: the audit's behaviour numbers (ritual share, reply length,
morning-run time, context size) were computed by throwaway scripts in a temp
folder — exactly how the 2026-10-11 review's scripts were lost. This module is
the tracked, repeatable version. It must report COUNTS ONLY (no message text
leaves it) and must measure the same things the fixed targets name.
All transcripts here are synthetic.
"""
import json

import pytest

import sessionstats as ss


def _u(ts, text):
    return {"type": "user", "timestamp": ts, "message": {"role": "user", "content": text}}


def _tool_result(ts):
    return {"type": "user", "timestamp": ts, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]}}


def _a(ts, text=None, bash=None, ctx=1000, out=50):
    content = []
    if bash is not None:
        content.append({"type": "tool_use", "id": "t1", "name": "Bash",
                        "input": {"command": bash}})
    if text is not None:
        content.append({"type": "text", "text": text})
    return {"type": "assistant", "timestamp": ts, "message": {
        "role": "assistant", "model": "m", "content": content,
        "usage": {"input_tokens": 10, "cache_read_input_tokens": ctx - 10,
                  "cache_creation_input_tokens": 0, "output_tokens": out}}}


def _write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


@pytest.fixture
def project(tmp_path):
    d = tmp_path / "proj"
    d.mkdir()
    _write(d / "s1.jsonl", [
        # turn 1: morning run, 10 minutes, ritual, sync-status opener
        _u("2026-11-20T15:00:00Z", "update your record from Robinhood and run the screener"),
        _a("2026-11-20T15:05:00Z", bash="python -c 'import screener; screener.run_scan()'", ctx=200000),
        _tool_result("2026-11-20T15:05:10Z"),
        _a("2026-11-20T15:09:00Z", bash="git add -u && git commit -m x && git push origin main", ctx=210000),
        _tool_result("2026-11-20T15:09:30Z"),
        _a("2026-11-20T15:10:00Z", text="Checkpoint pushed (verified `0 0`). " + "x" * 3000, ctx=220000),
        # turn 2: short ask, long reply with an internal id, no ritual
        _u("2026-11-20T15:20:00Z", "NVDA hold"),
        _a("2026-11-20T15:21:00Z", text="Per QF-056 the ruling is hold. " + "y" * 1970, ctx=230000),
        # turn 3: explain request
        _u("2026-11-20T15:30:00Z", 'explain "the act-line pre-answer on the GE 430C"'),
        _a("2026-11-20T15:30:30Z", text="It means the level where you decide.", ctx=240000),
        # turn 4: pure approval
        _u("2026-11-20T15:40:00Z", "yes"),
        _a("2026-11-20T15:40:20Z", bash="python -c 'import usagelog; usagelog.log_event()'", ctx=250000),
        _tool_result("2026-11-20T15:40:25Z"),
        _a("2026-11-20T15:40:40Z", text="Done.", ctx=260000),
    ])
    _write(d / "s2.jsonl", [
        # sidechain rows and meta rows must be ignored
        {"type": "user", "isSidechain": True, "timestamp": "2026-11-21T15:00:00Z",
         "message": {"role": "user", "content": "subagent prompt"}},
        {"type": "user", "isMeta": True, "timestamp": "2026-11-21T15:00:01Z",
         "message": {"role": "user", "content": "meta"}},
        _u("2026-11-21T15:01:00Z", "<command-name>/context</command-name>"),
        _u("2026-11-21T15:02:00Z", "Resolve the NVDA line"),
        _a("2026-11-21T15:02:30Z", text="Resolved.", ctx=60000),
    ])
    return d


def test_counts_real_turns_only(project):
    m = ss.measure(project)
    assert m["turns"] == 5
    assert m["sessions"] == 2
    assert m["active_days"] == 2


def test_ritual_share(project):
    m = ss.measure(project)
    assert m["ritual_turns"] == 2                 # the commit/push turn and the log_event turn
    assert m["ritual_turn_share"] == pytest.approx(2 / 5)


def test_morning_run_minutes(project):
    m = ss.measure(project)
    assert m["morning_runs"] == 1
    assert m["morning_run_median_min"] == pytest.approx(10.0)


def test_short_ask_reply_length(project):
    m = ss.measure(project)
    # asks of <=12 words: all five; median final-reply length among them
    assert m["short_asks"] == 5
    assert m["short_ask_reply_median_chars"] == len("It means the level where you decide.")


def test_reply_shape_shares(project):
    m = ss.measure(project)
    assert m["reply_internal_id_share"] == pytest.approx(1 / 5)
    assert m["reply_sync_status_share"] == pytest.approx(1 / 5)


def test_explain_and_approval_shares(project):
    m = ss.measure(project)
    assert m["explain_turn_share"] == pytest.approx(1 / 5)
    assert m["approval_turn_share"] == pytest.approx(2 / 5)   # "yes" and "Resolve the NVDA line"


@pytest.mark.parametrize("text,expected", [
    ("yes", True),
    ("Yes, draft them", True),
    ("ok go ahead", True),
    ("Hold with reason", True),
    ("Level 3 again", True),
    ("Ratify all the tripwires", True),
    ("Resolve the NVDA line", True),
    ("yes lets do some TESLA covered calls too, maybe fewer but I need the rent", False),
    ("Override the cash rule, I'll take the LRCX Oct-16 280P", False),
    ("should I buy back NVDA 240 C at 43% profits?", False),
    ("okay so what else can I do today across the three accounts?", False),
])
def test_approval_pattern(text, expected):
    """Approvals are short go-aheads and registry housekeeping the advisor teed
    up — not decisions, and not questions that merely open with 'yes'."""
    assert bool(ss.is_approval(text)) is expected


def test_context_median(project):
    m = ss.measure(project)
    # per-turn max context is 220k, 230k, 240k, 260k and 60k; the median is 230k
    assert m["context_median_tokens"] == 230000


def test_date_window(project):
    m = ss.measure(project, since="2026-11-21")
    assert m["turns"] == 1
    m = ss.measure(project, until="2026-11-20")
    assert m["turns"] == 4


def test_output_holds_no_message_text(project):
    m = ss.measure(project)
    blob = json.dumps(m)
    for leak in ("Robinhood", "NVDA", "GE", "act-line", "Resolved"):
        assert leak not in blob


def test_empty_project_is_reported_not_crashed(tmp_path):
    d = tmp_path / "empty"
    d.mkdir()
    m = ss.measure(d)
    assert m["turns"] == 0
    assert m["ritual_turn_share"] is None
    assert m["morning_run_median_min"] is None


def test_project_dir_derived_from_repo_path():
    assert ss.project_dir_for("/Users/x/Desktop/options-advisor", home="/Users/x").endswith(
        ".claude/projects/-Users-x-Desktop-options-advisor")
