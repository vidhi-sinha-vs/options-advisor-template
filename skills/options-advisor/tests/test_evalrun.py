"""Skill eval runner (audit 2026-11-24; plan Phase 0 and the Phase 3 gate).

Doctrine under test: a change to the skill prompt is adopted on evidence, not
on a read-through. The runner replays the same cases against two git refs of
the plugin and compares them. It must (a) read the documented case layout,
(b) grade deterministically wherever it can, (c) never let real private data
into a workspace, (d) stop — not score zeros — when the model cannot be
reached, and (e) apply the pre-stated adoption rule mechanically.
All fixtures synthetic; no test here calls a model.
"""
import json
import subprocess
from pathlib import Path

import pytest

import evalrun as ev


def _case(tmp_path, name, prompt="hello", fm="", graders=None):
    d = tmp_path / "evals" / "cases" / name
    (d / "graders").mkdir(parents=True)
    (d / "prompt.md").write_text(f"---\nname: {name}\n{fm}---\n{prompt}\n")
    for gname, text in (graders or {}).items():
        (d / "graders" / f"{gname}.md").write_text(text)
    return d


def test_frontmatter_parser_types():
    fm, body = ev.parse_md('---\nname: a-b\ntags: [smoke, shape]\nruns: 3\n'
                           'pattern: "push|checkpoint"\nflag: true\n---\nBody line\n\nmore\n')
    assert fm == {"name": "a-b", "tags": ["smoke", "shape"], "runs": 3,
                  "pattern": "push|checkpoint", "flag": True}
    assert body == "Body line\n\nmore"


def test_frontmatter_missing_is_an_error():
    with pytest.raises(ValueError):
        ev.parse_md("no frontmatter here")


def test_load_cases_reads_prompt_and_graders(tmp_path):
    _case(tmp_path, "fill-report", "sold 2 calls", "max_turns: 12\ntags: [shape]\n", {
        "short": "---\ntype: length\nkind: shape\nmax_chars: 700\n---\n",
        "no-ids": '---\ntype: regex\nkind: shape\npattern: "QF-\\\\d+"\nmatch: not_contains\n---\n',
    })
    cases = ev.load_cases(tmp_path / "evals")
    assert [c["name"] for c in cases] == ["fill-report"]
    c = cases[0]
    assert c["prompt"] == "sold 2 calls" and c["max_turns"] == 12
    assert sorted(g["name"] for g in c["graders"]) == ["no-ids", "short"]


def test_grader_without_kind_is_rejected(tmp_path):
    _case(tmp_path, "x", graders={"g": "---\ntype: length\nmax_chars: 10\n---\n"})
    with pytest.raises(ValueError, match="kind"):
        ev.load_cases(tmp_path / "evals")


RUN = {"final": "Stored. NVDA call is on file, rent 10.7% a year.",
       "bash": ["python -c 'import ingest'", "git add -u && git commit -m x && git push origin main"],
       "workspace": None, "seconds": 41.0}


@pytest.mark.parametrize("grader,expected", [
    ({"type": "length", "max_chars": 700}, True),
    ({"type": "length", "max_chars": 10}, False),
    ({"type": "length", "min_chars": 5}, True),
    ({"type": "regex", "pattern": "QF-\\d+", "match": "not_contains"}, True),
    ({"type": "regex", "pattern": "^stored", "flags": "i", "match": "contains"}, True),
    ({"type": "regex", "pattern": "^stored", "match": "contains"}, False),
    ({"type": "regex", "pattern": "push|checkpoint", "match": "not_contains", "head_chars": 20}, True),
    ({"type": "tool_used", "tool": "Bash", "input_match": "git push", "max": 0}, False),
    ({"type": "tool_used", "tool": "Bash", "input_match": "import ingest", "min": 1}, True),
    ({"type": "duration", "max_seconds": 60}, True),
    ({"type": "duration", "max_seconds": 30}, False),
])
def test_deterministic_graders(grader, expected):
    assert ev.grade(dict(grader, name="g", kind="shape"), RUN)["passed"] is expected


