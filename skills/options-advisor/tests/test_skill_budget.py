"""The skill file's own budget and pointers (audit 2026-11-24, F-C1, F-C7).

Doctrine under test: SKILL.md grew from 13 KB to 57 KB in five months and sat
at 603 lines against a 500-line guardrail nothing enforced, and it named two
memory facts that did not exist and restated rules that had since changed.
Three mechanical checks so that cannot recur: a line cap, every fact it names
exists in the tracked index, and every `module.function` it names exists in
`scripts/`. Reads the tracked index for NAMES only.
"""
import importlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SKILL = ROOT / "skills" / "options-advisor" / "SKILL.md"
INDEX = ROOT / "memory" / "INDEX.md"
SCRIPTS = ROOT / "skills" / "options-advisor" / "scripts"
MAX_LINES = 200


def _text():
    return SKILL.read_text()


def test_skill_stays_under_its_line_cap():
    n = len(_text().splitlines())
    assert n <= MAX_LINES, (
        f"SKILL.md is {n} lines; the cap is {MAX_LINES}. Move a reporting duty into "
        "scripts/readout.py, a rule into a memory fact, history into BACKLOG.md — or "
        "remove something. Do not raise the cap to make room.")


def test_the_guardrails_are_still_there():
    """The line cap must never be met by deleting a guardrail."""
    text = _text()
    for needle in ("Advice only", "A reject is a reject", "Never guess data", "Her rules bind",
                   "Provenance", "Privacy", "CONFIRMED earnings date", "never called clean",
                   "her word clears it", "never bypass", "Never widen the band",
                   "memory/INDEX.md", "company's own notice", "Never stage a stray"):
        assert needle in text, f"guardrail text missing from SKILL.md: {needle!r}"


def test_every_path_the_skill_names_exists():
    missing = []
    for rel in set(re.findall(r"`((?:reference|scripts)/[A-Za-z0-9_.\-]+\.(?:md|py|sh))`", _text())):
        base = ROOT / "skills" / "options-advisor" / rel
        if not base.exists():
            missing.append(rel)
    for rel in ("LOOP.md", "BACKLOG.md", ".claude/workflows/deep-research.js"):
        if rel in _text() and not (ROOT / rel).exists():
            missing.append(rel)
    assert not missing, f"SKILL.md names files that do not exist: {sorted(missing)}"


def test_no_line_is_a_paragraph_of_rules():
    longest = max(len(l) for l in _text().splitlines() if not l.startswith(("description:", "|")))
    assert longest <= 110, f"a {longest}-character prose line: rules buried mid-paragraph get skipped"


def _facts_named():
    section = _text().split("## Her rules live in facts", 1)[1].split("\n## ", 1)[0]
    names = set(re.findall(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`", section))
    return {n for n in names if not n.endswith((".md", ".py"))}


def test_every_fact_the_skill_names_exists():
    indexed = set(re.findall(r"(?m)^- \[([^\]]+)\]", INDEX.read_text()))
    named = _facts_named()
    assert len(named) >= 20
    missing = sorted(named - indexed)
    assert not missing, f"SKILL.md names facts that are not in memory/INDEX.md: {missing}"


def test_every_function_the_skill_names_exists():
    modules = {p.stem for p in SCRIPTS.glob("*.py")}
    missing = []
    for mod, attr in set(re.findall(r"`?\b([a-z_]+)\.([a-z_][a-z0-9_]*)\b", _text())):
        if mod not in modules or attr in ("py", "md", "sh", "json", "jsonl"):
            continue                      # a file name such as scripts/privacy.py, not a call
        if not hasattr(importlib.import_module(mod), attr):
            missing.append(f"{mod}.{attr}")
    assert not missing, f"SKILL.md names functions that do not exist: {sorted(missing)}"


def test_the_skill_does_not_restate_her_numbers():
    """A rule's value lives in its fact. A percentage or a cap written here
    would drift from the fact the way the rent floor and the pacing caps did."""
    body = _text().split("\n---\n", 1)[1]
    assert not re.search(r"\b\d+(\.\d+)?\s?%", body), "a percentage is restated in SKILL.md"
    assert not re.search(r"\b0\.\d{2}\b", body), "a delta or ratio is restated in SKILL.md"
