"""Session-end read-path sweep (audit 2026-08-07, F-B1).

The 2026-07-29 remediation's write-time gates achieved 100% compliance because
they raise inside calls the agent already makes. Its read-time mechanisms —
memory curation, the research staleness sweep, the windowed north star — were
invoked zero times in nine days, because each required the agent to DECIDE to
go look. This module is the trigger: the Stop hook runs it every session end
and prints one line, so the read path becomes a behavior instead of a
capability.

Report-only by contract: it never writes, never raises out of `run_sweep`
(each component degrades to an ERR marker naming itself), and the hook that
calls it keeps its always-exit-0 no-wedge property.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


_DATED = re.compile(r"-\d{4}-\d{2}(?:-\d{2})?$")


def _component(fn):
    """Run one sweep component; an error becomes data, never a crash."""
    try:
        return fn(), None
    except Exception as e:  # a broken sweep must say so, not kill the report
        return None, f"{type(e).__name__}: {e}"


def run_sweep(root=".", today=None):
    """All read-path checks at once. Returns a dict; see format_line."""
    root = Path(root)
    out = {}

    def memory():
        import usermemory
        mem = str(root / "memory")
        issues = usermemory.check_consistency(mem)
        by_kind = {}
        for i in issues:
            by_kind[i["kind"]] = by_kind.get(i["kind"], 0) + 1
        unratified = usermemory.unratified_facts(mem)
        names = [u if isinstance(u, str) else u.get("name", "") for u in unratified]
        # A dated analysis (a gate run, a review) is the advisor's own note: inferred
        # by nature, never hers to confirm. Only standing facts carry her authority
        # (audit 2026-11-24, F-C6: 153 of 174 "unratified" were dated notes).
        dated = [n for n in names if _DATED.search(n)]
        return {
            "consistency_issues": len(issues),
            "consistency_by_kind": by_kind,
            "unratified": len(unratified),
            "awaiting_her": len(names) - len(dated),
            "dated_notes_unratified": len(dated),
            "stale_30d": len(usermemory.stale_facts(mem, 30, today=today)),
        }

    def research():
        import research_index
        chk = research_index.check(str(root / "research"), today=today)
        return {
            "research_expired": len(chk["expired"]),
            "research_unadjudicated": len(chk["unadjudicated_runs"]),
            "research_orphaned": len(chk["orphaned_runs"]),
        }

    def northstar():
        import usagelog
        s = usagelog.summarize(str(root / "usage"))
        return {
            "clean_rate": s["clean_decision_rate"],
            "clean_recent": s["clean_decision_rate_recent"],
            "regression": s["clean_decision_regression"],
        }

    def ledger_counts():
        # The proposal ledger replaced the clean-decision rate as the measure
        # (audit 2026-11-24, F-C3: that rate read 0.0 for weeks, regression False).
        import ledger
        store = str(root / "store")
        return {"ledger_proposals": len(ledger.read_proposals(store)),
                "ledger_scored": len({o.get("proposal_id") for o in ledger.read_outcomes(store)
                                      if not o.get("invalid")}),
                "ledger_problems": len(ledger.verify_chain(store))}

    def rules():
        # her facts the rule inventory names, changed since it was read against them
        # (review pass 7: no tracked test can see a private fact change)
        import ruleinventory
        got = ruleinventory.facts_changed_since_review(root / "memory")
        return {"rule_facts_changed": got["changed"], "rule_facts_missing": got["missing"]}

    for name, fn in (("memory", memory), ("research", research),
                     ("northstar", northstar), ("ledger", ledger_counts), ("rules", rules)):
        data, err = _component(fn)
        if err:
            out[f"{name}_error"] = err
        else:
            out.update(data)
    return out


def format_line(d):
    """One line for the Stop-hook report. Numbers, no adjectives."""
    parts = []
    if "memory_error" in d:
        parts.append(f"memory=ERR({d['memory_error']})")
    else:
        parts.append(f"memory: {d['consistency_issues']} issues, "
                     f"{d['awaiting_her']} awaiting her confirmation "
                     f"(+{d['dated_notes_unratified']} dated notes), {d['stale_30d']} stale>30d")
    if "research_error" in d:
        parts.append(f"research=ERR({d['research_error']})")
    else:
        parts.append(f"research: {d['research_expired']} expired, "
                     f"{d['research_unadjudicated']} unadjudicated")
    if "ledger_error" in d:
        parts.append(f"ledger=ERR({d['ledger_error']})")
    else:
        bad = f", {d['ledger_problems']} RECORD PROBLEM(S)" if d.get("ledger_problems") else ""
        parts.append(f"ledger: {d['ledger_proposals']} on record, {d['ledger_scored']} scored{bad}")
    changed, missing = d.get("rule_facts_changed") or [], d.get("rule_facts_missing") or []
    if changed or missing:
        bits = []
        if changed:
            bits.append(f"{len(changed)} fact{'s' if len(changed) != 1 else ''} changed since "
                        f"the rule inventory was read ({', '.join(changed)})")
        if missing:
            bits.append(f"{len(missing)} named there {'is' if len(missing) == 1 else 'are'} not "
                        f"on file ({', '.join(missing)})")
        parts.append("rules: " + ", ".join(bits))
    return "🧹 read-path sweep — " + " · ".join(parts)


if __name__ == "__main__":
    print(format_line(run_sweep(sys.argv[1] if len(sys.argv) > 1 else ".")))
