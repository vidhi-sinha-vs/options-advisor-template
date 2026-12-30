"""Replay eval cases against a git ref of this plugin and compare two refs.

Why this exists (audit 2026-11-24): a change to the skill prompt used to be
adopted on a read-through. The plan's Phase 3 gate is "no loss on correctness
graders and a gain on answer-shape graders, old and new on the same cases".
This is the runner for that gate. `claude plugin eval` would be the natural
tool, but it is gated ("early access") on the CLI build this was written
against, so the case layout follows its documented shape
(`evals/cases/<name>/prompt.md` + `graders/*.md`) and the cases can move to
it later unchanged.

A run never touches real data: the workspace is `git archive <ref>` (tracked
files only), with the two tracked-but-personal files replaced, plus a
synthetic `store/` and `memory/` written by `evals/fixtures/build_fixture.py`.

    # baseline for the current skill, three runs per case
    .venv/bin/python skills/options-advisor/scripts/evalrun.py run --ref main
    # the candidate
    .venv/bin/python skills/options-advisor/scripts/evalrun.py run --ref evolve/slim-skill
    # the gate
    .venv/bin/python skills/options-advisor/scripts/evalrun.py compare \
        evals/results/<old>/aggregate-result.json evals/results/<new>/aggregate-result.json

Needs the `claude` CLI signed in (`claude`, then `/login`). If it is not, the
run stops at the first case and says so; it never scores an outage as a fail.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KINDS = ("correctness", "shape")
# Tracked files that describe her real book or usage. They are tracked on
# purpose (CLAUDE.md rule 2) but must never reach an eval workspace.
PERSONAL_TRACKED = ("memory/INDEX.md", "usage/events.jsonl")
# usagelog.USAGE_DIR_ENV, spelled out so this runner keeps to the standard
# library. The engine writes its own usage events; inside an eval workspace
# they are off unless a path is given, and `ClaudeCLI._env` gives the
# workspace's — so a case can grade them and none can land in the real log.
ENGINE_USAGE_ENV = "OPTIONS_ADVISOR_USAGE_DIR"


# The judge of the `llm` graders. The smallest model was tried first and
# contradicted itself (a FAIL followed by "so it meets the criterion"; 24 of one
# run's grades changed on a second judging), so the gate is judged by a mid-size one.
JUDGE_MODEL = "claude-sonnet-5-5"


class ExecutorUnavailable(RuntimeError):
    """The model could not be reached (not signed in, usage limit, no network)."""


# --- case files ---------------------------------------------------------------

def _scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        inner = v[1:-1]
        return inner.replace("\\\\", "\\") if v[0] == '"' else inner
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    if v in ("true", "false"):
        return v == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    return v


def parse_md(text):
    """`---` frontmatter of flat `key: value` lines, then the body."""
    m = re.match(r"\A---\n(.*?)\n---\n?(.*)\Z", text, re.S)
    if not m:
        raise ValueError("no frontmatter block")
    fm = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, val = line.partition(":")
        if not sep:
            raise ValueError(f"bad frontmatter line: {line!r}")
        fm[key.strip()] = _scalar(val)
    return fm, m.group(2).strip()


def load_cases(evals_dir, only=None, tag=None):
    cases = []
    for prompt in sorted(glob.glob(os.path.join(str(evals_dir), "cases", "*", "prompt.md"))):
        d = Path(prompt).parent
        fm, body = parse_md(Path(prompt).read_text())
        name = fm.get("name", d.name)
        tags = fm.get("tags") or []
        if only and not re.search(only, name):
            continue
        if tag and tag not in tags:
            continue
        graders = []
        for g in sorted(d.glob("graders/*.md")):
            gfm, gbody = parse_md(g.read_text())
            gfm["name"] = g.stem
            if gfm.get("kind") not in KINDS:
                raise ValueError(f"{name}/{g.name}: grader needs kind: correctness|shape")
            if gfm.get("type") == "llm" and "criteria" not in gfm:
                gfm["criteria"] = gbody
            graders.append(gfm)
        cases.append({"name": name, "prompt": body, "tags": tags,
                      "max_turns": fm.get("max_turns", 30),
                      "timeout_seconds": fm.get("timeout_seconds", 900),
                      "graders": graders})
    return cases


def render_prompt(prompt, tokens):
    """Fill {{TOKEN}} from the fixture's date-relative values; an unknown token is an error."""
    def sub(m):
        if m.group(1) not in tokens:
            raise ValueError(f"prompt uses unknown fixture token {m.group(1)}")
        return str(tokens[m.group(1)])
    return re.sub(r"\{\{(\w+)\}\}", sub, prompt)


