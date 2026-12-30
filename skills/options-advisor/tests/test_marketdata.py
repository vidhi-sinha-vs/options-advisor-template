"""Tests for the Polygon market-data integration (scripts/marketdata.py).

Network is injected (no live calls here): the PolygonClient takes an http_get
callable, and build_market_context takes a client. Pure derivations are tested
directly. A separate live smoke test (not in this file) hits the real API once.
"""
import math
from datetime import date, timedelta

import pytest

from marketdata import held_long_momentum
from marketdata import (
    PolygonClient,
    risk_free_rate,
    assess_liquidity,
    atm_iv_from_chain,
    build_market_context,
    classify_iv_regime,
    classify_price_regime,
    leap_chain,
    realized_vol,
    realized_vol_ex_event,
    sma,
)


# --- pure helpers ---------------------------------------------------------

def test_sma_of_known_series():
    assert sma([10, 20, 30]) == 20.0


def test_realized_vol_of_flat_series_is_zero():
    assert realized_vol([100.0] * 40) == 0.0


def test_realized_vol_is_positive_and_annualized_for_moving_series():
    closes = [100 * (1.01 ** i) for i in range(40)]  # steady 1%/day growth
    rv = realized_vol(closes)
    assert rv > 0


# --- price regime ---------------------------------------------------------

def test_strong_uptrend_when_price_well_above_rising_smas():
    closes = list(range(100, 300))  # steadily rising
    assert classify_price_regime(closes) == "strong_uptrend"


def test_downtrend_when_price_below_falling_smas():
    closes = list(range(300, 100, -1))  # steadily falling
    assert classify_price_regime(closes) == "downtrend"


def test_sideways_when_flat():
    closes = [100.0] * 200
    assert classify_price_regime(closes) == "sideways"


def test_price_regime_none_for_insufficient_history():
    # Fewer than 50 bars cannot support a 50-day SMA verdict.
    assert classify_price_regime(list(range(100, 130))) is None


# --- iv regime (implied vs realized) -------------------------------------

def test_iv_regime_high_when_iv_far_above_realized():
    assert classify_iv_regime(atm_iv=0.60, realized=0.30) == "high"


def test_iv_regime_low_when_iv_below_realized():
    assert classify_iv_regime(atm_iv=0.20, realized=0.30) == "low"


def test_iv_regime_normal_when_iv_near_realized():
    assert classify_iv_regime(atm_iv=0.33, realized=0.30) == "normal"


def test_iv_regime_normal_when_ratio_crosses_but_spread_under_3_vol_points():
    # CL-13 (WEAKENED): the VRP proxy is directional only when the absolute
    # IV-RV gap is material (>=3 vol-pts), not on any ratio crossing. A low-vol
    # name with a >1.3x ratio but a sub-3vp spread is NOT "high".
    assert classify_iv_regime(atm_iv=0.050, realized=0.038) == "normal"  # ratio 1.32, spread 1.2vp
    assert classify_iv_regime(atm_iv=0.020, realized=0.025) == "normal"  # ratio 0.80, spread 0.5vp


def test_iv_regime_still_high_low_when_spread_is_material():
    # >=3 vol-pt gap AND ratio threshold -> the label still fires.
    assert classify_iv_regime(atm_iv=0.60, realized=0.30) == "high"   # spread 30vp
    assert classify_iv_regime(atm_iv=0.20, realized=0.30) == "low"    # spread 10vp


# --- chain helpers --------------------------------------------------------

def contract(strike, iv=0.3, delta=0.3, oi=500, volume=50):
    # Real Polygon snapshot shape on this plan: no last_quote; OI + day.volume only.
    return {
        "details": {"strike_price": strike},
        "implied_volatility": iv,
        "greeks": {"delta": delta},
        "open_interest": oi,
        "day": {"volume": volume},
    }


def test_atm_iv_picks_strike_nearest_spot():
    chain = [contract(100, iv=0.5), contract(110, iv=0.4), contract(130, iv=0.2)]
    assert atm_iv_from_chain(chain, spot=108) == 0.4


def test_atm_iv_skips_invalid_iv_and_uses_nearest_valid():
    # Nearest strike has a bogus 0.0 IV; fall back to the nearest VALID-IV strike.
    chain = [contract(108, iv=0.0), contract(110, iv=0.4)]
    assert atm_iv_from_chain(chain, spot=108) == 0.4


def test_liquidity_true_for_high_oi_volume_in_sell_zone():
    chain = [contract(110, delta=0.30, oi=800, volume=120)]
    assert assess_liquidity(chain) is True


def test_liquidity_false_for_thin_open_interest():
    chain = [contract(110, delta=0.30, oi=5, volume=2)]
    assert assess_liquidity(chain) is False


def test_liquidity_ignores_deep_itm_contracts_outside_sell_zone():
    # Only a deep-ITM contract is liquid; nothing in the ~0.10-0.37 sell zone.
    chain = [contract(50, delta=0.95, oi=5000, volume=900)]
    assert assess_liquidity(chain) is False


def test_liquidity_covers_strong_uptrend_low_delta_write():
    # GATE-2 verification: the strong-uptrend write band is 0.10-0.15 (FRAMEWORK §2),
    # which the old (0.15,0.45) sell zone skipped. The corrected (0.10,0.37) band
    # must evaluate liquidity at a 0.12-delta strike the strategy actually sells.
    chain = [contract(150, delta=0.12, oi=800, volume=120)]
    assert assess_liquidity(chain) is True


def test_liquidity_excludes_near_atm_anti_pattern_strike():
    # GATE-2 verification: 0.37-0.45 overlaps the FRAMEWORK §6 "selling too close to
    # spot" anti-pattern. The corrected (0.10,0.37) band must exclude a 0.42-delta
    # strike even when its OI/volume are deep.
    chain = [contract(105, delta=0.42, oi=5000, volume=900)]
    assert assess_liquidity(chain) is False


# --- client auth ----------------------------------------------------------

