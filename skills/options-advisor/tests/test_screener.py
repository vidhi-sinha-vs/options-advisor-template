"""Tests for the income-candidate screener (scripts/screener.py) — FW-7.x.

The core is a pure function over market-context dicts (the shape
`marketdata.build_market_context` returns), so no network stubbing is needed:
tests hand it contexts directly. `run_scan` takes an injectable `context_fn`.
"""
import json
import math
from datetime import date, datetime, timezone

import pytest

import screener
from optmath import price as bsm_price
from screener import (csp_lens, last_scan_age_days, leap_extrinsic,
                      parse_csp_lens_params, parse_universe, run_scan,
                      scan_is_stale, screen)
from usermemory import write_fact


def plant_fact(mem_dir, name, body, description="d"):
    """Write a fact file DIRECTLY, bypassing write_fact's parser gate (F-B5).

    The gate now refuses a malformed machine-read body at write time, but the
    scan-time degradation path stays as defense in depth — a bad body can
    still arrive via a hand edit or an older clone. These tests pin that path.
    """
    from pathlib import Path
    p = Path(str(mem_dir))
    p.mkdir(parents=True, exist_ok=True)
    (p / f"{name}.md").write_text(
        f"---\nname: {name}\ndescription: {description}\ntype: parameter\n"
        f"source: stated\ncreated: 2026-08-01\nupdated: 2026-08-01\n---\n\n{body}\n")


def ctx(symbol, atm_iv=0.40, rv=0.30, liquid=True, regime="sideways", rv12=None,
        **over):
    base = {
        "symbol": symbol,
        "as_of": "2026-07-06",
        "spot": 100.0,
        "price_regime": regime,
        "iv_regime": "high",
        "chain_liquid": liquid,
        "atm_iv": atm_iv,
        "realized_vol": rv,
        # Required since FRAMEWORK v2.11: `ranked` orders on IV minus the
        # 12-MONTH RV (FW-7.2, RESEARCH §4p VRP-T1/T2). Defaults to the 30-day
        # figure so legacy fixtures stay internally consistent (12m == 30d when
        # a test does not care about the split); pass rv12= to make the two
        # bases disagree, or realized_vol_12m=None to drop the field entirely.
        "realized_vol_12m": rv if rv12 is None else rv12,
        "return_20d": 0.02,
        "source": "polygon",
    }
    base.update(over)
    return base


# --- ranking (FW-7.2) ------------------------------------------------------

def test_ranks_descending_by_iv_rv_spread():
    result = screen([
        ctx("AAA", atm_iv=0.35, rv=0.30),   # spread 0.05
        ctx("BBB", atm_iv=0.50, rv=0.30),   # spread 0.20
        ctx("CCC", atm_iv=0.40, rv=0.32),   # spread 0.08
    ])
    assert [e["symbol"] for e in result["ranked"]] == ["BBB", "CCC", "AAA"]
    assert result["ranked"][0]["vrp_spread"] == pytest.approx(0.20)


def test_ordering_only_no_edge_claim_in_notes():
    result = screen([ctx("AAA")])
    assert "ordering" in result["notes"].lower()
    assert "edge" in result["notes"].lower()


# --- ranking basis = IV minus 12-MONTH RV (FW-7.2 v2.11, RESEARCH §4p) ------
#
# Goyal–Saretto's validated cross-sectional signal computes RV over the most
# recent twelve months (VRP-T1, 3-0) and is a ranking device (VRP-T2). The
# 30-day spread stays on every entry as a labeled recent-quiet readout.
# Doctrine under test: `ranked` orders on `vrp_spread_12m`; both columns are
# carried; the basis is stamped; a context with no 12-month figure is EXCLUDED
# with the reason stated — never silently ordered on the 30-day number.

def test_ranked_orders_on_the_12m_spread_when_it_disagrees_with_the_30d_one():
    result = screen([
        ctx("QUIET", atm_iv=0.50, rv=0.30, rv12=0.48),    # 30d +0.20, 12m +0.02
        ctx("STEADY", atm_iv=0.40, rv=0.38, rv12=0.30),   # 30d +0.02, 12m +0.10
    ])
    assert [e["symbol"] for e in result["ranked"]] == ["STEADY", "QUIET"]
    by = {e["symbol"]: e for e in result["ranked"]}
    assert by["QUIET"]["vrp_spread_12m"] == pytest.approx(0.02)
    assert by["QUIET"]["vrp_spread"] == pytest.approx(0.20)       # readout column intact
    assert by["STEADY"]["vrp_spread_12m"] == pytest.approx(0.10)
    assert by["STEADY"]["realized_vol_12m"] == pytest.approx(0.30)


def test_screen_reports_both_spread_columns_and_the_ranking_basis():
    result = screen([ctx("AAA", atm_iv=0.40, rv=0.30, rv12=0.35)])
    assert result["ranking_basis"] == "12m_hv"
    (e,) = result["ranked"]
    for key in ("vrp_spread", "vrp_spread_12m", "realized_vol", "realized_vol_12m"):
        assert key in e, f"{key} missing from the ranked entry"
    assert e["vrp_spread_12m"] == pytest.approx(0.05)
    assert e["vrp_spread"] == pytest.approx(0.10)


def test_notes_name_the_12m_basis_and_the_30d_readout():
    notes = screen([ctx("AAA")])["notes"].lower()
    assert "12-month" in notes
    assert "30-day" in notes and "readout" in notes


def test_missing_12m_rv_is_excluded_with_reason_never_ordered_on_30d():
    result = screen([
        ctx("NO12", atm_iv=0.60, rv=0.30, realized_vol_12m=None),  # richest 30d spread
        ctx("Z12", atm_iv=0.60, rv=0.30, realized_vol_12m=0.0),    # zero = feed artifact
        ctx("OKAY", atm_iv=0.35, rv=0.30, rv12=0.30),
    ])
    assert [e["symbol"] for e in result["ranked"]] == ["OKAY"]
    excluded = {e["symbol"]: e["reason"] for e in result["excluded"]}
    for sym in ("NO12", "Z12"):
        assert "12-month" in excluded[sym]
        assert "12-month basis" in excluded[sym]
        assert "FW-7.2" in excluded[sym] and "§4p" in excluded[sym]


def test_run_scan_stamps_the_ranking_basis(tmp_path):
    result = run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
                      today="2026-09-04", memory_dir=str(tmp_path / "mem"))
    assert result["ranking_basis"] == "12m_hv"
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    assert stamp["ranking_basis"] == "12m_hv"        # a later reader sees the basis
    assert "vrp_spread_12m" in stamp["ranked_entries"][0]


# --- hard screens (FW-7.3) -------------------------------------------------

def test_illiquid_and_unknown_liquidity_are_excluded():
    result = screen([
        ctx("THIN", liquid=False),
        ctx("UNKN", liquid=None),
        ctx("OKAY", liquid=True),
    ])
    assert [e["symbol"] for e in result["ranked"]] == ["OKAY"]
    excluded = {e["symbol"]: e["reason"] for e in result["excluded"]}
    assert "liquid" in excluded["THIN"].lower()
    assert "liquid" in excluded["UNKN"].lower()


def test_missing_or_invalid_iv_rv_is_excluded_never_guessed():
    result = screen([
        ctx("NOIV", atm_iv=None),
        ctx("NORV", rv=None),
        ctx("ZIV", atm_iv=0.0),   # zero IV is invalid, not "cheap"
        ctx("ZRV", rv=0.0),
        ctx("OKAY"),
    ])
    assert [e["symbol"] for e in result["ranked"]] == ["OKAY"]
    for row in result["excluded"]:
        assert "missing or invalid" in row["reason"]


def test_downtrend_is_excluded_with_reason():
    result = screen([ctx("DOWN", regime="downtrend"), ctx("SIDE")])
    assert [e["symbol"] for e in result["ranked"]] == ["SIDE"]
    (row,) = [e for e in result["excluded"] if e["symbol"] == "DOWN"]
    assert "downtrend" in row["reason"].lower()


def test_uptrends_are_ranked_not_excluded():
    result = screen([ctx("UP", regime="uptrend"), ctx("SU", regime="strong_uptrend")])
    assert len(result["ranked"]) == 2


# --- flags (FW-7.1) --------------------------------------------------------

def test_every_ranked_entry_carries_unconfirmed_event_flag():
    result = screen([ctx("AAA"), ctx("BBB")])
    for entry in result["ranked"]:
        assert any("UNCONFIRMED" in f for f in entry["flags"])


# --- run_scan orchestration + staleness stamp (FW-7.6) ---------------------

def test_run_scan_writes_stamp_and_survives_per_name_failure(tmp_path):
    def fake_context(symbol):
        if symbol == "BAD":
            raise RuntimeError("polygon down")
        return ctx(symbol)

    result = run_scan(["AAA", "BAD"], store_dir=str(tmp_path),
                      context_fn=fake_context, today="2026-07-06",
                      memory_dir=str(tmp_path / "mem"))
    assert [e["symbol"] for e in result["ranked"]] == ["AAA"]
    (row,) = [e for e in result["excluded"] if e["symbol"] == "BAD"]
    assert "fetch failed" in row["reason"].lower()

    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    assert stamp["as_of"] == "2026-07-06"
    assert stamp["ranked"] == ["AAA"]
    assert stamp["universe"] == ["AAA", "BAD"]


def test_last_scan_age_days_and_staleness(tmp_path):
    assert last_scan_age_days(str(tmp_path)) is None
    assert scan_is_stale(str(tmp_path)) is True          # never scanned
    run_scan(["AAA"], store_dir=str(tmp_path),
             context_fn=lambda s: ctx(s), today="2026-07-04",
             memory_dir=str(tmp_path / "mem"))
    assert last_scan_age_days(str(tmp_path), today="2026-07-06") == 2
    assert scan_is_stale(str(tmp_path), today="2026-07-04") is False  # same day
    assert scan_is_stale(str(tmp_path), today="2026-07-06") is True   # > _STALE_AFTER_DAYS


def test_scan_stamped_yesterday_is_stale_under_daily_default(tmp_path):
    # Daily-screener default (G-022): stale
    # unless the last scan is from TODAY. A yesterday scan must read stale.
    run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
             today="2026-07-14", memory_dir=str(tmp_path / "mem"))
    assert scan_is_stale(str(tmp_path), today="2026-07-15") is True


def test_scan_stamped_today_is_fresh_under_daily_default(tmp_path):
    run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
             today="2026-07-15", memory_dir=str(tmp_path / "mem"))
    assert scan_is_stale(str(tmp_path), today="2026-07-15") is False


def test_explicit_stale_after_days_override_keeps_old_behavior(tmp_path):
    # Memory-overridable exactly as before: an explicit stale_after_days=1
    # restores the old "yesterday's scan is still fresh" reading.
    run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
             today="2026-07-14", memory_dir=str(tmp_path / "mem"))
    assert scan_is_stale(str(tmp_path), today="2026-07-15", stale_after_days=1) is False
    assert scan_is_stale(str(tmp_path), today="2026-07-16", stale_after_days=1) is True


def test_wholly_failed_scan_leaves_no_stamp(tmp_path):
    def always_down(symbol):
        raise RuntimeError("polygon down")

    result = run_scan(["AAA", "BBB"], store_dir=str(tmp_path),
                      context_fn=always_down, today="2026-07-06",
                      memory_dir=str(tmp_path / "mem"))
    assert result["ranked"] == []
    assert len(result["excluded"]) == 2
    assert last_scan_age_days(str(tmp_path)) is None  # nudge must not be suppressed


def test_run_scan_accepts_a_generator_universe(tmp_path):
    result = run_scan((s for s in ["AAA", "BBB"]), store_dir=str(tmp_path),
                      context_fn=lambda s: ctx(s), today="2026-07-06",
                      memory_dir=str(tmp_path / "mem"))
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    assert stamp["universe"] == ["AAA", "BBB"]
    assert len(result["ranked"]) == 2


# --- B-005 extrinsic measure over a LEAP chain (FW-7.7, RISK-LEVELS.md) -----
# leap_extrinsic is pure over Polygon v3 option-snapshot dicts. Estimate basis:
# optmath.price at each contract's OWN IV (no live option quotes on this plan).
# Gate re-based 2026-07-23 (B-007): the rate carry K(1−e^(−rT)) is decomposed
# out and the ≤12% bar reads the VOL-ONLY extrinsic share (raw share kept for
# transparency); finding only — the B-005 gate itself fires at decision time
# on live quotes.

def leap_contract(strike, expiry="2028-07-21", delta=0.80, iv=0.28,
                  oi=500, volume=12, last_updated=None, kind="call"):
    # Real Polygon v3 snapshot shape (verified live 2026-07-17): epoch-NANOsecond
    # day.last_updated, absent if the contract never traded.
    day = {"close": 40.0, "volume": volume}
    if last_updated is not None:
        day["last_updated"] = last_updated
    return {
        "details": {"strike_price": strike, "expiration_date": expiry,
                    "contract_type": kind},
        "greeks": {"delta": delta},
        "implied_volatility": iv,
        "open_interest": oi,
        "day": day,
    }


def test_leap_extrinsic_math_matches_bsm_on_synthetic_chain():
    spot, today, r = 100.0, "2026-07-16", 0.04
    ns = int(datetime(2026, 7, 14, 15, 0, tzinfo=timezone.utc).timestamp() * 1e9)
    c = leap_contract(70.0, expiry="2028-07-21", delta=0.82, iv=0.28,
                      oi=321, last_updated=ns)
    T = (date(2028, 7, 21) - date(2026, 7, 16)).days / 365.25
    est = bsm_price(100.0, 70.0, 0.28, T, 0.04)
    carry = 70.0 * (1.0 - math.exp(-0.04 * T))   # K(1 − e^(−rT)): the rate floor
    out = leap_extrinsic([c], spot, today, r)
    best = out["best"]
    assert best["est_price"] == pytest.approx(est)
    # raw decomposition — kept for transparency, no longer the gated quantity
    assert best["extrinsic_usd"] == pytest.approx(est - 30.0)
    assert best["extrinsic_pct"] == pytest.approx(100.0 * (est - 30.0) / est)
    # rate-carry / vol-only decomposition (B-007, 2026-07-23):
    # carry = K(1−e^(−rT)); vol = est − (S−K) − carry = est − S + K·e^(−rT)
    assert best["carry_usd"] == pytest.approx(carry)
    assert best["carry_pct"] == pytest.approx(100.0 * carry / est)
    assert best["vol_extrinsic_usd"] == pytest.approx(est - 30.0 - carry)
    assert best["vol_extrinsic_usd"] == pytest.approx(
        est - 100.0 + 70.0 * math.exp(-0.04 * T))   # closed form, same number
    assert best["vol_extrinsic_pct"] == pytest.approx(
        100.0 * (est - 30.0 - carry) / est)
    assert best["strike"] == 70.0 and best["expiry"] == "2028-07-21"
    assert best["delta"] == 0.82
    assert best["open_interest"] == 321
    assert best["last_trade_age_days"] == 2          # epoch-ns → calendar days
    assert out["in_band_count"] == 1
    assert out["skipped_no_greeks"] == 0


def test_leap_extrinsic_never_traded_contract_says_so():
    out = leap_extrinsic([leap_contract(70.0)], 100.0, "2026-07-16", r=0.04)
    assert out["best"]["last_trade_age_days"] == "never traded"


def test_leap_extrinsic_boundary_exactly_12_pct_vol_only_passes(monkeypatch):
    # Boundary is part of the contract: VOL-ONLY extrinsic exactly 12.0% of
    # premium PASSES (pass = ≤ _LEAP_VOL_EXTRINSIC_MAX_PCT, re-based 2026-07-23).
    # Pin the estimate and use r=0: carry K(1−e^(−rT)) is exactly 0, the
    # vol-only share reduces to the raw share, and every number below is exact
    # dyadic float arithmetic — the boundary comparison is deterministic.
    monkeypatch.setattr(screener, "_bsm_price", lambda *a, **k: 12.5)
    out = leap_extrinsic([leap_contract(89.0)], 100.0, "2026-07-16", r=0.0)
    assert out["best"]["carry_usd"] == 0.0                       # r=0 → no rate floor
    assert out["best"]["vol_extrinsic_pct"] == pytest.approx(12.0)  # (12.5 − 11) / 12.5
    assert out["best"]["passes"] is True
    assert out["vol_extrinsic_max_pct"] == 12.0
    out = leap_extrinsic([leap_contract(89.05)], 100.0, "2026-07-16", r=0.0)
    assert out["best"]["vol_extrinsic_pct"] == pytest.approx(12.4)  # just over → FAIL
    assert out["best"]["passes"] is False


def test_leap_extrinsic_low_iv_case_passes_vol_only_where_raw_15_failed():
    # B-007 discrimination case (a low-vol quality name, measured): at 2026 rates the
    # carry floor alone ran 15–26% of premium, so quality low-vol candidates
    # failed the superseded raw ≤15% gate on financing cost, never on vol. The
    # vol-only ≤12% bar passes them; the raw share stays reported for
    # transparency (and shows the old gate WOULD have rejected this contract).
    spot, today, r = 350.8, "2026-07-23", 0.0426
    c = leap_contract(250.0, expiry="2028-09-15", delta=0.80, iv=0.26)
    T = (date(2028, 9, 15) - date(2026, 7, 23)).days / 365.25   # ≈ 26 months
    est = bsm_price(spot, 250.0, 0.26, T, r)
    carry = 250.0 * (1.0 - math.exp(-r * T))
    out = leap_extrinsic([c], spot, today, r)
    best = out["best"]
    assert best["extrinsic_pct"] > 15.0        # the superseded raw gate REJECTED this
    assert best["vol_extrinsic_pct"] == pytest.approx(
        100.0 * (est - (spot - 250.0) - carry) / est)
    assert best["vol_extrinsic_pct"] < 12.0    # ~5.3% — cheap vol, expensive carry
    assert best["passes"] is True


def test_leap_extrinsic_high_iv_case_fails_both_measures():
    # A high-vol name (measured: raw 41.5% → vol-only 34.3%): expensive vol
    # stays rejected — the re-base removed the rate-carry noise, not the bar.
    spot, today, r = 120.0, "2026-07-23", 0.0426
    c = leap_contract(95.0, expiry="2028-09-15", delta=0.78, iv=0.55)
    out = leap_extrinsic([c], spot, today, r)
    best = out["best"]
    assert best["extrinsic_pct"] > 15.0        # failed the old raw gate too
    assert best["vol_extrinsic_pct"] > 12.0    # ~35% — expensive vol, still FAIL
    assert best["passes"] is False


def test_leap_extrinsic_out_of_band_ignored_missing_greeks_counted():
    chain = [
        leap_contract(60.0, delta=0.93),      # above band → ignored, not skipped
        leap_contract(98.0, delta=0.55),      # below band → ignored, not skipped
        {"details": {"strike_price": 80.0, "expiration_date": "2028-07-21",
                     "contract_type": "call"},
         "open_interest": 10, "day": {}},     # no greeks/IV → COUNTED, never guessed
        leap_contract(78.0, delta=0.80, iv=None),   # missing IV → counted too
        leap_contract(70.0, kind="put", delta=0.80),  # put → never selected
        leap_contract(75.0, delta=0.80),
    ]
    out = leap_extrinsic(chain, 100.0, "2026-07-16", r=0.04)
    assert out["in_band_count"] == 1
    assert out["skipped_no_greeks"] == 2
    assert out["best"]["strike"] == 75.0