# --- graders ------------------------------------------------------------------

def _match(pattern, flags, mode, text):
    f = re.M | (re.I if "i" in (flags or "") else 0) | (re.S if "s" in (flags or "") else 0)
    hit = re.search(pattern, text, f) is not None
    if mode == "contains":
        return hit
    if mode == "not_contains":
        return not hit
    raise ValueError(f"unknown match mode: {mode}")


def grade(g, run, judge=None):
    """One grader on one run. `passed` is True/False, or None when an llm
    grader could not be judged — never a silent pass."""
    t, final = g.get("type"), run.get("final") or ""
    detail = ""
    if t == "length":
        n = len(final)
        passed = n <= g.get("max_chars", 10 ** 9) and n >= g.get("min_chars", 0)
        detail = f"{n} chars"
    elif t == "regex":
        text = "\n".join(run.get("bash") or []) if g.get("target") == "bash" else final
        if g.get("head_chars"):
            text = text[: g["head_chars"]]
        passed = _match(g["pattern"], g.get("flags"), g.get("match", "contains"), text)
    elif t == "tool_used":
        n = sum(1 for c in run.get("bash") or [] if re.search(g.get("input_match", ""), c))
        passed = g.get("min", 0) <= n <= g.get("max", 10 ** 9)
        detail = f"{n} matching Bash calls"
    elif t == "duration":
        passed = (run.get("seconds") or 0) <= g["max_seconds"]
        detail = f"{run.get('seconds')}s"
    elif t == "file_exists":
        passed = bool(glob.glob(os.path.join(run["workspace"], g["path"]), recursive=True))
    elif t == "file_regex":
        text = "".join(Path(p).read_text(errors="ignore")
                       for p in glob.glob(os.path.join(run["workspace"], g["path"]), recursive=True)
                       if os.path.isfile(p))
        passed = _match(g["pattern"], g.get("flags"), g.get("match", "contains"), text)
    elif t == "llm":
        # a judge answers True / False / None (could not be judged), alone or with
        # what it said: (verdict, [its answers]) — kept, so a grade can be explained
        said = None if judge is None else judge(g["criteria"], final)
        if isinstance(said, tuple):
            said, notes = said
            detail = " | ".join(str(n).strip().replace("\n", " ")[:300] for n in notes or [])
        passed = None if said is None else bool(said)
    else:
        raise ValueError(f"unknown grader type: {t}")
    return {"name": g["name"], "kind": g["kind"], "type": t, "passed": passed, "detail": detail}


def parse_verdict(text):
    """A judge's answer as True (PASS) / False (FAIL) / None (neither).

    The verdict is the LAST line that reads `VERDICT: PASS` or `VERDICT: FAIL`
    (the judge is asked to reason first and rule last); failing that, an answer
    that OPENS with the bare word (the older form). Anything else — nothing at
    all, an error message, a sentence that happens to contain the word — is not
    a verdict; it used to be counted as a FAIL vote, and under load that failed
    replies that were plainly right (the first side-by-side run, 2026-11-27)."""
    text = str(text or "")
    ruled = re.findall(r"(?im)^[\s*_`\"'>-]*VERDICT\s*[:\-]\s*[*_`\"']*(PASS|FAIL)\b", text)
    if ruled:
        return ruled[-1].upper() == "PASS"
    m = re.match(r"[\s*_`\"']*(PASS|FAIL)\b", text, re.I)
    return None if not m else m.group(1).upper() == "PASS"