def test_client_attaches_api_key_and_path():
    seen = {}

    def fake_get(url):
        seen["url"] = url
        return {"status": "OK", "results": []}

    client = PolygonClient("SECRETKEY", http_get=fake_get)
    client.previous_close("msft")
    assert "apiKey=SECRETKEY" in seen["url"]
    assert "/v2/aggs/ticker/MSFT/prev" in seen["url"]


def test_urllib_get_translates_http_errors_to_clean_message(monkeypatch):
    import urllib.error
    import marketdata

    def boom(url, timeout=None):
        raise urllib.error.HTTPError(url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(marketdata.urllib.request, "urlopen", boom)
    with pytest.raises(RuntimeError) as exc:
        marketdata._urllib_get("https://api.polygon.io/x?apiKey=K")
    assert "401" in str(exc.value)


# --- LEAP chain fetch for the B-005 extrinsic estimate (RISK-LEVELS.md) ------
# Windowed expiry requests spanning today+18mo … today+36mo with strikes clipped
# to the deep-ITM side (≤ spot). Clipping at the 250-result page limit is
# SURFACED, never silent (live check: one name's unfiltered windows clipped).

def test_option_chain_passes_strike_filters_through():
    seen = {}

    def fake_get(url):
        seen["url"] = url
        return {"results": []}

    client = PolygonClient("KEY", http_get=fake_get)
    client.option_chain("MU", exp_gte="2028-01-01", exp_lte="2028-06-30",
                        strike_gte=50, strike_lte=120)
    assert "strike_price.gte=50" in seen["url"]
    assert "strike_price.lte=120" in seen["url"]
    # backwards-compatible: omitted filters never reach the request
    client.option_chain("MU", exp_gte="2028-01-01")
    assert "strike_price" not in seen["url"]


class RecordingChainClient:
    def __init__(self, pages):
        self.pages = list(pages)
        self.calls = []

    def option_chain(self, ticker, exp_gte=None, exp_lte=None,
                     contract_type="call", strike_gte=None, strike_lte=None):
        self.calls.append({"ticker": ticker, "gte": exp_gte, "lte": exp_lte,
                           "type": contract_type, "strike_lte": strike_lte})
        return self.pages.pop(0) if self.pages else []


def test_leap_chain_windows_cover_18_to_36_months():
    client = RecordingChainClient([[{"a": 1}], [], [{"b": 2}]])
    contracts, clipped = leap_chain("MU", "2026-07-16", spot=120.0, client=client)
    assert clipped is False
    assert contracts == [{"a": 1}, {"b": 2}]
    # windows span exactly +18mo … +36mo, contiguous and non-overlapping
    assert client.calls[0]["gte"] == "2028-01-16"
    assert client.calls[-1]["lte"] == "2029-07-16"
    for prev, nxt in zip(client.calls, client.calls[1:]):
        assert (date.fromisoformat(nxt["gte"])
                == date.fromisoformat(prev["lte"]) + timedelta(days=1))
    # deep-ITM restriction (0.75+ delta ⇒ strike below spot) and calls only
    assert all(c["strike_lte"] == 120.0 for c in client.calls)
    assert all(c["type"] == "call" for c in client.calls)


def test_leap_chain_flags_clipping_on_a_full_250_result_window():
    full_page = [{"i": i} for i in range(250)]
    client = RecordingChainClient([full_page, [], []])
    contracts, clipped = leap_chain("MU", "2026-07-16", spot=120.0, client=client)
    assert clipped is True                    # surfaced, never silent
    assert len(contracts) == 250


# --- orchestration (injected fake client) --------------------------------

class FakeClient:
    def __init__(self, spot, closes, chain):
        self._spot = spot
        self._closes = closes
        self._chain = chain

    def previous_close(self, ticker):
        return {"c": self._spot}

    def daily_bars(self, ticker, from_date, to_date):
        return [{"c": c} for c in self._closes]

    def option_chain(self, ticker, exp_gte=None, exp_lte=None, contract_type="call", **_):
        return self._chain


def test_build_market_context_fills_candidate_inputs():
    closes = list(range(100, 300))  # strong uptrend, spot 299
    chain = [contract(290, iv=0.6, delta=0.35, oi=900, volume=120),
             contract(300, iv=0.6, delta=0.30, oi=900, volume=120)]
    client = FakeClient(spot=299, closes=closes, chain=chain)

    ctx = build_market_context("MSFT", client=client, today="2026-06-18")

    assert ctx["symbol"] == "MSFT"
    assert ctx["spot"] == 299
    assert ctx["price_regime"] == "strong_uptrend"
    assert ctx["iv_regime"] == "high"          # IV 0.6 >> realized of a smooth ramp
    assert ctx["chain_liquid"] is True
    assert "atm_iv" in ctx and "realized_vol" in ctx


def test_build_market_context_degrades_gracefully_on_empty_chain():
    closes = [100.0] * 200
    client = FakeClient(spot=100, closes=closes, chain=[])
    ctx = build_market_context("MSFT", client=client, today="2026-06-18")
    # No chain -> IV/liquidity unknown, but price regime still computed.
    assert ctx["price_regime"] == "sideways"
    assert ctx["iv_regime"] is None
    assert ctx["chain_liquid"] is None


# --- intraday spot: prefer the running daily bar over previous_close ---------
# The daily_bars pull (to=today) already includes today's RUNNING intraday bar
# when the market is open, so spot must see today rather than lag a session.
# Zero new API calls — the bars are already fetched.

def test_spot_prefers_running_bar_close_over_previous_close():
    closes = [100.0] * 199 + [105.0]          # running bar closed fresher than prev
    client = FakeClient(spot=100.0, closes=closes, chain=[])
    ctx = build_market_context("MSFT", client=client, today="2026-07-15")
    assert ctx["spot"] == 105.0
    # honesty caveat is part of the contract: on this data tier spot is the
    # ~15-minute-delayed running-bar close, not a live NBBO quote.
    assert "delayed" in ctx["notes"].lower()
    assert "not a live" in ctx["notes"].lower()


def test_spot_falls_back_to_previous_close_when_bars_empty():
    client = FakeClient(spot=100.0, closes=[], chain=[])
    ctx = build_market_context("MSFT", client=client, today="2026-07-15")
    assert ctx["spot"] == 100.0


def test_atm_strike_selection_follows_running_bar_spot():
    # prev close 100 vs running-bar close 120: the ATM strike (and hence the
    # atm_iv fed to the regime math) must be chosen nearest the FRESHER spot.
    closes = [100.0] * 199 + [120.0]
    chain = [contract(100, iv=0.5, delta=0.30), contract(120, iv=0.8, delta=0.30)]
    client = FakeClient(spot=100.0, closes=closes, chain=chain)
    ctx = build_market_context("MSFT", client=client, today="2026-07-15")
    assert ctx["spot"] == 120.0
    assert ctx["atm_iv"] == 0.8               # nearest the running-bar spot, not prev close


# --- held-longs momentum-break flags (FW-5.5, RESEARCH.md §4h) --------------
# Warn-only conversation trigger: cheap to be wrong about by design (HLD-2).

def test_held_long_momentum_flags_sma_break():
    closes = [100.0] * 59 + [90.0]          # sharp close below the 20-day SMA
    out = held_long_momentum(closes)
    assert out["below_20d_sma"] is True
    assert out["prompt"] is True
    assert "heuristic" in out["note"]       # honesty label is part of the contract


def test_held_long_momentum_quiet_above_sma():
    closes = [100.0] * 59 + [101.0]
    out = held_long_momentum(closes)
    assert out["below_20d_sma"] is False
    assert out["prompt"] is False


def test_held_long_momentum_distribution_day_is_severity_not_gate():
    closes = [100.0] * 59 + [90.0]
    volumes = [1_000_000] * 59 + [2_000_000]     # down day on 2x average volume
    out = held_long_momentum(closes, volumes)
    assert out["distribution_day"] is True
    assert out["severity"] == "elevated"
    # the same volume spike on an UP day is not distribution
    out_up = held_long_momentum([100.0] * 59 + [110.0], volumes)
    assert out_up["distribution_day"] is False


def test_held_long_momentum_distribution_alone_prompts_basic():
    # rising tape, small down day on big volume, still ABOVE the 20d SMA:
    # the FW-5.5 disjunction ("SMA break OR distribution day") must fire.
    closes = [float(c) for c in range(100, 159)] + [157.0]
    volumes = [1_000_000] * 59 + [2_000_000]
    out = held_long_momentum(closes, volumes)
    assert out["below_20d_sma"] is False
    assert out["distribution_day"] is True
    assert out["prompt"] is True
    assert out["severity"] == "basic"


def test_held_long_momentum_unchecked_volume_is_none_and_quiet_severity():
    # no volumes -> distribution not checked (None, not False); quiet tape -> no severity
    out = held_long_momentum([100.0] * 59 + [101.0])
    assert out["distribution_day"] is None
    assert out["severity"] is None
    # short volume history is also "not checked"
    out_short = held_long_momentum([100.0] * 59 + [90.0], [1_000_000] * 30)
    assert out_short["distribution_day"] is None


def test_held_long_momentum_insufficient_history_is_none():
    assert held_long_momentum([100.0] * 10) is None


# --- risk_free_rate (QF-003: the leap_r observable) -----------------------

def test_risk_free_rate_uses_latest_2y_yield_as_decimal():
    calls = []

    def fake_get(url):
        calls.append(url)
        return {"results": [
            {"date": "2026-07-16", "yield_2_year": 4.16},
            {"date": "2026-07-15", "yield_2_year": 4.13},
        ]}

    out = risk_free_rate(PolygonClient("KEY", http_get=fake_get))
    assert out["rate"] == pytest.approx(0.0416)
    assert out["tenor"] == "2y"
    assert out["as_of"] == "2026-07-16"
    assert "fed/v1/treasury-yields" in calls[0]


def test_risk_free_rate_walks_back_past_unpopulated_rows():
    def fake_get(url):
        return {"results": [
            {"date": "2026-07-16", "yield_2_year": None},
            {"date": "2026-07-15", "yield_2_year": 4.13},
        ]}

    out = risk_free_rate(PolygonClient("KEY", http_get=fake_get))
    assert out["rate"] == pytest.approx(0.0413)
    assert out["as_of"] == "2026-07-15"


def test_risk_free_rate_raises_when_no_usable_row():
    def fake_get(url):
        return {"results": [{"date": "2026-07-16", "yield_2_year": None}]}

    with pytest.raises(ValueError):
        risk_free_rate(PolygonClient("KEY", http_get=fake_get))


# --- technical readout: RSI-14 + SMA relationship (B-015, 2026-07-29) -------
# DESCRIPTIVE ONLY. These compute and report numbers the user is already using by
# hand — a standing plan can gate on an RSI-14 level and FW-5.6's
# primary input is RSI, neither of which the engine could evaluate. Hand
# computation already put a wrong reading in front of her (the
# screen said a name was AT its 200-day; it was 7.7% below). NO THRESHOLD, no filter,
# no ranking, no pass/fail — the moment a threshold attaches, this stops being a
# readout and becomes a strategy claim requiring UPDATING.md propagation.

def test_rsi_is_none_when_underwarmed():
    from marketdata import rsi
    # Wilder RSI-14 needs period+1 closes to form the first average.
    assert rsi([100.0] * 14, period=14) is None
    assert rsi([], period=14) is None


def test_rsi_all_gains_is_100():
    from marketdata import rsi
    assert rsi([float(x) for x in range(1, 40)], period=14) == 100.0


def test_rsi_all_losses_is_zero():
    from marketdata import rsi
    assert rsi([float(x) for x in range(40, 1, -1)], period=14) == 0.0


def test_rsi_flat_series_has_no_movement():
    from marketdata import rsi
    # No gains and no losses: RSI is undefined by the ratio, reported neutral.
    assert rsi([100.0] * 40, period=14) == 50.0


def test_rsi_matches_wilder_reference_series():
    from marketdata import rsi
    # Wilder's own worked example (New Concepts in Technical Trading Systems).
    closes = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84,
              46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.00, 46.03, 46.41,
              46.22, 45.64]
    # The published RSI-14 sequence for this series runs
    #   70.53, 66.32, 66.55, 69.41, 66.36, 57.97, 62.93, ...
    # Pin BOTH ends of what these 20 closes can produce: the first value (needs
    # exactly 15 closes) and the sixth (needs all 20). Tolerances are wide enough
    # to absorb the reference table's rounded intermediates, tight enough that a
    # smoothing bug (e.g. simple instead of Wilder averaging) fails.
    assert 70.0 <= rsi(closes[:15], period=14) <= 71.0, rsi(closes[:15], period=14)
    v = rsi(closes, period=14)
    assert v is not None
    assert 57.5 <= v <= 58.5, v


