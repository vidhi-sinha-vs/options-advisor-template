"""Ingestion gate: validate normalized records, then store them.

Implements the research reliability pattern (analyze -> plan -> validate ->
execute). Claude reads a dropped screenshot/PDF/CSV and emits a list of
normalized records, each tagged with a `record_type` of "position", "trade" or
"snapshot". This module validates that plan and only then writes to the store.

`plan_ingest`  -- non-mutating: returns {valid, errors, completeness}. Show
                  this to the user.
`apply_ingest` -- validates ALL records first; if any is invalid, raises and
                  writes nothing (atomic); otherwise stores every record.

`completeness` (build 2026-10-07) is the per-record "please also send X"
layer: one entry per valid position or trade whose `missing_data_prompt`
is non-empty, carrying the report and the rendered prompt. A fill card
dropped without its entry delta/IV is ASKED for exactly the way a position
screenshot without greeks is — and a recommended gap never raises and never
blocks the store; only datastore's hard validation does.

Snapshots route through this gate too (audit 2026-08-07, F-B4): the surface
built 2026-08-02 sat OUTSIDE plan->validate — this module rejected
record_type='snapshot', so account-value records were written via direct
`save_snapshot` calls with no reviewable plan step. Snapshot ingests also get
`crosscheck_snapshot` run automatically; its result lands in `checks` so the
gap once reconciled by hand is machine-reported.
"""
import usagelog
from completeness import check_position, check_trade, missing_data_prompt
from datastore import (crosscheck_snapshot, save_position, save_snapshot,
                       save_trade, validate_position, validate_snapshot,
                       validate_trade)

_VALIDATORS = {"position": validate_position, "trade": validate_trade,
               "snapshot": validate_snapshot}
_SAVERS = {"position": save_position, "trade": save_trade,
           "snapshot": save_snapshot}
_CHECKERS = {"position": check_position, "trade": check_trade}


def _completeness_entry(index, rt, payload):
    """The soft layer: report + rendered prompt, or None when nothing to ask."""
    checker = _CHECKERS.get(rt)
    if checker is None:
        return None
    report = checker(payload)
    prompt = missing_data_prompt(report)
    if not prompt:
        return None
    return {"index": index, "record_type": rt, "symbol": payload.get("symbol"),
            "report": report, "prompt": prompt}


def _validate_one(rec):
    rt = rec.get("record_type")
    if rt not in _VALIDATORS:
        raise ValueError(f"unknown record_type: {rt!r} "
                         "(expected 'position', 'trade' or 'snapshot')")
    payload = {k: v for k, v in rec.items() if k != "record_type"}
    _VALIDATORS[rt](payload)
    return rt, payload


@usagelog.engine_entry("ingest", "plan", outcome=lambda r: "invalid" if r["errors"] else "ok")
def plan_ingest(records):
    valid, errors, completeness = [], [], []
    for i, rec in enumerate(records):
        try:
            rt, payload = _validate_one(rec)
            valid.append({"record_type": rt, "payload": payload})
        except ValueError as e:
            errors.append({"index": i, "error": str(e), "record": rec})
            continue
        entry = _completeness_entry(i, rt, payload)
        if entry:
            completeness.append(entry)
    return {"valid": valid, "errors": errors, "completeness": completeness}


@usagelog.engine_entry("ingest", "apply")
def apply_ingest(records, store_dir):
    report = plan_ingest(records)
    if report["errors"]:
        msgs = "; ".join(f"[{e['index']}] {e['error']}" for e in report["errors"])
        raise ValueError(f"refusing to ingest: {len(report['errors'])} invalid record(s): {msgs}")
    stored, checks = [], []
    for item in report["valid"]:
        path = _SAVERS[item["record_type"]](item["payload"], store_dir)
        stored.append(str(path))
        if item["record_type"] == "snapshot":
            checks.append({"record": str(path),
                           "crosscheck": crosscheck_snapshot(item["payload"])})
    return {"stored": stored, "checks": checks,
            "completeness": report["completeness"]}