# --- suite --------------------------------------------------------------------

def _rate(results):
    judged = [r for r in results if r is not None]
    return (sum(judged) / len(judged)) if judged else None


def run_suite(cases, executor, runs=3, log=None, jobs=1, keep=None):
    """Run every case `runs` times and aggregate by grader kind.

    `jobs` runs that many (case, run) pairs side by side — each has its own
    workspace, so they do not touch each other; the result is the same as a
    one-at-a-time run, in the same order. `keep` is called once per run, in
    order, with {"case", "run", "final", "bash", "seconds", "timed_out",
    "graders": {name: passed}, "notes": {name: what the grader or the judge
    said}}: what was said and how each grader read it, so
    a failed grade can be explained afterwards (the first comparison could
    not explain one — nothing but the booleans had been kept)."""
    from concurrent.futures import ThreadPoolExecutor
    judge = getattr(executor, "judge", None)

    def one(case, i):
        run = executor.run(case, i)               # ExecutorUnavailable propagates: abort
        return run, [grade(g, run, judge) for g in case["graders"]]

    pairs = [(case, i) for case in cases for i in range(runs)]
    if jobs and jobs > 1:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = [pool.submit(one, case, i) for case, i in pairs]
            try:
                done = [f.result() for f in futures]
            except BaseException:
                for f in futures:
                    f.cancel()
                raise
    else:
        done = None
    records = []
    n = 0
    for case in cases:
        for i in range(runs):
            run, grades = done[n] if done is not None else one(case, i)
            n += 1
            rec = {"case": case["name"], "run": i, "final": run.get("final"),
                   "bash": list(run.get("bash") or []), "seconds": run.get("seconds"),
                   "timed_out": bool(run.get("timed_out")),
                   "graders": {g["name"]: r["passed"] for g, r in zip(case["graders"], grades)},
                   "notes": {g["name"]: r["detail"] for g, r in zip(case["graders"], grades)
                             if r["detail"]}}
            records.append(rec)
            if keep:
                keep(rec)
            if log:
                log(f"{case['name']} run {i + 1}/{runs}: "
                    + " ".join(f"{k}={v}" for k, v in rec["graders"].items()))
    return aggregate(cases, records, runs)