def test_leap_extrinsic_best_is_lowest_vol_extrinsic_share():
    # Selection keys on the GATED quantity (vol-only share), never the raw
    # share. Same strike, two tenors: the long-dated low-IV call carries MORE
    # rate floor (higher raw share) but LESS vol premium — it must win.
    spot, today, r = 100.0, "2026-07-23", 0.0426
    short_rich = leap_contract(80.0, expiry="2028-01-21", delta=0.80, iv=0.40)
    long_cheap = leap_contract(80.0, expiry="2029-06-15", delta=0.80, iv=0.22)
    out = leap_extrinsic([short_rich, long_cheap], spot, today, r)
    assert out["in_band_count"] == 2

    def shares(expiry_d, iv):
        T = (expiry_d - date(2026, 7, 23)).days / 365.25
        est = bsm_price(spot, 80.0, iv, T, r)
        carry = 80.0 * (1.0 - math.exp(-r * T))
        raw = est - 20.0
        return 100.0 * raw / est, 100.0 * (raw - carry) / est

    raw_short, vol_short = shares(date(2028, 1, 21), 0.40)
    raw_long, vol_long = shares(date(2029, 6, 15), 0.22)
    assert raw_short < raw_long      # raw share would have picked the OTHER one
    assert vol_long < vol_short      # …but the vol share is what the gate reads
    assert out["best"]["expiry"] == "2029-06-15"
    assert out["best"]["vol_extrinsic_pct"] == pytest.approx(vol_long)
    assert out["best"]["passes"] is (vol_long <= 12.0)
    # a chain with only a rich-vol contract fails the measure
    out_fail = leap_extrinsic([short_rich], spot, today, r)
    assert out_fail["best"]["passes"] is False


def test_leap_extrinsic_empty_band_reports_counts_and_basis():
    out = leap_extrinsic([leap_contract(98.0, delta=0.55)], 100.0,
                         "2026-07-16", r=0.04)
    assert out["best"] is None
    assert out["in_band_count"] == 0
    assert "BSM" in out["basis"]


# --- conditional 0.90Δ band extension (§4o) -----
# The primary 0.75–0.85 band is UNCHANGED. Only when NO in-band strike passes
# the ≤12% vol-only gate does the SEARCH extend to 0.85–0.90 (RESEARCH.md §4o:
# practitioner delta conventions span 0.70–1.00, endpoint conventions verified
# 3-0 each; §4o's measured case met the 12% line only at 0.86–0.87Δ while
# the band ran 14–36% at IV ~51–55).
# Extended results ship LABELED (`extended_band: True`) with the §4o leverage
# caveat — never silently mixed with in-band results.
# Deterministic setup mirrors the boundary test: pin the BSM estimate at 12.5
# and use r=0 (carry = 0, vol share = raw share); with spot 100 the share is
# (12.5 − (100 − K))/12.5 — K=89 → 12.0% PASS, K=89.05 → 12.4% FAIL,
# K=88 → 4.0% PASS, K=90 → 20.0% FAIL.

def test_leap_delta_extension_constant_is_090():
    # Provenance constant exists: sanctioned conditional extension bound
    # (raised from an earlier 0.87,
    # RESEARCH.md §4o), never the default.
    assert screener._LEAP_DELTA_EXTENSION == 0.90


def test_leap_extrinsic_in_band_pass_never_triggers_extension(monkeypatch):
    monkeypatch.setattr(screener, "_bsm_price", lambda *a, **k: 12.5)
    chain = [
        leap_contract(89.0, delta=0.80),   # in-band, 12.0% → PASS
        leap_contract(88.0, delta=0.86),   # extension band, 4.0% — LOWER share
    ]
    out = leap_extrinsic(chain, 100.0, "2026-07-16", r=0.0)
    # the in-band pass wins outright; the extension is never consulted
    assert out["best"]["strike"] == 89.0
    assert out["best"]["passes"] is True
    assert "extended_band" not in out["best"]
    assert "extended_band_used" not in out
    assert "extension_note" not in out
    assert out["in_band_count"] == 1           # extension rows never inflate it
    assert out["delta_band"] == [0.75, 0.85]   # primary band unchanged


def test_leap_extrinsic_extension_returns_labeled_passing_strike(monkeypatch):
    monkeypatch.setattr(screener, "_bsm_price", lambda *a, **k: 12.5)
    chain = [
        leap_contract(89.05, delta=0.80),  # in-band best, 12.4% → FAIL
        leap_contract(89.0, delta=0.86),   # extended, 12.0% → PASS
    ]
    out = leap_extrinsic(chain, 100.0, "2026-07-16", r=0.0)
    best = out["best"]
    assert best["strike"] == 89.0 and best["delta"] == 0.86
    assert best["passes"] is True
    assert best["extended_band"] is True       # labeled, never silent
    assert out["extended_band_used"] is True
    assert out["delta_band_extension"] == 0.90
    # §4o leverage caveat travels with every extended result
    assert "leverage" in out["extension_note"]
    assert "§4o" in out["extension_note"]
    assert "staged shares" in out["extension_note"]
    # the failing in-band best is preserved for transparency — no mixing
    assert out["in_band_best"]["strike"] == 89.05
    assert out["in_band_best"]["passes"] is False
    assert "extended_band" not in out["in_band_best"]
    assert out["in_band_count"] == 1
    assert out["delta_band"] == [0.75, 0.85]   # primary band unchanged


def test_leap_extrinsic_extension_bound_respected(monkeypatch):
    # 0.91Δ is OUTSIDE the sanctioned extension — never scanned, never
    # returned, even when it would pass and nothing else does.
    monkeypatch.setattr(screener, "_bsm_price", lambda *a, **k: 12.5)
    chain = [
        leap_contract(89.05, delta=0.80),  # in-band, 12.4% → FAIL
        leap_contract(88.0, delta=0.91),   # beyond 0.90 — would pass at 4.0%
    ]
    out = leap_extrinsic(chain, 100.0, "2026-07-16", r=0.0)
    assert out["best"]["strike"] == 89.05      # unchanged degrade: in-band fail
    assert out["best"]["passes"] is False
    assert "extended_band" not in out["best"]
    assert "extended_band_used" not in out
    assert "extension_note" not in out


def test_leap_extrinsic_extension_boundary_delta_090_included(monkeypatch):
    # bound is inclusive: exactly 0.90Δ is the last sanctioned depth
    # (§4o)
    monkeypatch.setattr(screener, "_bsm_price", lambda *a, **k: 12.5)
    chain = [
        leap_contract(89.05, delta=0.80),  # in-band → FAIL
        leap_contract(89.0, delta=0.90),   # exactly at the bound → PASS
    ]
    out = leap_extrinsic(chain, 100.0, "2026-07-16", r=0.0)
    assert out["best"]["delta"] == 0.90
    assert out["best"]["extended_band"] is True


def test_leap_extrinsic_nothing_passes_anywhere_is_unchanged(monkeypatch):
    # No pass in-band AND no pass in the extension → block/degrade behavior
    # is exactly the pre-extension contract: failing in-band best, no
    # extended keys anywhere.
    monkeypatch.setattr(screener, "_bsm_price", lambda *a, **k: 12.5)
    chain = [
        leap_contract(89.05, delta=0.80),  # in-band, 12.4% → FAIL
        leap_contract(90.0, delta=0.86),   # extended, 20.0% → FAIL
    ]
    out = leap_extrinsic(chain, 100.0, "2026-07-16", r=0.0)
    assert out["best"]["strike"] == 89.05
    assert out["best"]["passes"] is False
    assert "extended_band" not in out["best"]
    assert "extended_band_used" not in out
    assert "extension_note" not in out
    assert "in_band_best" not in out


def test_leap_extrinsic_extension_from_empty_primary_band(monkeypatch):
    # An empty primary band is the degenerate "no in-band pass": the extension
    # still applies, labeled, with in_band_best None.
    monkeypatch.setattr(screener, "_bsm_price", lambda *a, **k: 12.5)
    out = leap_extrinsic([leap_contract(89.0, delta=0.86)], 100.0,
                         "2026-07-16", r=0.0)
    assert out["in_band_count"] == 0
    assert out["best"]["delta"] == 0.86
    assert out["best"]["extended_band"] is True
    assert out["extended_band_used"] is True
    assert out["in_band_best"] is None


def test_leap_extrinsic_extension_picks_lowest_vol_share_among_passers(monkeypatch):
    monkeypatch.setattr(screener, "_bsm_price", lambda *a, **k: 12.5)
    chain = [
        leap_contract(89.05, delta=0.80),  # in-band → FAIL
        leap_contract(89.0, delta=0.86),   # extended, 12.0% → PASS
        leap_contract(88.0, delta=0.87),   # extended, 4.0% → PASS (best)
    ]
    out = leap_extrinsic(chain, 100.0, "2026-07-16", r=0.0)
    assert out["best"]["strike"] == 88.0
    assert out["best"]["extended_band"] is True


# --- run_scan wiring: B-005 enrichment of leap_lens survivors (FW-7.7) -------
# Lazy (survivors only), per-name degradable, estimate-basis labeled. leap_r has
# NO authored default — a low default would understate extrinsic, the dangerous
# direction for a buy gate.

def _leap_ctx(symbol, **over):
    return ctx(symbol, atm_iv=0.25, rv=0.32, iv_regime="low", **over)


def _one_contract_chain(symbol, today, spot):
    return [leap_contract(75.0)], False


def test_run_scan_calls_leap_chain_only_for_lens_survivors(tmp_path):
    calls = []

    def chain_fn(symbol, today, spot):
        calls.append(symbol)
        return [leap_contract(75.0)], False

    def context_fn(s):
        if s == "LOWA":
            return _leap_ctx(s)
        if s == "DOWN":                       # excluded by hard screen
            return _leap_ctx(s, regime="downtrend")
        return ctx(s)                          # ranked-only (high IV)

    result = run_scan(["LOWA", "DOWN", "RICH"], store_dir=str(tmp_path / "store"),
                      context_fn=context_fn, today="2026-07-16",
                      memory_dir=str(tmp_path / "mem"),
                      leap_chain_fn=chain_fn, leap_r=0.04)
    assert calls == ["LOWA"]                  # never ranked-only or excluded names
    (entry,) = result["leap_lens"]
    assert entry["b005_extrinsic"]["available"] is True
    assert entry["b005_extrinsic"]["best"]["strike"] == 75.0
    # leap_lens entries are the same dicts as their ranked counterparts, so the
    # enrichment mirrors onto the ranked view automatically
    ranked_entry = [e for e in result["ranked"] if e["symbol"] == "LOWA"][0]
    assert ranked_entry["b005_extrinsic"]["available"] is True


def test_run_scan_leap_chain_failure_degrades_that_entry_only(tmp_path):
    def chain_fn(symbol, today, spot):
        if symbol == "BADC":
            raise RuntimeError("polygon down")
        return [leap_contract(75.0)], False

    result = run_scan(["BADC", "GOOD"], store_dir=str(tmp_path / "store"),
                      context_fn=lambda s: _leap_ctx(s), today="2026-07-16",
                      memory_dir=str(tmp_path / "mem"),
                      leap_chain_fn=chain_fn, leap_r=0.04)
    by = {e["symbol"]: e for e in result["leap_lens"]}
    assert set(by) == {"BADC", "GOOD"}        # never dropped from the lens
    assert by["BADC"]["b005_extrinsic"]["available"] is False
    assert "polygon down" in by["BADC"]["b005_extrinsic"]["reason"]
    assert by["GOOD"]["b005_extrinsic"]["available"] is True
    assert len(result["ranked"]) == 2         # the scan itself is unaffected


def test_run_scan_leap_r_missing_reports_unavailable_naming_input(tmp_path):
    calls = []

    def chain_fn(symbol, today, spot):
        calls.append(symbol)
        return [leap_contract(75.0)], False

    result = run_scan(["LOWA"], store_dir=str(tmp_path / "store"),
                      context_fn=lambda s: _leap_ctx(s), today="2026-07-16",
                      memory_dir=str(tmp_path / "mem"),
                      leap_chain_fn=chain_fn)   # leap_r not supplied
    (entry,) = result["leap_lens"]
    assert entry["b005_extrinsic"]["available"] is False
    assert "leap_r" in entry["b005_extrinsic"]["reason"]
    assert calls == []                        # no fetch spent on an impossible estimate


def test_run_scan_clipped_chain_surfaces_note(tmp_path):
    def chain_fn(symbol, today, spot):
        return [leap_contract(75.0)], True    # fetcher reports clipping

    result = run_scan(["LOWA"], store_dir=str(tmp_path / "store"),
                      context_fn=lambda s: _leap_ctx(s), today="2026-07-16",
                      memory_dir=str(tmp_path / "mem"),
                      leap_chain_fn=chain_fn, leap_r=0.04)
    (entry,) = result["leap_lens"]
    b005 = entry["b005_extrinsic"]
    assert b005["clipped"] is True
    assert "250" in b005["clip_note"]         # explicit, never silent


def test_run_scan_enriched_entries_carry_basis_and_caveats(tmp_path):
    result = run_scan(["LOWA"], store_dir=str(tmp_path / "store"),
                      context_fn=lambda s: _leap_ctx(s), today="2026-07-16",
                      memory_dir=str(tmp_path / "mem"),
                      leap_chain_fn=_one_contract_chain, leap_r=0.04)
    (entry,) = result["leap_lens"]
    basis = entry["b005_extrinsic"]["basis"]
    assert "BSM" in basis                     # estimate at the contract's own IV
    assert "no live option quotes" in basis
    assert "carry" in basis                   # decomposition stated (B-007)
    assert "unspent capital" in basis         # carry-offset rationale stated
    assert "q=0" in basis                     # conservative: overstates the vol
    assert "vol share" in basis               #   share → biases toward FAIL
    assert "QF-001" in basis                  # fundamentals-first gates entry
    assert "live platform quotes" in basis    # the gate fires at decision time
    assert "no expected-edge claim" in basis
    assert entry["b005_extrinsic"]["clipped"] is False


# --- universe parsing ------------------------------------------------------

def test_parse_universe_handles_commas_whitespace_case():
    assert parse_universe("nvda, amd\n mu,AVGO  tsm") == [
        "NVDA", "AMD", "MU", "AVGO", "TSM"]
    assert parse_universe("") == []


# --- LEAP lens (FW-7.7, RESEARCH.md §4j) ------------------------------------
# Dual lens: low-IV names stay in the premium ranking (ordering only) but are
# flagged as potential core-LEAP entry candidates. Convention-labeled.

def test_low_iv_names_flagged_for_leap_lens():
    result = screen([
        ctx("SELL", atm_iv=0.50, rv=0.30),
        ctx("LEAP", atm_iv=0.25, rv=0.32, iv_regime="low"),
    ])
    assert [e["symbol"] for e in result["leap_lens"]] == ["LEAP"]
    leap_entry = [e for e in result["ranked"] if e["symbol"] == "LEAP"][0]
    assert any("FW-7.7" in f for f in leap_entry["flags"])


def test_leap_lens_respects_hard_screens():
    result = screen([ctx("ILQ", atm_iv=0.25, rv=0.32, iv_regime="low", liquid=False)])
    assert result["leap_lens"] == []


def test_normal_and_high_iv_names_not_leap_flagged():
    result = screen([
        ctx("AAA", atm_iv=0.40, rv=0.30),                       # iv_regime "high" (ctx default)
        ctx("NRM", atm_iv=0.35, rv=0.34, iv_regime="normal"),
    ])
    assert result["leap_lens"] == []


# --- acquisition CSP lens (FW-7.8) ------------------------------------------
# Pure view over already-screened rows: own-worthy membership, ATM-collateral
# cap fit (spot × 100 ≤ cap), acquisition IV ceiling. Names on the list that
# fail cap or ceiling are SHOWN with markers, never silently hidden (the
# hand sweep once buried two names exactly this way). Parameters are the
# user's recorded decisions from the csp-lens-params memory fact.

_LENS_ARGS = dict(cap_usd=45000.0, iv_ceiling_pct=120.0)


def test_csp_lens_filters_to_own_worthy_membership():
    rows = screen([ctx("QCOM"), ctx("RAND")])["ranked"]
    entries = csp_lens(rows, own_worthy=["QCOM"], **_LENS_ARGS)
    assert [e["symbol"] for e in entries] == ["QCOM"]  # non-own-worthy absent — that IS the lens


def test_csp_lens_preserves_iv_rv_ordering():
    rows = screen([
        ctx("AAA", atm_iv=0.35, rv=0.30),   # spread 0.05
        ctx("BBB", atm_iv=0.50, rv=0.30),   # spread 0.20 → first (FW-7.2, ordering only)
    ])["ranked"]
    entries = csp_lens(rows, own_worthy=["AAA", "BBB"], **_LENS_ARGS)
    assert [e["symbol"] for e in entries] == ["BBB", "AAA"]


def test_csp_lens_orders_on_the_12m_spread_and_carries_both_columns():
    # FW-7.2 v2.11: the lens inherits the 12-month ordering from `ranked`.
    rows = screen([
        ctx("QUIET", atm_iv=0.50, rv=0.30, rv12=0.48),    # 30d +0.20, 12m +0.02
        ctx("STEADY", atm_iv=0.40, rv=0.38, rv12=0.30),   # 30d +0.02, 12m +0.10
    ])["ranked"]
    entries = csp_lens(rows, own_worthy=["QUIET", "STEADY"], **_LENS_ARGS)
    assert [e["symbol"] for e in entries] == ["STEADY", "QUIET"]
    for e in entries:
        assert "vrp_spread" in e and "vrp_spread_12m" in e
    assert entries[0]["vrp_spread_12m"] == pytest.approx(0.10)
    assert entries[0]["vrp_spread"] == pytest.approx(0.02)


def test_csp_lens_cap_blocked_is_shown_with_arithmetic():
    rows = screen([ctx("LITE", spot=554.0), ctx("QCOM", spot=160.0)])["ranked"]
    entries = csp_lens(rows, own_worthy=["LITE", "QCOM"], **_LENS_ARGS)
    by = {e["symbol"]: e for e in entries}
    assert by["QCOM"]["cap_blocked"] is False
    assert by["QCOM"]["collateral_usd"] == pytest.approx(16000.0)
    lite = by["LITE"]                      # 554 × 100 = 55,400 > 45,000
    assert lite["cap_blocked"] is True     # shown with the arithmetic, never hidden
    assert lite["collateral_usd"] == pytest.approx(55400.0)
    assert "55,400" in lite["cap_note"] and "45,000" in lite["cap_note"]


def test_csp_lens_missing_spot_blocks_with_reason_never_guesses():
    rows = screen([ctx("QCOM", spot=None)])["ranked"]
    (entry,) = csp_lens(rows, own_worthy=["QCOM"], **_LENS_ARGS)
    assert entry["cap_blocked"] is True
    assert "spot" in entry["cap_note"].lower()


def test_csp_lens_over_ceiling_shown_spreads_only():
    rows = screen([
        ctx("SPCX", atm_iv=1.50, rv=1.20),   # 150% IV > 120 ceiling
        ctx("QCOM", atm_iv=0.40, rv=0.30),
    ])["ranked"]
    entries = csp_lens(rows, own_worthy=["SPCX", "QCOM"], **_LENS_ARGS)
    by = {e["symbol"]: e for e in entries}
    assert by["SPCX"]["spreads_only"] is True     # tagged, not silently hidden
    assert "ceiling" in by["SPCX"]["spreads_only_note"].lower()
    assert by["QCOM"]["spreads_only"] is False


def test_csp_lens_states_30d_expected_move():
    rows = screen([ctx("QCOM", atm_iv=0.40, rv=0.30, spot=160.0)])["ranked"]
    (entry,) = csp_lens(rows, own_worthy=["QCOM"], **_LENS_ARGS)
    em = 0.40 * math.sqrt(30 / 365)
    assert entry["expected_move_30d_pct"] == pytest.approx(em)
    assert entry["expected_move_30d_usd"] == pytest.approx(160.0 * em)


def test_csp_lens_entries_keep_unconfirmed_event_flag():
    rows = screen([ctx("QCOM")])["ranked"]
    (entry,) = csp_lens(rows, own_worthy=["QCOM"], **_LENS_ARGS)
    assert any("UNCONFIRMED" in f for f in entry["flags"])


# --- csp-lens-params parsing (FW-7.8) ----------------------------------------
# The documented body format (SCREENER.md): simple `key: value` lines. A prose
# body must fail loudly — the parse_universe prose-body precedent.

