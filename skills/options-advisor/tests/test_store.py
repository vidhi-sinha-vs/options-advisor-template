"""Tests for the normalized record storage layer (scripts/store.py)."""
import pytest

from datastore import (
    load_positions,
    load_trades,
    save_position,
    save_trade,
    validate_position,
)


def equity_position(**ov):
    rec = {
        "broker": "tradestation",
        "symbol": "MSFT",
        "instrument": "equity",
        "quantity": 100,
        "as_of": "2026-06-18",
    }
    rec.update(ov)
    return rec


def option_position(**ov):
    rec = {
        "broker": "robinhood",
        "symbol": "MU",
        "instrument": "option",
        "quantity": -1,
        "as_of": "2026-06-18",
        "option": {"type": "call", "strike": 130.0, "expiration": "2026-07-17", "side": "short"},
    }
    rec.update(ov)
    return rec


def test_save_then_load_equity_position(tmp_path):
    save_position(equity_position(), tmp_path)
    loaded = load_positions(tmp_path)
    assert len(loaded) == 1
    assert loaded[0]["symbol"] == "MSFT"


def test_resaving_same_position_updates_in_place(tmp_path):
    save_position(equity_position(quantity=100), tmp_path)
    save_position(equity_position(quantity=200, as_of="2026-06-19"), tmp_path)
    loaded = load_positions(tmp_path)
    assert len(loaded) == 1
    assert loaded[0]["quantity"] == 200


def test_distinct_option_legs_are_separate_records(tmp_path):
    save_position(option_position(), tmp_path)
    save_position(option_position(option={"type": "call", "strike": 140.0, "expiration": "2026-07-17", "side": "short"}), tmp_path)
    assert len(load_positions(tmp_path)) == 2


def test_validate_rejects_missing_required_field(tmp_path):
    bad = equity_position()
    del bad["symbol"]
    with pytest.raises(ValueError):
        validate_position(bad)


def test_validate_rejects_option_without_option_block(tmp_path):
    bad = equity_position(instrument="option")  # no "option" key
    with pytest.raises(ValueError):
        validate_position(bad)


def test_save_then_load_trade(tmp_path):
    trade = {
        "broker": "tradestation",
        "symbol": "MU",
        "action": "sell_to_open",
        "instrument": "option",
        "quantity": 1,
        "price": 2.35,
        "timestamp": "2026-06-10T14:32:00",
        "option": {"type": "call", "strike": 130.0, "expiration": "2026-07-17", "side": "short"},
    }
    save_trade(trade, tmp_path)
    loaded = load_trades(tmp_path)
    assert len(loaded) == 1
    assert loaded[0]["action"] == "sell_to_open"
