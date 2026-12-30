"""Snapshot ingestion through the gate + cross-total (audit 2026-08-07, F-B4).

Doctrine under test:
  - snapshots route through plan->validate->execute like every other record
    (they were structurally outside it — ingest.py rejected the type);
  - the cross-total a re-mark once did BY HAND (breakdown vs sidebar,
    a small gap reconciled in a prose note) is machine-reported;
  - every live account identifier can hold a snapshot (some could not);
  - open equity records are no longer invisible to check_freshness.
All fixtures synthetic.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

from datastore import crosscheck_snapshot, validate_snapshot
from ingest import apply_ingest, plan_ingest
from portfolio import check_freshness


def snap(**over):
    rec = {"record_type": "snapshot", "broker": "robinhood",
           "as_of": "2026-08-07", "total_value": 100000.0, "source": "sidebar"}
    rec.update(over)
    return rec


def test_snapshot_routes_through_the_ingest_gate(tmp_path):
    result = apply_ingest([snap()], tmp_path)
    assert len(result["stored"]) == 1
    assert "snapshots" in result["stored"][0]


def test_malformed_snapshot_is_caught_at_plan_time(tmp_path):
    report = plan_ingest([snap(total_value=-5)])
    assert len(report["errors"]) == 1


def test_all_six_account_identifiers_can_snapshot():
    for broker in ("fidelity", "fidelity-blink", "fidelity-hsa",
                   "fidelity-roth", "robinhood", "tradestation"):
        validate_snapshot(snap(broker=broker, record_type="snapshot"))


def test_unknown_broker_is_still_refused():
    with pytest.raises(ValueError, match="broker"):
        validate_snapshot(snap(broker="etrade"))


def test_crosscheck_reports_the_gap(tmp_path):
    result = apply_ingest(
        [snap(components={"cash": 40000.0, "equities": 59873.59})], tmp_path)
    chk = result["checks"][0]["crosscheck"]
    assert chk["available"] is True
    assert chk["gap"] == 126.41
    assert chk["within_tolerance"] is False   # 0.126% > 0.1% default


def test_crosscheck_within_tolerance():
    chk = crosscheck_snapshot(snap(components={"cash": 100010.0}))
    assert chk["within_tolerance"] is True and chk["gap"] == -10.0


def test_crosscheck_unavailable_without_components_never_passes_silently():
    chk = crosscheck_snapshot(snap())
    assert chk["available"] is False
    assert "not computable" in chk["reason"]


def test_non_numeric_component_is_refused():
    with pytest.raises(ValueError, match="components"):
        validate_snapshot(snap(components={"cash": "a lot"}))


# --- F-B4: equity freshness -------------------------------------------------

def _equity(as_of):
    return {"broker": "fidelity-hsa", "symbol": "MSFT", "instrument": "equity",
            "quantity": 10, "as_of": as_of}


def test_stale_open_equity_now_warns():
    w = check_freshness([_equity("2026-07-16")], today="2026-08-07")
    assert len(w) == 1
    assert w[0]["instrument"] == "equity"
    assert "confirm holdings" in w[0]["message"]


def test_recent_equity_stays_quiet_at_the_laxer_threshold():
    assert check_freshness([_equity("2026-08-01")], today="2026-08-07") == []


def test_closed_equity_still_ignored():
    closed = {**_equity("2026-06-01"), "quantity": 0}
    assert check_freshness([closed], today="2026-08-07") == []