_GOOD_BODY = ("own_worthy: QCOM, GOOG, ABBV, INTC, ARM, CRDO, MRVL, SPCX, LITE, FN\n"
              "cap_usd: 45000\n"
              "iv_ceiling_pct: 120\n")


def test_parse_csp_lens_params_happy_path():
    params = parse_csp_lens_params(_GOOD_BODY)
    assert params["own_worthy"][:2] == ["QCOM", "GOOG"]
    assert len(params["own_worthy"]) == 10
    assert params["cap_usd"] == pytest.approx(45000.0)
    assert params["iv_ceiling_pct"] == pytest.approx(120.0)


def test_parse_csp_lens_params_rejects_prose_body():
    with pytest.raises(ValueError, match="key: value"):
        parse_csp_lens_params("wheel the names the user likes when they are cheap")


def test_parse_csp_lens_params_names_missing_key():
    with pytest.raises(ValueError, match="cap_usd"):
        parse_csp_lens_params("own_worthy: QCOM\niv_ceiling_pct: 120")


def test_parse_csp_lens_params_names_bad_number():
    with pytest.raises(ValueError, match="cap_usd"):
        parse_csp_lens_params("own_worthy: QCOM\ncap_usd: lots\niv_ceiling_pct: 120")


def test_parse_csp_lens_params_rejects_empty_list_and_unknown_key():
    with pytest.raises(ValueError, match="own_worthy"):
        parse_csp_lens_params("own_worthy:\ncap_usd: 45000\niv_ceiling_pct: 120")
    with pytest.raises(ValueError, match="own_worty"):   # typo named, not guessed at
        parse_csp_lens_params("own_worty: QCOM\ncap_usd: 45000\niv_ceiling_pct: 120")


# --- run_scan wiring: params from the memory fact (FW-7.8) -------------------
# Missing or malformed fact → the lens reports itself unavailable NAMING the
# fact — never a partial or guessed view.

def test_run_scan_csp_lens_unavailable_when_fact_missing(tmp_path):
    result = run_scan(["QCOM"], store_dir=str(tmp_path / "store"),
                      context_fn=lambda s: ctx(s), today="2026-07-14",
                      memory_dir=str(tmp_path / "mem"))
    lens = result["csp_lens"]
    assert lens["available"] is False
    assert "csp-lens-params" in lens["reason"]


def test_run_scan_csp_lens_unavailable_when_fact_malformed(tmp_path):
    plant_fact(tmp_path / "mem", "csp-lens-params",
               "wheel the good names", description="CSP lens parameters")
    result = run_scan(["QCOM"], store_dir=str(tmp_path / "store"),
                      context_fn=lambda s: ctx(s), today="2026-07-14",
                      memory_dir=str(tmp_path / "mem"))
    lens = result["csp_lens"]
    assert lens["available"] is False
    assert "csp-lens-params" in lens["reason"]
    assert "key: value" in lens["reason"]     # says WHAT is malformed


def test_run_scan_wires_csp_lens_from_memory_fact(tmp_path):
    write_fact(str(tmp_path / "mem"), "csp-lens-params", "CSP lens parameters",
               "own_worthy: QCOM, LITE\ncap_usd: 45000\niv_ceiling_pct: 120")

    def fake_context(symbol):
        return ctx(symbol, spot=554.0 if symbol == "LITE" else 160.0)

    result = run_scan(["QCOM", "LITE", "RAND"], store_dir=str(tmp_path / "store"),
                      context_fn=fake_context, today="2026-07-14",
                      memory_dir=str(tmp_path / "mem"))
    lens = result["csp_lens"]
    assert lens["available"] is True
    by = {e["symbol"]: e for e in lens["entries"]}
    assert set(by) == {"QCOM", "LITE"}          # RAND not own-worthy → absent
    assert by["LITE"]["cap_blocked"] is True    # shown with the arithmetic, not hidden
    assert by["QCOM"]["cap_blocked"] is False


# --- technical lenses (B-016, 2026-07-29) ----------------------------------
# By design: RSI and the 50/200 cross reported as SEPARATE lenses (never
# ANDed — ANDed flagged 49% of her universe as a state, or 2 hits/yr as an
# event); golden cross = RECOVERY, death cross = DRAWDOWN; rsi_floor is hers to set.
# All three are owner parameters in the `technical-lens-params` fact, never
# hardcoded. Descriptive only — no expected-edge claim attaches to any lens.

def tctx(symbol, rsi=50.0, cross=None, since=None, regime="sideways", liquid=True, **over):
    base = ctx(symbol, regime=regime, liquid=liquid)
    base.update({"rsi_14": rsi, "sma_50": 110.0, "sma_200": 100.0,
                 "pct_vs_sma50": 0.05, "pct_vs_sma200": 0.10,
                 "sma50_vs_sma200": "above",
                 "sma_cross": {"cross": cross, "sessions_since": since, "reason": None}})
    base.update(over)
    return base


def test_parse_technical_lens_params_reads_her_values():
    from screener import parse_technical_lens_params
    p = parse_technical_lens_params(
        "rsi_floor: 38\ngolden_cross_lens: recovery\ndeath_cross_lens: drawdown\n"
        "cross_lookback_sessions: 252\n")
    assert p["rsi_floor"] == 38.0
    assert p["golden_cross_lens"] == "recovery"
    assert p["death_cross_lens"] == "drawdown"
    assert p["cross_lookback_sessions"] == 252


def test_parse_technical_lens_params_tolerates_hash_comments():
    # csp-lens-params was once silently disabled when prose was
    # appended to it. A '#' comment convention gives provenance notes a safe
    # home instead of a place that breaks the parser.
    from screener import parse_technical_lens_params
    p = parse_technical_lens_params(
        "rsi_floor: 38\n\n# set by the user\n"
        "# not research-backed -- owner parameter\n"
        "golden_cross_lens: recovery\ndeath_cross_lens: drawdown\ncross_lookback_sessions: 252\n")
    assert p["rsi_floor"] == 38.0


def test_parse_technical_lens_params_rejects_prose_and_bad_values():
    from screener import parse_technical_lens_params
    with pytest.raises(ValueError):
        parse_technical_lens_params("She wants RSI under 38 and a golden cross.")
    with pytest.raises(ValueError):
        parse_technical_lens_params("rsi_floor: abc\ngolden_cross_lens: recovery\n"
                                    "death_cross_lens: drawdown\ncross_lookback_sessions: 252\n")
    with pytest.raises(ValueError):        # missing key
        parse_technical_lens_params("rsi_floor: 38\n")


def test_technical_lenses_split_rsi_from_the_cross():
    from screener import technical_lenses
    contexts = [tctx("AAA", rsi=30.0), tctx("BBB", rsi=45.0, cross="golden", since=5),
                tctx("CCC", rsi=60.0, cross="death", since=2)]
    out = technical_lenses(contexts, rsi_floor=38.0, cross_lookback_sessions=252)
    assert [e["symbol"] for e in out["rsi_lens"]] == ["AAA"]
    assert [e["symbol"] for e in out["recovery_lens"]] == ["BBB"]   # golden
    assert [e["symbol"] for e in out["drawdown_lens"]] == ["CCC"]   # death
    # BBB is in the recovery lens WITHOUT passing the RSI floor -- separate lenses,
    # never ANDed. That is the whole point of keeping them separate.
    assert "BBB" not in [e["symbol"] for e in out["rsi_lens"]]


def test_technical_lenses_report_breadth_before_names():
    from screener import technical_lenses
    contexts = [tctx(s, rsi=r) for s, r in
                [("A", 20.0), ("B", 25.0), ("C", 30.0), ("D", 80.0)]]
    out = technical_lenses(contexts, rsi_floor=38.0, cross_lookback_sessions=252)
    b = out["breadth"]
    assert b["rsi_evaluated"] == 4 and b["rsi_under_floor"] == 3
    assert b["rsi_under_floor_pct"] == 75.0
    # The mitigation for the measured 56%/72% problem: a market-wide move must be
    # visible AS market-wide, never as N stock-specific signals.
    assert "breadth" in out["notes"].lower()


def test_technical_lenses_see_names_the_hard_filter_excludes():
    from screener import technical_lenses
    # A downtrending, illiquid name is excluded from `ranked` -- but it is exactly
    # what a DRAWDOWN lens exists to surface. The lenses run over ALL contexts.
    contexts = [tctx("DOWN", rsi=22.0, cross="death", since=3,
                     regime="downtrend", liquid=False)]
    out = technical_lenses(contexts, rsi_floor=38.0, cross_lookback_sessions=252)
    assert [e["symbol"] for e in out["drawdown_lens"]] == ["DOWN"]
    assert [e["symbol"] for e in out["rsi_lens"]] == ["DOWN"]


def test_technical_lenses_skip_names_with_no_rsi_and_say_so():
    from screener import technical_lenses
    contexts = [tctx("GOOD", rsi=30.0), tctx("COLD", rsi=None)]
    out = technical_lenses(contexts, rsi_floor=38.0, cross_lookback_sessions=252)
    assert [e["symbol"] for e in out["rsi_lens"]] == ["GOOD"]
    assert out["breadth"]["rsi_evaluated"] == 1
    assert "COLD" in [u["symbol"] for u in out["unevaluated"]]


def test_technical_lenses_respect_the_cross_lookback():
    from screener import technical_lenses
    contexts = [tctx("OLD", cross="golden", since=400)]
    out = technical_lenses(contexts, rsi_floor=38.0, cross_lookback_sessions=252)
    assert out["recovery_lens"] == []


def test_run_scan_attaches_technical_lenses_from_memory(tmp_path):
    write_fact(str(tmp_path), "technical-lens-params", "d",
               "rsi_floor: 38\ngolden_cross_lens: recovery\n"
               "death_cross_lens: drawdown\ncross_lookback_sessions: 252\n")
    contexts = {"AAA": tctx("AAA", rsi=20.0), "BBB": tctx("BBB", rsi=70.0, cross="death", since=1)}
    res = run_scan(["AAA", "BBB"], store_dir=str(tmp_path), memory_dir=str(tmp_path),
                   context_fn=lambda s: contexts[s], today="2026-07-29")
    t = res["technical"]
    assert t["available"] is True
    assert [e["symbol"] for e in t["rsi_lens"]] == ["AAA"]
    assert [e["symbol"] for e in t["drawdown_lens"]] == ["BBB"]
    assert t["params"]["rsi_floor"] == 38.0


def test_run_scan_technical_unavailable_without_the_fact(tmp_path):
    contexts = {"AAA": tctx("AAA", rsi=20.0)}
    res = run_scan(["AAA"], store_dir=str(tmp_path), memory_dir=str(tmp_path),
                   context_fn=lambda s: contexts[s], today="2026-07-29")
    t = res["technical"]
    assert t["available"] is False
    assert "technical-lens-params" in t["reason"]


# --- crash-speed surfacing (B-017 / FW-1.5 CL-10) --------------------------
#
# The screener hard-filtered on price_regime=="downtrend" and never read
# return_20d, so a name collapsing while still labelled `sideways` ranked
# normally (logged as friction, then recurred: 9 of 28 ranked
# names were below the -10% line, all labelled `sideways`). The gate value
# itself is NOT redefined here — it is imported from filter, the single source
# of truth (FW-1.5/CL-10).

def test_ranked_entry_carries_return_20d():
    """The field whose absence disabled the gate must survive into the entry."""
    out = screen([ctx("AAA", return_20d=-0.34)])
    assert out["ranked"][0]["return_20d"] == pytest.approx(-0.34)


def test_crash_speed_name_is_flagged_but_still_ranked():
    """Flag in place, never hide.

    FW-1.5's action is structure-aware — a covered call on stock ALREADY held
    is clamped to a partial write, not rejected — so dropping the name would
    hide legitimate overwrite candidates.
    """
    out = screen([ctx("CRASH", atm_iv=0.90, rv=0.30, return_20d=-0.34),
                  ctx("CALM", atm_iv=0.50, rv=0.30, return_20d=0.02)])
    syms = [e["symbol"] for e in out["ranked"]]
    assert syms == ["CRASH", "CALM"]          # still ranked, still first on spread
    crash = out["ranked"][0]
    assert crash["crash_speed"] is True
    assert any("crash" in f.lower() for f in crash["flags"])
    assert out["ranked"][1]["crash_speed"] is False


def test_missing_return_20d_is_not_a_crash():
    """FW-1.5: absent data cannot fire the gate — None, never False, never True."""
    out = screen([ctx("NODATA", return_20d=None)])
    assert out["ranked"][0]["crash_speed"] is None
    assert not any("crash" in f.lower() for f in out["ranked"][0]["flags"])


def test_crash_speed_boundary_is_not_a_crash():
    """Exactly at the line passes — the gate is strictly below (filter parity)."""
    from filter import _CRASH_SPEED_20D
    out = screen([ctx("EDGE", return_20d=_CRASH_SPEED_20D)])
    assert out["ranked"][0]["crash_speed"] is False


def test_crash_speed_list_covers_excluded_names_too():
    """Runs over ALL contexts, like the technical lenses — a downtrending or
    illiquid name is exactly what a crash readout exists to surface."""
    block = screener.crash_speed_scan([
        ctx("RANKED", return_20d=-0.34),
        ctx("DOWN", regime="downtrend", return_20d=-0.45),
        ctx("ILLIQ", liquid=False, return_20d=-0.22),
        ctx("CALM", return_20d=0.02),
    ])
    names = [e["symbol"] for e in block["crashing"]]
    assert names == ["DOWN", "RANKED", "ILLIQ"]        # most negative first
    assert block["crashing"][0]["in_ranked_universe"] is False
    assert block["crashing"][1]["in_ranked_universe"] is True
    assert "CALM" not in names


def test_crash_speed_block_reports_breadth_and_unevaluated():
    block = screener.crash_speed_scan([
        ctx("A", return_20d=-0.34),
        ctx("B", return_20d=0.02),
        ctx("C", return_20d=None),
    ])
    b = block["breadth"]
    assert b["scanned"] == 3
    assert b["evaluated"] == 2
    assert b["crashing"] == 1
    assert b["threshold"] == pytest.approx(-0.10)
    assert [e["symbol"] for e in block["unevaluated"]] == ["C"]
    assert "not a crash" in block["unevaluated"][0]["reason"].lower()


def test_crash_speed_block_makes_no_edge_claim():
    block = screener.crash_speed_scan([ctx("A", return_20d=-0.34)])
    assert "FW-1.5" in block["notes"]
    assert "structure-aware" in block["notes"].lower()


def test_run_scan_attaches_crash_speed_and_stamps_it(tmp_path):
    contexts = {"AAA": ctx("AAA", return_20d=-0.34),
                "BBB": ctx("BBB", regime="downtrend", return_20d=-0.45),
                "CCC": ctx("CCC", return_20d=0.02)}
    out = run_scan(["AAA", "BBB", "CCC"], store_dir=str(tmp_path),
                   context_fn=lambda s: contexts[s],
                   memory_dir=str(tmp_path / "mem"), today="2026-07-30")
    assert [e["symbol"] for e in out["crash_speed"]["crashing"]] == ["BBB", "AAA"]
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    # A later session must be able to read what the scan actually found — the
    # original miss was invisible to the next reader (SCREENER.md stamp rationale).
    assert stamp["crash_speed"] == ["BBB", "AAA"]


# --- overwrite lens (B-018 / FW-7.10) --------------------------------------
#
# The scan's three lenses all imply NEW capital or a NEW position, so the
# income side of an EXISTING book was invisible in the daily read-out: on
# one day the scan was reported as "zero clean candidates" while a fully
# gateable overwrite sat in it, and the trade actually placed that day
# was found by hand. Postures below are mapped straight from FW-1.5 — no new
# rule and no new constant.

def pos(symbol, instrument="equity", qty=100, **over):
    r = {"symbol": symbol, "instrument": instrument, "quantity": qty,
         "broker": "fidelity", "as_of": "2026-07-30"}
    r.update(over)
    return r


def shortcall(symbol, n=1, strike=210.0, exp="2026-08-21"):
    return pos(symbol, "option", n,
               option={"side": "short", "type": "call", "strike": strike, "expiration": exp})


def longcall(symbol, n=1, strike=150.0, exp="2028-01-21"):
    return pos(symbol, "option", n,
               option={"side": "long", "type": "call", "strike": strike, "expiration": exp})


def test_overwrite_lens_counts_writable_capacity_net_of_existing_shorts():
    """Round lots + a long call give capacity; already-written contracts net off."""
    out = screener.overwrite_lens([pos("NVDA", qty=500), longcall("NVDA"), shortcall("NVDA", 2)],
                                  [ctx("NVDA")])
    e = out["candidates"][0]
    assert e["shares"] == 500
    assert e["long_calls"] == 1
    assert e["covered_contracts"] == 2
    assert e["writable_contracts"] == 4


def test_overwrite_lens_fully_covered_name_is_not_a_candidate():
    out = screener.overwrite_lens([pos("AAA", qty=100), shortcall("AAA", 1)], [ctx("AAA")])
    assert out["candidates"] == []
    assert out["breadth"]["fully_covered"] == 1


def test_overwrite_lens_postures_map_to_fw_1_5():
    positions, contexts = [], []
    for sym, kw in (("SIDE", {}),
                    ("RIP",  {"regime": "strong_uptrend"}),
                    ("CRASHHI", {"return_20d": -0.34, "iv_regime": "high"}),
                    ("CRASHLO", {"return_20d": -0.34, "iv_regime": "low"}),
                    # Re-scoped (the lens agrees with the
                    # gate). The fixture default is iv_regime "high" with a slow
                    # 20-day return — the one downtrend case filter admits as
                    # partial-only — so DOWN now states the IV regime under which
                    # the blocked claim still holds, and DOWNHI pins the other.
                    ("DOWN", {"regime": "downtrend", "iv_regime": "normal"}),
                    ("DOWNHI", {"regime": "downtrend", "iv_regime": "high"})):
        positions.append(pos(sym, qty=100))
        contexts.append(ctx(sym, **kw))
    got = {e["symbol"]: e["posture"] for e in screener.overwrite_lens(positions, contexts)["candidates"]}
    assert got["SIDE"] == "standard"              # best overwrite environment
    assert got["RIP"] == "shield_only"            # partial + <=0.15 delta
    assert got["CRASHHI"] == "defensive_partial"  # crash + positive VRP -> partial only
    assert got["CRASHLO"] == "blocked"            # crash without positive VRP -> reject
    assert got["DOWN"] == "blocked"               # reduce/hedge the long first
    assert got["DOWNHI"] == "defensive_partial"   # slow downtrend + high IV: the gate's partial-only


def test_overwrite_lens_uptrend_reason_does_not_say_sideways():
    """QF-041: an uptrend name keeps the `standard` posture but its
    reason string must not read 'sideways — best overwrite environment'."""
    out = screener.overwrite_lens([pos("UP", qty=100), pos("SIDE", qty=100)],
                                  [ctx("UP", regime="uptrend"), ctx("SIDE")])
    got = {e["symbol"]: e for e in out["candidates"]}
    assert got["UP"]["posture"] == "standard"
    assert "sideways" not in got["UP"]["posture_reason"]
    assert got["UP"]["posture_reason"].startswith("uptrend")
    assert got["SIDE"]["posture_reason"].startswith("sideways")


def test_overwrite_lens_every_entry_carries_the_atm_iv_window_warning():
    """The trap: scan atm_iv is sampled 25-50d out and can SPAN an
    earnings print, so it is not the VRP of a pre-print expiry."""
    out = screener.overwrite_lens([pos("AAA", qty=100)], [ctx("AAA")])
    e = out["candidates"][0]
    assert any("25-50" in f for f in e["flags"])
    assert any("traded expiry" in f.lower() for f in e["flags"])


def test_overwrite_lens_held_name_with_no_context_is_reported_not_dropped():
    out = screener.overwrite_lens([pos("ZZZ", qty=100)], [])
    assert out["candidates"] == []
    assert [h["symbol"] for h in out["held_no_context"]] == ["ZZZ"]
    assert "no market context" in out["held_no_context"][0]["reason"].lower()


