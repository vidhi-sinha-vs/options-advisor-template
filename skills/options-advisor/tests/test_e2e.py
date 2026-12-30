"""End-to-end: the full advisor pipeline composes across all modules.

Simulates a session: ingest dropped broker data -> store -> build a candidate ->
run the gates -> get regime defaults -> score it -> learn a user parameter.
"""
import pytest

from datastore import load_positions
from filter import evaluate_candidate
from ingest import apply_ingest
from regime import recommend
from scorecard import expected_value_per_trade
from usermemory import read_index, write_fact


def test_full_advisory_pipeline(tmp_path):
    store = tmp_path / "store"
    mem = tmp_path / "memory"

    # 1. User drops TradeStation data; we normalized it to records and ingest.
    records = [
        {
            "record_type": "position",
            "broker": "tradestation",
            "symbol": "MSFT",
            "instrument": "equity",
            "quantity": 100,
            "as_of": "2026-06-18",
        },
        {
            "record_type": "trade",
            "broker": "tradestation",
            "symbol": "MSFT",
            "action": "buy",
            "instrument": "equity",
            "quantity": 100,
            "price": 430.0,
            "timestamp": "2026-05-01T10:00:00",
        },
    ]
    result = apply_ingest(records, store)
    assert len(result["stored"]) == 2
    assert any(p["symbol"] == "MSFT" for p in load_positions(store))

    # 2. Advise on a covered call against that holding (sideways, normal IV).
    candidate = {
        "symbol": "MSFT",
        "structure": "covered_call",
        "own_business_6_18mo": True,
        "event_within_15d": False,
        "chain_liquid": True,
        "iv_regime": "normal",
        "price_regime": "sideways",
        "assignment_acceptable": True,
    }
    verdict = evaluate_candidate(candidate)
    assert verdict["decision"] == "trade"

    # 3. Regime defaults inform the structure.
    rec = recommend(candidate["price_regime"], candidate["iv_regime"])
    assert rec["delta_range"] == (0.22, 0.37)  # CL-2: widened sideways band

    # 4. Score it (net of costs).
    ev = expected_value_per_trade(p_win=0.7, avg_win=1.0, p_loss=0.3, avg_loss=1.5, costs=0.05)
    assert ev == pytest.approx(0.2)

    # 5. Learn a parameter; it shows up in the always-loaded index.
    write_fact(mem, name="max-single-name-size", description="5% of equity cap", body="stated 2026-06-18")
    assert any(e["name"] == "max-single-name-size" for e in read_index(mem))


def test_pipeline_rejects_a_bad_candidate_end_to_end():
    candidate = {
        "symbol": "ACME",
        "structure": "covered_call",
        "own_business_6_18mo": True,
        "event_within_15d": True,        # earnings window
        "chain_liquid": True,
        "iv_regime": "normal",
        "price_regime": "downtrend",     # and a downtrend
        "assignment_acceptable": True,
    }
    verdict = evaluate_candidate(candidate)
    assert verdict["decision"] == "reject"
    assert len(verdict["reasons"]) == 2
