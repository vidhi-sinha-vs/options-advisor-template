"""Read-path sweep (audit 2026-08-07, F-B1).

Doctrine under test: the sweep is the TRIGGER for the read-time mechanisms the
2026-07-29 remediation shipped without one. It must (a) report real queue
sizes, (b) degrade per component instead of dying, and (c) never write.
All fixtures synthetic.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import sweep
import usermemory
from usagelog import log_event


def _seed(root):
    (root / "usage").mkdir()
    (root / "research").mkdir()
    (root / "memory").mkdir()
    usermemory.write_fact(root / "memory", "a-fact", "desc", "body",
                          source="stated", today="2026-08-01")
    usermemory.write_fact(root / "memory", "b-fact", "desc", "body",
                          source="inferred", today="2026-08-01")
    for i in range(25):
        log_event(root / "usage", user="v", workflow="advise", intent="t",
                  handled="full", ts=f"2026-07-{i + 1:02d}T12:00:00")


def test_sweep_counts_real_queues(tmp_path):
    _seed(tmp_path)
    (tmp_path / "research" / "2026-07-01-old.md").write_text(
        "# old\nRefresh-by: 2026-07-15\n")
    d = sweep.run_sweep(tmp_path, today="2026-08-07")
    assert d["unratified"] == 1                      # b-fact is inferred
    assert d["research_expired"] == 1                # past its refresh date
    assert d["clean_rate"] == 1.0
    assert d["regression"] is False


def test_sweep_degrades_per_component_never_raises(tmp_path):
    # No memory/, no research/, no usage/ at all — every component must
    # degrade to data, and format_line must still render.
    d = sweep.run_sweep(tmp_path / "nowhere", today="2026-08-07")
    line = sweep.format_line(d)
    assert "read-path sweep" in line


def test_sweep_reports_unadjudicated_runs(tmp_path):
    _seed(tmp_path)
    runs = tmp_path / "research" / ".runs"
    runs.mkdir()
    (runs / "dead-run.claims.json").write_text(json.dumps({"claims": []}))
    d = sweep.run_sweep(tmp_path, today="2026-08-07")
    assert d["research_unadjudicated"] == 1


def test_sweep_is_read_only(tmp_path):
    _seed(tmp_path)
    before = sorted(p.name for p in tmp_path.rglob("*") if p.is_file())
    sweep.run_sweep(tmp_path, today="2026-08-07")
    after = sorted(p.name for p in tmp_path.rglob("*") if p.is_file())
    assert before == after


def test_refresh_by_bold_markdown_is_parsed(tmp_path):
    """F-B12: '**Refresh-by:** DATE' read as undated by the first regex."""
    _seed(tmp_path)
    (tmp_path / "research" / "2026-07-30-x.md").write_text(
        "# x\n**Refresh-by:** 2026-11-05\n")
    d = sweep.run_sweep(tmp_path, today="2026-08-07")
    assert d["research_expired"] == 0


def test_the_confirmation_queue_counts_only_what_carries_her_authority(tmp_path):
    """Audit 2026-11-24, F-C6: the nightly line read "173 unratified" for months
    and nothing drained it — because 153 of those were the advisor's own dated
    analyses, which are inferred by nature and never need her word. The queue
    she is asked to clear is the standing facts only; the dated notes are
    reported beside it, not inside it."""
    _seed(tmp_path)                                   # b-fact: inferred, undated → hers to confirm
    for name in ("nvda-gate-run-2026-08-01", "book-review-2026-07"):
        usermemory.write_fact(tmp_path / "memory", name, "desc", "body",
                              source="inferred", today="2026-08-01")
    d = sweep.run_sweep(tmp_path, today="2026-08-07")
    assert d["unratified"] == 3                       # the old total is still reported
    assert d["awaiting_her"] == 1
    assert d["dated_notes_unratified"] == 2
    line = sweep.format_line(d)
    assert "1 awaiting her confirmation" in line and "2 dated notes" in line
    assert "3 unratified" not in line


def test_the_line_reports_the_ledger_not_the_retired_north_star(tmp_path):
    """The clean-decision rate read 0.0 for weeks with its regression flag False
    (F-C3). The measure is now the proposal ledger; the line says how many
    proposals are on record and how many have outcomes, or that there are none."""
    _seed(tmp_path)
    (tmp_path / "store").mkdir()
    d = sweep.run_sweep(tmp_path, today="2026-08-07")
    line = sweep.format_line(d)
    assert "north-star" not in line
    assert "ledger: 0 on record" in line
    import ledger
    ledger.record_proposal(str(tmp_path / "store"), kind="proposal", symbol="NVDA", structure="covered_call",
                           rows=[{"label": "band", "type": "call", "side": "short", "strike": 270.0,
                                  "expiry": "2026-12-18", "p_itm": 0.2}],
                           made_at="2026-08-06T15:00:00Z")
    line = sweep.format_line(sweep.run_sweep(tmp_path, today="2026-08-07"))
    assert "ledger: 1 on record, 0 scored" in line