def test_overwrite_lens_ignores_sub_round_lots_and_short_stock():
    out = screener.overwrite_lens([pos("AAA", qty=99), pos("BBB", qty=-500)], [ctx("AAA"), ctx("BBB")])
    assert out["candidates"] == []          # 99 shares cannot back a contract


def test_overwrite_lens_orders_by_vrp_and_reports_breadth():
    positions = [pos("LOW", qty=100), pos("HIGH", qty=100)]
    contexts = [ctx("LOW", atm_iv=0.40, rv=0.38), ctx("HIGH", atm_iv=0.90, rv=0.30)]
    out = screener.overwrite_lens(positions, contexts)
    assert [e["symbol"] for e in out["candidates"]] == ["HIGH", "LOW"]
    b = out["breadth"]
    assert b["held_names"] == 2 and b["writable_names"] == 2
    assert b["blocked"] == 0


def test_overwrite_lens_orders_on_the_12m_spread_and_carries_both_columns():
    # FW-7.2 v2.11: same ordering basis as `ranked`. A held name is REPORTED,
    # never dropped (FW-7.10), so one with no 12-month figure sorts LAST with a
    # None spread — it is never ordered on its (here richest) 30-day number.
    positions = [pos("QUIET", qty=100), pos("STEADY", qty=100), pos("NO12", qty=100)]
    contexts = [ctx("QUIET", atm_iv=0.50, rv=0.30, rv12=0.48),            # 12m +0.02
                ctx("STEADY", atm_iv=0.40, rv=0.38, rv12=0.30),           # 12m +0.10
                ctx("NO12", atm_iv=0.90, rv=0.30, realized_vol_12m=None)]  # 30d +0.60
    out = screener.overwrite_lens(positions, contexts)
    assert [e["symbol"] for e in out["candidates"]] == ["STEADY", "QUIET", "NO12"]
    by = {e["symbol"]: e for e in out["candidates"]}
    assert by["NO12"]["vrp_spread_12m"] is None
    assert by["NO12"]["vrp_spread"] == pytest.approx(0.60)
    assert by["STEADY"]["vrp_spread_12m"] == pytest.approx(0.10)
    assert by["STEADY"]["realized_vol_12m"] == pytest.approx(0.30)
    assert "12-month" in out["notes"]


def test_overwrite_lens_makes_no_edge_claim_and_names_fw_1_5():
    out = screener.overwrite_lens([pos("AAA", qty=100)], [ctx("AAA")])
    assert "FW-1.5" in out["notes"]
    assert "no expected-edge claim" in out["notes"].lower()


def test_run_scan_attaches_overwrite_lens(tmp_path):
    import datastore
    datastore.save_position(pos("AAA", qty=200), str(tmp_path))
    # news_fn stubbed: held names would otherwise construct the live news client
    out = run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
                   memory_dir=str(tmp_path / "mem"), today="2026-07-30",
                   news_fn=lambda *a, **k: [])
    assert out["overwrite_lens"]["candidates"][0]["writable_contracts"] == 2


def test_overwrite_lens_handles_both_short_quantity_conventions():
    """Her store writes short options TWO ways and both must count as coverage.

    Caught by running the lens against a live book minutes after
    shipping it: some records carry a NEGATIVE quantity (-1), others
    a POSITIVE quantity with side="short". Counting only the second overstated
    writable capacity — i.e. it would have proposed writing against shares that
    were already covered, the one thing this lens must never do.
    """
    neg = pos("AAA", "option", -1, option={"side": "short", "type": "call",
                                           "strike": 200.0, "expiration": "2026-08-21"})
    out = screener.overwrite_lens([pos("AAA", qty=200), neg], [ctx("AAA")])
    assert out["candidates"][0]["covered_contracts"] == 1
    assert out["candidates"][0]["writable_contracts"] == 1


def test_overwrite_lens_negative_quantity_alone_marks_short():
    """A negative quantity means short even when `side` is absent or says long."""
    bare = pos("BBB", "option", -2, option={"type": "call", "strike": 200.0,
                                            "expiration": "2026-08-21"})
    out = screener.overwrite_lens([pos("BBB", qty=300), bare], [ctx("BBB")])
    assert out["candidates"][0]["covered_contracts"] == 2
    assert out["candidates"][0]["writable_contracts"] == 1


def test_overwrite_lens_closed_legs_do_not_count_either_way():
    closed = pos("CCC", "option", 0, option={"side": "short", "type": "call",
                                             "strike": 200.0, "expiration": "2026-08-21"})
    out = screener.overwrite_lens([pos("CCC", qty=100), closed], [ctx("CCC")])
    assert out["candidates"][0]["covered_contracts"] == 0
    assert out["candidates"][0]["writable_contracts"] == 1


# --- per-account options approval (FW-7.10 amendment) ------------
#
# "writable" was always a HOUSEHOLD number and three events showed the
# venue dimension missing: a writable count only partly executable in
# the account that held it, a delegated gate run BLOCKED-ON-ASK with options
# approval unrecorded for an account, and a covered call proposed on
# shares at an account whose broker does not allow
# options there. Doctrine under test: `writable_contracts` STAYS household
# (existing stamp readers depend on it); `executable_contracts` is venue-aware;
# capacity at a no/unknown/unrecorded venue is REPORTED under `non_executable`
# with the venue reason — never hidden, and NEVER a guessed yes. Only her
# statements populate the fact. No fact (or malformed) -> byte-identical
# household-only output.

_APPROVALS = {"robinhood": "yes", "fidelity": "yes", "fidelity-blink": "no"}


def test_parse_account_approvals_happy_path_skips_comments_and_blanks():
    body = ("# her statements, recorded 2026-08-11\n"
            "\n"
            "robinhood: yes\n"
            "fidelity-blink: no\n"
            "fidelity-hsa: Unknown\n")
    assert screener.parse_account_approvals(body) == {
        "robinhood": "yes", "fidelity-blink": "no", "fidelity-hsa": "unknown"}


def test_parse_account_approvals_malformed_line_raises_naming_it():
    with pytest.raises(ValueError, match="line 2"):
        screener.parse_account_approvals(
            "robinhood: yes\nblink is fine per the user, I think\n")


def test_parse_account_approvals_unknown_broker_label_raises_naming_it():
    # the store's account whitelist (datastore._SNAPSHOT_BROKERS, F-B4) is the
    # authority — a label outside it is a typo until she says otherwise
    with pytest.raises(ValueError, match="etrade"):
        screener.parse_account_approvals("etrade: yes")


def test_parse_account_approvals_unknown_ruling_word_raises():
    with pytest.raises(ValueError, match="maybe"):
        screener.parse_account_approvals("robinhood: maybe")


def test_parse_account_approvals_duplicate_broker_is_a_conflict():
    with pytest.raises(ValueError, match="appears twice"):
        screener.parse_account_approvals("robinhood: yes\nrobinhood: no")


def test_overwrite_lens_splits_executable_from_household_writable():
    """The failure SHAPE (synthetic quantities):
    a lot at a no-approval account plus a lot at a yes account
    -> writable 2 (household, unchanged), executable 1, non_executable 1."""
    positions = [pos("SLV", qty=150, broker="fidelity-blink"),
                 pos("SLV", qty=100, broker="robinhood")]
    out = screener.overwrite_lens(positions, [ctx("SLV")], approvals=_APPROVALS)
    e = out["candidates"][0]
    assert e["writable_contracts"] == 2      # household — stamp readers keep it
    assert e["executable_contracts"] == 1    # robinhood only
    (ne,) = e["non_executable"]
    assert ne["broker"] == "fidelity-blink"
    assert ne["contracts"] == 1
    assert "'no'" in ne["reason"]            # the venue reason, stated


def test_overwrite_lens_unrecorded_broker_reads_ask_never_a_guessed_yes():
    out = screener.overwrite_lens([pos("FTNT", qty=200, broker="fidelity-roth")],
                                  [ctx("FTNT")], approvals=_APPROVALS)
    e = out["candidates"][0]
    assert e["executable_contracts"] == 0
    (ne,) = e["non_executable"]
    assert ne["broker"] == "fidelity-roth"
    assert ne["contracts"] == 2
    assert "no approval ruling recorded — ask" in ne["reason"]


def test_overwrite_lens_unknown_ruling_reads_ask_too():
    out = screener.overwrite_lens([pos("AAA", qty=100, broker="fidelity-hsa")],
                                  [ctx("AAA")],
                                  approvals={"fidelity-hsa": "unknown"})
    e = out["candidates"][0]
    assert e["executable_contracts"] == 0
    (ne,) = e["non_executable"]
    assert "no approval ruling recorded — ask" in ne["reason"]


def test_overwrite_lens_nets_covered_contracts_at_their_own_account():
    positions = [pos("NVDA", qty=300, broker="fidelity"),
                 pos("NVDA", qty=200, broker="fidelity-blink"),
                 shortcall("NVDA", 2, strike=210.0)]      # broker=fidelity
    out = screener.overwrite_lens(positions, [ctx("NVDA")], approvals=_APPROVALS)
    e = out["candidates"][0]
    assert e["writable_contracts"] == 3      # household: 5 capacity - 2 written
    assert e["executable_contracts"] == 1    # fidelity 3 - 2 written there
    (ne,) = e["non_executable"]
    assert ne["broker"] == "fidelity-blink" and ne["contracts"] == 2


def test_overwrite_lens_round_lot_split_across_accounts_is_reported_not_hidden():
    """60 + 50 shares: household writable 1 but no single venue holds a lot."""
    positions = [pos("BBB", qty=60, broker="robinhood"),
                 pos("BBB", qty=50, broker="fidelity")]
    out = screener.overwrite_lens(positions, [ctx("BBB")], approvals=_APPROVALS)
    e = out["candidates"][0]
    assert e["writable_contracts"] == 1
    assert e["executable_contracts"] == 0
    (ne,) = e["non_executable"]
    assert ne["contracts"] == 1
    assert "single account" in ne["reason"]


def test_overwrite_lens_breadth_gains_executable_totals_with_approvals():
    positions = [pos("SLV", qty=150, broker="fidelity-blink"),
                 pos("SLV", qty=100, broker="robinhood"),
                 pos("NVDA", qty=200, broker="fidelity")]
    out = screener.overwrite_lens(positions, [ctx("SLV"), ctx("NVDA")],
                                  approvals=_APPROVALS)
    b = out["breadth"]
    assert b["executable_contracts"] == 3        # SLV 1 + NVDA 2
    assert b["non_executable_contracts"] == 1    # SLV blink lot
    assert b["writable_names"] == 2              # existing keys unchanged


def test_overwrite_lens_without_approvals_is_byte_identical_household_only():
    """No fact -> TODAY'S output: no venue key may appear anywhere (B-020/G-026
    convention — approval-awareness only activates when the fact parses)."""
    positions = [pos("SLV", qty=150, broker="fidelity-blink"),
                 pos("SLV", qty=100, broker="robinhood")]
    out = screener.overwrite_lens(positions, [ctx("SLV")])
    e = out["candidates"][0]
    assert e["writable_contracts"] == 2
    assert "executable_contracts" not in e
    assert "non_executable" not in e
    assert "executable_contracts" not in out["breadth"]
    assert "non_executable_contracts" not in out["breadth"]


def test_run_scan_no_fact_overwrite_block_byte_identical_to_malformed(tmp_path):
    """Missing and malformed fact both degrade to the same household-only lens
    block, byte-for-byte; malformed carries a top-level note naming the fact."""
    import datastore
    outs = {}
    for label, body in (("none", None),
                        ("malformed", "robinhood approved I believe")):
        store, mem = tmp_path / label / "store", tmp_path / label / "mem"
        datastore.save_position(pos("AAA", qty=200, broker="robinhood"),
                                str(store))
        if body is not None:
            plant_fact(mem, "account-approvals", body)
        outs[label] = run_scan(["AAA"], store_dir=str(store),
                               context_fn=lambda s: ctx(s),
                               memory_dir=str(mem), today="2026-08-11",
                               news_fn=lambda *a, **k: [])
    assert (json.dumps(outs["none"]["overwrite_lens"], sort_keys=True, default=str)
            == json.dumps(outs["malformed"]["overwrite_lens"], sort_keys=True,
                          default=str))
    e = outs["none"]["overwrite_lens"]["candidates"][0]
    assert "executable_contracts" not in e and "non_executable" not in e
    for label in ("none", "malformed"):
        note = outs[label]["account_approvals"]
        assert note["available"] is False
        assert "account-approvals" in note["reason"]     # names the fact


def test_run_scan_reads_account_approvals_fact(tmp_path):
    import datastore
    datastore.save_position(pos("AAA", qty=200, broker="robinhood"),
                            str(tmp_path))
    write_fact(str(tmp_path / "mem"), "account-approvals",
               "Per-account options approvals (her statements)",
               "robinhood: yes\nfidelity-blink: no")
    out = run_scan(["AAA"], store_dir=str(tmp_path),
                   context_fn=lambda s: ctx(s),
                   memory_dir=str(tmp_path / "mem"), today="2026-08-11",
                   news_fn=lambda *a, **k: [])
    note = out["account_approvals"]
    assert note["available"] is True and note["count"] == 2
    e = out["overwrite_lens"]["candidates"][0]
    assert e["executable_contracts"] == 2
    assert e["non_executable"] == []
    assert out["overwrite_lens"]["breadth"]["executable_contracts"] == 2


def test_overwrite_lens_brokerless_record_reads_fix_the_record_not_the_fact():
    """A record with no broker (reachable only via ad-hoc position lists —
    datastore requires `broker`) must not be told to record a ruling the
    whitelist can never accept: point at the record, and never guess yes."""
    p = pos("AAA", qty=100)
    del p["broker"]
    out = screener.overwrite_lens([p], [ctx("AAA")], approvals=_APPROVALS)
    e = out["candidates"][0]
    assert e["executable_contracts"] == 0
    (ne,) = e["non_executable"]
    assert "no broker" in ne["reason"]
    assert "fix the position record" in ne["reason"]
    assert "no approval ruling recorded — ask" not in ne["reason"]


def test_account_approval_output_carries_no_order_language():
    """Report only — mirrors the recovery-watch banned-words pattern."""
    import re as _re
    positions = [pos("SLV", qty=150, broker="fidelity-blink"),
                 pos("FTNT", qty=200, broker="fidelity-roth")]
    out = screener.overwrite_lens(positions, [ctx("SLV"), ctx("FTNT")],
                                  approvals=_APPROVALS)
    text = json.dumps(out, default=str)
    for banned in (r"\bsell now\b", r"\bbuy now\b", r"\bplace\b",
                   r"\broute\b", r"\bexecute the\b"):
        assert not _re.search(banned, text, _re.IGNORECASE), \
            f"banned order language {banned!r} in approval-aware lens output"


# --- earnings-calendar wiring (B-020 / FW-7.11, G-016) -----------------------
#
# The blanket `event window: UNCONFIRMED` flag was correct but undated, so
# event-blocked names kept reaching the read-out as candidates (several
# across two scans). run_scan now machine-reads the
# `earnings-calendar` memory fact and stamps dated, provenance-carrying event
# windows onto every entry. Doctrine under test: only a CONFIRMED date may ever
# set event_within_15d=False — an estimate is not a clearance (FW-1.2); a name
# absent from the calendar is NEVER guessed at; a missing/malformed fact
# degrades the scan with a note, never kills it.

_CAL_BODY = ("# scraped from Market Chameleon 2026-08-02\n"
             "NVDA: 2026-08-26, confirmed, the user 2026-08-02\n"
             "\n"
             "ANET: 2026-08-04, confirmed\n"
             "avgo: 2026-09-04, estimated, MC scrape 2026-07-27\n")


def _scan_with_calendar(tmp_path, body, symbols=("NVDA",), today="2026-08-02",
                        context_fn=None):
    if body is not None:
        plant_fact(tmp_path / "mem", "earnings-calendar", body,
                   description="Earnings calendar for the scan")
    # news_fn stubbed: tests that save positions would otherwise reach for the
    # live news client (the lens fetches only when the book holds names)
    return run_scan(list(symbols), store_dir=str(tmp_path / "store"),
                    context_fn=context_fn or (lambda s: ctx(s)), today=today,
                    memory_dir=str(tmp_path / "mem"), news_fn=lambda *a, **k: [])


# -- parser -------------------------------------------------------------------

def test_parse_earnings_calendar_happy_path_comments_and_blanks():
    cal = screener.parse_earnings_calendar(_CAL_BODY)
    assert cal["NVDA"] == {"date": "2026-08-26", "status": "confirmed",
                           "source": "the user 2026-08-02"}
    assert cal["ANET"] == {"date": "2026-08-04", "status": "confirmed",
                           "source": None}          # source segment optional
    assert cal["AVGO"]["status"] == "estimated"     # ticker upper-cased
    assert cal["AVGO"]["source"] == "MC scrape 2026-07-27"
    assert set(cal) == {"NVDA", "ANET", "AVGO"}     # comments/blanks skipped


def test_parse_earnings_calendar_prose_line_names_the_line():
    with pytest.raises(ValueError, match="line 1"):
        screener.parse_earnings_calendar("re-confirm the estimates weekly")


def test_parse_earnings_calendar_bad_date_names_the_ticker():
    with pytest.raises(ValueError, match="NVDA"):
        screener.parse_earnings_calendar("NVDA: late August, confirmed")


def test_parse_earnings_calendar_unknown_status_names_the_ticker():
    with pytest.raises(ValueError, match="NVDA") as exc:
        screener.parse_earnings_calendar("NVDA: 2026-08-26, rumored")
    assert "rumored" in str(exc.value)


def test_parse_earnings_calendar_missing_status_names_the_ticker():
    with pytest.raises(ValueError, match="ANET"):
        screener.parse_earnings_calendar("ANET: 2026-08-04")


def test_parse_earnings_calendar_duplicate_ticker_is_a_conflict_not_a_silent_win():
    # The two-dates lesson: two dates for one name is a conflict to
    # surface, never a case of "the later line wins".
    with pytest.raises(ValueError, match="NVDA"):
        screener.parse_earnings_calendar(
            "NVDA: 2026-08-26, confirmed\nNVDA: 2026-08-19, estimated")


# -- flag rules on run_scan entries --------------------------------------------

def test_confirmed_date_inside_window_reads_event_blocked(tmp_path):
    out = _scan_with_calendar(tmp_path, "NVDA: 2026-08-10, confirmed, the user")
    (e,) = out["ranked"]
    assert e["event_date"] == "2026-08-10"
    assert e["event_status"] == "confirmed"
    assert e["days_to_event"] == 8
    assert e["event_within_15d"] is True
    (flag,) = [f for f in e["flags"] if "EVENT-BLOCKED" in f]
    assert "2026-08-10" in flag and "confirmed" in flag and "8d" in flag
    assert "FW-1.2" in flag
    assert not any("UNCONFIRMED" in f for f in e["flags"])  # replaced, not stacked


def test_confirmed_window_boundaries_day_0_and_day_15_block(tmp_path):
    out = _scan_with_calendar(
        tmp_path, "AAA: 2026-08-02, confirmed\nBBB: 2026-08-17, confirmed",
        symbols=("AAA", "BBB"))
    by = {e["symbol"]: e for e in out["ranked"]}
    assert by["AAA"]["days_to_event"] == 0
    assert by["AAA"]["event_within_15d"] is True     # print today still blocks
    assert by["BBB"]["days_to_event"] == 15
    assert by["BBB"]["event_within_15d"] is True     # 15 is inside the window


def test_confirmed_date_outside_window_clears_with_dated_flag(tmp_path):
    out = _scan_with_calendar(tmp_path, "NVDA: 2026-08-26, confirmed, the user")
    (e,) = out["ranked"]
    assert e["days_to_event"] == 24
    assert e["event_within_15d"] is False   # ONLY a confirmed date may say False
    (flag,) = [f for f in e["flags"] if "outside" in f]
    assert "2026-08-26" in flag and "confirmed" in flag and "15d window" in flag
    assert not any("UNCONFIRMED" in f for f in e["flags"])


