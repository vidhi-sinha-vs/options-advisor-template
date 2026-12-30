"""Research staleness + single-copy sweep (audit 2026-07-29, F-A6 / F-A15)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import research_index as ri


def _report(d, name, body="# Title\n\ncontent\n"):
    (d / name).write_text(body)


def test_reports_reads_date_and_refresh(tmp_path):
    _report(tmp_path, "2026-07-14-cohr-fundamentals.md",
            "# COHR\n\n> **Refresh-by: 2026-10-12**\n\nbody\n")
    r = ri.reports(tmp_path)[0]
    assert r["run_date"] == "2026-07-14"
    assert r["slug"] == "cohr-fundamentals"
    assert r["refresh_by"] == "2026-10-12"


def test_undated_report_is_reported_not_assumed_fresh(tmp_path):
    _report(tmp_path, "2026-07-14-cohr-fundamentals.md")
    e = ri.expired(tmp_path, today="2026-07-15")
    assert len(e) == 1
    assert e[0]["refresh_by"] is None
    assert "no Refresh-by" in e[0]["reason"]


def test_expired_report_is_flagged_with_days(tmp_path):
    _report(tmp_path, "2026-01-01-old-thesis.md",
            "# Old\n\n> **Refresh-by: 2026-06-01**\n\nbody\n")
    e = ri.expired(tmp_path, today="2026-07-29")
    assert e[0]["days_overdue"] == 58


def test_current_report_is_not_flagged(tmp_path):
    _report(tmp_path, "2026-07-14-cohr-fundamentals.md",
            "# COHR\n\n> **Refresh-by: 2026-10-12**\n\nbody\n")
    assert ri.expired(tmp_path, today="2026-07-29") == []


def test_orphaned_run_detected_when_subject_appears_nowhere(tmp_path):
    runs = tmp_path / ".runs"
    runs.mkdir()
    (runs / "visa-v-fundamentals.verified.json").write_text(
        json.dumps({"question": "Visa fundamentals pass for a core-LEAP entry",
                    "confirmed": [], "refuted": []}))
    o = ri.orphaned_runs(tmp_path)
    assert len(o) == 1
    assert "HEURISTIC" in o[0]["reason"]


def test_run_with_a_tracked_report_is_not_orphaned(tmp_path):
    runs = tmp_path / ".runs"
    runs.mkdir()
    (runs / "visa-v-fundamentals.verified.json").write_text(
        json.dumps({"question": "Visa fundamentals pass", "confirmed": []}))
    _report(tmp_path, "2026-07-23-visa-fundamentals.md")
    assert ri.orphaned_runs(tmp_path) == []


def test_mangled_filename_still_matches_via_question(tmp_path):
    """The CBRS run's file is named 'cerebras-systems…' — filename match fails."""
    runs = tmp_path / ".runs"
    runs.mkdir()
    (runs / "cerebras-systems-ticker-cbrs.verified.json").write_text(
        json.dumps({"question": "Cerebras Systems (ticker CBRS) fundamentals pass"}))
    _report(tmp_path, "2026-07-25-cbrs-fundamentals.md",
            "# CBRS\n\nCerebras Systems analysis\n")
    assert ri.orphaned_runs(tmp_path) == []


def test_unadjudicated_run_detected(tmp_path):
    runs = tmp_path / ".runs"
    runs.mkdir()
    (runs / "dead-run.claims.json").write_text("{}")
    u = ri.unadjudicated_runs(tmp_path)
    assert u and u[0]["run"] == "dead-run"


def test_verified_run_is_not_unadjudicated(tmp_path):
    runs = tmp_path / ".runs"
    runs.mkdir()
    (runs / "good.claims.json").write_text("{}")
    (runs / "good.verified.json").write_text("{}")
    assert ri.unadjudicated_runs(tmp_path) == []


def test_check_bundles_everything(tmp_path):
    _report(tmp_path, "2026-07-14-x-fundamentals.md")
    c = ri.check(tmp_path, today="2026-07-29")
    assert set(c) == {"expired", "orphaned_runs", "unadjudicated_runs"}


def test_missing_dir_is_not_an_error(tmp_path):
    assert ri.reports(tmp_path / "nope") == []
    assert ri.orphaned_runs(tmp_path / "nope") == []
