"""Net-worth + realized-income monitor (build 2026-08-02).

Four sign-off decisions bind this surface:
  - cadence MONTHLY + on-demand (not tested here — doc surface);
  - net-worth series = robinhood + fidelity + tradestation, each dated honestly;
  - household composite dated by its OLDEST component (house convention);
  - assignment/equity gains a SEPARATE bucket, never merged with option premium.

HARD RULE (memory/monthly-networth-target.md): the target is a measuring stick,
never a sizing input — networth_report is a pure reader whose output never
feeds a gate or recommendation, and its one target line is descriptive only.

All figures below are SYNTHETIC (privacy: no real account values in tests).
"""
import pytest

from datastore import load_snapshots, save_position, save_snapshot
import portfolio


# ------------------------------------------------------------------ fixtures

def snapshot(**ov):
    rec = {
        "record_type": "snapshot",
        "broker": "robinhood",
        "as_of": "2026-08-01",
        "total_value": 50000.0,
        "source": "stated",
    }
    rec.update(ov)
    return rec


def closed_option(sym="NVDA", pnl=400.0, closed_on="2026-07-21", **ov):
    rec = {
        "broker": "robinhood", "symbol": sym, "instrument": "option",
        "quantity": 0, "as_of": "2026-07-21", "status": "closed",
        "closed_on": closed_on,
        "option": {"type": "call", "strike": 100.0,
                   "expiration": "2026-07-18", "side": "short"},
    }
    if pnl is not None:
        rec["realized_pnl"] = pnl
    rec.update(ov)
    return rec


def closed_equity(sym="MSFT", pnl=1500.0, closed_on="2026-07-30", **ov):
    rec = {
        "broker": "robinhood", "symbol": sym, "instrument": "equity",
        "quantity": 0, "as_of": "2026-07-30", "status": "closed",
        "closed_on": closed_on,
        "note": "shares called away on assignment",
    }
    if pnl is not None:
        rec["realized_pnl"] = pnl
    rec.update(ov)
    return rec


# ----------------------------------------------- datastore: snapshot records

def test_snapshot_round_trip(tmp_path):
    save_snapshot(snapshot(), tmp_path)
    loaded = load_snapshots(tmp_path)
    assert len(loaded) == 1
    assert loaded[0]["broker"] == "robinhood"
    assert loaded[0]["total_value"] == 50000.0
    assert loaded[0]["record_type"] == "snapshot"


def test_snapshot_series_keeps_distinct_dates_per_broker(tmp_path):
    save_snapshot(snapshot(as_of="2026-07-01", total_value=48000.0), tmp_path)
    save_snapshot(snapshot(as_of="2026-08-01", total_value=50000.0), tmp_path)
    assert len(load_snapshots(tmp_path)) == 2       # a series, not an overwrite


def test_snapshot_same_broker_same_date_overwrites_in_place(tmp_path):
    save_snapshot(snapshot(total_value=50000.0), tmp_path)
    save_snapshot(snapshot(total_value=50100.0), tmp_path)   # corrected re-drop
    loaded = load_snapshots(tmp_path)
    assert len(loaded) == 1 and loaded[0]["total_value"] == 50100.0


def test_snapshot_rejects_unknown_broker(tmp_path):
    with pytest.raises(ValueError):
        save_snapshot(snapshot(broker="etrade"), tmp_path)


def test_snapshot_rejects_non_positive_value(tmp_path):
    with pytest.raises(ValueError):
        save_snapshot(snapshot(total_value=0), tmp_path)
    with pytest.raises(ValueError):
        save_snapshot(snapshot(total_value=-100.0), tmp_path)
    with pytest.raises(ValueError):
        save_snapshot(snapshot(total_value="lots"), tmp_path)


def test_snapshot_rejects_as_of_regression_per_broker(tmp_path):
    """An older snapshot dropped after a fresher one looks like a stale
    screenshot re-drop (same guard as positions; store/ has no history)."""
    save_snapshot(snapshot(as_of="2026-08-01"), tmp_path)
    with pytest.raises(ValueError):
        save_snapshot(snapshot(as_of="2026-07-01"), tmp_path)
    # a DIFFERENT broker's older date is fine — the guard is per-broker
    save_snapshot(snapshot(broker="fidelity", as_of="2026-07-01"), tmp_path)


def test_snapshot_rejects_missing_required_and_bad_dates(tmp_path):
    bad = snapshot()
    del bad["source"]
    with pytest.raises(ValueError):
        save_snapshot(bad, tmp_path)
    with pytest.raises(ValueError):
        save_snapshot(snapshot(as_of="last tuesday"), tmp_path)