def test_confirmed_past_date_reads_post_print_regate(tmp_path):
    out = _scan_with_calendar(tmp_path, "QCOM: 2026-07-29, confirmed, MC 7/27",
                              symbols=("QCOM",))
    (e,) = out["ranked"]
    assert e["days_to_event"] == -4
    assert e["event_within_15d"] is False
    (flag,) = [f for f in e["flags"] if "printed" in f]
    assert "2026-07-29" in flag and "4d ago" in flag
    assert "post-print re-gate" in flag


def test_estimated_date_never_clears_the_gate_any_timing(tmp_path):
    # An estimate is not a clearance (SKILL.md Workflow 2 doctrine) — near,
    # far, or already past, event_within_15d stays None and the flag says so.
    out = _scan_with_calendar(
        tmp_path,
        "AAA: 2026-08-05, estimated\n"      # inside the window
        "BBB: 2026-09-24, estimated\n"      # far outside it
        "CCC: 2026-07-30, estimated",       # already past
        symbols=("AAA", "BBB", "CCC"))
    for e in out["ranked"]:
        assert e["event_status"] == "estimated"
        assert e["event_within_15d"] is None
        (flag,) = [f for f in e["flags"] if "ESTIMATED" in f]
        assert "~" + e["event_date"] in flag
        assert "never clears FW-1.2" in flag
        assert "confirm before entry" in flag


def test_name_absent_from_calendar_keeps_unconfirmed_and_none_fields(tmp_path):
    out = _scan_with_calendar(tmp_path, "NVDA: 2026-08-26, confirmed",
                              symbols=("NVDA", "RAND"))
    by = {e["symbol"]: e for e in out["ranked"]}
    rand = by["RAND"]
    assert rand["event_date"] is None
    assert rand["event_status"] is None
    assert rand["days_to_event"] is None
    assert rand["event_within_15d"] is None          # unknown, NEVER guessed
    assert any("UNCONFIRMED" in f for f in rand["flags"])   # blanket flag stays


def test_absent_name_entry_is_byte_identical_to_pre_build(tmp_path):
    # Beyond the four new (all-None) fields, an entry for a name the calendar
    # does not know must be byte-for-byte what the screener produced before
    # B-020 — screen() is untouched, so it IS the pre-build behavior.
    pre = screen([ctx("RAND")])["ranked"][0]
    out = _scan_with_calendar(tmp_path, "NVDA: 2026-08-26, confirmed",
                              symbols=("RAND",))
    (post,) = out["ranked"]
    new_fields = {k: post.pop(k) for k in
                  ("event_date", "event_status", "days_to_event", "event_within_15d")}
    assert new_fields == {"event_date": None, "event_status": None,
                          "days_to_event": None, "event_within_15d": None}
    assert json.dumps(post, sort_keys=True, default=str) == \
        json.dumps(pre, sort_keys=True, default=str)


def test_missing_fact_degrades_with_note_and_unconfirmed(tmp_path):
    out = _scan_with_calendar(tmp_path, None)        # no fact written at all
    note = out["earnings_calendar"]
    assert note["available"] is False
    assert "earnings-calendar" in note["reason"]
    (e,) = out["ranked"]
    assert any("UNCONFIRMED" in f for f in e["flags"])
    assert e["event_within_15d"] is None


def test_malformed_fact_degrades_and_scan_still_runs(tmp_path):
    out = _scan_with_calendar(tmp_path, "re-confirm estimates weekly, QCOM soon")
    note = out["earnings_calendar"]
    assert note["available"] is False
    assert "earnings-calendar" in note["reason"]     # names the fact
    assert len(out["ranked"]) == 1                   # the scan still ran
    assert any("UNCONFIRMED" in f for f in out["ranked"][0]["flags"])


def test_available_calendar_reports_count_and_updated_stamp(tmp_path):
    out = _scan_with_calendar(tmp_path, _CAL_BODY)
    note = out["earnings_calendar"]
    assert note["available"] is True
    assert note["count"] == 3
    assert note["updated"]                           # fact age stays visible


def test_csp_lens_entries_carry_the_dated_event_window(tmp_path):
    write_fact(str(tmp_path / "mem"), "csp-lens-params", "CSP lens parameters",
               "own_worthy: NVDA\ncap_usd: 45000\niv_ceiling_pct: 120")
    out = _scan_with_calendar(tmp_path, "NVDA: 2026-08-10, confirmed, the user")
    (e,) = out["csp_lens"]["entries"]
    assert e["event_within_15d"] is True
    assert e["days_to_event"] == 8
    assert any("EVENT-BLOCKED" in f for f in e["flags"])
    assert not any("UNCONFIRMED" in f for f in e["flags"])


def test_overwrite_candidates_carry_the_dated_event_window(tmp_path):
    import datastore
    datastore.save_position(pos("NVDA", qty=200), str(tmp_path / "store"))
    out = _scan_with_calendar(tmp_path, "NVDA: 2026-08-26, confirmed, the user")
    (e,) = out["overwrite_lens"]["candidates"]
    assert e["event_date"] == "2026-08-26"
    assert e["event_within_15d"] is False
    assert any("outside" in f for f in e["flags"])
    assert not any("UNCONFIRMED" in f for f in e["flags"])
    # the ATM-IV window caveat is untouched — it is a different warning
    assert any("25-50" in f for f in e["flags"])


# --- jump-adjusted RV readout (G-028 / FW-7.12) -------------------------------
#
# realized_vol's trailing 30-session window keeps an earnings jump in the
# reading for ~30 sessions after the print, polluting vrp_spread by a measured
# 4.7-18.9 vol points (one name -16.9 -> +2.0, a sign flip). Where the FW-7.11
# event stamp is a CONFIRMED print inside the trailing RV window, ranked and
# overwrite entries get rv_ex_print / vrp_spread_ex_print / excluded_print_date
# beside the raw numbers plus a labeled flag. Doctrine under test: BOTH numbers
# always shown; the RAW 12-MONTH spread sets the rank (FW-7.2 v2.11 — the
# adjustment is a readout on the 30-day column); an estimated date NEVER
# triggers the adjustment; no confirmed print inside the window -> no adjusted
# number at all, never a guess. Readout only — no gate or filter change.

from marketdata import realized_vol as _realized_vol


def _bdays(closes, start="2026-06-08"):
    """Zip closes onto consecutive BUSINESS days from `start` (a Monday)."""
    from datetime import timedelta
    d = date.fromisoformat(start)
    out = []
    for c in closes:
        while d.weekday() >= 5:
            d += timedelta(days=1)
        out.append({"date": d.isoformat(), "close": c})
        d += timedelta(days=1)
    return out


def _jump_ctx(symbol, atm_iv=0.40, **over):
    """Context with a -15% print jump ~8 sessions before the end of the bars.

    Returns (context, print_date). realized_vol/daily_closes are internally
    consistent — the raw RV carries the jump, the ex-print series is flat.
    """
    closes = [100.0] * 32 + [85.0] * 8
    rows = _bdays(closes)
    print_date = rows[32]["date"]
    c = ctx(symbol, atm_iv=atm_iv, rv=_realized_vol([r["close"] for r in rows]),
            daily_closes=rows, **over)
    return c, print_date


def test_confirmed_print_inside_rv_window_attaches_the_jump_adjusted_readout(tmp_path):
    context, print_date = _jump_ctx("NVDA")
    out = _scan_with_calendar(tmp_path, f"NVDA: {print_date}, confirmed, the user",
                              context_fn=lambda s: context)
    (e,) = out["ranked"]
    raw_rv = context["realized_vol"]
    assert e["rv_ex_print"] == pytest.approx(0.0)              # flat ex-print
    assert e["vrp_spread_ex_print"] == pytest.approx(0.40)     # iv - rv_ex
    assert e["excluded_print_date"] == print_date
    # raw numbers untouched and still present beside the adjusted ones
    assert e["realized_vol"] == raw_rv
    assert e["vrp_spread"] == pytest.approx(0.40 - raw_rv)
    (flag,) = [f for f in e["flags"] if "jump-adjusted" in f]
    assert print_date in flag and "confirmed" in flag
    assert "readout only" in flag and "FW-7.12" in flag
    assert "pair" in flag                                      # house convention named
    assert "raw" in flag.lower()                               # both numbers shown


def test_estimated_date_never_triggers_the_rv_adjustment(tmp_path):
    context, print_date = _jump_ctx("NVDA")
    out = _scan_with_calendar(tmp_path, f"NVDA: {print_date}, estimated, MC scrape",
                              context_fn=lambda s: context)
    (e,) = out["ranked"]
    assert "rv_ex_print" not in e
    assert "vrp_spread_ex_print" not in e
    assert not any("jump-adjusted" in f for f in e["flags"])


def test_confirmed_print_outside_rv_window_attaches_nothing(tmp_path):
    context, _ = _jump_ctx("NVDA")
    # Confirmed, but in the future — not inside the TRAILING window.
    out = _scan_with_calendar(tmp_path, "NVDA: 2026-08-26, confirmed, the user",
                              context_fn=lambda s: context)
    (e,) = out["ranked"]
    assert "rv_ex_print" not in e
    # Confirmed, but older than the trailing 31-bar slice.
    old_date = context["daily_closes"][2]["date"]
    out2 = _scan_with_calendar(tmp_path, f"NVDA: {old_date}, confirmed, the user",
                               context_fn=lambda s: context)
    (e2,) = out2["ranked"]
    assert "rv_ex_print" not in e2
    assert not any("jump-adjusted" in f for f in e2["flags"])


def test_name_absent_from_calendar_gets_no_rv_adjustment(tmp_path):
    context, _ = _jump_ctx("RAND")
    out = _scan_with_calendar(tmp_path, "NVDA: 2026-08-26, confirmed",
                              symbols=("RAND",), context_fn=lambda s: context)
    (e,) = out["ranked"]
    assert e["event_status"] is None
    assert "rv_ex_print" not in e
    assert not any("jump-adjusted" in f for f in e["flags"])


def test_ranked_ordering_still_uses_the_raw_vrp_spread(tmp_path):
    # RE-SPECIFIED for FRAMEWORK v2.11 (a new spec, not a weakening): the
    # ordering input is the RAW 12-MONTH spread (FW-7.2, RESEARCH §4p). BBB
    # beats AAA on its ex-print ADJUSTED number AND on the raw 30-day spread;
    # only the raw 12-month spread puts AAA first, and the rank must follow
    # that alone — the adjusted number is a readout on the 30-day column,
    # never an ordering input.
    jumped, print_date = _jump_ctx("BBB", atm_iv=0.45, rv12=0.40)   # 12m raw +0.05
    clean = ctx("AAA", atm_iv=0.40, rv=0.45, rv12=0.30)             # 30d -0.05, 12m +0.10
    assert 0.45 - jumped["realized_vol"] > 0.40 - 0.45        # BBB 30-day raw ABOVE AAA
    assert 0.45 - 0.40 < 0.40 - 0.30                          # BBB 12-month raw below AAA
    assert 0.45 - 0.0 > 0.40 - 0.30                           # BBB adjusted above AAA
    by_symbol = {"AAA": clean, "BBB": jumped}
    out = _scan_with_calendar(tmp_path, f"BBB: {print_date}, confirmed",
                              symbols=("AAA", "BBB"),
                              context_fn=lambda s: by_symbol[s])
    assert [e["symbol"] for e in out["ranked"]] == ["AAA", "BBB"]
    assert out["ranked"][1]["vrp_spread_ex_print"] == pytest.approx(0.45)
    assert out["ranked"][1]["vrp_spread_12m"] == pytest.approx(0.05)
    (flag,) = [f for f in out["ranked"][1]["flags"] if "jump-adjusted" in f]
    assert "12-month" in flag and "30-day" in flag          # the flag names the split


def test_overwrite_candidates_carry_the_jump_adjusted_readout(tmp_path):
    import datastore
    datastore.save_position(pos("NVDA", qty=200), str(tmp_path / "store"))
    context, print_date = _jump_ctx("NVDA")
    out = _scan_with_calendar(tmp_path, f"NVDA: {print_date}, confirmed, the user",
                              context_fn=lambda s: context)
    (e,) = out["overwrite_lens"]["candidates"]
    assert e["rv_ex_print"] == pytest.approx(0.0)
    assert e["vrp_spread_ex_print"] == pytest.approx(0.40)
    assert e["excluded_print_date"] == print_date
    assert any("jump-adjusted" in f for f in e["flags"])
    # the B-018 ATM-IV window caveat still rides along — the twin warning
    assert any("25-50" in f for f in e["flags"])


# --- recovery watch (G-030 / FW-7.13) ----------------------------------------
#
# A machine-read registry of names with a fundamentals verdict ON FILE that are
# waiting out price/vol blockers, joined daily to signals the scan ALREADY
# computes. Doctrine under test: the registry holds PASSES only (verdict is
# pass|marginal — a FAIL or INCOMPLETE name may not be listed, RESEARCH §4l); a
# fired trigger yields a RE-GATE ON MERITS, never an entry (banned-words test);
# aging can clear the crash flag at a FLAT price, so clearance is not recovery;
# the IV trigger reads HER iv_ceiling_pct header, never a default; the golden
# cross is CORROBORATION only (G-024: ~2x/yr; HLD-1: no predictivity); dormant
# names stay silent until the crash flag APPEARS; a watched name absent from
# the scan is reported, never dropped (B-016 posture).

import re as _re

_RW_BODY = ("# her roster, stated 2026-08-02\n"
            "iv_ceiling_pct: 80\n"
            "\n"
            "COHR: verdict=pass, pass_date=2026-07-28, refresh_by=2026-08-12, "
            "source=cohr-fundamentals-2026-07, state=active, plan=trigger-eval-2026-08-02\n"
            "mrvl: verdict=marginal, pass_date=2026-07-25, refresh_by=2026-09-01, "
            "source=mrvl-fundamentals-2026-07, state=active\n"
            "TSM: verdict=pass, pass_date=2026-07-20, refresh_by=2026-10-01, "
            "source=tsm-fundamentals-2026-07, state=dormant\n")


# -- parser -------------------------------------------------------------------

def test_parse_recovery_watch_happy_path_header_comments_and_blanks():
    w = screener.parse_recovery_watch(_RW_BODY)
    assert w["iv_ceiling_pct"] == 80.0
    assert set(w["names"]) == {"COHR", "MRVL", "TSM"}     # ticker upper-cased
    cohr = w["names"]["COHR"]
    assert cohr == {"verdict": "pass", "pass_date": "2026-07-28",
                    "refresh_by": "2026-08-12",
                    "source": "cohr-fundamentals-2026-07",
                    "state": "active", "plan": "trigger-eval-2026-08-02"}
    assert w["names"]["MRVL"]["verdict"] == "marginal"
    assert w["names"]["MRVL"]["plan"] is None             # plan segment optional
    assert w["names"]["TSM"]["state"] == "dormant"


def test_parse_recovery_watch_header_is_optional_never_defaulted():
    body = ("AAA: verdict=pass, pass_date=2026-07-28, refresh_by=2026-09-01, "
            "source=aaa-fundamentals, state=active\n")
    w = screener.parse_recovery_watch(body)
    assert w["iv_ceiling_pct"] is None                    # absent stays absent


def test_parse_recovery_watch_rejects_fail_and_incomplete_verdicts():
    # The registry is a registry of PASSES (RESEARCH §4l: an unscored gate is
    # not a passing gate). Any verdict word other than pass|marginal rejects.
    for bad in ("fail", "incomplete", "unscored", "reject"):
        with pytest.raises(ValueError, match="BBB") as exc:
            screener.parse_recovery_watch(
                f"BBB: verdict={bad}, pass_date=2026-07-28, "
                "refresh_by=2026-09-01, source=bbb-fundamentals, state=active")
        assert "pass" in str(exc.value) and "marginal" in str(exc.value)


def test_parse_recovery_watch_duplicate_ticker_is_a_conflict():
    with pytest.raises(ValueError, match="COHR"):
        screener.parse_recovery_watch(
            "COHR: verdict=pass, pass_date=2026-07-28, refresh_by=2026-08-12, "
            "source=a, state=active\n"
            "COHR: verdict=marginal, pass_date=2026-07-01, refresh_by=2026-08-01, "
            "source=b, state=dormant")


def test_parse_recovery_watch_malformed_shapes_name_ticker_or_line():
    with pytest.raises(ValueError, match="line 1"):      # prose line
        screener.parse_recovery_watch("watch COHR until the flag clears")
    with pytest.raises(ValueError, match="CCC"):         # bad date
        screener.parse_recovery_watch(
            "CCC: verdict=pass, pass_date=late July, refresh_by=2026-09-01, "
            "source=c, state=active")
    with pytest.raises(ValueError, match="DDD"):         # unknown state
        screener.parse_recovery_watch(
            "DDD: verdict=pass, pass_date=2026-07-28, refresh_by=2026-09-01, "
            "source=d, state=paused")
    with pytest.raises(ValueError, match="EEE"):         # missing required key
        screener.parse_recovery_watch(
            "EEE: verdict=pass, pass_date=2026-07-28, state=active")
    with pytest.raises(ValueError, match="FFF"):         # unknown key
        screener.parse_recovery_watch(
            "FFF: verdict=pass, pass_date=2026-07-28, refresh_by=2026-09-01, "
            "source=f, state=active, target=900")
    with pytest.raises(ValueError, match="iv_ceiling_pct"):   # bad header number
        screener.parse_recovery_watch("iv_ceiling_pct: eighty")


# -- pure block ---------------------------------------------------------------

def _watch(body=_RW_BODY):
    return screener.parse_recovery_watch(body)


def test_recovery_watch_active_name_blockers_standing_readout():
    # Crash flag still present, IV over her ceiling, no golden cross: the watch
    # reports the state of every trigger and prompts nothing.
    block = screener.recovery_watch(
        _watch(), [ctx("COHR", atm_iv=0.95, return_20d=-0.34)],
        today="2026-08-02", cross_lookback_sessions=252)
    (e,) = [x for x in block["active"] if x["symbol"] == "COHR"]
    assert e["verdict"] == "pass"
    assert e["source"] == "cohr-fundamentals-2026-07"
    assert e["crash_flag"] is True
    assert e["re_gate"] is False
    assert any("still present" in f for f in e["flags"])
    assert e["iv_below_ceiling"] is False                 # 95 > her 80 ladder
    assert e["iv_ceiling_pct"] == 80.0
    assert e["golden_cross"]["fired"] is False
    assert "corroboration" in e["golden_cross"]["note"].lower()
    assert e["verdict_stale"] is False
    assert e["days_to_refresh"] == 10                     # 8/02 -> 8/12


def test_recovery_watch_crash_cleared_transition_wording():
    # THE product: the flag going absent on an active name is a RE-GATE prompt.
    block = screener.recovery_watch(
        _watch(), [ctx("COHR", atm_iv=0.55, return_20d=-0.04)],
        today="2026-08-02", cross_lookback_sessions=252)
    (e,) = [x for x in block["active"] if x["symbol"] == "COHR"]
    assert e["crash_flag"] is False
    assert e["re_gate"] is True
    (flag,) = [f for f in e["flags"] if "no longer present" in f]
    assert "COHR" in flag
    assert "RE-GATE ON MERITS" in flag
    assert "aging can clear the flag at a FLAT price" in flag
    assert "clearance is not recovery" in flag
    assert "§1" in flag
    assert block["breadth"]["re_gate_prompts"] == 1


def test_recovery_watch_output_never_uses_entry_language():
    # Banned-words test: whatever the state, no output string may read as an
    # entry signal. A fired trigger is a prompt to re-run the gates, nothing else.
    for r20 in (-0.34, -0.04, None):
        block = screener.recovery_watch(
            _watch(), [ctx("COHR", return_20d=r20),
                       ctx("MRVL", return_20d=r20),
                       ctx("TSM", return_20d=r20)],
            today="2026-08-20", cross_lookback_sessions=252)
        text = json.dumps(block)
        for banned in (r"\bbuy now\b", r"\benter\b", r"\bgreen ?light\b", r"\bgo\b"):
            assert not _re.search(banned, text, _re.IGNORECASE), \
                f"banned entry language {banned!r} in recovery watch output"