def test_rsi_is_bounded_and_falls_on_a_selloff():
    from marketdata import rsi
    up = [float(100 + i) for i in range(40)]
    down = up + [float(up[-1] - 3 * i) for i in range(1, 15)]
    assert 0.0 <= rsi(down, period=14) <= 100.0
    assert rsi(down, period=14) < rsi(up, period=14)


def test_sma_cross_event_detects_golden_and_death():
    from marketdata import sma_cross_event
    # Long decline then a sharp sustained rally drags SMA50 up through SMA200.
    closes = [float(300 - i) for i in range(250)] + [float(50 + 6 * i) for i in range(120)]
    ev = sma_cross_event(closes)
    assert ev["cross"] == "golden", ev
    assert ev["sessions_since"] is not None and ev["sessions_since"] >= 0

    inv = [float(50 + i) for i in range(250)] + [float(300 - 6 * i) for i in range(120)]
    ev2 = sma_cross_event(inv)
    assert ev2["cross"] == "death", ev2


def test_sma_cross_event_reports_none_without_a_cross():
    from marketdata import sma_cross_event
    ev = sma_cross_event([float(100 + i) for i in range(300)])
    assert ev["cross"] is None


def test_sma_cross_event_needs_enough_history():
    from marketdata import sma_cross_event
    ev = sma_cross_event([100.0] * 120)
    assert ev["cross"] is None
    assert ev["reason"] is not None   # says WHY, never a silent None


