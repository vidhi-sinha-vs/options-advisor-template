"""Screener persistence + quality gate (audit 2026-07-29, F-A17 / E3).

Measured defects:
  * `last_scan.json` stamped only {as_of, universe, ranked-symbols} — 739 B — so
    exclusion REASONS, the `leap_lens` and `csp_lens` output, and every
    `event window: UNCONFIRMED` flag existed only in that session's transcript.
    21 of 40 names were dropped one day with no recorded reason.
  * `if contexts:` meant ONE success out of 40 stamped the day as scanned, and
    `scan_is_stale` checks only a date — so a scan where 39 fetches failed
    suppressed the re-run, with failures indistinguishable from hard-filter drops.
  * `parse_universe` upper-cased any token with zero validation, so a prose
    sentence in the fact body became fabricated tickers that each "failed to
    fetch" — indistinguishable from a feed outage.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

import screener


def _ctx(symbol, **over):
    c = {"symbol": symbol, "price_regime": "sideways", "iv_regime": "normal",
         "chain_liquid": True, "atm_iv": 0.5, "realized_vol": 0.3,
         "realized_vol_12m": 0.3, "return_20d": 0.01, "spot": 100.0}
    c.update(over)
    return c


def _run(tmp_path, symbols, ctx_fn, **kw):
    return screener.run_scan(symbols, store_dir=str(tmp_path),
                             memory_dir=str(tmp_path), context_fn=ctx_fn,
                             today="2026-07-29", **kw)


# --- the stamp keeps what the scan actually produced -------------------------

def test_stamp_records_exclusions_with_reasons(tmp_path):
    def ctx(s):
        if s == "BAD":
            raise RuntimeError("feed 503")
        return _ctx(s)
    _run(tmp_path, ["AAPL", "BAD"], ctx)
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    reasons = {e["symbol"]: e["reason"] for e in stamp["excluded"]}
    assert "BAD" in reasons and "feed 503" in reasons["BAD"]


def test_stamp_records_all_three_lenses(tmp_path):
    _run(tmp_path, ["AAPL", "MSFT"], _ctx)
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    for key in ("ranked", "leap_lens", "csp_lens"):
        assert key in stamp, f"{key} missing from the persisted scan"


def test_stamp_records_overwrite_recovery_and_full_entries(tmp_path):
    """QF-2026-08-05: overwrite_lens/recovery_watch/full ranked entries persist
    — found missing when a subagent tried to re-read the day's stamp."""
    r = _run(tmp_path, ["AAPL", "MSFT"], _ctx)
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    for key in ("ranked_entries", "overwrite_lens", "recovery_watch"):
        assert key in stamp, f"{key} missing from the persisted scan"
    assert stamp["ranked_entries"] == r["ranked"]  # full dicts, not bare symbols


def test_stamp_records_event_window_unconfirmed(tmp_path):
    """The flag must live in the DATA, not only in the session's narration."""
    _run(tmp_path, ["AAPL"], _ctx)
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    assert stamp["event_window"] == "UNCONFIRMED"


def test_stamp_records_fetch_counts(tmp_path):
    """Counts must be persisted so a later reader can judge scan quality."""
    def ctx(s):
        if s == "D":
            raise RuntimeError("nope")
        return _ctx(s)
    r = _run(tmp_path, ["AAPL", "B", "C", "D"], ctx)
    assert r["degraded"] is False           # 3 of 4 clears the ratio
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    assert stamp["fetched"] == 3
    assert stamp["requested"] == 4


# --- a mostly-failed scan is not a scan -------------------------------------

def test_mostly_failed_scan_does_not_stamp_the_day_fresh(tmp_path):
    def ctx(s):
        if s == "AAPL":
            return _ctx(s)
        raise RuntimeError("feed down")
    r = _run(tmp_path, ["AAPL"] + [f"S{i}" for i in range(9)], ctx)
    assert r["degraded"] is True
    assert screener.scan_is_stale(str(tmp_path), today="2026-07-29") is True, \
        "1 of 10 fetches must not suppress the re-run"


def test_healthy_scan_stamps_the_day(tmp_path):
    r = _run(tmp_path, [f"S{i}" for i in range(10)], _ctx)
    assert r["degraded"] is False
    assert screener.scan_is_stale(str(tmp_path), today="2026-07-29") is False


def test_wholly_failed_scan_still_leaves_staleness_true(tmp_path):
    def ctx(s):
        raise RuntimeError("all down")
    _run(tmp_path, ["A", "B"], ctx)
    assert screener.scan_is_stale(str(tmp_path), today="2026-07-29") is True


# --- universe parsing validates -------------------------------------------

def test_parse_universe_accepts_normal_lists():
    assert screener.parse_universe("aapl, msft nvda") == ["AAPL", "MSFT", "NVDA"]


def test_parse_universe_rejects_a_prose_body():
    """The failure mode: prose becomes fabricated tickers."""
    with pytest.raises(ValueError, match="universe"):
        screener.parse_universe(
            "These are the names she watches, updated after the July review.")


def test_parse_universe_reports_the_offending_tokens():
    with pytest.raises(ValueError) as e:
        screener.parse_universe("AAPL, MSFT, and ALSOAVERYLONGWORD NVDA")
    assert "alsoaverylongword" in str(e.value).lower()


def test_parse_universe_returns_empty_for_empty_body():
    """Emptiness is the caller's call — parse_csp_lens_params reuses this."""
    assert screener.parse_universe("") == []


def test_parse_universe_allows_dotted_and_hyphenated_tickers():
    assert screener.parse_universe("BRK.B, RDS-A") == ["BRK.B", "RDS-A"]





# --- the fixture itself (phase 1, item 10) -----------------------------------

def test_integrity_fixture_survives_the_hard_screen(tmp_path):
    """`_ctx` used the keys `iv30` / `hv30`, which `screen()` never reads — so
    every context here was EXCLUDED for missing IV/RV and the stamp tests above
    compared an empty ranking with an empty ranking."""
    assert [e["symbol"] for e in screener.screen([_ctx("AAPL")])["ranked"]] == ["AAPL"]
    r = _run(tmp_path, ["AAPL", "MSFT"], _ctx)
    stamp = json.loads((tmp_path / "scan" / "last_scan.json").read_text())
    assert sorted(e["symbol"] for e in stamp["ranked_entries"]) == ["AAPL", "MSFT"]
    assert r["excluded"] == []