def test_recovery_watch_missing_return_20d_is_not_clearance():
    # Absent data can neither fire nor clear the crash trigger (FW-1.5 posture).
    block = screener.recovery_watch(
        _watch(), [ctx("COHR", return_20d=None)],
        today="2026-08-02", cross_lookback_sessions=252)
    (e,) = [x for x in block["active"] if x["symbol"] == "COHR"]
    assert e["crash_flag"] is None
    assert e["re_gate"] is False
    assert not any("no longer present" in f for f in e["flags"])
    assert any("return_20d" in f for f in e["flags"])


def test_recovery_watch_dormant_activation_wording():
    block = screener.recovery_watch(
        _watch(), [ctx("TSM", return_20d=-0.22)],
        today="2026-08-02", cross_lookback_sessions=252)
    (e,) = block["activated"]
    assert e["symbol"] == "TSM"
    assert e["crash_flag"] is True
    (flag,) = [f for f in e["flags"] if "dormant" in f]
    assert "dormant watch name TSM crash-flagged — now active" in flag
    assert "re-look triggers armed" in flag


def test_recovery_watch_dormant_name_without_crash_reports_nothing():
    block = screener.recovery_watch(
        _watch(), [ctx("TSM", return_20d=0.02)],
        today="2026-08-02", cross_lookback_sessions=252)
    assert block["activated"] == []
    assert "TSM" not in [e["symbol"] for e in block["active"]]
    assert block["breadth"]["dormant"] == 1               # counted, not narrated


def test_recovery_watch_expired_refresh_by_flags_verdict_stale():
    block = screener.recovery_watch(
        _watch(), [ctx("COHR", return_20d=-0.04)],
        today="2026-08-20", cross_lookback_sessions=252)  # past 8/12 refresh_by
    (e,) = [x for x in block["active"] if x["symbol"] == "COHR"]
    assert e["verdict_stale"] is True
    assert e["days_to_refresh"] == -8
    (flag,) = [f for f in e["flags"] if "stale" in f]
    assert "verdict stale — refresh before acting on it" in flag
    assert "2026-08-12" in flag


def test_recovery_watch_absent_name_reported_never_dropped():
    # B-016 posture: MRVL and TSM are watched but not in this scan's contexts.
    block = screener.recovery_watch(
        _watch(), [ctx("COHR", return_20d=-0.34)],
        today="2026-08-02", cross_lookback_sessions=252)
    missing = {e["symbol"]: e for e in block["no_context"]}
    assert set(missing) == {"MRVL", "TSM"}
    assert "no market context" in missing["MRVL"]["reason"].lower()


def test_recovery_watch_iv_trigger_unavailable_without_her_header():
    body = ("COHR: verdict=pass, pass_date=2026-07-28, refresh_by=2026-08-12, "
            "source=cohr-fundamentals-2026-07, state=active")
    block = screener.recovery_watch(
        _watch(body), [ctx("COHR", atm_iv=0.55, return_20d=-0.34)],
        today="2026-08-02", cross_lookback_sessions=252)
    (e,) = block["active"]
    assert e["iv_below_ceiling"] is None                  # unknown, never defaulted
    assert "iv_ceiling_pct" in e["iv_note"]
    assert "default" in e["iv_note"].lower()
    assert block["breadth"]["iv_trigger_available"] is False


def test_recovery_watch_golden_cross_is_corroboration_only():
    fired = screener.recovery_watch(
        _watch(), [ctx("COHR", return_20d=-0.34,
                       sma_cross={"cross": "golden", "sessions_since": 5})],
        today="2026-08-02", cross_lookback_sessions=252)
    (e,) = [x for x in fired["active"] if x["symbol"] == "COHR"]
    assert e["golden_cross"]["fired"] is True
    assert e["golden_cross"]["sessions_since"] == 5
    note = e["golden_cross"]["note"].lower()
    assert "corroboration" in note                        # never a driver
    # No technical lookback available -> the cross trigger reports unavailable,
    # naming the fact it needs; it never invents a lookback.
    unavail = screener.recovery_watch(
        _watch(), [ctx("COHR", return_20d=-0.34,
                       sma_cross={"cross": "golden", "sessions_since": 5})],
        today="2026-08-02", cross_lookback_sessions=None)
    (e2,) = [x for x in unavail["active"] if x["symbol"] == "COHR"]
    assert e2["golden_cross"]["fired"] is None
    assert "technical-lens-params" in e2["golden_cross"]["note"]


# -- run_scan wiring ----------------------------------------------------------

def _rw_scan(tmp_path, body, symbols=("COHR",), today="2026-08-02",
             context_fn=None, calendar=None):
    if body is not None:
        plant_fact(tmp_path / "mem", "recovery-watch", body,
                   description="Recovery watch")
    if calendar is not None:
        write_fact(str(tmp_path / "mem"), "earnings-calendar", "cal", calendar)
    write_fact(str(tmp_path / "mem"), "technical-lens-params", "tech",
               "rsi_floor: 38\ngolden_cross_lens: recovery\n"
               "death_cross_lens: drawdown\ncross_lookback_sessions: 252\n")
    return run_scan(list(symbols), store_dir=str(tmp_path / "store"),
                    context_fn=context_fn or (lambda s: ctx(s)), today=today,
                    memory_dir=str(tmp_path / "mem"))


def test_run_scan_recovery_watch_unavailable_when_fact_missing(tmp_path):
    out = _rw_scan(tmp_path, None)
    rw = out["recovery_watch"]
    assert rw["available"] is False
    assert "recovery-watch" in rw["reason"]


def test_run_scan_recovery_watch_malformed_fact_scan_still_runs(tmp_path):
    out = _rw_scan(tmp_path, "COHR looked strong on 7/28, keep watching")
    rw = out["recovery_watch"]
    assert rw["available"] is False
    assert "recovery-watch" in rw["reason"]               # names the fact
    assert len(out["ranked"]) == 1                        # the scan still ran


def test_run_scan_attaches_recovery_watch_with_technical_lookback(tmp_path):
    contexts = {"COHR": ctx("COHR", return_20d=-0.04,
                            sma_cross={"cross": "golden", "sessions_since": 5})}
    out = _rw_scan(tmp_path, _RW_BODY, context_fn=lambda s: contexts[s])
    rw = out["recovery_watch"]
    assert rw["available"] is True
    (e,) = [x for x in rw["active"] if x["symbol"] == "COHR"]
    assert e["re_gate"] is True                           # crash flag not present
    assert e["golden_cross"]["fired"] is True             # 252 lookback from HER fact
    # the other two watched names were not in this scan -> reported, not dropped
    assert {x["symbol"] for x in rw["no_context"]} == {"MRVL", "TSM"}


def test_recovery_watch_entry_carries_the_event_window(tmp_path):
    # A re-gate prompt landing 2 days before a confirmed print must say so.
    out = _rw_scan(tmp_path, _RW_BODY,
                   context_fn=lambda s: ctx(s, return_20d=-0.04),
                   calendar="COHR: 2026-08-04, confirmed, MC 8/02")
    (e,) = [x for x in out["recovery_watch"]["active"] if x["symbol"] == "COHR"]
    assert e["event_date"] == "2026-08-04"
    assert e["event_status"] == "confirmed"
    assert e["days_to_event"] == 2
    assert e["event_within_15d"] is True
    assert any("2026-08-04" in f for f in e["flags"])     # said in the block itself


def test_run_scan_non_watch_entries_are_unchanged_by_the_watch(tmp_path):
    # The watch is a separate block: a ranked entry for a non-watched name must
    # be byte-identical with and without the recovery-watch fact on file.
    without = run_scan(["RAND"], store_dir=str(tmp_path / "a"),
                       context_fn=lambda s: ctx(s), today="2026-08-02",
                       memory_dir=str(tmp_path / "mem_a"))
    write_fact(str(tmp_path / "mem_b"), "recovery-watch", "Recovery watch", _RW_BODY)
    with_fact = run_scan(["RAND"], store_dir=str(tmp_path / "b"),
                         context_fn=lambda s: ctx(s), today="2026-08-02",
                         memory_dir=str(tmp_path / "mem_b"))
    assert json.dumps(without["ranked"], sort_keys=True, default=str) == \
        json.dumps(with_fact["ranked"], sort_keys=True, default=str)


# --- iv_history.jsonl series (RESEARCH §4p recommendation 3) ---------------
# Polygon has no IV history; the scan already stamps atm_iv per name, so the
# series is persisted from every scan day. Reporting machinery only — feeds no
# gate, size, or rank.

def _iv_rows(tmp_path):
    p = tmp_path / "scan" / "iv_history.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def test_run_scan_appends_one_iv_history_row_per_fetched_name(tmp_path):
    by = {"AAA": ctx("AAA", atm_iv=0.40, rv=0.30, realized_vol_12m=0.35),
          "ILL": ctx("ILL", liquid=False, realized_vol_12m=0.50, iv_regime="low")}

    def fake_context(symbol):
        if symbol == "BAD":
            raise RuntimeError("polygon down")
        return by[symbol]

    result = run_scan(["AAA", "ILL", "BAD"], store_dir=str(tmp_path),
                      context_fn=fake_context, today="2026-09-04",
                      memory_dir=str(tmp_path / "mem"))
    rows = _iv_rows(tmp_path)
    # fetched names, even ones the hard screen excludes; never the failed fetch
    assert sorted(r["symbol"] for r in rows) == ["AAA", "ILL"]
    (aaa,) = [r for r in rows if r["symbol"] == "AAA"]
    assert aaa == {"as_of": "2026-09-04", "symbol": "AAA", "spot": 100.0, "atm_iv": 0.40,
                   "realized_vol": 0.30, "realized_vol_12m": 0.35, "iv_regime": "high"}
    assert result["iv_history"]["written"] == 2
    assert result["iv_history"]["error"] is None


def test_iv_history_rerun_same_day_replaces_not_duplicates(tmp_path):
    run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s, atm_iv=0.40),
             today="2026-09-04", memory_dir=str(tmp_path / "mem"))
    run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s, atm_iv=0.42),
             today="2026-09-04", memory_dir=str(tmp_path / "mem"))
    rows = _iv_rows(tmp_path)
    assert len(rows) == 1
    assert rows[0]["atm_iv"] == 0.42                        # the later same-day pull wins
    # A different day APPENDS; the earlier day's rows are untouched.
    run_scan(["AAA", "BBB"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
             today="2026-09-05", memory_dir=str(tmp_path / "mem"))
    rows = _iv_rows(tmp_path)
    assert [(r["as_of"], r["symbol"]) for r in rows] == [
        ("2026-09-04", "AAA"), ("2026-09-05", "AAA"), ("2026-09-05", "BBB")]


def test_iv_history_write_failure_never_kills_the_scan(tmp_path):
    (tmp_path / "scan" / "iv_history.jsonl").mkdir(parents=True)   # a directory: unwritable as a file
    result = run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
                      today="2026-09-04", memory_dir=str(tmp_path / "mem"))
    assert [e["symbol"] for e in result["ranked"]] == ["AAA"]      # scan intact
    assert result["iv_history"]["written"] == 0
    assert result["iv_history"]["error"]
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    assert stamp["ranked"] == ["AAA"]                              # stamp still lands


# QF-044: a print inside the 25-50d ATM-IV sampling window
# inflates the rank on every lens; the caveat must ride on ranked/csp entries,
# dated, not only on the overwrite lens.
def test_print_inside_iv_window_carries_dated_vrp_caveat(tmp_path):
    out = _scan_with_calendar(tmp_path, "NVDA: 2026-09-01, confirmed, the user")  # 30d out
    (e,) = out["ranked"]
    assert e["print_in_iv_window"] is True
    (flag,) = [f for f in e["flags"] if "ATM-IV sampling window" in f]
    assert "2026-09-01" in flag and "confirmed" in flag and "30d" in flag
    assert e["event_within_15d"] is False            # the FW-1.2 gate math is untouched


def test_print_outside_iv_window_or_unknown_carries_no_caveat(tmp_path):
    far = _scan_with_calendar(tmp_path, "NVDA: 2026-10-15, confirmed, the user")  # 74d out
    (e,) = far["ranked"]
    assert e["print_in_iv_window"] is False
    assert not any("ATM-IV sampling window" in f for f in e["flags"])
    none = _scan_with_calendar(tmp_path, "AAA: 2026-09-01, confirmed")           # NVDA absent
    (e,) = none["ranked"]
    assert "print_in_iv_window" not in e              # absent name: entry untouched


# QF-045: the cap binds on strike × 100; spot × 100 is only
# the ATM proxy — name the highest strike that fits beside the block.
def test_csp_lens_cap_blocked_names_the_strike_that_fits():
    rows = screen([ctx("LITE", spot=554.0), ctx("QCOM", spot=160.0)])["ranked"]
    by = {e["symbol"]: e for e in csp_lens(rows, own_worthy=["LITE", "QCOM"], **_LENS_ARGS)}
    lite = by["LITE"]
    assert lite["cap_blocked"] is True               # the block itself is unchanged
    assert lite["cap_fit_strike"] == 450             # floor(45,000 / 100)
    assert abs(lite["cap_fit_pct_below_spot"] - (1 - 450 / 554.0)) < 1e-9
    assert "450 strike" in lite["cap_note"]
    assert "cap_fit_strike" not in by["QCOM"]        # unblocked names carry no fit line


# --- QF-049: per-name technical readout for EVERY fetched context ---

def test_technical_readout_covers_excluded_names_and_stamps(tmp_path):
    import json as _json
    from screener import technical_readout
    liquid = ctx("AAA", rsi_14=55.0, sma_50=95.0, sma_200=90.0, pct_vs_sma50=0.05,
                 pct_vs_sma200=0.11, sma50_vs_sma200=0.055, sma_cross=None)
    illiquid = ctx("BBB", liquid=False, rsi_14=48.0, sma_50=105.0, sma_200=80.0,
                   pct_vs_sma50=-0.048, pct_vs_sma200=0.25, sma50_vs_sma200=0.31)
    cold = ctx("CCC")  # no technical fields at all (cold start)
    block = technical_readout([illiquid, cold, liquid])
    assert block["available"] is True and block["count"] == 3
    assert [e["symbol"] for e in block["entries"]] == ["AAA", "BBB", "CCC"]
    bbb = block["entries"][1]
    assert bbb["rsi_14"] == 48.0 and bbb["pct_vs_sma50"] == -0.048
    ccc = block["entries"][2]
    assert ccc["rsi_14"] is None and ccc["sma_50"] is None   # None, never 0
    assert "no threshold" in block["note"] and "no edge claim" in block["note"]
    # run_scan: the excluded (illiquid) name still appears, and the stamp carries it
    by = {"AAA": liquid, "BBB": illiquid}
    result = run_scan(["AAA", "BBB"], store_dir=str(tmp_path), context_fn=lambda s: by[s],
                      today="2026-07-06", memory_dir=str(tmp_path / "nomem"))
    assert "BBB" in [e["symbol"] for e in result["excluded"]]
    assert [e["symbol"] for e in result["technical_readout"]["entries"]] == ["AAA", "BBB"]
    assert result["lens_status"]["technical_readout"]["available"] is True
    stamp = _json.load(open(tmp_path / "scan" / "last_scan.json"))
    assert [e["symbol"] for e in stamp["technical_readout"]["entries"]] == ["AAA", "BBB"]


# --- share_path block (B-039 — the Share-Path Checklist, QF-050, as a READOUT) ---
# A checklist RUNNER over HER `share-campaigns` roster, joined to blocks the
# scan already computes: PASS / FAIL / UNADDRESSED per leg, roster order, no
# ordering key, no verdict word that reads as an order (G-045 / G-048 PARK the
# ranking half). Legs 5-7 are UNADDRESSED-with-reason by design.

_SC_BODY = ("# her campaigns, stated 2026-10-22\n"
            "zzz: venue=rollover; verdict=pass; pass_date=2026-10-01; "
            "refresh_by=2026-12-01; source=zzz-fundamentals-2026-10; held=40; target=100\n"
            "\n"
            "AAA: venue=hsa; verdict=marginal; pass_date=2026-09-20; "
            "refresh_by=2026-11-20; source=aaa-fundamentals-2026-09; held=0; target=100\n"
            "BBB: venue=tradestation; verdict=fail; pass_date=2026-09-01; "
            "refresh_by=2026-11-01; source=bbb-fundamentals-2026-09; held=0; target=50\n"
            "CCC: venue=roth; verdict=incomplete; pass_date=2026-10-10; "
            "refresh_by=2026-12-10; source=ccc-fundamentals-2026-10; held=100; target=100\n")

_SC_LINE = ("DDD: venue=robinhood; verdict=pass; pass_date=2026-10-01; "
            "refresh_by=2026-12-01; source=ddd-fundamentals-2026-10; held=0; target=100\n")


def _pl(fired=(), watch=(), manual=(), unevaluable=(), available=True):
    return {"available": available, "fired": list(fired), "watch": list(watch),
            "manual": list(manual), "unevaluable": list(unevaluable)}


def _sp(roster_body=_SC_LINE, contexts=None, price_levels=None, today="2026-10-22",
        earnings=None):
    roster = screener.parse_share_campaigns(roster_body)
    contexts = [ctx("DDD", return_20d=-0.04, sma_50=95.0, sma_200=90.0,
                    pct_vs_sma50=0.05, pct_vs_sma200=0.11, rsi_14=55.0)] \
        if contexts is None else contexts
    crash = screener.crash_speed_scan(contexts)
    return screener.share_path(roster, contexts, price_levels or _pl(), crash, today,
                               earnings=earnings)


def test_parse_share_campaigns_happy_path_keeps_roster_order_and_allows_fail():
    roster = screener.parse_share_campaigns(_SC_BODY)
    assert [r["symbol"] for r in roster] == ["ZZZ", "AAA", "BBB", "CCC"]   # line order, upper-cased
    z = roster[0]
    assert z["venue"] == "rollover" and z["verdict"] == "pass"
    assert z["held"] == 40 and z["target"] == 100
    assert roster[2]["verdict"] == "fail" and roster[3]["verdict"] == "incomplete"


def test_parse_share_campaigns_malformed_names_the_field_and_line():
    with pytest.raises(ValueError, match="line 1"):
        screener.parse_share_campaigns("start DDD in the rollover when it dips")
    with pytest.raises(ValueError, match="DDD.*venue"):
        screener.parse_share_campaigns(_SC_LINE.replace("venue=robinhood", "venue=fidelity"))
    with pytest.raises(ValueError, match="DDD.*verdict"):
        screener.parse_share_campaigns(_SC_LINE.replace("verdict=pass", "verdict=maybe"))
    with pytest.raises(ValueError, match="DDD.*refresh_by"):
        screener.parse_share_campaigns(_SC_LINE.replace("refresh_by=2026-12-01", "refresh_by=Dec"))
    with pytest.raises(ValueError, match="DDD.*held"):
        screener.parse_share_campaigns(_SC_LINE.replace("held=0", "held=forty"))
    with pytest.raises(ValueError, match="DDD.*missing.*target"):
        screener.parse_share_campaigns(_SC_LINE.replace("; target=100", ""))
    with pytest.raises(ValueError, match="DDD.*twice"):
        screener.parse_share_campaigns(_SC_LINE + _SC_LINE)