def test_price_regime_refuses_a_fake_sma200_under_200_bars():
    # marketdata.py computed sma(closes[-200:]) with no length guard, so a name
    # with 50-199 bars got a "200-day average" that was really a 52-day average,
    # with a real-looking regime label attached (a recent listing with 52 bars).
    assert classify_price_regime(list(range(100, 260))) is None   # 160 bars
    assert classify_price_regime(list(range(100, 300))) is not None  # 200 bars


def test_build_market_context_exposes_the_technical_readout():
    closes = list(range(100, 300))
    chain = [contract(290, iv=0.6, delta=0.35, oi=900, volume=120)]
    ctx = build_market_context("MSFT", client=FakeClient(spot=299, closes=closes, chain=chain),
                               today="2026-06-18")
    for field in ("rsi_14", "sma_50", "sma_200", "pct_vs_sma50", "pct_vs_sma200",
                  "sma50_vs_sma200", "sma_cross"):
        assert field in ctx, f"{field} missing from build_market_context"
    assert ctx["rsi_14"] == 100.0            # monotonic ramp
    assert ctx["sma_50"] > ctx["sma_200"]    # rising series
    assert ctx["sma50_vs_sma200"] == "above"
    assert ctx["pct_vs_sma200"] > 0


# --- jump-adjusted RV (G-028 / FW-7.12) --------------------------------------
#
# realized_vol's trailing 30-session window keeps an earnings jump in the
# reading for ~30 sessions after the print (measured distortion 4.7-18.9 vol
# points; one name -16.9 -> +2.0, a sign flip). realized_vol_ex_event is the pure
# derivation beside it: same window, same log-return math, DROPPING the
# return(s) that cross a CONFIRMED print. House convention under test (a
# mechanical fail-safe, not a tuned constant): the calendar records dates but
# not reliably BMO/AMC, so the returns landing on BOTH the print date D and
# the following session D+1 are dropped — the only variant that never misses
# the jump regardless of session timing. Drop, never replace; no confirmed
# print inside the window -> None, never a guess.

def bdays(closes, start="2026-06-08"):
    """Zip closes onto consecutive BUSINESS days from `start` (a Monday)."""
    d = date.fromisoformat(start)
    out = []
    for c in closes:
        while d.weekday() >= 5:
            d += timedelta(days=1)
        out.append({"date": d.isoformat(), "close": c})
        d += timedelta(days=1)
    return out


def test_rv_ex_event_drops_a_bmo_jump_day_and_its_next_session():
    # Flat except one -15% jump landing ON the print date (BMO reaction).
    closes = [100.0] * 15 + [85.0] * 16          # 31 closes -> full 30-return window
    rows = bdays(closes)
    print_date = rows[15]["date"]                # the jump lands on D
    rv_ex = realized_vol_ex_event(rows, print_date)
    assert realized_vol(closes) > 0.4            # raw reading carries the jump (~0.46)
    assert rv_ex == pytest.approx(0.0)           # ex-print the series is flat


def test_rv_ex_event_pair_rule_catches_an_amc_jump_without_knowing_the_session():
    # AMC print on D: the reaction return lands on D+1. The caller passes only
    # the print DATE — the D/D+1 pair drop must catch the jump anyway.
    closes = [100.0] * 16 + [85.0] * 15
    rows = bdays(closes)
    print_date = rows[15]["date"]                # jump lands on rows[16] = D+1
    rv_ex = realized_vol_ex_event(rows, print_date)
    assert rv_ex == pytest.approx(0.0)


def test_rv_ex_event_pair_rule_spans_a_weekend():
    # Friday AMC print: the reaction return lands MONDAY, whose previous
    # session is the print date itself — the pair rule must span the weekend.
    closes = [100.0] * 10 + [85.0] * 12
    rows = bdays(closes)
    jump_row = rows[10]
    prior_row = rows[9]
    assert date.fromisoformat(prior_row["date"]).weekday() == 4   # a Friday
    assert date.fromisoformat(jump_row["date"]).weekday() == 0    # jump lands Monday
    rv_ex = realized_vol_ex_event(rows, prior_row["date"])        # print date = Friday
    assert rv_ex == pytest.approx(0.0)


