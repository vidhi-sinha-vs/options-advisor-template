"""Research staleness + single-copy checks (audit 2026-07-29, F-A6 / F-A15).

Two findings this enforces:
  F-A15  0 occurrences of "Refresh-by" across 100,841 B of RESEARCH.md and 0 of
         13 reports in research/. The five fundamentals reports satisfying
         QF-001's HARD GATE on all LEAP entries were undated quarter-snapshots.
         Undated knowledge is a bet wearing a verified badge.
  F-A6   A completed 3-vote run existed only in the gitignored
         research/.runs/ with no tracked report, no memory link and no RESEARCH.md
         mention — F5's single-copy failure recurring from a directory F5's
         backfill never looked at. AUDIT.md also notes no Refresh-by sweep runs
         outside a cairn instance, so this is the sweep.

Pure functions plus filesystem reads. No network.
"""
import os
import re
from datetime import date

_DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)\.md$")
# Tolerates markdown emphasis around the label ("**Refresh-by:** 2026-11-05").
# The first two reports written after this sweep shipped used exactly that form
# and read as "undated" — silent over-reporting that trains a reader to ignore
# the sweep (audit 2026-08-07, F-B12).
_REFRESH = re.compile(r"Refresh-by:?\*{0,2}\s*(\d{4}-\d{2}-\d{2})")


def _today(today=None):
    return date.fromisoformat(today) if isinstance(today, str) else (today or date.today())


def reports(research_dir="research"):
    """Every tracked, dated report with its refresh-by date (None if missing)."""
    out = []
    if not os.path.isdir(research_dir):
        return out
    for name in sorted(os.listdir(research_dir)):
        m = _DATED.match(name)
        if not m:
            continue
        text = open(os.path.join(research_dir, name), encoding="utf-8").read()
        rb = _REFRESH.search(text)
        out.append({"file": name, "slug": m.group(2), "run_date": m.group(1),
                    "refresh_by": rb.group(1) if rb else None})
    return out


def expired(research_dir="research", today=None):
    """Reports past their refresh-by date, or carrying none at all.

    A missing date is reported as `refresh_by: None` rather than treated as
    fresh — that is the whole point of the finding.
    """
    ref = _today(today)
    out = []
    for r in reports(research_dir):
        if r["refresh_by"] is None:
            out.append({**r, "days_overdue": None,
                        "reason": "no Refresh-by date — cannot be known to be current"})
            continue
        try:
            due = date.fromisoformat(r["refresh_by"])
        except ValueError:
            out.append({**r, "days_overdue": None, "reason": "unparseable Refresh-by"})
            continue
        if ref > due:
            out.append({**r, "days_overdue": (ref - due).days,
                        "reason": f"expired {(ref - due).days}d ago"})
    return out


# Words too generic to identify a run.
_STOP = {"context", "question", "decision", "served", "whether", "should",
         "prior", "work", "analysis", "fundamental", "fundamentals", "pass",
         "july", "june", "august", "2026", "2027", "core", "leap", "entry",
         "investor", "holds", "large", "book", "already", "under", "gate",
         "outlook", "cycle", "serving", "watch", "universe", "addition", "as"}


def orphaned_runs(research_dir="research", extra_records=()):
    """Completed harness runs whose findings appear nowhere tracked (F-A6).

    HEURISTIC — confirm by hand before acting. Run filenames are long and
    mangled, so this matches distinctive words from the run's QUESTION against
    every tracked record (report slugs, plus any extra files passed in, e.g.
    RESEARCH.md and BACKLOG.md). A naive filename match produced false positives:
    one run's file is named after the company while its report slug is
    "<ticker>-fundamentals".
    """
    import json as _json
    runs_dir = os.path.join(research_dir, ".runs")
    if not os.path.isdir(runs_dir):
        return []

    corpus = " ".join(r["slug"] for r in reports(research_dir)).lower()
    for path in extra_records:
        try:
            corpus += " " + open(path, encoding="utf-8").read().lower()
        except OSError:
            pass
    # Report bodies too — a run's subject is usually named in its own report.
    for r in reports(research_dir):
        try:
            corpus += " " + open(os.path.join(research_dir, r["file"]),
                                 encoding="utf-8").read().lower()
        except OSError:
            pass

    out = []
    for name in sorted(os.listdir(runs_dir)):
        if not name.endswith(".verified.json"):
            continue
        try:
            q = (_json.load(open(os.path.join(runs_dir, name),
                                 encoding="utf-8")).get("question") or "").lower()
        except Exception:
            q = ""
        words = [w for w in re.split(r"[^a-z0-9]+", q)
                 if len(w) > 3 and w not in _STOP]
        probe = [w for w in dict.fromkeys(words)][:12]
        if probe and not any(w in corpus for w in probe):
            out.append({"run": name, "probe": probe[:5],
                        "reason": ("completed run whose subject appears in no tracked "
                                   "record — HEURISTIC, confirm by hand")})
    return out


def unadjudicated_runs(research_dir="research"):
    """Runs that produced claims but never a verdict — they died mid-verify."""
    runs_dir = os.path.join(research_dir, ".runs")
    if not os.path.isdir(runs_dir):
        return []
    names = os.listdir(runs_dir)
    claims = {n[: -len(".claims.json")] for n in names if n.endswith(".claims.json")}
    verified = {n[: -len(".verified.json")] for n in names if n.endswith(".verified.json")}
    return [{"run": s, "reason": "claims produced but never verified — resume or drop"}
            for s in sorted(claims - verified)]


def check(research_dir="research", today=None):
    """Everything at once, for a curation pass or an audit."""
    return {
        "expired": expired(research_dir, today),
        "orphaned_runs": orphaned_runs(research_dir),
        "unadjudicated_runs": unadjudicated_runs(research_dir),
    }
