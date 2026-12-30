"""Dated-plans sweep: her dated plan items must be machine-swept every scan.

Five recorded misses in four weeks of the duty-without-sweep pattern forced
this build: a tranche date passed
unnoticed, an assignment sat unrecorded 11 days, a written invalidation fired
five closes silently (B-025), a held name sat unsurfaced a week with
active dated plans (G-031), and a fired trigger went unraised two days.
Every plan family given a machine sweep
(B-020, G-030, B-025, QF-016) stopped missing.

Doctrine under test: (1) the registry is a strict key:value fact — nothing is
ever auto-extracted from prose; (2) the sweep is pure and takes `today` as an
argument — no hidden clock; (3) an overdue entry PERSISTS in `overdue` every
sweep until the fact line is edited or removed — resolution is HER edit,
never an auto-clear; (4) output is report-only language, never an order.
ALL fixtures synthetic/hypothetical — never her real plans or dates.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

from screener import parse_dated_plans, dated_plan_sweep, run_scan
import usermemory
from usermemory import write_fact


# --- fixtures (hypothetical registry; today = 2026-08-11 in every sweep) -----

_TODAY = "2026-08-11"

_BODY = (
    "# EXAMPLE registry — hypothetical plans only\n"
    "\n"
    "widgetco-tranche-2: due=2026-08-05, action=review tranche-2 entry per written plan, source=widgetco-entry-plan\n"
    "sleeve-review: due=2026-08-11, action=re-read sleeve sizing note, source=sleeve-sizing-note\n"
    "ladder-check: due=2026-08-13, action=refresh the ladder header, source=recovery-watch\n"
    "quarterly-review: due=2026-09-30, action=quarterly book review, source=quarterly-note\n"
    "hedge-revisit: manual, action=revisit hedge note if the vol regime flips, source=hedge-plan\n"
)


def _sweep(body=_BODY, today=_TODAY, **kw):
    return dated_plan_sweep(parse_dated_plans(body), today, **kw)


# --- (a) parser happy path ---------------------------------------------------

def test_parse_happy_path_skips_comments_and_blanks():
    plans = parse_dated_plans(_BODY)
    assert [p["slug"] for p in plans] == [
        "widgetco-tranche-2", "sleeve-review", "ladder-check",
        "quarterly-review", "hedge-revisit"]
    dated = plans[0]
    assert dated["kind"] == "dated"
    assert dated["due"] == "2026-08-05"
    assert dated["action"] == "review tranche-2 entry per written plan"
    assert dated["source"] == "widgetco-entry-plan"
    manual = plans[-1]
    assert manual["kind"] == "manual"
    assert manual["due"] is None
    assert manual["source"] == "hedge-plan"


def test_parse_normalizes_slug_case():
    plans = parse_dated_plans(
        "Widgetco-Tranche-2: due=2026-08-05, action=review, source=plan")
    assert plans[0]["slug"] == "widgetco-tranche-2"


# --- (b) parser rejections, each naming the line -----------------------------

@pytest.mark.parametrize("body", [
    "remember the widgetco tranche in august",                    # prose line
    "widgetco: due=soon, action=review, source=plan",             # bad date
    "widgetco: due=2026-13-45, action=review, source=plan",       # bad date
    "widgetco: due=2026-08-05, source=plan",                      # missing action
    "widgetco: due=2026-08-05, action=review",                    # missing source
    "widgetco: action=review, source=plan",                       # neither due nor manual
    "widgetco: manual, due=2026-08-05, action=review, source=plan",  # both
    "widgetco: due=2026-08-05, action=review, source=plan, extra=1",  # unknown key
    "widgetco: due=2026-08-05, due=2026-08-06, action=review, source=plan",  # dup key
])
def test_malformed_line_raises_naming_it(body):
    with pytest.raises(ValueError) as exc:
        parse_dated_plans(body)
    assert "widgetco" in str(exc.value) or "line 1" in str(exc.value)


def test_duplicate_slug_raises():
    body = ("widgetco: due=2026-08-05, action=review, source=plan\n"
            "widgetco: due=2026-08-06, action=review again, source=plan\n")
    with pytest.raises(ValueError, match="appears twice"):
        parse_dated_plans(body)


def test_error_names_the_offending_line_number():
    body = ("widgetco: due=2026-08-05, action=review, source=plan\n"
            "sleeve: due=nope, action=review, source=plan\n")
    with pytest.raises(ValueError) as exc:
        parse_dated_plans(body)
    assert "sleeve" in str(exc.value) and "line 2" in str(exc.value)


def test_never_auto_extracts_from_prose():
    """A prose body raises — the sweep must never silently invent plan items."""
    with pytest.raises(ValueError):
        parse_dated_plans("she plans to add a tranche on 2026-08-20 maybe")


# --- (c) sweep bucketing -----------------------------------------------------

def test_bucketing_with_default_window():
    out = _sweep()
    assert [e["slug"] for e in out["overdue"]] == ["widgetco-tranche-2"]
    assert [e["slug"] for e in out["due_today"]] == ["sleeve-review"]
    assert [e["slug"] for e in out["upcoming"]] == ["ladder-check"]
    assert [e["slug"] for e in out["manual"]] == ["hedge-revisit"]
    assert out["counts"] == {"overdue": 1, "due_today": 1, "upcoming": 1,
                             "manual": 1, "beyond_window": 1, "total": 5}


def test_due_today_boundary_is_due_today_not_overdue_or_upcoming():
    out = _sweep("x: due=2026-08-11, action=review, source=plan")
    assert out["overdue"] == [] and out["upcoming"] == []
    assert [e["slug"] for e in out["due_today"]] == ["x"]


def test_overdue_day_counts_and_most_overdue_first():
    body = ("older: due=2026-07-30, action=review, source=plan\n"
            "newer: due=2026-08-09, action=review, source=plan\n")
    out = _sweep(body)
    assert [e["slug"] for e in out["overdue"]] == ["older", "newer"]
    assert out["overdue"][0]["days_overdue"] == 12
    assert out["overdue"][1]["days_overdue"] == 2


def test_upcoming_window_boundary_and_parameter():
    body = ("edge: due=2026-08-14, action=review, source=plan\n"    # today+3
            "past-edge: due=2026-08-15, action=review, source=plan\n")  # today+4
    out = _sweep(body)                                # default N=3
    assert [e["slug"] for e in out["upcoming"]] == ["edge"]
    assert out["upcoming"][0]["days_until"] == 3
    assert out["counts"]["beyond_window"] == 1
    wide = _sweep(body, upcoming_days=4)
    assert [e["slug"] for e in wide["upcoming"]] == ["edge", "past-edge"]


def test_manual_entries_are_listed_unswept():
    out = _sweep("h: manual, action=revisit if regime flips, source=hedge-plan")
    assert out["overdue"] == [] and out["due_today"] == [] and out["upcoming"] == []
    m = out["manual"][0]
    assert m["slug"] == "h"
    assert m["reminder"] == "unswept — check by hand"


# --- (d) overdue persists until HER edit, never auto-clears ------------------

def test_overdue_entry_persists_across_repeated_sweeps():
    """Pure function, no state: the same fact line reads overdue on EVERY
    sweep — only editing/removing the line resolves it (her edit)."""
    first = _sweep()
    again = _sweep()
    assert first == again
    assert [e["slug"] for e in again["overdue"]] == ["widgetco-tranche-2"]
    msg = again["overdue"][0]["message"]
    assert "edited or removed" in msg
    assert "her edit" in msg.lower()


def test_no_hidden_clock_today_is_an_argument():
    """Same registry, different `today` passed in -> different buckets."""
    out = _sweep(today="2026-08-05")
    assert out["overdue"] == []
    assert [e["slug"] for e in out["due_today"]] == ["widgetco-tranche-2"]


# --- (e) report-only language ------------------------------------------------

def test_output_carries_no_order_language():
    """Report only — mirrors the recovery-watch banned-words pattern."""
    import re as _re
    text = json.dumps(_sweep(), default=str)
    for banned in (r"\bsell now\b", r"\bbuy now\b", r"\bplace\b", r"\broute\b",
                   r"\bexecute the\b", r"\benter\b", r"\bexit now\b",
                   r"\bgreen ?light\b", r"\bgo\b"):
        assert not _re.search(banned, text, _re.IGNORECASE), \
            f"banned order language {banned!r} in dated-plans output"


# --- (f) run_scan wiring + stamp ---------------------------------------------

def _ctx(symbol, **over):
    c = {"symbol": symbol, "price_regime": "sideways", "iv_regime": "normal",
         "chain_liquid": True, "iv30": 0.5, "hv30": 0.3, "return_20d": 0.01,
         "spot": 100.0}
    c.update(over)
    return c


def test_run_scan_dated_plans_block_and_stamp(tmp_path):
    write_fact(str(tmp_path / "mem"), "dated-plans", "dated plan registry",
               _BODY, source="stated")
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 memory_dir=str(tmp_path / "mem"),
                 context_fn=lambda s: _ctx(s), today=_TODAY,
                 news_fn=lambda *a, **k: [])
    block = r["dated_plans"]
    assert block["available"] is True
    assert [e["slug"] for e in block["overdue"]] == ["widgetco-tranche-2"]
    assert block["updated"]                       # registry age stays visible
    stamp = json.loads((tmp_path / "store" / "scan" / "last_scan.json").read_text())
    assert "dated_plans" in stamp, "additive stamp key missing (QF-015 precedent)"
    assert stamp["dated_plans"]["available"] is True


def test_run_scan_missing_fact_reports_unavailable_naming_it(tmp_path):
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 memory_dir=str(tmp_path / "mem"),
                 context_fn=lambda s: _ctx(s), today=_TODAY,
                 news_fn=lambda *a, **k: [])
    block = r["dated_plans"]
    assert block["available"] is False
    assert "dated-plans" in block["reason"]       # names the fact
    assert "ranked" in r                          # the scan still ran
    assert "dated_plans" in r["lens_status"]["unavailable"]


def test_run_scan_malformed_fact_reports_unavailable_and_scan_survives(tmp_path):
    # Direct write bypassing write_fact's parser gate (F-B5): the scan-time
    # degradation path stays as defense in depth for bodies arriving outside
    # the gate (hand edits, older clones).
    mem = tmp_path / "mem"
    mem.mkdir(parents=True, exist_ok=True)
    (mem / "dated-plans.md").write_text(
        "---\nname: dated-plans\ndescription: dated plan registry\n"
        "type: parameter\nsource: stated\ncreated: 2026-08-11\n"
        "updated: 2026-08-11\n---\n\n"
        "widgetco: due=soon, action=review, source=plan\n")
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 memory_dir=str(mem),
                 context_fn=lambda s: _ctx(s), today=_TODAY,
                 news_fn=lambda *a, **k: [])
    block = r["dated_plans"]
    assert block["available"] is False
    assert "dated-plans" in block["reason"] and "widgetco" in block["reason"]
    assert "ranked" in r


def test_run_scan_without_fact_rest_of_scan_is_byte_identical(tmp_path):
    """The B-027 convention: the sweep is reporting machinery — with no fact,
    every other block of the scan output is byte-for-byte what it was
    (only `dated_plans` itself and `lens_status`, which records the
    availability, may differ)."""
    outs, dirs = {}, {}
    for label, body in (("with", _BODY), ("without", None)):
        store, mem = tmp_path / label / "store", tmp_path / label / "mem"
        dirs[label] = (str(store), str(mem))
        if body is not None:
            write_fact(str(mem), "dated-plans", "dated plan registry", body,
                       source="stated")
        outs[label] = run_scan(["AAPL"], store_dir=str(store),
                               memory_dir=str(mem),
                               context_fn=lambda s: _ctx(s), today=_TODAY,
                               news_fn=lambda *a, **k: [])
    assert outs["with"]["dated_plans"]["available"] is True
    assert outs["without"]["dated_plans"]["available"] is False

    def dump(label, key):
        # Normalize the per-label tmp paths that unavailable-fact reasons
        # embed ("... not found in <memory_dir>/") — test scaffolding, not
        # scan output.
        text = json.dumps(outs[label].get(key), sort_keys=True, default=str)
        store, mem = dirs[label]
        return text.replace(store, "<store>").replace(mem, "<mem>")

    keys = set(outs["with"]) | set(outs["without"])
    for key in sorted(keys - {"dated_plans", "lens_status"}):
        assert dump("with", key) == dump("without", key), \
            f"{key} changed when the dated-plans fact appeared — the sweep " \
            "must never feed the scan"


# --- (g) F-B5 write gate -----------------------------------------------------

def test_dated_plans_body_gate_refuses_prose_at_write(tmp_path):
    with pytest.raises(ValueError, match="dated-plans.*parser"):
        usermemory.write_fact(tmp_path, "dated-plans", "d",
                              "add a tranche sometime around late August",
                              source="stated")
    assert not (tmp_path / "dated-plans.md").exists()
    usermemory.write_fact(
        tmp_path, "dated-plans", "d",
        "# hypothetical\nwidgetco: due=2026-08-20, action=review, source=plan",
        source="stated")
    assert (tmp_path / "dated-plans.md").exists()


# --- QF-048: daily-close triggers are never manual lines ---

def test_manual_line_with_daily_close_level_is_refused():
    body = ("widget-t3: manual, action=buy tranche 3 on a daily close back above the "
            "100 shelf OR a held retest of ~90, source=widget-plan\n")
    with pytest.raises(ValueError) as e:
        parse_dated_plans(body)
    msg = str(e.value)
    assert "widget-t3" in msg and "price-levels" in msg and "QF-048" in msg


def test_manual_line_pointing_at_price_levels_and_dated_lines_still_parse():
    body = ("widget-pair: manual, action=manage the pair - a close below 90 = exit "
            "conversation per the price-levels line, source=widget-plan\n"
            "widget-t3: due=2026-01-05, action=review tranche 3 if a daily close "
            "above 100 held, source=widget-plan\n"
            "hedge-revisit: manual, action=revisit hedge note if the vol regime "
            "flips, source=hedge-plan\n")
    plans = parse_dated_plans(body)
    assert [p["slug"] for p in plans] == ["widget-pair", "widget-t3", "hedge-revisit"]