def test_rv_ex_event_matches_realized_vol_math_on_the_kept_returns():
    # Same window slice, same log-return/pstdev/sqrt(252) recipe as
    # realized_vol — verified against the hand-built formula on a noisy series.
    import statistics
    closes = [100 + 3 * math.sin(i) + (10 if i == 25 else 0) for i in range(40)]
    rows = bdays(closes)
    window_rows = rows[-31:]                     # realized_vol's last window+1 slice
    print_date = window_rows[10]["date"]
    d_next = window_rows[11]["date"]
    kept = [math.log(window_rows[i]["close"] / window_rows[i - 1]["close"])
            for i in range(1, len(window_rows))
            if window_rows[i]["date"] not in (print_date, d_next)]
    expected = statistics.pstdev(kept) * math.sqrt(252)
    assert realized_vol_ex_event(rows, print_date) == pytest.approx(expected)


def test_rv_ex_event_none_when_print_not_inside_trailing_window():
    closes = [100.0 + (i % 3) for i in range(60)]
    rows = bdays(closes)
    # Print older than the trailing 31-bar slice: in the DATA, not the WINDOW.
    assert realized_vol_ex_event(rows, rows[5]["date"]) is None
    # Future confirmed print: nothing to drop yet.
    assert realized_vol_ex_event(rows, "2027-01-15") is None
    # Non-session date inside the span still crosses a return -> adjusted, but
    # a date BEFORE all bars never is.
    assert realized_vol_ex_event(rows, "2020-01-02") is None


def test_rv_ex_event_none_when_too_few_returns_survive_the_drop():
    rows = bdays([100.0, 90.0, 91.0, 92.0])      # 3 returns; pair drop leaves 1
    assert realized_vol_ex_event(rows, rows[1]["date"]) is None
    assert realized_vol_ex_event([], "2026-07-01") is None


def test_build_market_context_exposes_dated_daily_closes():
    # G-028 plumbing: the bars are already fetched — exposing them dated lets
    # the screener compute rv_ex_print without a second fetch.
    from datetime import datetime, timezone

    class DatedClient(FakeClient):
        def daily_bars(self, ticker, from_date, to_date):
            start = datetime(2026, 6, 1, 5, 0, tzinfo=timezone.utc)  # midnight ET
            return [{"c": c, "t": int((start + timedelta(days=i)).timestamp() * 1000)}
                    for i, c in enumerate(self._closes)]

    closes = [100.0] * 200
    ctx = build_market_context("MSFT", client=DatedClient(spot=100, closes=closes, chain=[]),
                               today="2026-06-18")
    assert len(ctx["daily_closes"]) == 200
    # G-042: rows also carry `volume` — None when the bar has no `v`, never guessed.
    assert ctx["daily_closes"][0] == {"date": "2026-06-01", "close": 100.0, "volume": None}
    assert ctx["daily_closes"][1]["date"] == "2026-06-02"

    # Bars without a timestamp cannot be dated — empty, never guessed.
    ctx2 = build_market_context("MSFT", client=FakeClient(spot=100, closes=closes, chain=[]),
                                today="2026-06-18")
    assert ctx2["daily_closes"] == []


# --- iv_regime re-based on 12-month HV (FW-1.4, RESEARCH §4p VRP-T1) --------
# The 30-day RV stays on the context for CL-9 sizing / readout (since v2.11 the ranker orders on the 12-month spread); the
# REGIME label must read against the literature's 12-month window so it cannot
# flip sign when a handful of extreme days age out of a short window.

def _quiet_after_a_wild_year():
    """~270 sessions of ±5% alternation, then 30 near-flat sessions.

    RV30 is tiny (recent quiet); RV12m is large (the wild year is still inside
    the 12-month window). An ATM IV of 0.30 is HIGH vs RV30 and LOW vs RV12m.
    """
    closes, px = [], 100.0
    for i in range(270):
        px *= 1.05 if i % 2 == 0 else 0.95
        closes.append(px)
    for i in range(30):
        px *= 1.001 if i % 2 == 0 else 0.999
        closes.append(px)
    return closes


def test_iv_regime_classifies_from_12_month_hv_not_30_day():
    closes = _quiet_after_a_wild_year()
    spot = closes[-1]
    chain = [contract(round(spot), iv=0.30, delta=0.30, oi=900, volume=120)]
    ctx = build_market_context("MU", client=FakeClient(spot=spot, closes=closes, chain=chain),
                               today="2026-09-04")
    # Sanity: the two windows DISAGREE on this series.
    assert classify_iv_regime(0.30, ctx["realized_vol"]) == "high"      # vs recent-quiet RV30
    assert classify_iv_regime(0.30, ctx["realized_vol_12m"]) == "low"   # vs 12-month HV
    # The label must come from the 12-month figure.
    assert ctx["iv_regime"] == "low"
    assert ctx["iv_regime_basis"] == "12m_hv"


def test_context_carries_12m_rv_fields_and_keeps_30d_rv():
    closes = _quiet_after_a_wild_year()               # 300 closes -> 299 returns available
    spot = closes[-1]
    chain = [contract(round(spot), iv=0.30, delta=0.30, oi=900, volume=120)]
    ctx = build_market_context("MU", client=FakeClient(spot=spot, closes=closes, chain=chain),
                               today="2026-09-04")
    assert ctx["realized_vol"] == pytest.approx(realized_vol(closes))            # 30-day, unchanged
    assert ctx["realized_vol_12m"] == pytest.approx(realized_vol(closes, window=252))
    assert ctx["rv_regime_window_sessions"] == 252
    assert ctx["rv_regime_window_short"] is False