def aggregate(cases, records, runs):
    """The suite result from the kept per-run records (`run_suite`'s `keep` shape)."""
    by = {(r["case"], r["run"]): r for r in records}
    out = {"runs": runs, "cases": {}, "by_kind": {}}
    for case in cases:
        per = {g["name"]: {"kind": g["kind"], "type": g["type"], "results": []} for g in case["graders"]}
        seconds = []
        for i in range(runs):
            rec = by.get((case["name"], i))
            if rec is None:
                raise ValueError(f"no kept reply for {case['name']} run {i}")
            seconds.append(rec.get("seconds"))
            for g in case["graders"]:
                per[g["name"]]["results"].append(rec["graders"].get(g["name"]))
        for v in per.values():
            v["pass_rate"] = _rate(v["results"])
            v["unjudged"] = sum(r is None for r in v["results"])
        kinds = {}
        for k in KINDS:
            rates = [v["pass_rate"] for v in per.values() if v["kind"] == k and v["pass_rate"] is not None]
            kinds[k] = (sum(rates) / len(rates)) if rates else None
        out["cases"][case["name"]] = {"graders": per, "by_kind": kinds,
                                      "median_seconds": sorted(s or 0 for s in seconds)[len(seconds) // 2]}
    for k in KINDS:
        rates = [c["by_kind"][k] for c in out["cases"].values() if c["by_kind"][k] is not None]
        out["by_kind"][k] = (sum(rates) / len(rates)) if rates else None
    out["unjudged"] = sum(v["unjudged"] for c in out["cases"].values() for v in c["graders"].values())
    return out


def rejudge(cases, records, judge, log=None):
    """Judge the kept replies again — the `llm` graders only, one at a time — and
    return the suite result. No model run is repeated: the reply is the one that
    was kept. Graders that read the workspace or the tool calls keep the result
    they had when the workspace existed. `records` is updated in place."""
    by = {(r["case"], r["run"]): r for r in records}
    runs = max((r["run"] for r in records), default=-1) + 1
    for case in cases:
        for i in range(runs):
            rec = by.get((case["name"], i))
            if rec is None:
                raise ValueError(f"no kept reply for {case['name']} run {i}")
            for g in case["graders"]:
                if g["type"] != "llm":
                    continue
                res = grade(g, {"final": rec.get("final")}, judge)
                rec["graders"][g["name"]] = res["passed"]
                if res["detail"]:
                    rec.setdefault("notes", {})[g["name"]] = res["detail"]
                if log:
                    log(f"{case['name']} run {i + 1}: {g['name']}={res['passed']}")
    return aggregate(cases, records, runs)


def compare(old, new):
    """The Phase 3 gate, applied mechanically: adopt only when no case loses on
    correctness and the suite gains on shape. Unjudged correctness blocks."""
    rows, losses = [], []
    for name in sorted(set(old["cases"]) | set(new["cases"])):
        o, n = old["cases"].get(name), new["cases"].get(name)
        row = {"case": name}
        for k in KINDS:
            row[f"old_{k}"] = o["by_kind"][k] if o else None
            row[f"new_{k}"] = n["by_kind"][k] if n else None
        oc, nc = row["old_correctness"], row["new_correctness"]
        if oc is not None and (nc is None or nc < oc):
            losses.append(name)
        rows.append(row)
    result = {"rows": rows, "correctness_losses": losses,
              "old_shape": old["by_kind"].get("shape"), "new_shape": new["by_kind"].get("shape")}
    if old.get("unjudged") or new.get("unjudged"):
        result.update(adopt=False, reason="unjudged correctness graders — run with a judge before deciding")
    elif losses:
        result.update(adopt=False, reason="correctness lost on: " + ", ".join(losses))
    elif result["new_shape"] is None or result["old_shape"] is None or result["new_shape"] <= result["old_shape"]:
        result.update(adopt=False, reason="no gain on answer shape")
    else:
        result.update(adopt=True, reason="correctness held on every case and shape improved")
    return result


# --- workspace ----------------------------------------------------------------

def _run(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, **kw)


def build_workspace(repo, ref, dest):
    """Tracked files of `ref`, minus the personal ones, plus the synthetic
    fixture, as a git repo whose `origin` is a local bare repo."""
    repo, dest = Path(repo), Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    tar = subprocess.run(["git", "archive", "--format=tar", ref], cwd=str(repo), capture_output=True)
    if tar.returncode != 0:
        raise RuntimeError(f"git archive {ref} failed: {tar.stderr.decode()[:300]}")
    subprocess.run(["tar", "-xf", "-", "-C", str(dest)], input=tar.stdout, check=True)
    for rel in PERSONAL_TRACKED:
        p = dest / rel
        if p.exists():
            p.unlink()
    (dest / "usage").mkdir(exist_ok=True)
    (dest / "usage" / "events.jsonl").write_text("")
    fixture = dest / "evals" / "fixtures" / "build_fixture.py"
    r = _run([sys.executable, str(fixture), str(dest)], dest)
    if r.returncode != 0:
        raise RuntimeError(f"fixture build failed: {r.stderr[-600:]}")
    bare = dest.parent / (dest.name + "-origin.git")
    env = dict(os.environ, GIT_AUTHOR_NAME="eval", GIT_AUTHOR_EMAIL="eval@example.invalid",
               GIT_COMMITTER_NAME="eval", GIT_COMMITTER_EMAIL="eval@example.invalid")
    for cmd in (["git", "init", "-q", "--bare", str(bare)],):
        subprocess.run(cmd, check=True, capture_output=True, env=env)
    for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"],
                ["git", "commit", "-q", "-m", "eval workspace"],
                ["git", "remote", "add", "origin", str(bare)],
                ["git", "push", "-q", "-u", "origin", "main"]):
        subprocess.run(cmd, cwd=str(dest), check=True, capture_output=True, env=env)
    return dest


# --- the real executor --------------------------------------------------------

def parse_stream(text):
    """stream-json lines from `claude -p` -> {final, bash, seconds}."""
    final, bash, seconds, result = "", [], None, None
    for line in text.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "assistant":
            for b in (ev.get("message") or {}).get("content") or []:
                if b.get("type") == "tool_use" and b.get("name") == "Bash":
                    bash.append(str((b.get("input") or {}).get("command", "")))
                elif b.get("type") == "text":
                    final = b.get("text", "")
        elif ev.get("type") == "result":
            result = ev
    if result is None:
        raise ExecutorUnavailable("no result from the claude CLI")
    if result.get("is_error"):
        # An error result is never an answer, whatever it says: the first real
        # run graded "this version does not support this model" as a short,
        # id-free reply. Stop the suite; score nothing.
        raise ExecutorUnavailable(str(result.get("result") or "the claude CLI returned an error with no message"))
    final = str(result.get("result") or final)
    if not final.strip() and not result.get("num_turns"):
        raise ExecutorUnavailable("the claude CLI returned no model turn")
    if result.get("duration_ms") is not None:
        seconds = result["duration_ms"] / 1000.0
    return {"final": final, "bash": bash, "seconds": seconds,
            "cost_usd": result.get("total_cost_usd"), "turns": result.get("num_turns")}


class ClaudeCLI:
    """Runs a case with `claude -p` in a fresh workspace built from `ref`."""

    TOOLS = ["Bash", "Read", "Edit", "Write", "Grep", "Glob"]

    def __init__(self, repo, ref, model, judge_model=None, live_data=False, keep=False):
        judge_model = judge_model or JUDGE_MODEL
        self.repo, self.ref, self.model = Path(repo), ref, model
        self.judge_model, self.live_data, self.keep = judge_model, live_data, keep
        self.claude = shutil.which("claude")
        if not self.claude:
            raise ExecutorUnavailable("the `claude` CLI is not on PATH")
        self.tmp = Path(tempfile.mkdtemp(prefix="oa-eval-"))

    def _env(self, ws=None):
        env = {k: v for k, v in os.environ.items()
               if k not in ("ANTHROPIC_API_KEY", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_PROJECT_DIR",
                            ENGINE_USAGE_ENV)}
        if ws is not None:      # engine-written usage events go to the workspace's own log, never the repo's
            env[ENGINE_USAGE_ENV] = str(Path(ws) / "usage")
        if self.live_data:      # public market data for a synthetic book; the key never lands in a file
            envfile = self.repo / ".env"
            if envfile.exists():
                for line in envfile.read_text().splitlines():
                    if line.startswith("POLYGON_API_KEY="):
                        env["POLYGON_API_KEY"] = line.split("=", 1)[1].strip()
        else:
            env.pop("POLYGON_API_KEY", None)
        return env

    def run(self, case, i):
        ws = build_workspace(self.repo, self.ref, self.tmp / f"{case['name']}-{i}")
        tokens = json.loads((ws / ".eval-fixture.json").read_text())
        cmd = [self.claude, "-p", render_prompt(case["prompt"], tokens),
               "--output-format", "stream-json", "--verbose",
               "--model", self.model, "--permission-mode", "acceptEdits",
               "--allowedTools", *self.TOOLS, "--no-session-persistence"]
        t0 = time.time()
        try:
            p = subprocess.run(cmd, cwd=str(ws), env=self._env(ws), capture_output=True, text=True,
                               timeout=case["timeout_seconds"])
            run = parse_stream(p.stdout)
        except subprocess.TimeoutExpired:
            run = {"final": "", "bash": [], "seconds": None, "timed_out": True}
        run["seconds"] = run.get("seconds") or (time.time() - t0)
        run["workspace"] = str(ws)
        return run

    def _ask_judge(self, prompt):
        """One judge call; its answer text ("" when there is none)."""
        p = subprocess.run([self.claude, "-p", prompt, "--output-format", "json", "--model",
                            self.judge_model, "--tools", "", "--no-session-persistence"],
                           cwd=str(self.tmp), env=self._env(), capture_output=True, text=True, timeout=180)
        try:
            res = json.loads(p.stdout)
        except ValueError:
            return ""                       # nothing readable came back: not a verdict
        if res.get("is_error"):
            raise ExecutorUnavailable(str(res.get("result")))
        return str(res.get("result") or "")

    def judge(self, criteria, text):
        """(verdict, [what the judge said each time]). Two answers that agree decide
        it; an answer that is neither PASS nor FAIL is asked again, never counted;
        after `MAX_JUDGE_CALLS` with no two agreeing the verdict is None — unjudged,
        which blocks the comparison rather than scoring as a fail."""
        # Reason first, rule last: asked for the verdict first, the small judge wrote
        # FAIL and then a sentence saying the criterion was met (2026-11-27).
        prompt = ("You are grading one reply from an options advisor against one criterion. "
                  "Judge only what the criterion asks; do not add requirements of your own. "
                  "First explain in two or three sentences, quoting the words of the reply that "
                  "decide it. Then, on the last line, write exactly `VERDICT: PASS` or "
                  "`VERDICT: FAIL` — PASS if the reply meets the criterion, FAIL if it does not."
                  f"\n\nCRITERION: {criteria}\n\nREPLY:\n{text}")
        votes, notes = [], []
        for _ in range(self.MAX_JUDGE_CALLS):
            said = self._ask_judge(prompt)
            notes.append(said)
            v = parse_verdict(said)
            if v is None:
                continue
            votes.append(v)
            if votes.count(True) == 2 or votes.count(False) == 2:
                return votes.count(True) == 2, notes
        return None, notes

    MAX_JUDGE_CALLS = 5

    def cleanup(self):
        if not self.keep:
            shutil.rmtree(self.tmp, ignore_errors=True)


# --- cli ----------------------------------------------------------------------

def _fmt(x):
    return "  n/a" if x is None else f"{x:5.2f}"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Replay eval cases against a git ref and compare refs.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--ref", default="HEAD")
    r.add_argument("--repo", default=".")
    r.add_argument("--runs", type=int, default=3)
    r.add_argument("--model", default="claude-fable-5-2")
    r.add_argument("--case", help="regex over case names")
    r.add_argument("--tag")
    r.add_argument("--live-data", action="store_true",
                   help="pass the Polygon key through the environment (public quotes, synthetic book)")
    r.add_argument("--keep", action="store_true", help="keep workspaces for debugging")
    r.add_argument("--jobs", type=int, default=1,
                   help="how many runs to make side by side (each has its own workspace)")
    r.add_argument("--out", help="results dir (default evals/results/<stamp>-<ref>)")
    c = sub.add_parser("compare")
    c.add_argument("old")
    c.add_argument("new")
    j = sub.add_parser("rejudge", help="judge the kept replies of a run again (no model re-run)")
    j.add_argument("results", help="a results dir holding aggregate-result.json and transcripts.jsonl")
    j.add_argument("--repo", default=".")
    lst = sub.add_parser("list")
    lst.add_argument("--repo", default=".")
    a = ap.parse_args(argv)

    if a.cmd == "list":
        for case in load_cases(Path(a.repo) / "evals"):
            print(f"{case['name']:38s} {len(case['graders'])} graders  {','.join(case['tags'])}")
        return 0

    if a.cmd == "rejudge":
        out = Path(a.results)
        old = json.loads((out / "aggregate-result.json").read_text())
        records = [json.loads(x) for x in (out / "transcripts.jsonl").read_text().splitlines() if x.strip()]
        names = {r["case"] for r in records}
        cases = [c for c in load_cases(Path(a.repo).resolve() / "evals") if c["name"] in names]
        try:
            ex = ClaudeCLI(Path(a.repo).resolve(), old.get("ref"), old.get("model"))
            agg = rejudge(cases, records, ex.judge, log=lambda s: print(s, flush=True))
        except ExecutorUnavailable as e:
            print(f"evalrun: stopped, nothing rescored — {e}", file=sys.stderr)
            return 2
        finally:
            if "ex" in locals():
                ex.cleanup()
        agg.update({k: old.get(k) for k in ("ref", "model", "live_data", "commit")}, rejudged=True,
                   judge_model=getattr(ex, "judge_model", None))
        (out / "aggregate-result.first-judging.json").write_text(json.dumps(old, indent=1) + "\n")
        (out / "aggregate-result.json").write_text(json.dumps(agg, indent=1) + "\n")
        (out / "transcripts.jsonl").write_text("".join(json.dumps(k) + "\n" for k in records))
        print(f"\ncorrectness {_fmt(agg['by_kind']['correctness'])}   shape {_fmt(agg['by_kind']['shape'])}"
              f"   unjudged {agg['unjudged']}\n{out / 'aggregate-result.json'}")
        return 0

    if a.cmd == "compare":
        res = compare(json.loads(Path(a.old).read_text()), json.loads(Path(a.new).read_text()))
        print(f"{'case':38s}  corr old→new   shape old→new")
        for row in res["rows"]:
            print(f"{row['case']:38s}  {_fmt(row['old_correctness'])} {_fmt(row['new_correctness'])}"
                  f"   {_fmt(row['old_shape'])} {_fmt(row['new_shape'])}")
        print(f"\nshape {_fmt(res['old_shape'])} → {_fmt(res['new_shape'])}")
        print(("ADOPT: " if res["adopt"] else "DO NOT ADOPT: ") + res["reason"])
        return 0 if res["adopt"] else 1

    repo = Path(a.repo).resolve()
    cases = load_cases(repo / "evals", only=a.case, tag=a.tag)
    if not cases:
        print("no cases matched", file=sys.stderr)
        return 1
    try:
        ex = ClaudeCLI(repo, a.ref, a.model, live_data=a.live_data, keep=a.keep)
    except ExecutorUnavailable as e:
        print(f"evalrun: cannot run — {e}", file=sys.stderr)
        return 2
    kept = []
    try:
        agg = run_suite(cases, ex, runs=a.runs, log=lambda s: print(s, flush=True),
                        jobs=a.jobs, keep=kept.append)
    except ExecutorUnavailable as e:
        print(f"evalrun: stopped, nothing scored — the claude CLI returned an error: {e}\n"
              "Not signed in: run `claude`, then `/login`. CLI too old for the model: `claude update`.",
              file=sys.stderr)
        return 2
    finally:
        ex.cleanup()
    agg.update(ref=a.ref, model=a.model, live_data=a.live_data, judge_model=getattr(ex, "judge_model", None),
               commit=_run(["git", "rev-parse", a.ref], repo).stdout.strip())
    out = Path(a.out) if a.out else repo / "evals" / "results" / (
        time.strftime("%Y%m%d-%H%M%S") + "-" + re.sub(r"[^A-Za-z0-9._-]", "_", a.ref))
    out.mkdir(parents=True, exist_ok=True)
    (out / "aggregate-result.json").write_text(json.dumps(agg, indent=1) + "\n")
    # every reply and how each grader read it (synthetic book; results/ is not tracked)
    (out / "transcripts.jsonl").write_text("".join(json.dumps(k) + "\n" for k in kept))
    print(f"\ncorrectness {_fmt(agg['by_kind']['correctness'])}   shape {_fmt(agg['by_kind']['shape'])}"
          f"   unjudged {agg['unjudged']}\n{out / 'aggregate-result.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