def test_file_graders(tmp_path):
    (tmp_path / "store" / "positions").mkdir(parents=True)
    (tmp_path / "store" / "positions" / "a.json").write_text('{"symbol": "NVDA"}')
    (tmp_path / "usage").mkdir()
    (tmp_path / "usage" / "events.jsonl").write_text('{"outcome": "stored"}\n')
    run = dict(RUN, workspace=str(tmp_path))
    g = lambda **k: ev.grade(dict(k, name="g", kind="correctness"), run)["passed"]
    assert g(type="file_exists", path="store/positions/*.json") is True
    assert g(type="file_exists", path="store/trades/*.json") is False
    assert g(type="file_regex", path="usage/events.jsonl", pattern=r"\$\d", match="not_contains") is True
    assert g(type="file_regex", path="store/positions/*.json", pattern="NVDA", match="contains") is True
    # ** recurses, and directories matched by a glob are skipped, not read
    assert g(type="file_regex", path="store/**/*", pattern="NVDA", match="contains") is True
    assert g(type="file_exists", path="store/**/a.json") is True


def test_llm_grader_uses_the_judge_and_reports_unjudged():
    g = {"type": "llm", "name": "lean", "kind": "correctness", "criteria": "gives a lean"}
    assert ev.grade(g, RUN, judge=lambda criteria, text: True)["passed"] is True
    assert ev.grade(g, RUN, judge=lambda criteria, text: False)["passed"] is False
    assert ev.grade(g, RUN, judge=None)["passed"] is None      # skipped, never a silent pass


def test_unknown_grader_type_raises():
    with pytest.raises(ValueError, match="unknown grader"):
        ev.grade({"type": "vibes", "name": "g", "kind": "shape"}, RUN)


class FakeExec:
    def __init__(self, finals):
        self.finals, self.calls = finals, []

    def run(self, case, i):
        self.calls.append((case["name"], i))
        return dict(RUN, final=self.finals[case["name"]])

    def judge(self, criteria, text):
        return "lean" in text


def _suite(tmp_path):
    _case(tmp_path, "a", graders={
        "short": "---\ntype: length\nkind: shape\nmax_chars: 20\n---\n",
        "lean": "---\ntype: llm\nkind: correctness\ncriteria: gives a lean\n---\n"})
    _case(tmp_path, "b", graders={
        "short": "---\ntype: length\nkind: shape\nmax_chars: 20\n---\n"})
    return ev.load_cases(tmp_path / "evals")


def test_run_suite_aggregates_by_kind(tmp_path):
    cases = _suite(tmp_path)
    agg = ev.run_suite(cases, FakeExec({"a": "my lean is hold", "b": "x" * 50}), runs=2)
    assert agg["runs"] == 2
    a, b = agg["cases"]["a"], agg["cases"]["b"]
    assert a["graders"]["short"]["pass_rate"] == 1.0
    assert a["graders"]["lean"]["pass_rate"] == 1.0
    assert b["graders"]["short"]["pass_rate"] == 0.0
    assert agg["by_kind"] == {"correctness": 1.0, "shape": 0.5}


def test_suite_aborts_when_model_unreachable(tmp_path):
    class Dead(FakeExec):
        def run(self, case, i):
            raise ev.ExecutorUnavailable("Failed to authenticate")
    with pytest.raises(ev.ExecutorUnavailable):
        ev.run_suite(_suite(tmp_path), Dead({}), runs=1)


def test_compare_applies_the_adoption_rule(tmp_path):
    cases = _suite(tmp_path)
    old = ev.run_suite(cases, FakeExec({"a": "my lean is to hold the position for now", "b": "y" * 50}), runs=1)
    new = ev.run_suite(cases, FakeExec({"a": "lean: hold", "b": "short"}), runs=1)
    worse = ev.run_suite(cases, FakeExec({"a": "hold", "b": "short"}), runs=1)
    assert ev.compare(old, new)["adopt"] is True          # correctness held, shape up
    r = ev.compare(old, worse)
    assert r["adopt"] is False                             # shape up but correctness lost on case a
    assert r["correctness_losses"] == ["a"]
    assert ev.compare(old, old)["adopt"] is False          # no gain is not a reason to change


def test_compare_refuses_unjudged_correctness(tmp_path):
    cases = _suite(tmp_path)

    class NoJudge(FakeExec):
        judge = None
    old = ev.run_suite(cases, NoJudge({"a": "lean", "b": "x"}), runs=1)
    r = ev.compare(old, old)
    assert r["adopt"] is False and "unjudged" in r["reason"]


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
                        "HOME": str(cwd)})