def test_short_history_flags_the_12m_window_as_short_and_uses_what_exists():
    closes = [100.0 + (i % 3) for i in range(120)]   # 119 returns < 252
    spot = closes[-1]
    chain = [contract(round(spot), iv=0.30, delta=0.30, oi=900, volume=120)]
    ctx = build_market_context("NEW", client=FakeClient(spot=spot, closes=closes, chain=chain),
                               today="2026-09-04")
    assert ctx["rv_regime_window_sessions"] == 119
    assert ctx["rv_regime_window_short"] is True
    assert ctx["realized_vol_12m"] == pytest.approx(realized_vol(closes, window=119))
    assert ctx["iv_regime"] == classify_iv_regime(0.30, ctx["realized_vol_12m"])


def test_no_bars_means_no_12m_rv_and_no_regime_never_a_guess():
    ctx = build_market_context("X", client=FakeClient(spot=100.0, closes=[], chain=[]),
                               today="2026-09-04")
    assert ctx["realized_vol_12m"] is None
    assert ctx["iv_regime"] is None
    assert ctx["rv_regime_window_sessions"] == 0
    assert ctx["rv_regime_window_short"] is True


# --- ATM-IV expiry sampling (phase 1, audit 2026-11-24) ----------------------
# The chain used to be fetched only for expiries in [today+25, today+50], a
# 26-date window that holds NO standard monthly on ~44 weekdays a year (e.g.
# 2026-11-24: Dec-18 is 24 days out, Jan-15 is 52), so ATM IV and chain_liquid
# came from thin weeklies or were None. Now: a window wide enough to always
# hold a monthly, and the expiry NEAREST 30 days that has a near-the-money
# strike is the one sampled — and named on the context.

def dated(expiry, strike, iv=0.3, delta=0.3, oi=500, volume=50):
    c = contract(strike, iv=iv, delta=delta, oi=oi, volume=volume)
    c["details"]["expiration_date"] = expiry
    return c


class WindowClient:
    """Chain fake that honours expiry bounds, order and the page cap like the
    real snapshot endpoint, and records every chain request."""

    def __init__(self, closes, contracts, page_limit=250):
        self._closes = closes
        self._contracts = contracts
        self._limit = page_limit
        self.calls = []

    def previous_close(self, ticker):
        return {"c": self._closes[-1]}

    def daily_bars(self, ticker, from_date, to_date):
        return [{"c": c} for c in self._closes]

    def option_chain(self, ticker, exp_gte=None, exp_lte=None, contract_type="call",
                     strike_gte=None, strike_lte=None, sort="expiration_date",
                     order="asc"):
        self.calls.append({"exp_gte": exp_gte, "exp_lte": exp_lte, "order": order})
        rows = [c for c in self._contracts
                if (exp_gte is None or c["details"]["expiration_date"] >= exp_gte)
                and (exp_lte is None or c["details"]["expiration_date"] <= exp_lte)]
        rows.sort(key=lambda c: c["details"]["expiration_date"], reverse=(order == "desc"))
        return rows[:self._limit]


def _flat(n=260, px=100.0):
    return [px + (0.5 if i % 2 else -0.5) for i in range(n)]


def test_atm_iv_samples_the_monthly_the_old_25_50_window_missed():
    # 2026-11-24: the Dec-18 monthly is 24 days out — one day short of the old
    # window — and only dead weeklies sat inside it.
    closes = _flat()
    chain = [dated("2026-12-18", 100, iv=0.40, delta=0.30, oi=900, volume=120),   # 24d monthly
             dated("2026-12-24", 100, iv=0.0, oi=3, volume=0),                    # 30d weekly, no IV
             dated("2026-12-31", 100, iv=0.0, oi=1, volume=0),                    # 37d weekly, no IV
             dated("2027-01-08", 100, iv=0.0, oi=0, volume=0),                    # 45d weekly, no IV
             dated("2027-01-15", 100, iv=0.55, delta=0.30, oi=900, volume=120)]   # 52d monthly: outside
    ctx = build_market_context("MSFT", client=WindowClient(closes, chain), today="2026-11-24")
    assert ctx["atm_iv"] == 0.40
    assert ctx["atm_iv_expiry"] == "2026-12-18"
    assert ctx["atm_iv_strike"] == 100
    assert ctx["chain_liquid"] is True


def test_atm_iv_takes_the_expiry_nearest_30_days_not_the_nearest_strike():
    closes = _flat(px=101.0)
    spot = closes[-1]
    chain = [dated("2026-12-10", 100, iv=0.20),                       # 16d
             dated("2026-12-22", 95, iv=0.31), dated("2026-12-22", 105, iv=0.33),   # 28d
             dated("2027-01-08", round(spot), iv=0.50)]               # 45d, strike AT spot
    ctx = build_market_context("MSFT", client=WindowClient(closes, chain), today="2026-11-24")
    assert ctx["atm_iv_expiry"] == "2026-12-22"       # |28-30| beats |16-30| and |45-30|
    assert ctx["atm_iv_strike"] == 105                # nearest spot WITHIN that expiry
    assert ctx["atm_iv"] == 0.33


def test_atm_iv_expiry_tie_goes_to_the_nearer_expiry():
    closes = _flat()
    chain = [dated("2026-12-19", 100, iv=0.25),       # 25d
             dated("2026-12-29", 100, iv=0.45)]       # 35d
    ctx = build_market_context("MSFT", client=WindowClient(closes, chain), today="2026-11-24")
    assert ctx["atm_iv_expiry"] == "2026-12-19"


def test_atm_iv_skips_an_expiry_with_no_near_the_money_strike():
    # The 30-day expiry lists strikes around spot but only a far one carries an
    # IV: that is not an ATM sample. The next-nearest expiry is used instead.
    closes = _flat()
    chain = ([dated("2026-12-24", k, iv=0.0) for k in (90, 95, 100, 105, 110)]
             + [dated("2026-12-24", 70, iv=0.95)]
             + [dated("2026-12-18", 100, iv=0.40)])
    ctx = build_market_context("MSFT", client=WindowClient(closes, chain), today="2026-11-24")
    assert ctx["atm_iv_expiry"] == "2026-12-18"
    assert ctx["atm_iv"] == 0.40


