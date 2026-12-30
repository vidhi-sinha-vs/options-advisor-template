"""Tests for the ingestion gate (scripts/ingest.py).

Implements the research reliability pattern: validate a plan artifact (the
normalized records Claude extracts from a dropped screenshot/PDF/CSV) BEFORE
mutating the store. Never partially apply an invalid batch.
"""
import pytest

from ingest import apply_ingest, plan_ingest
from datastore import load_positions, load_trades


def pos(**ov):
    rec = {
        "record_type": "position",
        "broker": "tradestation",
        "symbol": "MSFT",
        "instrument": "equity",
        "quantity": 100,
        "as_of": "2026-06-18",
    }
    rec.update(ov)
    return rec


def trade(**ov):
    rec = {
        "record_type": "trade",
        "broker": "tradestation",
        "symbol": "MU",
        "action": "sell_to_open",
        "instrument": "equity",
        "quantity": 100,
        "price": 130.0,
        "timestamp": "2026-06-10T14:32:00",
    }
    rec.update(ov)
    return rec


def test_plan_separates_valid_and_invalid_and_writes_nothing(tmp_path):
    bad = pos()
    del bad["symbol"]
    report = plan_ingest([pos(), bad])
    assert len(report["valid"]) == 1
    assert len(report["errors"]) == 1
    assert load_positions(tmp_path) == []  # nothing written


def test_apply_stores_valid_records_and_returns_paths(tmp_path):
    result = apply_ingest([pos(), trade()], tmp_path)
    assert len(result["stored"]) == 2
    assert len(load_positions(tmp_path)) == 1
    assert len(load_trades(tmp_path)) == 1


def test_apply_is_atomic_refuses_partial_on_any_invalid(tmp_path):
    bad = trade()
    del bad["price"]
    with pytest.raises(ValueError):
        apply_ingest([pos(), bad], tmp_path)
    # store untouched
    assert load_positions(tmp_path) == []
    assert load_trades(tmp_path) == []


def test_unknown_record_type_is_an_error(tmp_path):
    report = plan_ingest([{"record_type": "mystery"}])
    assert len(report["errors"]) == 1


# --- entry greeks on option trades (B: entry-greeks-on-trades, 2026-10-07) ----
#
# The gate surfaces the completeness prompt for each record it validates, so a
# fill card dropped without its delta/IV is ASKED for the way a position
# screenshot without greeks is — and a recommended gap never blocks the store.

def _opt_trade(action="sell_to_open", **opt):
    o = {"type": "call", "strike": 130.0, "expiration": "2027-01-15", "side": "short"}
    o.update(opt)
    return trade(symbol="NVDA", instrument="option", action=action, quantity=1,
                 price=3.20, option=o)


def test_plan_ingest_surfaces_the_trade_prompt_without_raising(tmp_path):
    report = plan_ingest([_opt_trade()])
    assert report["errors"] == []
    assert len(report["valid"]) == 1
    (entry,) = report["completeness"]
    assert entry["record_type"] == "trade"
    assert entry["symbol"] == "NVDA"
    assert entry["report"]["kind"] == "trade"
    assert "option.delta" in {m["field"] for m in entry["report"]["recommended_missing"]}
    assert "model = estimate" in entry["prompt"]
    assert load_trades(tmp_path) == []        # plan is still non-mutating


def test_apply_ingest_stores_the_fill_and_surfaces_the_prompt(tmp_path):
    result = apply_ingest([_opt_trade()], tmp_path)
    assert len(result["stored"]) == 1
    assert len(load_trades(tmp_path)) == 1
    (entry,) = result["completeness"]
    assert entry["record_type"] == "trade"
    assert "delta" in entry["prompt"]


def test_closing_trade_raises_no_completeness_entry(tmp_path):
    report = plan_ingest([_opt_trade("buy_to_close")])
    assert report["errors"] == []
    assert report["completeness"] == []


def test_complete_open_trade_raises_no_completeness_entry(tmp_path):
    report = plan_ingest([_opt_trade(delta=0.31, iv=0.42, greeks_source="broker")])
    assert report["errors"] == []
    assert report["completeness"] == []


def test_invalid_greeks_source_is_an_ingest_error(tmp_path):
    report = plan_ingest([_opt_trade(delta=0.31, greeks_source="vibes")])
    assert len(report["errors"]) == 1
    assert "greeks_source" in report["errors"][0]["error"]
    with pytest.raises(ValueError):
        apply_ingest([_opt_trade(delta=0.31, greeks_source="vibes")], tmp_path)
    assert load_trades(tmp_path) == []


def test_position_completeness_is_surfaced_the_same_way(tmp_path):
    bare = pos(symbol="NVDA", instrument="option", quantity=-1,
               option={"type": "call", "strike": 130.0, "expiration": "2027-01-15",
                       "side": "short"})
    report = plan_ingest([bare])
    (entry,) = report["completeness"]
    assert entry["record_type"] == "position"
    assert entry["report"]["kind"] == "position"
    assert "delta" in entry["prompt"]
