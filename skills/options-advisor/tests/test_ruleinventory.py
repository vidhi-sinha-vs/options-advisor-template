"""The rule inventory is held to her files and to the code (2026-11-27).

Doctrine under test: `advise` enforces or DECLARES every standing rule of hers
that bears on a new call, put or roll. The declared list used to be kept by
hand; the sixth review found three rules missing from it in one pass. These
tests are the completeness check that review asked for:

* every row quoted from `reference/RISK-LEVELS.md` appears there word for word,
  and every rule-bearing line of its in-scope sections is covered by a row —
  so a rule added to the file fails here until it is listed;
* every declared row points at an entry of `advise._NOT_APPLIED`, and every
  entry of that table is in the inventory — neither list can grow alone;
* every enforced row names a status the code actually reports;
* every fact a row or a declared entry names is in the tracked memory index,
  and every function a declared entry tells the model to call exists.
"""
import importlib
import re
from pathlib import Path

import pytest

import advise
import ruleinventory as inv

SKILL = Path(__file__).resolve().parents[1]
REPO = SKILL.parents[1]
RISK_LEVELS = (SKILL / inv.RISK_LEVELS).read_text()

# the sections of the file whose lines are rules for the structures the checks cover
SECTIONS = {"### Level 1": "list", "### Level 2": "list", "### Level 3": "list",
            "## Market-Condition Gates": "table", "## Moving Between Levels": "list",
            "## Execution Rules": "list"}


def rule_lines():
    """(line number, text) for every rule-bearing line of the in-scope sections:
    a bullet or a numbered line, or a row of the market-condition table."""
    out, kind = [], None
    for i, line in enumerate(RISK_LEVELS.splitlines(), 1):
        if line.startswith("#"):
            kind = next((v for k, v in SECTIONS.items() if line.startswith(k)), None)
            continue
        if kind == "table":
            if line.startswith("| ") and not line.startswith(("| Condition", "|---")):
                out.append((i, line))
        elif kind == "list" and re.match(r"^\s*(-|\d+a?\.)\s", line):
            out.append((i, line))
    return out


def test_the_table_is_well_formed():
    ids = [r["id"] for r in inv.RULES]
    assert len(ids) == len(set(ids))
    for r in inv.RULES:
        assert r["how"] in inv.HOWS, r["id"]
        assert set(r["kinds"]) <= set(inv.KINDS), r["id"]
        assert r["where"], r["id"]
        assert r["source"] == inv.RISK_LEVELS or r["source"].startswith("fact ") \
            or r["source"] == "her facts that name the symbol", r["id"]
        # a row from a private fact carries no quote; a row from the tracked file must
        assert bool(r["quote"]) == (r["source"] == inv.RISK_LEVELS), r["id"]


def test_every_quote_is_in_the_file_word_for_word():
    for r in inv.RULES:
        if r["quote"]:
            assert any(r["quote"] in line for line in RISK_LEVELS.splitlines()), (
                f"{r['id']}: its quote is no longer in {inv.RISK_LEVELS} — the rule's wording "
                "changed; re-read it and bring the row and the code in line")


def test_every_rule_line_of_the_file_is_covered_by_a_row():
    quotes = [r["quote"] for r in inv.RULES if r["quote"]]
    lines = rule_lines()
    assert len(lines) >= 30                                   # the sections were found
    bare = [(i, line[:90]) for i, line in lines if not any(q in line for q in quotes)]
    assert bare == [], (
        f"{inv.RISK_LEVELS} has rule lines with no row in scripts/ruleinventory.py: {bare} — "
        "list each as enforced, declared, stricter or said before it is relied on")


def test_declared_rows_and_the_declared_table_cover_each_other():
    table = {x["rule"]: x for rules in advise._NOT_APPLIED.values() for x in rules}
    listed = inv.declared()
    assert set(listed) <= set(table), (
        f"declared in the inventory, missing from advise._NOT_APPLIED: {set(listed) - set(table)}")
    assert set(table) <= set(listed), (
        f"in advise._NOT_APPLIED with no inventory row: {set(table) - set(listed)}")
    for x in table.values():
        assert set(advise._NOT_APPLIED_KEYS) <= set(x) and all(x[k] for k in advise._NOT_APPLIED_KEYS)
    # the table is keyed by the kind of structure, and a rule is listed once
    assert set(advise._NOT_APPLIED) == {"put", "call", "both"}
    every = [x["rule"] for rules in advise._NOT_APPLIED.values() for x in rules]
    assert len(every) == len(set(every))