def test_atm_iv_is_none_with_no_near_the_money_strike_anywhere():
    closes = _flat()
    chain = ([dated("2026-12-24", k, iv=0.0) for k in (90, 95, 100, 105, 110)]
             + [dated("2026-12-24", 70, iv=0.95)])
    ctx = build_market_context("MSFT", client=WindowClient(closes, chain), today="2026-11-24")
    assert ctx["atm_iv"] is None
    assert ctx["atm_iv_expiry"] is None and ctx["atm_iv_strike"] is None
    assert ctx["iv_regime"] is None            # never a regime off a far strike


def test_atm_iv_window_is_14_to_50_days_and_nothing_outside_is_sampled():
    # Mutation guard: widening the fetch (e.g. 5-90d) must fail here. The upper
    # bound stays 50 (the QF-044 print-in-window caveat reads it); the lower is
    # 50 minus the widest gap between standard monthlies (36 days).
    closes = _flat()
    chain = [dated("2026-12-02", 100, iv=0.40, delta=0.30, oi=900, volume=120),   # 8d
             dated("2027-02-07", 100, iv=0.40, delta=0.30, oi=900, volume=120)]   # 75d
    client = WindowClient(closes, chain)
    ctx = build_market_context("MSFT", client=client, today="2026-11-24")
    assert ctx["atm_iv"] is None and ctx["chain_liquid"] is None
    assert min(c["exp_gte"] for c in client.calls) == "2026-12-08"     # today+14
    assert max(c["exp_lte"] for c in client.calls) == "2027-01-13"     # today+50


def test_atm_iv_window_always_holds_a_standard_monthly():
    # Third Fridays are at most 36 days apart (35, plus one when a Good-Friday
    # expiry moves to Thursday), so every date's window must contain one.
    import marketdata
    lo, hi = marketdata._ATM_IV_WINDOW_DAYS
    assert hi - lo + 1 >= 36
    d = date(2026, 1, 1)
    while d <= date(2027, 12, 31):
        window = [d + timedelta(days=n) for n in range(lo, hi + 1)]
        assert any(x.weekday() == 4 and 15 <= x.day <= 21 for x in window), d
        d += timedelta(days=1)


def test_page_cap_cannot_hide_the_expiry_nearest_30_days():
    # A big chain fills the 250-row page with the first expiries it is sorted
    # by. The below-target half is read DESCENDING so the expiry nearest the
    # target is first on its page and clipping only drops the far tail.
    closes = _flat()
    chain = ([dated("2026-12-11", 60 + i * 0.5, iv=0.90) for i in range(250)]     # 17d, 250 rows
             + [dated("2026-12-23", 100, iv=0.42)])                               # 29d
    client = WindowClient(closes, chain)
    ctx = build_market_context("MSFT", client=client, today="2026-11-24")
    assert ctx["atm_iv_expiry"] == "2026-12-23"
    assert ctx["atm_iv"] == 0.42
    assert ctx["chain_clipped"] is True        # a full page is surfaced, never silent


def test_context_stamps_the_atm_iv_sampling_basis():
    import marketdata
    closes = _flat()
    chain = [dated("2026-12-18", 100, iv=0.40)]
    ctx = build_market_context("MSFT", client=WindowClient(closes, chain), today="2026-11-24")
    assert ctx["atm_iv_basis"] == marketdata.ATM_IV_BASIS
    assert ctx["chain_clipped"] is False
    # Undated fixture rows (no expiration_date) still yield an IV, with no expiry claimed.
    legacy = build_market_context(
        "MSFT", client=FakeClient(spot=100, closes=closes, chain=[contract(100, iv=0.37)]),
        today="2026-11-24")
    assert legacy["atm_iv"] == 0.37 and legacy["atm_iv_expiry"] is None


# --- today's still-forming bar is not a close (phase 1, audit 2026-11-24) -----
# The daily_bars pull includes today's RUNNING bar during the session. `spot`
# wants it; nothing that reads "closes" does — a 10:00 print is not a close, and
# a partial-day volume is not a day's volume. The clock is injected.

from datetime import datetime, timezone  # noqa: E402

from marketdata import return_20d, rsi  # noqa: E402


def _session_dates(n, last="2026-11-24"):
    """n consecutive weekdays ending on `last` (ISO), oldest first."""
    d, out = date.fromisoformat(last), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


class BarClient:
    """Dated daily bars (Polygon shape: `t` = session start, epoch ms) + a chain."""

    def __init__(self, closes, volumes=None, last="2026-11-24", chain=()):
        days = _session_dates(len(closes), last)
        self.bars = []
        for i, (d, c) in enumerate(zip(days, closes)):
            t = datetime(d.year, d.month, d.day, 5, 0, tzinfo=timezone.utc)   # midnight ET
            bar = {"c": c, "t": int(t.timestamp() * 1000)}
            if volumes is not None:
                bar["v"] = volumes[i]
            self.bars.append(bar)
        self._chain = list(chain)

    def previous_close(self, ticker):
        return {"c": self.bars[-2]["c"]}

    def daily_bars(self, ticker, from_date, to_date):
        return list(self.bars)

    def option_chain(self, ticker, exp_gte=None, exp_lte=None, contract_type="call", **_):
        return self._chain


_MID_SESSION = datetime(2026, 11, 24, 15, 0, tzinfo=timezone.utc)     # 10:00 ET
_AFTER_CLOSE = datetime(2026, 11, 24, 21, 30, tzinfo=timezone.utc)    # 16:30 ET


def _ramp_then_gap():
    """259 completed sessions of a steady climb, then today's bar gapping -30%."""
    done = [100.0 + 0.5 * i + (1.5 if i % 2 else 0.0) for i in range(259)]
    return done, done[-1] * 0.70