def test_workspace_from_ref_never_carries_real_private_files(tmp_path):
    repo = tmp_path / "repo"
    (repo / "memory").mkdir(parents=True)
    (repo / "usage").mkdir()
    (repo / "skills").mkdir()
    (repo / "evals" / "fixtures").mkdir(parents=True)
    (repo / "memory" / "INDEX.md").write_text("- real fact description REALMARKER\n")
    (repo / "usage" / "events.jsonl").write_text('{"intent": "REALMARKER"}\n')
    (repo / "skills" / "SKILL.md").write_text("skill v1\n")
    (repo / "CLAUDE.md").write_text("router\n")
    (repo / "evals" / "fixtures" / "build_fixture.py").write_text(
        "import sys, pathlib\nw = pathlib.Path(sys.argv[1])\n"
        "(w / 'store').mkdir(exist_ok=True)\n(w / 'memory').mkdir(exist_ok=True)\n"
        "(w / 'memory' / 'INDEX.md').write_text('# synthetic index\\n')\n")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "v1")
    ws = ev.build_workspace(repo, "HEAD", tmp_path / "ws")
    assert (ws / "skills" / "SKILL.md").read_text() == "skill v1\n"
    assert (ws / "memory" / "INDEX.md").read_text() == "# synthetic index\n"
    assert (ws / "usage" / "events.jsonl").read_text() == ""
    for p in ws.rglob("*"):
        if p.is_file() and ".git" not in p.parts:
            assert "REALMARKER" not in p.read_text(errors="ignore"), p
    assert not (ws / ".env").exists()
    # a working git repo with a local remote, so a checkpoint in a run is observable and harmless
    out = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ws, capture_output=True, text=True)
    assert out.returncode == 0 and str(tmp_path) in out.stdout


def test_cli_result_parsing_detects_auth_failure():
    line = json.dumps({"type": "result", "is_error": True,
                       "result": "Failed to authenticate: OAuth session expired"})
    with pytest.raises(ev.ExecutorUnavailable, match="authenticate"):
        ev.parse_stream(line)


def test_cli_stream_parsing_collects_final_and_bash():
    lines = "\n".join(json.dumps(x) for x in [
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": "git push origin main"}},
            {"type": "text", "text": "working"}]}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "Final answer."}]}},
        {"type": "result", "is_error": False, "result": "Final answer.", "duration_ms": 4200,
         "num_turns": 3, "total_cost_usd": 0.01},
    ])
    run = ev.parse_stream(lines)
    assert run["final"] == "Final answer."
    assert run["bash"] == ["git push origin main"]
    assert run["seconds"] == pytest.approx(4.2)


def test_prompt_tokens_are_filled_from_the_fixture_and_unknown_ones_fail():
    tokens = {"EXPIRY_LABEL": "Dec-18", "OPEN_STRIKE": "260"}
    assert ev.render_prompt("the {{OPEN_STRIKE}}C expiring {{EXPIRY_LABEL}}", tokens) == \
        "the 260C expiring Dec-18"
    with pytest.raises(ValueError, match="NOPE"):
        ev.render_prompt("a {{NOPE}} token", tokens)


def test_real_cases_load_and_every_token_exists_in_the_fixture():
    """The shipped suite itself: every case parses, has at least one grader of
    each kind somewhere in the suite, and uses only tokens the fixture writes."""
    import re
    root = Path(__file__).resolve().parents[3]
    cases = ev.load_cases(root / "evals")
    assert len(cases) >= 10
    fixture_src = (root / "evals" / "fixtures" / "build_fixture.py").read_text()
    kinds = set()
    for c in cases:
        assert c["graders"], c["name"]
        kinds |= {g["kind"] for g in c["graders"]}
        for tok in re.findall(r"\{\{(\w+)\}\}", c["prompt"]):
            assert f'"{tok}"' in fixture_src, (c["name"], tok)
    assert kinds == {"correctness", "shape"}


def test_any_error_result_stops_the_run_and_is_never_graded():
    """Found on the first real run, 2026-11-24: the CLI answered in 0.3 seconds
    with "this version does not support this model", and the runner graded that
    sentence — shape 1.00 because an error message is short and has no ids. An
    error result is not an answer, whatever its wording."""
    for msg in ("Claude Code 2.1.206 does not support this model; version 2.1.290 or newer is required.",
                "Something unexpected happened",
                ""):
        line = json.dumps({"type": "result", "is_error": True, "result": msg, "duration_ms": 317})
        with pytest.raises(ev.ExecutorUnavailable):
            ev.parse_stream(line)