def test_snapshot_net_contributions_optional_never_defaulted(tmp_path):
    """Absent means UNKNOWN — a 0 default would silently claim 'no deposits'."""
    save_snapshot(snapshot(), tmp_path)
    assert "net_contributions" not in load_snapshots(tmp_path)[0]
    save_snapshot(snapshot(broker="fidelity", net_contributions=-2000.0), tmp_path)
    fid = [s for s in load_snapshots(tmp_path) if s["broker"] == "fidelity"][0]
    assert fid["net_contributions"] == -2000.0      # withdrawals are negative
    with pytest.raises(ValueError):
        save_snapshot(snapshot(broker="tradestation",
                               net_contributions="some"), tmp_path)


# ------------------------------------- portfolio: realized-income buckets

def test_realized_buckets_route_premium_and_assignment_separately(tmp_path):
    save_position(closed_option(pnl=400.0, closed_on="2026-07-21"), tmp_path)
    save_position(closed_equity(pnl=1500.0, closed_on="2026-07-30"), tmp_path)
    inc = portfolio.summarize_realized(tmp_path)["realized_income"]
    m = inc["by_month"]["2026-07"]
    assert m["option_premium_realized"] == 400.0
    assert m["assignment_equity_realized"] == 1500.0
    # never merged: both keys always present, even when one side is empty
    assert set(m) >= {"option_premium_realized", "assignment_equity_realized"}


def test_realized_buckets_group_by_closed_on_month(tmp_path):
    save_position(closed_option(sym="NVDA", pnl=400.0, closed_on="2026-06-20"),
                  tmp_path)
    save_position(closed_option(sym="AMD", pnl=250.0, closed_on="2026-07-05"),
                  tmp_path)
    inc = portfolio.summarize_realized(tmp_path)["realized_income"]
    assert inc["by_month"]["2026-06"]["option_premium_realized"] == 400.0
    assert inc["by_month"]["2026-07"]["option_premium_realized"] == 250.0
    assert inc["totals"]["option_premium_realized"] == 650.0
    assert inc["by_month"]["2026-06"]["assignment_equity_realized"] == 0.0


def test_interest_bucket_reports_unavailable_with_reason(tmp_path):
    inc = portfolio.summarize_realized(tmp_path)["realized_income"]
    assert inc["interest"]["available"] is False
    assert inc["interest"]["reason"]                 # named, never guessed


def test_closed_legs_missing_realized_pnl_are_counted_not_skipped(tmp_path):
    save_position(closed_option(sym="NVDA", pnl=None), tmp_path)
    save_position(closed_option(sym="AMD", pnl=300.0, closed_on="2026-07-10"),
                  tmp_path)
    inc = portfolio.summarize_realized(tmp_path)["realized_income"]
    assert inc["closed_missing_realized_pnl"] == 1   # visible debt
    assert inc["totals"]["option_premium_realized"] == 300.0


def test_open_positions_never_enter_realized_buckets(tmp_path):
    open_leg = closed_option(sym="MU", pnl=999.0)
    open_leg["quantity"] = 2                          # still open
    del open_leg["status"]
    save_position(open_leg, tmp_path)
    inc = portfolio.summarize_realized(tmp_path)["realized_income"]
    assert inc["by_month"] == {}
    assert inc["closed_missing_realized_pnl"] == 0


def test_realized_buckets_respect_symbol_filter(tmp_path):
    save_position(closed_option(sym="NVDA", pnl=400.0), tmp_path)
    save_position(closed_option(
        sym="AMD", pnl=250.0,
        option={"type": "put", "strike": 90.0,
                "expiration": "2026-07-18", "side": "short"}), tmp_path)
    inc = portfolio.summarize_realized(tmp_path, symbol="AMD")["realized_income"]
    assert inc["totals"]["option_premium_realized"] == 250.0


def test_trades_based_behavior_and_no_pnl_guess_unchanged(tmp_path):
    s = portfolio.summarize_realized(tmp_path)
    assert s["realized_pnl"] is None                  # pairing still not guessed
    assert "guessed" in s["note"]


# --------------------------------------------- portfolio: networth_report

def _seed_three_brokers(tmp_path, month1="2026-07", month2="2026-08",
                        day2=("01", "02", "03")):
    """Two aligned endpoints across all three brokers. Synthetic values."""
    vals = {"robinhood": (50000.0, 52000.0),
            "fidelity": (90000.0, 91000.0),
            "tradestation": (30000.0, 29500.0)}
    for i, (broker, (v1, v2)) in enumerate(sorted(vals.items())):
        save_snapshot(snapshot(broker=broker, as_of=f"{month1}-01",
                               total_value=v1), tmp_path)
        save_snapshot(snapshot(broker=broker, as_of=f"{month2}-{day2[i]}",
                               total_value=v2), tmp_path)
    return vals