def test_forming_bar_is_excluded_from_every_close_derivation_mid_session():
    done, running = _ramp_then_gap()
    ctx = build_market_context("MSFT", client=BarClient(done + [running]),
                               today="2026-11-24", now=_MID_SESSION)
    assert ctx["spot"] == running                          # spot still sees the running bar
    assert ctx["daily_closes"][-1]["date"] == "2026-11-23"
    assert len(ctx["daily_closes"]) == 259 and ctx["bars"] == 259
    assert ctx["forming_bar"] == {"date": "2026-11-24", "close": running, "volume": None}
    assert ctx["realized_vol"] == pytest.approx(realized_vol(done))
    assert ctx["realized_vol_12m"] == pytest.approx(realized_vol(done, window=252))
    assert ctx["return_20d"] == pytest.approx(return_20d(done))
    assert ctx["rsi_14"] == pytest.approx(rsi(done))
    assert ctx["price_regime"] == classify_price_regime(done)
    assert ctx["price_regime"] != classify_price_regime(done + [running])   # the bar would have flipped it
    assert ctx["sma_50"] == pytest.approx(sma(done[-50:]))
    assert ctx["sma_200"] == pytest.approx(sma(done[-200:]))
    assert "forming" in ctx["notes"]


def test_bar_dated_today_is_a_close_once_the_regular_session_has_closed():
    done, running = _ramp_then_gap()
    ctx = build_market_context("MSFT", client=BarClient(done + [running]),
                               today="2026-11-24", now=_AFTER_CLOSE)
    assert ctx["forming_bar"] is None
    assert ctx["daily_closes"][-1] == {"date": "2026-11-24", "close": running, "volume": None}
    assert ctx["bars"] == 260
    assert ctx["return_20d"] == pytest.approx(return_20d(done + [running]))
    assert ctx["realized_vol"] == pytest.approx(realized_vol(done + [running]))


def test_session_close_is_1600_new_york_to_the_minute():
    done, running = _ramp_then_gap()
    client = BarClient(done + [running])
    before = build_market_context("MSFT", client=client, today="2026-11-24",
                                  now=datetime(2026, 11, 24, 20, 59, tzinfo=timezone.utc))
    at = build_market_context("MSFT", client=client, today="2026-11-24",
                              now=datetime(2026, 11, 24, 21, 0, tzinfo=timezone.utc))
    assert before["forming_bar"] is not None and at["forming_bar"] is None


def test_last_bar_from_an_earlier_session_is_never_treated_as_forming():
    # Pre-market / weekend: the newest bar is a finished prior session.
    done, _ = _ramp_then_gap()
    ctx = build_market_context("MSFT", client=BarClient(done, last="2026-11-23"),
                               today="2026-11-24", now=_MID_SESSION)
    assert ctx["forming_bar"] is None and ctx["bars"] == 259


def test_price_level_sweep_does_not_fire_on_the_forming_bar():
    import screener
    done, running = _ramp_then_gap()
    level = {"symbol": "MSFT", "level": done[-1] * 0.9, "dir": "below", "kind": "close",
             "set": "2026-11-02", "note": ""}

    def sweep(now):
        ctx = build_market_context("MSFT", client=BarClient(done + [running]),
                                   today="2026-11-24", now=now)
        rows = [(r["date"], r["close"]) for r in ctx["daily_closes"]]
        return screener.price_level_sweep([level], {"MSFT": rows})

    mid = sweep(_MID_SESSION)
    assert mid["fired"] == []                              # a 10:00 print is not a close
    assert mid["watch"][0]["last_close_date"] == "2026-11-23"
    assert [f["first_fired"] for f in sweep(_AFTER_CLOSE)["fired"]] == ["2026-11-24"]


def test_held_long_momentum_volume_leg_reads_the_last_completed_session():
    import screener
    # Yesterday: a down day on 2x the 50-day average volume (a distribution day).
    # Today, 10:00: slightly lower again on a sliver of a day's volume.
    done = [100.0] * 58 + [99.0]
    vols = [1_000_000.0] * 58 + [2_000_000.0]
    client = BarClient(done + [98.9], volumes=vols + [90_000.0])
    ctx = build_market_context("MSFT", client=client, today="2026-11-24", now=_MID_SESSION)
    closes, volumes, leg, dates = screener._momentum_series(ctx)
    assert leg == "ok" and dates[-1] == "2026-11-23"
    assert held_long_momentum(closes, volumes)["distribution_day"] is True


# --- mutation guards (phase 1, item 10; audit 2026-11-24) ---------------------
# Each of these survived a one-token mutation of a gate constant: the suite had
# a far-side example for every threshold and nothing near the line.
# (The ATM-IV fetch window's guard is
# test_atm_iv_window_is_14_to_50_days_and_nothing_outside_is_sampled, above.)

def test_liquidity_needs_open_interest_AND_volume_not_either():
    assert assess_liquidity([contract(110, delta=0.30, oi=5000, volume=0)]) is False
    assert assess_liquidity([contract(110, delta=0.30, oi=0, volume=5000)]) is False
    # both floors are inclusive, and each binds on its own
    assert assess_liquidity([contract(110, delta=0.30, oi=100, volume=10)]) is True
    assert assess_liquidity([contract(110, delta=0.30, oi=99, volume=10)]) is False
    assert assess_liquidity([contract(110, delta=0.30, oi=100, volume=9)]) is False


def _above_rising_sma50(last):
    """150 closes at 90, 49 at 100, then `last`: SMA50 > SMA200, spot above both."""
    return [90.0] * 150 + [100.0] * 49 + [last]


def test_strong_uptrend_line_is_five_percent_above_the_sma50():
    under = _above_rising_sma50(104.9)        # 4.80% above its SMA50
    over = _above_rising_sma50(105.3)         # 5.19% above
    assert 1.04 < under[-1] / sma(under[-50:]) < 1.05 < over[-1] / sma(over[-50:]) < 1.06
    assert classify_price_regime(under) == "uptrend"
    assert classify_price_regime(over) == "strong_uptrend"
    assert classify_price_regime(_above_rising_sma50(102.0)) == "uptrend"   # 1.96%: not strong


def test_iv_low_line_is_parity_with_realized_vol():
    # ratio 0.93 with a 4-vol-point gap: BELOW realized by a material spread = low
    assert classify_iv_regime(atm_iv=0.56, realized=0.60) == "low"
    # at parity, and just above it, it is not low
    assert classify_iv_regime(atm_iv=0.60, realized=0.60) == "normal"
    assert classify_iv_regime(atm_iv=0.64, realized=0.60) == "normal"