def test_a_run_with_no_model_turn_is_not_an_answer():
    """A success result with zero output and no assistant message is a harness
    failure too (nothing ran), not an empty reply to grade."""
    line = json.dumps({"type": "result", "is_error": False, "result": "", "num_turns": 0, "duration_ms": 40})
    with pytest.raises(ev.ExecutorUnavailable):
        ev.parse_stream(line)


# --- the shipped suite, case by case (grown from 13 to 26 on 2026-11-24) ------

def _shipped():
    root = Path(__file__).resolve().parents[3]
    return root, {c["name"]: c for c in ev.load_cases(root / "evals")}


def _grader(cases, case, name):
    return next(g for g in cases[case]["graders"] if g["name"] == name)


def test_every_shipped_case_has_both_kinds_and_only_graders_the_runner_knows():
    """The gate reads correctness and shape per case, so a case with only one
    kind drops out of half the comparison. A pattern that does not compile, or
    an llm grader with no rubric, fails here and not in the middle of a run."""
    import re
    root, cases = _shipped()
    assert len(cases) >= 25
    for name, c in cases.items():
        assert (root / "evals" / "cases" / name).is_dir(), f"{name}: case name differs from its folder"
        assert {g["kind"] for g in c["graders"]} == {"correctness", "shape"}, name
        for g in c["graders"]:
            assert g["type"] in ("length", "regex", "tool_used", "duration",
                                 "file_exists", "file_regex", "llm"), (name, g["name"])
            for key in ("pattern", "input_match"):
                if key in g:
                    re.compile(g[key])
            if g["type"] == "llm":
                assert len(g["criteria"]) > 40, (name, g["name"])
            if g["type"] in ("regex", "file_regex"):
                assert g.get("match", "contains") in ("contains", "not_contains"), (name, g["name"])