def test_networth_report_unavailable_without_snapshots(tmp_path):
    r = portfolio.networth_report(tmp_path)
    assert r["available"] is False
    assert r["reason"]


def test_household_composite_dated_by_oldest_component(tmp_path):
    save_snapshot(snapshot(broker="robinhood", as_of="2026-08-02",
                           total_value=50000.0), tmp_path)
    save_snapshot(snapshot(broker="fidelity", as_of="2026-07-30",
                           total_value=90000.0), tmp_path)
    save_snapshot(snapshot(broker="tradestation", as_of="2026-08-01",
                           total_value=30000.0), tmp_path)
    r = portfolio.networth_report(tmp_path)
    assert r["household"]["total_value"] == 170000.0
    assert r["household"]["as_of"] == "2026-07-30"    # oldest component dates it
    assert "2026-07-30" in r["household"]["label"]


def test_per_broker_delta_uses_the_two_latest_snapshots(tmp_path):
    _seed_three_brokers(tmp_path)
    r = portfolio.networth_report(tmp_path)
    rb = r["per_broker"]["robinhood"]
    assert rb["delta"]["amount"] == 2000.0
    assert rb["delta"]["from_as_of"] == "2026-07-01"
    assert rb["as_of"].startswith("2026-08")


def test_blended_delta_available_when_endpoints_aligned(tmp_path):
    _seed_three_brokers(tmp_path)                     # spread 2d < tolerance
    r = portfolio.networth_report(tmp_path)
    hd = r["household_delta"]
    assert hd["available"] is True
    assert hd["amount"] == (52000.0 + 91000.0 + 29500.0) - (50000.0 + 90000.0 + 30000.0)
    assert "house convention" in hd["label"]


def test_blended_delta_unavailable_when_endpoint_spread_exceeds_tolerance(tmp_path):
    _seed_three_brokers(tmp_path, day2=("01", "02", "20"))   # 19-day spread
    r = portfolio.networth_report(tmp_path)
    assert r["household_delta"]["available"] is False
    assert "tolerance" in r["household_delta"]["reason"]


def test_blended_delta_unavailable_when_a_broker_is_missing(tmp_path):
    save_snapshot(snapshot(broker="robinhood", as_of="2026-07-01",
                           total_value=50000.0), tmp_path)
    save_snapshot(snapshot(broker="robinhood", as_of="2026-08-01",
                           total_value=52000.0), tmp_path)
    r = portfolio.networth_report(tmp_path)
    assert r["household_delta"]["available"] is False
    assert "fidelity" in r["household_delta"]["reason"]


def test_change_ex_contributions_only_when_stated(tmp_path):
    _seed_three_brokers(tmp_path)
    # restate robinhood's latest WITH stated contributions (same date = in-place)
    save_snapshot(snapshot(broker="robinhood", as_of="2026-08-02",
                           total_value=52000.0, net_contributions=1000.0),
                  tmp_path)
    r = portfolio.networth_report(tmp_path)
    rb = r["per_broker"]["robinhood"]
    assert rb["change_ex_contributions"]["available"] is True
    assert rb["change_ex_contributions"]["amount"] == 2000.0 - 1000.0
    fid = r["per_broker"]["fidelity"]
    assert fid["change_ex_contributions"]["available"] is False
    assert "not stated" in fid["change_ex_contributions"]["reason"]


def test_target_gap_line_present_only_when_target_passed(tmp_path):
    _seed_three_brokers(tmp_path)
    r = portfolio.networth_report(tmp_path)
    assert r.get("target_gap_line") is None
    r2 = portfolio.networth_report(tmp_path, target_monthly=10000.0)
    line = r2["target_gap_line"]
    assert isinstance(line, str) and line.count("\n") == 0    # ONE line
    assert "measuring stick" in line
    for banned in ("recommend", "should", "pace", "run-rate", "run rate"):
        assert banned not in line.lower()


def test_target_gap_line_degrades_when_blend_unavailable(tmp_path):
    save_snapshot(snapshot(broker="robinhood", as_of="2026-08-01",
                           total_value=50000.0), tmp_path)
    r = portfolio.networth_report(tmp_path, target_monthly=10000.0)
    assert "unavailable" in r["target_gap_line"]


def test_networth_report_carries_the_hard_rule_note(tmp_path):
    _seed_three_brokers(tmp_path)
    r = portfolio.networth_report(tmp_path)
    assert "never" in r["note"] and "sizing" in r["note"]