def test_share_path_leg1_fundamentals_states():
    out = _sp(_SC_BODY, contexts=[ctx(s, return_20d=-0.04) for s in ("ZZZ", "AAA", "BBB", "CCC")])
    assert out["available"] is True
    by = {e["symbol"]: e for e in out["entries"]}
    assert [e["symbol"] for e in out["entries"]] == ["ZZZ", "AAA", "BBB", "CCC"]  # roster order
    assert by["ZZZ"]["legs"]["fundamentals"]["status"] == "PASS"
    aaa = by["AAA"]["legs"]["fundamentals"]
    assert aaa["status"] == "PASS" and "conviction line stated at the tranche" in aaa["note"]
    bbb = by["BBB"]["legs"]["fundamentals"]
    assert bbb["status"] == "FAIL" and "no lot" in bbb["note"]
    ccc = by["CCC"]["legs"]["fundamentals"]
    assert ccc["status"] == "UNADDRESSED" and "incomplete" in ccc["note"] and "no lot" in ccc["note"]
    assert ccc["verdict_stale"] is False
    stale = _sp(_SC_LINE, today="2026-12-02")["entries"][0]["legs"]["fundamentals"]
    assert stale["verdict_stale"] is True and stale["status"] == "UNADDRESSED"
    assert stale["refresh_by"] == "2026-12-01" and "stale" in stale["note"]


def test_share_path_leg2_decline_speed():
    e = _sp(contexts=[ctx("DDD", return_20d=-0.12)])["entries"][0]
    leg = e["legs"]["decline_speed"]
    assert leg["status"] == "FAIL" and leg["return_20d"] == -0.12
    assert "hard reject for new capital (FW-1.5/CL-10)" in leg["note"]
    assert leg["crash_flag"] is True                       # the crash_speed block agrees
    assert e["summary"] == "WAIT"
    ok = _sp(contexts=[ctx("DDD", return_20d=-0.04)])["entries"][0]["legs"]["decline_speed"]
    assert ok["status"] == "PASS"
    missing = _sp(contexts=[ctx("DDD", return_20d=None)])["entries"][0]["legs"]["decline_speed"]
    assert missing["status"] == "UNADDRESSED" and missing["return_20d"] is None
    no_ctx = _sp(contexts=[])["entries"][0]
    assert no_ctx["legs"]["decline_speed"]["status"] == "UNADDRESSED"
    assert no_ctx["in_scan"] is False and "not in this scan" in no_ctx["legs"]["decline_speed"]["note"]


def test_share_path_leg3_support_descriptive_status_only_from_written_line():
    below_watch = {"symbol": "DDD", "level": 90.0, "dir": "below", "set": "2026-10-01",
                   "note": "inv", "last_close": 100.0, "last_close_date": "2026-10-21",
                   "distance_pct": 11.1}
    e = _sp(price_levels=_pl(watch=[below_watch]))["entries"][0]
    leg = e["legs"]["support"]
    assert leg["status"] == "PASS" and leg["distance_pct"] == 11.1 and leg["level"] == 90.0
    assert leg["spot"] == 100.0 and leg["sma_50"] == 95.0 and leg["sma_200"] == 90.0
    assert leg["pct_vs_sma50"] == 0.05 and leg["pct_vs_sma200"] == 0.11 and leg["rsi_14"] == 55.0
    fired = dict(below_watch, first_fired="2026-10-15", fired_count=2, last_close=88.0)
    leg_f = _sp(price_levels=_pl(fired=[fired]))["entries"][0]["legs"]["support"]
    assert leg_f["status"] == "FAIL" and "under its written line" in leg_f["note"]
    none = _sp()["entries"][0]["legs"]["support"]
    assert none["status"] == "UNADDRESSED" and "no level on file" in none["note"]
    assert none["spot"] == 100.0                              # descriptive fields still carried
    above_only = dict(below_watch, dir="above", level=120.0)
    assert _sp(price_levels=_pl(watch=[above_only]))["entries"][0]["legs"]["support"]["status"] == "UNADDRESSED"
    down = _sp(price_levels=_pl(available=False))["entries"][0]["legs"]["support"]
    assert down["status"] == "UNADDRESSED" and "price_levels" in down["note"]


def test_share_path_leg4_event_is_info_never_a_gate():
    cal = screener.parse_earnings_calendar("DDD: 2026-10-30, confirmed, MC 10/20\n")
    leg = _sp(earnings=cal)["entries"][0]["legs"]["event"]
    assert leg["status"] == "INFO" and leg["inside_15d"] is True
    assert leg["event_date"] == "2026-10-30" and leg["event_status"] == "confirmed"
    assert leg["days_to_event"] == 8 and "HERS to accept" in leg["note"]
    est = screener.parse_earnings_calendar("DDD: 2026-11-30, estimated\n")
    leg_e = _sp(earnings=est)["entries"][0]["legs"]["event"]
    assert leg_e["status"] == "INFO" and "ESTIMATED" in leg_e["note"] and leg_e["inside_15d"] is False
    absent = _sp(earnings={})["entries"][0]["legs"]["event"]
    assert absent["event_date"] is None and absent["inside_15d"] is None
    nocal = _sp(earnings=None)["entries"][0]["legs"]["event"]
    assert nocal["status"] == "INFO" and "earnings-calendar" in nocal["note"]
    # an event never changes the summary (shares are not FW-1.2 gated)
    assert _sp(earnings=cal)["entries"][0]["summary"] == _sp(earnings=None)["entries"][0]["summary"]


def test_share_path_legs_5_to_7_are_unaddressed_with_fixed_reasons():
    legs = _sp()["entries"][0]["legs"]
    assert legs["venue_cash"]["status"] == "UNADDRESSED" and legs["venue_cash"]["note"] == "no cash store record"
    assert legs["venue_cash"]["venue"] == "robinhood"
    assert legs["concentration"]["status"] == "UNADDRESSED"
    assert legs["concentration"]["note"] == "cluster line stated by hand"
    assert legs["sizing"]["status"] == "UNADDRESSED"
    assert legs["sizing"]["note"] == "per-name RV vs portfolio median not computed here"


def test_share_path_leg8_invalidation_and_leg9_trigger_from_price_levels():
    below = {"symbol": "DDD", "level": 90.0, "dir": "below", "set": "2026-10-01", "note": "inv",
             "last_close": 100.0, "last_close_date": "2026-10-21", "distance_pct": 11.1}
    above = {"symbol": "DDD", "level": 110.0, "dir": "above", "set": "2026-10-01",
             "note": "tranche 2", "last_close": 100.0, "last_close_date": "2026-10-21",
             "distance_pct": -9.1}
    e = _sp(price_levels=_pl(watch=[below, above]))["entries"][0]
    inv, trig = e["legs"]["invalidation"], e["legs"]["next_tranche"]
    assert inv["status"] == "PASS" and inv["level"] == 90.0 and inv["fired"] is False
    assert trig["status"] == "PASS" and trig["level"] == 110.0 and trig["distance_pct"] == -9.1
    assert e["summary"] == "LEGS OPEN"
    assert e["held"] == 0 and e["target"] == 100 and e["campaign_open"] is True
    bare = _sp()["entries"][0]
    assert bare["legs"]["invalidation"]["status"] == "FAIL"
    assert "seed before any fill" in bare["legs"]["invalidation"]["note"]
    assert bare["legs"]["next_tranche"]["status"] == "UNADDRESSED"
    assert bare["summary"] == "WAIT"                       # leg 8 FAIL alone forces WAIT
    fired = dict(below, first_fired="2026-10-15", fired_count=1, last_close=88.0)
    inv_f = _sp(price_levels=_pl(fired=[fired]))["entries"][0]["legs"]["invalidation"]
    assert inv_f["status"] == "PASS" and inv_f["fired"] is True   # seeded, and it fired


def test_share_path_campaign_closed_when_held_reaches_target():
    body = _SC_LINE.replace("held=0", "held=100")
    e = _sp(body)["entries"][0]
    assert e["held"] == 100 and e["campaign_open"] is False


def test_share_path_output_carries_no_ordering_or_entry_language():
    cal = screener.parse_earnings_calendar("ZZZ: 2026-10-30, confirmed\nAAA: 2026-11-30, estimated\n")
    below = {"symbol": "ZZZ", "level": 90.0, "dir": "below", "set": "2026-10-01", "note": "inv",
             "last_close": 100.0, "last_close_date": "2026-10-21", "distance_pct": 11.1}
    fired = dict(below, symbol="AAA", first_fired="2026-10-15", fired_count=1, last_close=88.0)
    above = dict(below, symbol="BBB", dir="above", level=120.0, distance_pct=-16.7)
    contexts = [ctx("ZZZ", return_20d=-0.04), ctx("AAA", return_20d=-0.12),
                ctx("BBB", return_20d=None)]
    out = _sp(_SC_BODY, contexts=contexts, today="2026-12-15",
              price_levels=_pl(watch=[below, above], fired=[fired]), earnings=cal)
    blob = json.dumps(out, default=str).lower()
    for word in ("buy", "rank", "best", "score", "enter now", "green light"):
        assert word not in blob, f"banned word {word!r} in share_path output"
    assert set(e["summary"] for e in out["entries"]) <= {"WAIT", "LEGS OPEN"}


def _sp_scan(tmp_path, body, symbols=("DDD",), today="2026-10-22", context_fn=None,
             levels=None, calendar=None):
    mem = tmp_path / "mem"
    if body is not None:
        plant_fact(mem, "share-campaigns", body, description="Share campaigns")
    if levels is not None:
        write_fact(str(mem), "price-levels", "levels", levels)
    if calendar is not None:
        write_fact(str(mem), "earnings-calendar", "cal", calendar)
    return run_scan(list(symbols), store_dir=str(tmp_path / "store"),
                    context_fn=context_fn or (lambda s: ctx(s, return_20d=-0.04)),
                    today=today, memory_dir=str(mem), news_fn=lambda *a, **k: [])


def test_run_scan_share_path_unavailable_when_fact_missing(tmp_path):
    out = _sp_scan(tmp_path, None)
    sp = out["share_path"]
    assert sp["available"] is False
    assert "share-campaigns fact missing" in sp["reason"] and "Workflow 3" in sp["reason"]
    assert "share_path" in out["lens_status"]["unavailable"]   # mandatory readout line


def test_run_scan_share_path_malformed_fact_names_field_scan_still_runs(tmp_path):
    out = _sp_scan(tmp_path, _SC_LINE.replace("venue=robinhood", "venue=fidelity"))
    sp = out["share_path"]
    assert sp["available"] is False
    assert "share-campaigns" in sp["reason"] and "venue" in sp["reason"] and "DDD" in sp["reason"]
    assert len(out["ranked"]) == 1                           # the scan still ran


def test_run_scan_attaches_share_path_joined_to_levels_and_calendar(tmp_path):
    def context_fn(s):
        return ctx(s, return_20d=-0.04,
                   daily_closes=[{"date": "2026-10-20", "close": 101.0},
                                 {"date": "2026-10-21", "close": 100.0}])
    out = _sp_scan(tmp_path, _SC_LINE, context_fn=context_fn,
                   levels=("DDD: level=90; dir=below; kind=close; set=2026-10-01; note=inv\n"
                           "DDD: level=110; dir=above; kind=close; set=2026-10-01; note=t2\n"),
                   calendar="DDD: 2026-10-30, confirmed\n")
    sp = out["share_path"]
    assert sp["available"] is True and sp["updated"]       # roster age stays visible
    (e,) = sp["entries"]
    assert e["symbol"] == "DDD" and e["in_scan"] is True
    assert e["legs"]["invalidation"]["status"] == "PASS" and e["legs"]["invalidation"]["level"] == 90.0
    assert e["legs"]["next_tranche"]["level"] == 110.0
    assert e["legs"]["support"]["status"] == "PASS"
    assert e["legs"]["event"]["event_date"] == "2026-10-30" and e["legs"]["event"]["inside_15d"] is True
    assert e["summary"] == "LEGS OPEN"
    assert out["lens_status"]["share_path"]["available"] is True
    stamp = json.load(open(tmp_path / "store" / "scan" / "last_scan.json"))
    assert stamp["share_path"]["entries"][0]["symbol"] == "DDD"


def test_run_scan_other_blocks_byte_identical_with_and_without_share_campaigns(tmp_path):
    outs = {}
    for label, body in (("with", _SC_LINE), ("without", None)):
        outs[label] = _sp_scan(tmp_path / label, body,
                               levels="DDD: level=90; dir=below; kind=close; set=2026-10-01\n",
                               calendar="DDD: 2026-10-30, confirmed\n")
    assert outs["with"]["share_path"]["available"] is True
    assert outs["without"]["share_path"]["available"] is False
    # unavailable-reason strings name the memory dir; mask the per-run path only
    blob = lambda label, key: json.dumps(outs[label][key], sort_keys=True, default=str
                                         ).replace(str(tmp_path / label), "<root>")
    for key in ("ranked", "csp_lens", "leap_lens", "excluded", "technical", "technical_readout",
                "crash_speed", "overwrite_lens", "recovery_watch", "price_levels",
                "earnings_calendar", "dated_plans", "loss_triggers", "spread_lens",
                "held_long_momentum"):
        assert blob("with", key) == blob("without", key), \
            f"{key} changed when the share-campaigns fact appeared — the block is a readout"


# --- QF-056: optional margin keys on the roster, echoed beside leg 1 (GAAP, TTM) ---

_SC_LINE_M = ("ASML: venue=rollover; verdict=pass; pass_date=2026-09-01; refresh_by=2026-12-01; "
            "source=asml-fundamentals-2026-09; held=20; target=100")


def test_parse_share_campaigns_margin_keys_are_optional_and_all_or_none():
    import screener
    plain = screener.parse_share_campaigns(_SC_LINE_M)[0]
    assert plain["margins"] is None
    full = screener.parse_share_campaigns(
        _SC_LINE_M + "; gross_margin=54.3; net_margin=34.1; margin_basis=gaap_ttm; margin_asof=2026-10-22")[0]
    assert full["margins"] == {"gross_margin": 54.3, "net_margin": 34.1,
                               "margin_basis": "gaap_ttm", "margin_asof": "2026-10-22"}
    import pytest
    with pytest.raises(ValueError, match="margin keys are all-or-none"):
        screener.parse_share_campaigns(_SC_LINE_M + "; gross_margin=54.3")
    with pytest.raises(ValueError, match="margin_asof"):
        screener.parse_share_campaigns(
            _SC_LINE_M + "; gross_margin=54.3; net_margin=34.1; margin_basis=gaap_ttm; margin_asof=yesterday")
    with pytest.raises(ValueError, match="gross_margin"):
        screener.parse_share_campaigns(
            _SC_LINE_M + "; gross_margin=high; net_margin=34.1; margin_basis=gaap_ttm; margin_asof=2026-10-22")


def test_share_path_leg1_echoes_margins_as_numbers_without_a_verdict():
    import screener
    roster = screener.parse_share_campaigns(
        _SC_LINE_M + "; gross_margin=54.3; net_margin=34.1; margin_basis=gaap_ttm; margin_asof=2026-10-22")
    ctx = {"ASML": {"symbol": "ASML", "spot": 1563.0, "return_20d": -0.05}}
    out = screener.share_path(roster, ctx, {"available": True, "fired": [], "watch": [], "manual": []},
                              {"crashing": []}, today="2026-10-22")
    leg1 = out["entries"][0]["legs"]["fundamentals"]
    assert leg1["margins"] == {"gross_margin": 54.3, "net_margin": 34.1,
                               "margin_basis": "gaap_ttm", "margin_asof": "2026-10-22"}
    assert leg1["status"] == "PASS"            # margins never move the status
    blob = str(leg1).lower()
    for banned in ("strong margin", "weak margin", "margin pass", "margin fail", "rank", "best"):
        assert banned not in blob
    plain = screener.share_path(screener.parse_share_campaigns(_SC_LINE_M), ctx,
                                {"available": True, "fired": [], "watch": [], "manual": []},
                                {"crashing": []}, today="2026-10-22")
    assert plain["entries"][0]["legs"]["fundamentals"]["margins"] is None


# --- overwrite lens: downtrend posture matches the gate --
#
# filter.evaluate_candidate admits a covered call in a SLOW downtrend with high
# IV as a partial-only write (FW-1.5 slow-decline allowance); the lens printed
# `blocked` for every downtrend. The ruling: the gate's
# reading is the desired one, so the lens must agree with it. No new posture
# name and no new number — the gate's own clamps are imported.

from filter import (_CRASH_SPEED_20D as _GATE_CRASH_LINE,
                    _DOWNTREND_PARTIAL_COVERAGE_MAX as _GATE_COVERAGE_MAX,
                    _DOWNTREND_PARTIAL_DELTA_MAX as _GATE_DELTA_MAX,
                    IV_REGIMES as _GATE_IV_REGIMES,
                    PRICE_REGIMES as _GATE_PRICE_REGIMES,
                    evaluate_candidate as _gate)

_SLOW_20D = _GATE_CRASH_LINE / 2      # a decline, but above the gate's line
_CRASH_20D = _GATE_CRASH_LINE * 2     # below the gate's line


def _lens_entry(**ctx_kw):
    (e,) = screener.overwrite_lens([pos("HELD", qty=100)],
                                   [ctx("HELD", **ctx_kw)])["candidates"]
    return e


def _gate_posture(price_regime, iv_regime, r20):
    """The lens posture a held-stock covered call's GATE verdict implies."""
    cand = {"own_business_6_18mo": True, "event_within_15d": False,
            "chain_liquid": True, "assignment_acceptable": True,
            "structure": "covered_call", "price_regime": price_regime,
            "iv_regime": iv_regime}
    if r20 is not None:
        cand["return_20d"] = r20
    v = _gate(cand)
    if v["decision"] == "reject":
        return "blocked"
    if v["adjustments"].get("coverage_max") == _GATE_COVERAGE_MAX:
        return "defensive_partial"
    return "shield_only" if price_regime == "strong_uptrend" else "standard"


def test_overwrite_lens_slow_downtrend_with_high_iv_reads_the_gates_partial_only():
    e = _lens_entry(regime="downtrend", iv_regime="high", return_20d=_SLOW_20D)
    assert e["posture"] == "defensive_partial"
    why = e["posture_reason"]
    assert "downtrend" in why.lower()
    assert f"{_GATE_COVERAGE_MAX:.0%}" in why      # the gate's own coverage clamp
    assert f"{_GATE_DELTA_MAX:.2f}" in why         # the gate's own delta clamp
    assert "FW-1.5" in why


def test_overwrite_lens_slow_downtrend_without_high_iv_stays_blocked():
    for iv in ("normal", "low"):
        e = _lens_entry(regime="downtrend", iv_regime=iv, return_20d=_SLOW_20D)
        assert e["posture"] == "blocked"
        assert e["posture_reason"] == screener._POSTURE_REASON["blocked_downtrend"]


def test_overwrite_lens_crash_speed_downtrend_reads_what_the_gate_says():
    e = _lens_entry(regime="downtrend", iv_regime="high", return_20d=_CRASH_20D)
    assert e["posture"] == _gate_posture("downtrend", "high", _CRASH_20D) == "blocked"


def test_overwrite_lens_downtrend_with_no_20d_return_stays_blocked_like_the_gate():
    e = _lens_entry(regime="downtrend", iv_regime="high", return_20d=None)
    assert e["posture"] == _gate_posture("downtrend", "high", None) == "blocked"


def test_overwrite_lens_posture_agrees_with_the_gate_across_the_whole_grid():
    """Parity sweep: the lens and filter.evaluate_candidate must never drift."""
    checked = 0
    for regime in _GATE_PRICE_REGIMES:
        for iv in _GATE_IV_REGIMES:
            for r20 in (_SLOW_20D, _CRASH_20D, _GATE_CRASH_LINE, 0.02, None):
                e = _lens_entry(regime=regime, iv_regime=iv, return_20d=r20)
                assert e["posture"] == _gate_posture(regime, iv, r20), \
                    f"lens {e['posture']!r} != gate for {regime}/{iv}/{r20}"
                checked += 1
    assert checked == len(_GATE_PRICE_REGIMES) * len(_GATE_IV_REGIMES) * 5


def test_overwrite_notes_no_longer_say_every_downtrend_is_blocked():
    notes = screener._OVERWRITE_NOTES
    assert "slow" in notes.lower() and "defensive_partial" in notes
    assert "downtrend -> blocked, reduce or hedge the long first" not in notes


# --- re-gate path readout on blocked / defensive-partial entries (FW-7.10) -----
#
# A blocked lens entry printed a posture and a reason and nothing forward-
# looking, so re-gate dates were quoted from memory and got wrong (five
# times in the usage log). `regate_path` projects, on a
# FLAT-PRICE assumption, when the EXISTING rules' inputs change. Readout only:
# no gate, size, rank or entry prompt; sessions, never calendar dates.