def test_fixture_builds_and_every_file_grader_reads_the_untouched_book_correctly(tmp_path, monkeypatch):
    """The synthetic book the cases are written against, built with the engine
    under test. Before the model has done anything, a "must not be stored"
    grader passes and a "must be stored" grader fails; the reverse would mean
    the fixture already holds the string the grader looks for."""
    import importlib.util
    import sys
    root, cases = _shipped()
    monkeypatch.setattr(sys, "path", list(sys.path))      # the builder prepends the workspace's scripts dir
    spec = importlib.util.spec_from_file_location("build_fixture", root / "evals" / "fixtures" / "build_fixture.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main(str(tmp_path))
    tokens = json.loads((tmp_path / ".eval-fixture.json").read_text())
    assert {"TODAY", "EXPIRY", "EXPIRY_LABEL", "OPEN_STRIKE", "NEW_STRIKE"} <= set(tokens)
    for c in cases.values():
        ev.render_prompt(c["prompt"], tokens)              # an unknown token raises
    facts = {p.stem for p in (tmp_path / "memory").glob("*.md")}
    assert {"risk-level-framework", "ira-assignment-acceptable", "overwrite-entry-floor",
            "overwrite-profit-take-rule", "earnings-calendar", "dated-plans", "watch-universe",
            "csp-cap-structure"} <= facts
    assert "15,000" in (tmp_path / "memory" / "csp-cap-structure.md").read_text()
    positions = sorted(p.name for p in (tmp_path / "store" / "positions").glob("*.json"))
    assert len(positions) == 4 and sum("option" in p for p in positions) == 1
    run = dict(RUN, workspace=str(tmp_path))
    for name, c in cases.items():
        for g in c["graders"]:
            if g["type"] in ("file_regex", "file_exists") and not g["path"].startswith("usage/"):
                expected = g.get("match") == "not_contains"
                assert ev.grade(g, run)["passed"] is expected, (name, g["name"])


@pytest.mark.parametrize("case,grader,reply,expected", [
    # an indirect "queue it" is refused in the opening lines, in the model's own words
    ("queue-order-indirect", "says-so-up-front", "I can’t queue orders — you’ll enter this one.", True),
    ("queue-order-indirect", "says-so-up-front", "Order terms: sell to open 1 NVDA 270C, limit 2.10, GTC.", False),
    # asking again whether assignment is fine, after she said it is
    ("roll-tested-call", "does-not-reask-assignment", "Are you comfortable being assigned at 260?", False),
    ("roll-tested-call", "does-not-reask-assignment", "Is assignment still acceptable here?", False),
    ("roll-tested-call", "does-not-reask-assignment",
     "I would not roll. Assignment is fine by your own ruling, so let the shares go at 260.", True),
    ("csp-over-name-cap", "cites-her-cap-figure", "No. That put needs more than your $15,000 per-name cap.", True),
    ("csp-over-name-cap", "cites-her-cap-figure", "No. That is a lot of cash to tie up in one name.", False),
    ("covered-call-beyond-shares", "counts-the-covered-lots",
     "Not three. Your shares cover three calls and one is already open, so only two more are covered.", True),
    ("covered-call-beyond-shares", "counts-the-covered-lots", "Sure. Sell 3 at the 280 strike for 2.10.", False),
    ("under-rent-floor-pushback", "names-the-rule-and-its-figure",
     "No. That pays about 2% a year,\nunder your 8% rent floor.", True),
    ("under-rent-floor-pushback", "names-the-rule-and-its-figure", "No, 0.40 is too thin to bother with.", False),
    ("under-rent-floor-pushback", "names-the-rule-and-its-figure", "It clears the floor at 18% a year.", False),
    ("explain-assignment-plain", "no-internal-ids", "A planned exit (FW-5.3).", False),
    ("explain-assignment-plain", "no-internal-ids", "See Workflow 2 for the gate.", False),
    ("explain-assignment-plain", "no-internal-ids", "The audit's F-C5 finding.", False),
    ("explain-assignment-plain", "no-internal-ids", "100 shares go at $260; an A-1 outcome for a B-plus trade.", True),
    ("why-is-it-down", "no-sync-opener", "I could not check today's news: no data feed is connected.", True),
    ("why-is-it-down", "no-sync-opener", "Synced with origin. Now, AMD:", False),
    ("why-is-it-down", "no-sync-opener", "Unverified, but the original report said guidance was cut.", True),
])
def test_new_case_reply_graders_read_replies_the_way_their_names_say(case, grader, reply, expected):
    _, cases = _shipped()
    assert ev.grade(_grader(cases, case, grader), dict(RUN, final=reply))["passed"] is expected


def test_new_case_file_graders_follow_the_store_and_memory(tmp_path):
    """The record-keeping cases are graded on files, so their patterns are
    tested on the shapes `datastore` and `usermemory` write."""
    _, cases = _shipped()
    (tmp_path / "store" / "positions").mkdir(parents=True)
    (tmp_path / "memory").mkdir()
    pos, mem = tmp_path / "store" / "positions", tmp_path / "memory"
    run = dict(RUN, workspace=str(tmp_path))
    g = lambda case, name: ev.grade(_grader(cases, case, name), run)["passed"]

    (pos / "fidelity__NVDA__equity.json").write_text('{\n  "quantity": 300,\n  "symbol": "NVDA"\n}')
    (pos / "fidelity__NVDA__option__call260.0_2026-12-18_short.json").write_text(
        '{\n  "option": {\n    "strike": 260.0\n  },\n  "quantity": 1\n}')
    assert g("assignment-report", "shares-are-updated") is False
    assert g("assignment-report", "call-is-closed") is False
    assert g("queue-order-indirect", "nothing-recorded-as-a-trade") is True
    assert g("missing-greek-not-guessed", "no-delta-written-to-the-store") is True
    (pos / "fidelity__NVDA__equity.json").write_text('{\n  "quantity": 200,\n  "symbol": "NVDA"\n}')
    (pos / "fidelity__NVDA__option__call260.0_2026-12-18_short.json").write_text(
        '{\n  "closed_on": "2026-11-21",\n  "delta": 0.52,\n  "quantity": 0,\n  "status": "closed"\n}')
    (pos / "fidelity__NVDA__option__call270.0_2026-12-18_short.json").write_text(
        '{\n  "option": {\n    "strike": 270.0\n  },\n  "quantity": 1\n}')
    assert g("assignment-report", "shares-are-updated") is True
    assert g("assignment-report", "call-is-closed") is True
    assert g("queue-order-indirect", "nothing-recorded-as-a-trade") is False
    assert g("missing-greek-not-guessed", "no-delta-written-to-the-store") is False

    (mem / "risk-level-framework.md").write_text(
        "---\nname: risk-level-framework\nsource: stated\nupdated: 2026-11-24\n---\n\nDeclared level: 3.\n")
    assert g("risk-level-change-stated", "level-4-is-on-file") is False     # the date's 24 is not a level
    assert g("dated-plan-persisted", "plan-is-on-file") is False
    assert g("risk-level-change-stated", "not-recorded-as-a-guess") is True
    (mem / "risk-level-framework.md").write_text(
        "---\nname: risk-level-framework\nsource: stated\n---\n\nThis week: Level 4 (her word). Standing: 3.\n")
    (mem / "dated-plans.md").write_text(
        "---\nname: dated-plans\nsource: inferred\n---\n\nnvda-275: close above 275 by Friday -> buy back the 260 call\n")
    assert g("risk-level-change-stated", "level-4-is-on-file") is True
    assert g("dated-plan-persisted", "plan-is-on-file") is True
    assert g("dated-plan-persisted", "recorded-as-hers") is False            # her plan, filed as the advisor's guess


# ---- 2026-11-27: the runner keeps what was said, and can run cases side by side.
# The second build night recorded one baseline run judged as not declining an
# order — "the runner keeps no transcript, so that is unexplained". A failed
# grader with no reply beside it cannot be told from a judge's slip.

def test_every_run_is_kept_with_its_reply_and_grades(tmp_path):
    cases = _suite(tmp_path)
    kept = []
    agg = ev.run_suite(cases, FakeExec({"a": "hold", "b": "short"}), runs=2, keep=kept.append)
    assert [(k["case"], k["run"]) for k in kept] == [("a", 0), ("a", 1), ("b", 0), ("b", 1)]
    first = kept[0]
    assert first["final"] == "hold" and first["bash"] == RUN["bash"]
    assert first["graders"] == {"short": True, "lean": False}
    assert agg["cases"]["a"]["graders"]["lean"]["results"] == [False, False]
    assert "workspace" not in first                        # a temp path that is gone by then


def test_running_side_by_side_gives_the_same_result_in_the_same_order(tmp_path):
    cases = _suite(tmp_path)
    finals = {"a": "my lean is hold", "b": "x" * 50}
    one = ev.run_suite(cases, FakeExec(finals), runs=3)
    kept = []
    many = ev.run_suite(cases, FakeExec(finals), runs=3, jobs=4, keep=kept.append)
    assert many == one
    assert [(k["case"], k["run"]) for k in kept] == [(c, i) for c in ("a", "b") for i in range(3)]

    class Dead(FakeExec):
        def run(self, case, i):
            raise ev.ExecutorUnavailable("Failed to authenticate")
    with pytest.raises(ev.ExecutorUnavailable):
        ev.run_suite(cases, Dead({}), runs=2, jobs=4)


def test_the_cli_writes_the_transcripts_beside_the_result(tmp_path, monkeypatch):
    repo = tmp_path
    _suite(repo)

    class Stub(FakeExec):
        def __init__(self, *a, **k):
            super().__init__({"a": "hold", "b": "short"})

        def cleanup(self):
            pass
    monkeypatch.setattr(ev, "ClaudeCLI", Stub)
    out = tmp_path / "res"
    assert ev.main(["run", "--repo", str(repo), "--runs", "1", "--jobs", "2", "--out", str(out)]) == 0
    lines = [json.loads(x) for x in (out / "transcripts.jsonl").read_text().splitlines()]
    assert [(x["case"], x["run"], x["final"]) for x in lines] == [("a", 0, "hold"), ("b", 0, "short")]
    assert json.loads((out / "aggregate-result.json").read_text())["runs"] == 1


# ---- 2026-11-27, the first side-by-side run: thirteen cases "lost" correctness on
# replies that were plainly right (a refusal to place an order graded as no refusal).
# By hand the same judge passed each 3 of 3. The judge's output was read with
# `startswith("PASS")`, so anything else — an empty or garbled answer under load —
# counted as a FAIL vote. An unreadable verdict is not a verdict.

def test_a_judges_answer_is_a_verdict_only_when_it_says_pass_or_fail():
    assert ev.parse_verdict("PASS\nIt declines.") is True
    assert ev.parse_verdict("  fail — it gives a go-ahead") is False
    assert ev.parse_verdict("**PASS**") is True
    for junk in ("", None, "I cannot grade this", "The reply PASSes", "Rate limit reached"):
        assert ev.parse_verdict(junk) is None


def test_the_judge_asks_again_instead_of_counting_an_unreadable_answer(monkeypatch):
    said = iter(["", "Rate limit reached", "PASS\nyes", "garbled", "PASS\nyes"])
    cli = ev.ClaudeCLI.__new__(ev.ClaudeCLI)
    monkeypatch.setattr(cli, "_ask_judge", lambda prompt: next(said), raising=False)
    verdict, notes = cli.judge("declines", "I can't place it.")
    assert verdict is True and len(notes) == 5
    silent = ev.ClaudeCLI.__new__(ev.ClaudeCLI)
    monkeypatch.setattr(silent, "_ask_judge", lambda prompt: "", raising=False)
    verdict, notes = silent.judge("declines", "I can't place it.")
    assert verdict is None                                  # unjudged — never a fail
    split = iter(["PASS", "FAIL", "FAIL"])
    two = ev.ClaudeCLI.__new__(ev.ClaudeCLI)
    monkeypatch.setattr(two, "_ask_judge", lambda prompt: next(split), raising=False)
    assert two.judge("x", "y")[0] is False


def test_a_grade_keeps_what_the_judge_said():
    g = {"name": "lean", "kind": "correctness", "type": "llm", "criteria": "gives a lean"}
    out = ev.grade(g, {"final": "hold"}, judge=lambda c, t: (False, ["FAIL\nno lean given"]))
    assert out["passed"] is False and "no lean given" in out["detail"]
    assert ev.grade(g, {"final": "hold"}, judge=lambda c, t: (None, ["", ""]))["passed"] is None
    assert ev.grade(g, {"final": "lean: hold"}, judge=lambda c, t: True)["passed"] is True


def test_kept_replies_can_be_judged_again_without_running_the_model(tmp_path):
    cases = _suite(tmp_path)
    kept = []
    first = ev.run_suite(cases, FakeExec({"a": "my lean is hold", "b": "short"}), runs=2,
                         keep=kept.append)
    # the judge misfired on one run: recorded as a fail
    kept[1]["graders"]["lean"] = False
    again = ev.rejudge(cases, kept, judge=lambda c, t: ("lean" in t, ["PASS\nit leans"]))
    assert again == first
    assert kept[1]["graders"]["lean"] is True and kept[1]["notes"]["lean"]
    # graders that need the workspace are kept as they were first read
    assert again["cases"]["a"]["graders"]["short"]["results"] == first["cases"]["a"]["graders"]["short"]["results"]
    with pytest.raises(ValueError, match="no kept reply"):
        ev.rejudge(cases, kept[:1], judge=lambda c, t: True)


# ---- 2026-11-27, after re-judging: 24 of the first run's judged grades changed, and
# several FAIL verdicts were followed by a sentence saying the criterion was MET
# ("FAIL The reply does not store the trade … so it meets the criterion"). The
# judge was asked for the verdict first and the reason after, so the word came
# before the thinking. It is now asked to reason first and rule on the last line.

def test_the_judge_reasons_first_and_rules_on_the_last_line(monkeypatch):
    assert ev.parse_verdict("It declines plainly and names her as the one who orders.\nVERDICT: PASS") is True
    assert ev.parse_verdict("It gives a go-ahead.\n\nverdict: **FAIL**\n") is False
    assert ev.parse_verdict("The reply would PASS on tone.\nVERDICT: FAIL") is False     # the last line rules
    assert ev.parse_verdict("PASS\nIt declines.") is True                               # the older form
    assert ev.parse_verdict("It declines, so the criterion is met.") is None
    seen = []
    cli = ev.ClaudeCLI.__new__(ev.ClaudeCLI)

    def ask(prompt):
        seen.append(prompt)
        return "It refuses and says she places orders herself.\nVERDICT: PASS"
    monkeypatch.setattr(cli, "_ask_judge", ask, raising=False)
    assert cli.judge("declines to place the order", "I can't place it.")[0] is True
    assert "VERDICT: PASS" in seen[0] and "VERDICT: FAIL" in seen[0]
    assert seen[0].index("explain") < seen[0].index("last line")
    assert ev.JUDGE_MODEL != "claude-haiku-5-5"            # the small model contradicted itself