def test_an_enforced_row_names_a_status_the_code_reports():
    source = (SKILL / "scripts" / "advise.py").read_text() + (SKILL / "scripts" / "readout.py").read_text()
    for r in inv.RULES:
        if r["how"] in ("enforced", "stricter"):
            assert r["where"] in advise._STATUSES or r["where"] in inv.GATE_ONLY_STATUSES, r["id"]
            assert f'"{r["where"]}"' in source, r["id"]
    for status in inv.GATE_ONLY_STATUSES:
        assert f'"status": "{status}"' in source
    # each "untested" status the notes lean on exists too
    for status in ("not_tested_breakeven", "not_tested_pacing", "not_tested_rent_floor",
                   "not_tested_loss_line", "not_tested_buying_power", "not_tested_iv_percentile",
                   "not_tested_cluster_cap"):
        assert status in advise._STATUSES


def test_every_fact_named_is_in_the_tracked_index():
    index = REPO / "memory" / "INDEX.md"
    if not index.exists() or index.stat().st_size < 200:
        pytest.skip("no memory index in this checkout (an eval workspace)")
    text = index.read_text()
    named = set(inv.fact_names())
    for x in (e for rules in advise._NOT_APPLIED.values() for e in rules):
        named |= set(re.findall(r"fact ([a-z0-9][a-z0-9-]+)", x["source"] + " " + x["how"]))
    missing = sorted(n for n in named if f"({n}.md)" not in text and f"[{n}]" not in text
                     and f"`{n}`" not in text and not re.search(rf"\b{re.escape(n)}\b", text))
    assert missing == [], f"facts named by the inventory or a declared rule, not in the index: {missing}"


def test_every_function_a_declared_rule_names_exists():
    for x in (e for rules in advise._NOT_APPLIED.values() for e in rules):
        for mod, fn in re.findall(r"\b(datastore|marketdata|advise|bookrisk|readout)\.([a-z_]+)\b",
                                  x["how"]):
            assert hasattr(importlib.import_module(mod), fn), f"{x['rule']}: {mod}.{fn}"


def test_no_row_from_a_private_fact_carries_a_figure_or_a_holding():
    tickers = re.compile(r"\b[A-Z]{3,5}\b")
    allowed = {"IV", "CSP", "CSPs", "GTC", "PMCC", "ONE", "NOTHING", "DECLARES", "ALL"}
    for r in inv.RULES:
        if r["source"] != inv.RISK_LEVELS:
            text = f'{r["id"]} {r["where"]} {r["note"]}'
            assert not re.search(r"\$\s?\d|\d{2,}%|\d,\d{3}", text), r["id"]
            assert not (set(tickers.findall(text)) - allowed), (r["id"], tickers.findall(text))


# ---- review pass 7 (2026-11-27): the line test above sees a new bullet in six
# sections and nothing else — not a sentence added to a line, not another
# section, not the header. The whole file is pinned instead: ANY change to it
# fails here until the inventory has been re-read against it.

def test_the_rules_file_is_the_one_the_inventory_was_read_against():
    import hashlib
    digest = hashlib.sha256(RISK_LEVELS.encode()).hexdigest()
    assert digest == inv.REVIEWED_SHA256, (
        f"{inv.RISK_LEVELS} has changed since the rule inventory was read against it "
        f"({inv.REVIEWED_ON}). Re-read the change against scripts/ruleinventory.py and "
        "advise._NOT_APPLIED — a rule added to any line or section needs a row — then set "
        f"REVIEWED_SHA256 = {digest!r} and REVIEWED_ON.")


def test_rules_outside_the_six_sections_have_rows_too():
    ids = inv.by_id()
    assert "level_is_a_ceiling" in ids and "overwrite_a_long_call_when_momentum_breaks" in ids


def test_her_facts_changed_since_the_review_are_named(tmp_path):
    def fact(name, updated, typ="parameter"):
        (tmp_path / f"{name}.md").write_text(
            f"---\nname: {name}\ndescription: d\ntype: {typ}\nsource: stated\n"
            f"created: 2026-07-01\nupdated: {updated}\n---\n\nx\n")
    for name in inv.fact_names():
        fact(name, "2026-11-01")
    assert inv.facts_changed_since_review(tmp_path) == {"changed": [], "missing": []}
    fact("overwrite-roll-budget", "2099-01-01")
    (tmp_path / "ivp-coverage-binding.md").unlink()
    got = inv.facts_changed_since_review(tmp_path)
    assert got == {"changed": ["overwrite-roll-budget"], "missing": ["ivp-coverage-binding"]}


def test_the_session_end_line_says_when_a_rule_fact_changed_after_the_review(tmp_path):
    import sweep
    quiet = sweep.format_line({"memory_error": "x", "research_error": "x", "ledger_error": "x",
                               "rule_facts_changed": [], "rule_facts_missing": []})
    assert "rules:" not in quiet
    loud = sweep.format_line({"memory_error": "x", "research_error": "x", "ledger_error": "x",
                              "rule_facts_changed": ["overwrite-roll-budget"],
                              "rule_facts_missing": ["ivp-coverage-binding"]})
    assert "rules: 1 fact changed since the rule inventory was read (overwrite-roll-budget)" in loud
    assert "1 named there is not on file (ivp-coverage-binding)" in loud