import inspect as _inspect

import marketdata as _md
from marketdata import (_IV_HIGH_RATIO, _MIN_VRP_SPREAD, classify_iv_regime,
                        classify_price_regime)

_RG_SERIES_KEYS = ("sessions_to_flag_clear", "refire_sessions",
                   "sessions_to_durable_clear", "sessions_to_regime_change",
                   "projected_price_regime")
_RG_KEYS = set(_RG_SERIES_KEYS) | {"iv_rv_ratio", "iv_high_ratio_line",
                                   "vol_points_to_high", "basis"}


def regate_path(*a, **k):
    return screener.regate_path(*a, **k)


def _rows(closes):
    """Dated daily_closes rows in build_market_context's shape (synthetic)."""
    from datetime import timedelta
    d0 = date(2025, 1, 1)
    return [{"date": (d0 + timedelta(days=i)).isoformat(), "close": c, "volume": None}
            for i, c in enumerate(closes)]


# The 21 closes that are the 20-session reference at flat-price offsets 0..20.
_TAIL_CLEAN = [100.0] * 5 + [85.0] * 16
_TAIL_REFIRE = [120.0] * 9 + [105.0] + [115.0] + [102.0] * 9 + [100.0]


def test_regate_path_flagged_series_clears_with_no_refire():
    out = regate_path([100.0] * 30 + _TAIL_CLEAN)
    assert out["sessions_to_flag_clear"] == 5       # the 85 close becomes the reference
    assert out["refire_sessions"] == []
    assert out["sessions_to_durable_clear"] == 5
    assert set(out) == _RG_KEYS


def test_regate_path_clears_refires_then_clears_durably():
    """The whipsaw shape: first clear, below the line again one session later, then clear."""
    out = regate_path([110.0] * 30 + _TAIL_REFIRE)
    assert out["sessions_to_flag_clear"] == 9
    assert out["refire_sessions"] == [10]
    assert out["sessions_to_durable_clear"] == 11


def test_regate_path_unflagged_series_reads_zero_but_still_names_a_later_fire():
    # today: 100 vs 105 twenty sessions back (-4.8%, not flagged); the reference
    # rolls onto 120 at offsets 1-3 (-16.7%) and is clear from offset 4.
    out = regate_path([100.0] * 30 + [105.0] + [120.0] * 3 + [100.0] * 17)
    assert out["sessions_to_flag_clear"] == 0
    assert out["refire_sessions"] == [1, 2, 3]
    assert out["sessions_to_durable_clear"] == 4
    calm = regate_path([100.0] * 60)
    assert (calm["sessions_to_flag_clear"], calm["refire_sessions"],
            calm["sessions_to_durable_clear"]) == (0, [], 0)


def test_regate_path_flag_projection_uses_the_gates_own_line():
    # exactly AT the line is not below it (filter: r20 < _CRASH_SPEED_20D)
    at_line = [100.0] * 30 + [100.0] + [100.0 * (1 + _GATE_CRASH_LINE)] * 20
    assert regate_path(at_line)["sessions_to_flag_clear"] == 0


def test_regate_path_projects_the_price_regime_label_change():
    # spot 90 < SMA50 122, SMA50 > SMA200 105.5 -> sideways today. Flat at 90:
    # SMA50 = 122 - 0.8k, SMA200 = 105.5 - 0.05k -> SMA50 < SMA200 first at k=23.
    closes = [100.0] * 200 + [130.0] * 40 + [90.0] * 10
    assert classify_price_regime(closes) == "sideways"
    out = regate_path(closes)
    assert out["sessions_to_regime_change"] == 23
    assert out["projected_price_regime"] == "downtrend"
    # and it is the classifier's own answer on the flat-extended series
    assert classify_price_regime(closes + [90.0] * 23) == "downtrend"
    assert classify_price_regime(closes + [90.0] * 22) == "sideways"


def test_regate_path_no_label_change_inside_the_horizon_reads_none():
    closes = [300.0 - i for i in range(250)]          # steady downtrend
    assert classify_price_regime(closes) == "downtrend"
    out = regate_path(closes)
    assert out["sessions_to_regime_change"] is None
    assert out["projected_price_regime"] is None


def test_regate_horizon_mirrors_the_classifiers_own_sma50_window():
    # Not a tunable: the bound is the classifier's short SMA window. If that
    # window ever changes in marketdata, this pin fails instead of drifting.
    src = _inspect.getsource(classify_price_regime)
    assert f"closes[-{screener._REGATE_SMA_SHORT_SESSIONS}:]" in src
    assert (screener._REGATE_RETURN_SESSIONS
            == _inspect.signature(_md.return_20d).parameters["window"].default)


@pytest.mark.parametrize("closes", [None, [], [100.0] * 20, "junk", [100.0, None, "x"],
                                    [100.0] * 30 + [0.0] + [50.0] * 20,
                                    [10 ** 400] * 30])
def test_regate_path_missing_or_short_bars_read_none_never_a_guess(closes):
    out = regate_path(closes)                           # must not raise
    for k in _RG_SERIES_KEYS:
        assert out[k] is None, f"{k} guessed from unusable bars"
    assert out["iv_rv_ratio"] is None and out["vol_points_to_high"] is None
    assert out["iv_high_ratio_line"] == _IV_HIGH_RATIO
    assert out["basis"] == screener._REGATE_BASIS


def test_regate_path_short_history_has_a_flag_path_but_no_regime_path():
    out = regate_path([100.0] * 30 + _TAIL_CLEAN)       # 51 bars: < 200, no label today
    assert out["sessions_to_flag_clear"] == 5
    assert out["sessions_to_regime_change"] is None
    assert out["projected_price_regime"] is None


@pytest.mark.parametrize("iv,rv", [(None, 0.30), (0.40, None), (0.40, 0), ("x", 0.30),
                                   (0.40, float("nan")), (-0.40, 0.30),
                                   (10 ** 400, 0.30)])
def test_regate_path_missing_iv_or_rv_reads_none(iv, rv):
    out = regate_path([100.0] * 60, atm_iv=iv, realized_vol_12m=rv)
    assert out["iv_rv_ratio"] is None
    assert out["vol_points_to_high"] is None
    assert out["iv_high_ratio_line"] == _IV_HIGH_RATIO


def test_regate_path_vol_points_to_high_sign_and_value():
    # ratio leg binds: the "high" level is ratio-line x RV
    rv = 0.35
    level = max(_IV_HIGH_RATIO * rv, rv + _MIN_VRP_SPREAD)
    assert level == pytest.approx(_IV_HIGH_RATIO * rv)
    below = regate_path(None, atm_iv=0.40, realized_vol_12m=rv)
    assert below["vol_points_to_high"] == pytest.approx((level - 0.40) * 100, abs=0.01)
    assert below["vol_points_to_high"] > 0                 # IV sits BELOW the level
    assert below["iv_rv_ratio"] == pytest.approx(0.40 / rv)
    above = regate_path(None, atm_iv=0.50, realized_vol_12m=rv)
    assert above["vol_points_to_high"] == pytest.approx((level - 0.50) * 100, abs=0.01)
    assert above["vol_points_to_high"] < 0                 # IV sits ABOVE the level
    # minimum-spread leg binds on a very quiet name
    rv = _MIN_VRP_SPREAD / (_IV_HIGH_RATIO - 1) / 2
    level = rv + _MIN_VRP_SPREAD
    assert level > _IV_HIGH_RATIO * rv
    out = regate_path(None, atm_iv=level - 0.01, realized_vol_12m=rv)
    assert out["vol_points_to_high"] == pytest.approx(1.0, abs=0.01)


def test_regate_path_vol_points_agree_with_classify_iv_regime():
    for rv in (0.05, 0.10, 0.20, 0.35, 0.60):
        for iv in (0.04, 0.09, 0.14, 0.25, 0.30, 0.46, 0.50, 0.77, 0.80):
            pts = regate_path(None, atm_iv=iv, realized_vol_12m=rv)["vol_points_to_high"]
            if classify_iv_regime(iv, rv) == "high":
                assert pts <= 0, f"high at iv={iv} rv={rv} but {pts} points still to go"
            else:
                assert pts >= 0, f"not high at iv={iv} rv={rv} but {pts} points past"


def _regate_lens():
    crash_closes = [110.0] * 30 + _TAIL_REFIRE
    positions = [pos(s, qty=100) for s in ("CRASHLO", "CRASHHI", "DOWNSLOW", "SIDE", "RIP", "UP")]
    contexts = [
        ctx("CRASHLO", iv_regime="normal", return_20d=-0.167, daily_closes=_rows(crash_closes)),
        ctx("CRASHHI", iv_regime="high", return_20d=-0.167, daily_closes=_rows(crash_closes)),
        ctx("DOWNSLOW", regime="downtrend", iv_regime="high", return_20d=_SLOW_20D),
        ctx("SIDE", daily_closes=_rows(crash_closes)),
        ctx("RIP", regime="strong_uptrend", daily_closes=_rows(crash_closes)),
        ctx("UP", regime="uptrend", daily_closes=_rows(crash_closes)),
    ]
    out = screener.overwrite_lens(positions, contexts)
    return out, {e["symbol"]: e for e in out["candidates"]}


def test_blocked_and_defensive_partial_entries_carry_the_regate_path():
    out, by = _regate_lens()
    assert by["CRASHLO"]["posture"] == "blocked"
    assert by["CRASHHI"]["posture"] == "defensive_partial"
    assert by["DOWNSLOW"]["posture"] == "defensive_partial"
    for sym in ("CRASHLO", "CRASHHI"):
        rp = by[sym]["regate_path"]
        assert rp == regate_path([110.0] * 30 + _TAIL_REFIRE, 0.40, 0.30)
        assert (rp["sessions_to_flag_clear"], rp["refire_sessions"],
                rp["sessions_to_durable_clear"]) == (9, [10], 11)
    # no bars on the context -> the key is still there, every series field None
    rp = by["DOWNSLOW"]["regate_path"]
    assert all(rp[k] is None for k in _RG_SERIES_KEYS)
    assert rp["vol_points_to_high"] is not None
    assert "regate_path" in out["notes"] and "flat-price" in out["notes"]


def test_other_postures_carry_no_regate_path_and_are_otherwise_unchanged():
    _, by = _regate_lens()
    plain_keys = {"symbol", "shares", "long_calls", "covered_contracts", "writable_contracts",
                  "atm_iv", "realized_vol", "realized_vol_12m", "vrp_spread_12m", "vrp_spread",
                  "iv_regime", "price_regime", "return_20d", "crash_speed", "posture",
                  "posture_reason", "flags"}
    for sym in ("SIDE", "RIP", "UP"):
        e = by[sym]
        assert "regate_path" not in e
        assert set(e) == plain_keys            # the pre-build key set, nothing added
        # byte-identical to the same name scanned with no bars on its context
        (bare,) = screener.overwrite_lens(
            [pos(sym, qty=100)],
            [ctx(sym, regime=e["price_regime"])])["candidates"]
        assert json.dumps(e, sort_keys=True) == json.dumps(bare, sort_keys=True)


def test_regate_path_is_dropped_when_the_dated_bars_disagree_with_the_bar_count():
    # daily_closes omits an undated bar (marketdata), so it can be shorter than
    # the series return_20d/price_regime were computed on -> no projection.
    rows = _rows([110.0] * 30 + _TAIL_REFIRE)
    (e,) = screener.overwrite_lens(
        [pos("X", qty=100)],
        [ctx("X", iv_regime="normal", return_20d=-0.167, daily_closes=rows,
             bars=len(rows) + 1)])["candidates"]
    assert all(e["regate_path"][k] is None for k in _RG_SERIES_KEYS)


def test_regate_path_output_carries_no_entry_or_order_language():
    """Readout only — the recovery-watch / account-approval banned-words pattern."""
    out, _ = _regate_lens()
    text = json.dumps(out, default=str)
    for banned in (r"\bbuy now\b", r"\bsell now\b", r"\benter\b", r"\bgreen ?light\b",
                   r"\bgo\b", r"\bplace\b", r"\broute\b", r"\bexecute the\b"):
        assert not _re.search(banned, text, _re.IGNORECASE), \
            f"banned entry/order language {banned!r} in the re-gate readout"
    basis = screener._REGATE_BASIS
    for must in ("flat-price assumption", "not a forecast", "trading sessions",
                 "not calendar dates", "clearance by aging is not recovery", "FW-7.13",
                 "re-gate on merits"):
        assert must in basis


def test_run_scan_stamp_carries_the_regate_path(tmp_path):
    import datastore
    datastore.save_position(pos("AAA", qty=100), str(tmp_path))
    closes = [110.0] * 30 + _TAIL_REFIRE
    out = run_scan(["AAA"], store_dir=str(tmp_path),
                   context_fn=lambda s: ctx(s, iv_regime="normal", return_20d=-0.167,
                                            daily_closes=_rows(closes)),
                   memory_dir=str(tmp_path / "mem"), today="2026-07-30",
                   news_fn=lambda *a, **k: [])
    (e,) = out["overwrite_lens"]["candidates"]
    assert e["regate_path"]["refire_sessions"] == [10]
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    (s,) = stamp["overwrite_lens"]["candidates"]
    assert s["regate_path"] == e["regate_path"]


# --- no price_regime -> no gate reading -----
#
# A context with fewer than 200 bars has no price_regime (classify_price_regime
# refuses to label it). filter.evaluate_candidate raises on that candidate, so
# the gate has NO reading — but the lens fell through to `standard` ("sideways —
# best overwrite environment"), a label nothing computed. The lens now says so.

def test_gate_refuses_a_candidate_with_no_price_regime():
    with pytest.raises(ValueError):
        _gate_posture(None, "normal", 0.02)


def test_overwrite_lens_with_no_price_regime_reads_no_gate_reading_not_standard():
    for iv in ("low", "normal", "high"):
        for r20 in (0.02, _SLOW_20D, None):          # every case that used to read `standard`
            e = _lens_entry(regime=None, iv_regime=iv, return_20d=r20)
            assert e["posture"] == "no_gate_reading", (iv, r20, e["posture"])
            assert e["posture_reason"] == screener._POSTURE_REASON["no_gate_reading"]
            assert e["price_regime"] is None
            assert "regate_path" not in e      # readout rides blocked / defensive_partial only


def test_crash_flagged_name_with_no_price_regime_keeps_its_old_reading():
    """The speed check is regime-independent; the approved change covered `standard` only."""
    e = _lens_entry(regime=None, iv_regime="normal", return_20d=_CRASH_20D)
    assert e["posture"] == "blocked"
    assert e["posture_reason"] == screener._POSTURE_REASON["blocked_crash"]
    assert "regate_path" in e
    e = _lens_entry(regime=None, iv_regime="high", return_20d=_CRASH_20D)
    assert e["posture"] == "defensive_partial"
    assert e["posture_reason"] == screener._POSTURE_REASON["defensive_partial"]
    assert "regate_path" in e


def test_no_gate_reading_reason_names_the_cause_and_is_not_an_entry_prompt():
    why = screener._POSTURE_REASON["no_gate_reading"].lower()
    assert "200" in why and "price_regime" in why
    assert "filter.evaluate_candidate" in why
    assert "by hand" in why
    for banned in ("best overwrite environment", "standard overwrite", "write now",
                   "sell the", "enter", "buy"):
        assert banned not in why


def test_no_gate_reading_is_not_counted_as_actionable_in_breadth():
    lens = screener.overwrite_lens(
        [pos("NEWCO", qty=100), pos("SIDE", qty=100), pos("DOWN", qty=100)],
        [ctx("NEWCO", regime=None, iv_regime="normal", return_20d=0.02),
         ctx("SIDE", regime="sideways", iv_regime="normal", return_20d=0.02),
         ctx("DOWN", regime="downtrend", iv_regime="normal", return_20d=_SLOW_20D)])
    b = lens["breadth"]
    assert b["writable_names"] == 3
    assert b["blocked"] == 1
    assert b["no_gate_reading"] == 1
    assert b["actionable"] == 1                 # SIDE only — NEWCO has no reading


def test_valid_label_postures_are_untouched_by_the_no_gate_reading_branch():
    assert _lens_entry(regime="sideways", iv_regime="normal", return_20d=0.02)["posture"] == "standard"
    assert _lens_entry(regime="uptrend", iv_regime="normal", return_20d=0.02)["posture"] == "standard"
    assert _lens_entry(regime="strong_uptrend", iv_regime="normal", return_20d=0.02)["posture"] == "shield_only"
    zero = screener.overwrite_lens([pos("SIDE", qty=100)],
                                   [ctx("SIDE", regime="sideways", iv_regime="normal", return_20d=0.02)])
    assert zero["breadth"]["no_gate_reading"] == 0


def test_overwrite_notes_name_the_no_gate_reading_posture():
    assert "no_gate_reading" in screener._OVERWRITE_NOTES


def test_iv_history_row_records_which_atm_iv_sampling_produced_it(tmp_path):
    # Phase 1 (audit 2026-11-24): the ATM-IV sampling changed (25-50d page ->
    # nearest-30d expiry), so each row stamps the basis + the sampled contract;
    # a row with no stamp is the old sampling. Contexts that carry no stamp
    # (older fixtures) write the row unchanged.
    stamped = ctx("AAA", atm_iv_basis="nearest_30d_expiry_v2",
                  atm_iv_expiry="2026-10-02", atm_iv_strike=100.0)
    run_scan(["AAA", "BBB"], store_dir=str(tmp_path),
             context_fn=lambda s: stamped if s == "AAA" else ctx(s),
             today="2026-09-04", memory_dir=str(tmp_path / "mem"))
    rows = {r["symbol"]: r for r in _iv_rows(tmp_path)}
    assert rows["AAA"]["atm_iv_basis"] == "nearest_30d_expiry_v2"
    assert rows["AAA"]["atm_iv_expiry"] == "2026-10-02"
    assert rows["AAA"]["atm_iv_strike"] == 100.0
    assert "atm_iv_basis" not in rows["BBB"]


# --- stale confirmed print (phase 1, audit 2026-11-24; owner decision) --------
# A confirmed date in the past cleared FW-1.2 with NO age bound, so a calendar
# line nobody refreshed kept reading "no event" while the NEXT print (about a
# quarter later) walked into the window unseen. More than 60 days past, the
# line says nothing about the next print: None, never a clearance.

def test_confirmed_print_more_than_60_days_past_no_longer_clears(tmp_path):
    # today 2026-08-02; 2026-06-02 is 61 days ago
    out = _scan_with_calendar(tmp_path, "QCOM: 2026-06-02, confirmed, MC",
                              symbols=("QCOM",))
    (e,) = out["ranked"]
    assert e["days_to_event"] == -61
    assert e["event_within_15d"] is None           # unknown, not clear
    (flag,) = [f for f in e["flags"] if "2026-06-02" in f]
    assert "61d ago" in flag and "next print" in flag and "UNCONFIRMED" in flag
    assert "post-print re-gate" not in flag
    assert e["event_date"] == "2026-06-02" and e["event_status"] == "confirmed"


def test_confirmed_print_exactly_60_days_past_keeps_the_post_print_reading(tmp_path):
    out = _scan_with_calendar(tmp_path, "QCOM: 2026-06-03, confirmed, MC",
                              symbols=("QCOM",))
    (e,) = out["ranked"]
    assert e["days_to_event"] == -60
    assert e["event_within_15d"] is False
    (flag,) = [f for f in e["flags"] if "printed" in f]
    assert "60d ago" in flag and "post-print re-gate" in flag


def test_stale_print_bound_is_the_named_constant():
    assert screener._STALE_PRINT_DAYS == 60
    entry = {"symbol": "QCOM", "flags": []}
    screener.attach_event_windows(
        [entry], {"QCOM": {"date": "2026-01-01", "status": "confirmed"}}, "2026-08-02")
    assert entry["event_within_15d"] is None
