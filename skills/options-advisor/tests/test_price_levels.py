"""B-025 (FW-7.15): written price levels must be machine-swept.

Two misses in ONE failure family within 72h forced this build:

* a short call — the 1.5x loss trigger fired intraday, was recorded in
  a re-mark note, and was never raised by any routine readout (QF-016 closed that
  one rule with the loss-trigger sweep).
* a core long — a WRITTEN invalidation (a daily close below a level) fired on
  FIVE closes and went unnoticed for days after the last — zero cost
  only because the name whipsawed back up. The level lived in a prose fact
  nothing machine-reads.

These tests pin the two hard requirements: (1) EVERY daily close since the
level's `set` date is evaluated — a latest-close-only check would read FN at
565 as NOT FIRED and reproduce the exact miss; (2) a fired level is a
REASSESSMENT PROMPT, never an auto-action (advice-only guardrail).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

from screener import parse_price_levels, price_level_sweep, run_scan
from usermemory import write_fact


# --- fixtures ----------------------------------------------------------------

_FN_LINE = "FN: level=457; dir=below; kind=close; set=2026-07-15; note=core-LEAP written invalidation"

# The regression tape: closes before the set date, the 7/28-8/3 dip (5 closes
# under 457, low 414.50), then the whipsaw recovery far above the level.
_FN_CLOSES = [
    ("2026-07-10", 500.0),   # before set — must never count
    ("2026-07-20", 480.0),   # since set, above the level — no fire
    ("2026-07-28", 440.0),   # fire 1
    ("2026-07-29", 430.0),   # fire 2
    ("2026-07-30", 420.0),   # fire 3
    ("2026-07-31", 414.5),   # fire 4 (the low)
    ("2026-08-03", 450.0),   # fire 5
    ("2026-08-06", 560.0),   # whipsaw back up
    ("2026-08-07", 565.0),   # last close, well ABOVE the level
]


def _sweep(body=_FN_LINE, closes=None):
    levels = parse_price_levels(body)
    return price_level_sweep(levels, closes if closes is not None
                             else {"FN": list(_FN_CLOSES)})


# --- (a) the FN regression ---------------------------------------------------

def test_fn_regression_fires_with_first_date_and_count():
    out = _sweep()
    assert len(out["fired"]) == 1
    e = out["fired"][0]
    assert e["symbol"] == "FN"
    assert e["level"] == 457.0
    assert e["dir"] == "below"
    assert e["first_fired"] == "2026-07-28"
    assert e["fired_count"] == 5
    assert e["last_close"] == 565.0
    assert "invalidation" in e["note"]


# --- (b) the latest-close-only trap, explicitly --------------------------------

def test_recovered_price_still_reads_fired_never_not_fired():
    """FN's last close (565) is ABOVE the 457 level. A latest-close-only
    check reports NOT FIRED and reproduces the original miss verbatim."""
    out = _sweep()
    assert out["fired"], ("level must read FIRED from the closes since `set` "
                          "even though the LAST close is back above it")
    assert out["fired"][0]["last_close"] > out["fired"][0]["level"]
    assert out["watch"] == []


def test_fired_message_is_a_reassessment_prompt_never_an_action():
    e = _sweep()["fired"][0]
    text = e["message"]
    assert "REASSESSMENT PROMPT" in text
    assert "never an auto-action" in text.lower() or "advice only" in text.lower()
    import re as _re
    for banned in (r"\bsell now\b", r"\bbuy now\b", r"\benter\b", r"\bexit now\b",
                   r"\bgreen ?light\b", r"\bgo\b", r"\bclose the position\b"):
        assert not _re.search(banned, text, _re.IGNORECASE), \
            f"banned action language {banned!r} in fired-level message"


# --- (c) not-fired watch entry with distance ---------------------------------

def test_unfired_level_lands_in_watch_with_distance():
    closes = {"XOM": [("2026-07-28", 380.0), ("2026-08-06", 372.0)]}
    out = _sweep("XOM: level=363; dir=below; kind=close; set=2026-07-27; "
                 "note=XOM LEAP invalidation", closes)
    assert out["fired"] == []
    assert len(out["watch"]) == 1
    w = out["watch"][0]
    assert w["symbol"] == "XOM"
    assert w["last_close"] == 372.0
    # 372 vs 363: last close sits ~2.48% above the level
    assert w["distance_pct"] == pytest.approx((372.0 / 363.0 - 1.0) * 100, abs=0.01)


# --- (d) dir=above fires on a close above ------------------------------------

def test_dir_above_fires_on_a_close_above_the_level():
    closes = {"NET": [("2026-08-01", 248.0), ("2026-08-05", 252.5),
                      ("2026-08-06", 249.0)]}
    out = _sweep("NET: level=250; dir=above; kind=close; set=2026-07-30; "
                 "note=roll re-decision line", closes)
    assert len(out["fired"]) == 1
    e = out["fired"][0]
    assert e["first_fired"] == "2026-08-05"
    assert e["fired_count"] == 1
    assert e["last_close"] == 249.0


# --- (e) closes before the set date never fire -------------------------------

def test_closes_before_the_set_date_never_fire():
    closes = {"FN": [("2026-07-10", 400.0), ("2026-07-12", 390.0)]}  # both < 457
    out = _sweep("FN: level=457; dir=below; kind=close; set=2026-07-15", closes)
    assert out["fired"] == [], "a close BEFORE the level existed must not fire it"
    assert len(out["watch"]) == 1


# --- (f) kind=manual is listed verbatim, never evaluated ---------------------

def test_manual_level_is_listed_verbatim_never_evaluated():
    closes = {"NVDA": [("2026-08-06", 1000.0)]}
    out = _sweep("NVDA: level=delta 0.25/0.30; dir=above; kind=manual; "
                 "note=trim band", closes)
    assert out["fired"] == [] and out["watch"] == []
    assert len(out["manual"]) == 1
    m = out["manual"][0]
    assert m["symbol"] == "NVDA"
    assert m["level"] == "delta 0.25/0.30"     # verbatim, no numeric coercion
    assert m["reminder"] == "unswept — check by hand"


# --- (g) malformed body raises naming the line -------------------------------

@pytest.mark.parametrize("body", [
    "FN: level=abc; dir=below; kind=close; set=2026-07-15",   # non-numeric level
    "FN: level=457; dir=sideways; kind=close; set=2026-07-15",  # bad dir
    "FN: level=457; dir=below; kind=close; set=soon",         # bad date
    "FN: level=457; dir=below; kind=close",                   # missing set
    "FN: dir=below; kind=close; set=2026-07-15",              # missing level
    "FN: level=457; dir=below; kind=maybe; set=2026-07-15",   # bad kind
    "FN: level=457; dir=below; kind=close; set=2026-07-15; nonsense=1",  # unknown key
    "watch FN under 457 please",                              # prose line
])
def test_malformed_body_raises_naming_the_symbol_or_line(body):
    with pytest.raises(ValueError) as exc:
        parse_price_levels(body)
    assert "FN" in str(exc.value) or "line 1" in str(exc.value)


def test_error_names_the_offending_line_number():
    body = (_FN_LINE + "\n" + "XOM: level=oops; dir=below; kind=close; set=2026-07-27")
    with pytest.raises(ValueError) as exc:
        parse_price_levels(body)
    assert "XOM" in str(exc.value)


# --- (h) missing closes -> unevaluable with reason, never silent -------------

def test_missing_symbol_closes_is_unevaluable_never_silent():
    out = _sweep(closes={})
    assert out["fired"] == [] and out["watch"] == []
    assert len(out["unevaluable"]) == 1
    u = out["unevaluable"][0]
    assert u["symbol"] == "FN"
    assert "no daily closes" in u["reason"]


# --- (i) parse: multiple levels per symbol -----------------------------------

def test_multiple_levels_per_symbol_all_parse_and_sweep():
    body = ("FN: level=457; dir=below; kind=close; set=2026-07-15; note=invalidation\n"
            "# a comment line is skipped\n"
            "FN: level=600; dir=above; kind=close; set=2026-07-15; note=trim review\n")
    levels = parse_price_levels(body)
    assert len(levels) == 2
    out = price_level_sweep(levels, {"FN": list(_FN_CLOSES)})
    assert len(out["fired"]) == 1          # the 457 invalidation
    assert len(out["watch"]) == 1          # 600 never touched (high close 565)
    assert out["watch"][0]["level"] == 600.0


# --- run_scan wiring + stamp (the QF-015/loss_triggers additive-key pattern) --

def _ctx(symbol, closes=None, **over):
    c = {"symbol": symbol, "price_regime": "sideways", "iv_regime": "normal",
         "chain_liquid": True, "iv30": 0.5, "hv30": 0.3, "return_20d": 0.01,
         "spot": 100.0,
         "daily_closes": [{"date": d, "close": px} for d, px in (closes or [])]}
    c.update(over)
    return c


def test_run_scan_price_levels_block_and_stamp(tmp_path):
    write_fact(str(tmp_path / "mem"), "price-levels", "written price levels",
               _FN_LINE + "\nMSFT: level=999; dir=below; kind=close; set=2026-07-01")
    r = run_scan(["FN", "MSFT"], store_dir=str(tmp_path / "store"),
                 memory_dir=str(tmp_path / "mem"),
                 context_fn=lambda s: _ctx(s, closes=_FN_CLOSES if s == "FN" else None),
                 today="2026-08-07")
    block = r["price_levels"]
    assert block["available"] is True
    assert [e["symbol"] for e in block["fired"]] == ["FN"]
    # MSFT context fetched but carries no dated bars -> unevaluable with reason
    assert [u["symbol"] for u in block["unevaluable"]] == ["MSFT"]
    stamp = json.loads((tmp_path / "store" / "scan" / "last_scan.json").read_text())
    assert "price_levels" in stamp, "additive stamp key missing (QF-015 precedent)"
    assert stamp["price_levels"]["available"] is True


def test_run_scan_price_levels_missing_fact_reports_and_scan_survives(tmp_path):
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 memory_dir=str(tmp_path / "mem"),
                 context_fn=lambda s: _ctx(s), today="2026-08-07")
    block = r["price_levels"]
    assert block["available"] is False
    assert "price-levels" in block["reason"]
    assert "ranked" in r                     # the scan still ran


def test_run_scan_price_levels_malformed_fact_reports_and_scan_survives(tmp_path):
    # Direct write bypassing write_fact's parser gate (F-B5): the scan-time
    # degradation path stays as defense in depth for bodies arriving outside
    # the gate (hand edits, older clones).
    mem = Path(str(tmp_path / "mem"))
    mem.mkdir(parents=True, exist_ok=True)
    (mem / "price-levels.md").write_text(
        "---\nname: price-levels\ndescription: written price levels\n"
        "type: parameter\nsource: stated\ncreated: 2026-08-01\n"
        "updated: 2026-08-01\n---\n\n"
        "FN: level=oops; dir=below; kind=close; set=2026-07-15\n")
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 memory_dir=str(tmp_path / "mem"),
                 context_fn=lambda s: _ctx(s), today="2026-08-07")
    block = r["price_levels"]
    assert block["available"] is False
    assert "price-levels" in block["reason"] and "FN" in block["reason"]
    assert "ranked" in r


def test_run_scan_symbol_not_in_universe_is_unevaluable_with_reason(tmp_path):
    write_fact(str(tmp_path / "mem"), "price-levels", "written price levels",
               "SPCX: level=50; dir=below; kind=close; set=2026-07-01")
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 memory_dir=str(tmp_path / "mem"),
                 context_fn=lambda s: _ctx(s), today="2026-08-07")
    block = r["price_levels"]
    assert block["available"] is True
    assert [u["symbol"] for u in block["unevaluable"]] == ["SPCX"]
    assert "no daily closes" in block["unevaluable"][0]["reason"]


# --- QF-027: held-LEAP invalidation-coverage gap check ------------------------

def test_leap_invalidation_gaps_reports_only_uncovered_open_leaps():
    from screener import leap_invalidation_gaps
    lines = [{"symbol": "XOM", "level": 392.52}]
    positions = [
        {"symbol": "ORCL", "instrument": "option", "quantity": 1, "broker": "rh",
         "option": {"side": "long", "strike": 260.0, "expiration": "2028-01-21"}},
        {"symbol": "XOM", "instrument": "option", "quantity": 1, "broker": "rh",
         "option": {"side": "long", "strike": 330.0, "expiration": "2028-12-15"}},
        # short options never count, whatever the tenor
        {"symbol": "COHR", "instrument": "option", "quantity": 1, "broker": "rh",
         "option": {"side": "short", "strike": 270.0, "expiration": "2028-09-18"}},
        # near-dated long is not a LEAP
        {"symbol": "NET", "instrument": "option", "quantity": 1, "broker": "ts",
         "option": {"side": "long", "strike": 250.0, "expiration": "2026-10-16"}},
        # closed LEAP never counts
        {"symbol": "TXN", "instrument": "option", "quantity": 0, "broker": "rh",
         "option": {"side": "long", "strike": 750.0, "expiration": "2028-06-16"}},
        # unreadable expiry: skipped, never guessed
        {"symbol": "ZZZ", "instrument": "option", "quantity": 1, "broker": "rh",
         "option": {"side": "long", "strike": 1.0, "expiration": "not-a-date"}},
    ]
    gaps = leap_invalidation_gaps(positions, lines, "2026-08-26")
    assert [g["symbol"] for g in gaps] == ["ORCL"]
    # a gap is an ASK-line for her ratification, never a machine-set level
    assert "ratification" in gaps[0]["reason"]
    assert "never auto-set" in gaps[0]["reason"]


def test_leap_invalidation_gaps_any_line_kind_counts_as_covered():
    from screener import leap_invalidation_gaps
    # a manual (unswept) line still counts: the check is presence, not quality
    lines = [{"symbol": "ORCL", "level": "manual watch", "reminder": "unswept"}]
    positions = [
        {"symbol": "ORCL", "instrument": "option", "quantity": 1, "broker": "rh",
         "option": {"side": "long", "strike": 260.0, "expiration": "2028-01-21"}},
    ]
    assert leap_invalidation_gaps(positions, lines, "2026-08-26") == []


def test_leap_invalidation_gaps_reads_a_legacy_long_leap_by_sign():
    # Phase 1 (item 9): a legacy record has no `option.side`; the raw read
    # skipped it, so a held LEAP with no written line reported no gap.
    from screener import leap_invalidation_gaps
    positions = [
        {"symbol": "ORCL", "instrument": "option", "quantity": 1, "broker": "rh",
         "option": {"type": "call", "strike": 260.0, "expiration": "2028-01-21"}},
        # legacy SHORT (negative quantity, no side): never a held LEAP
        {"symbol": "COHR", "instrument": "option", "quantity": -1, "broker": "rh",
         "option": {"type": "call", "strike": 270.0, "expiration": "2028-09-18"}},
    ]
    gaps = leap_invalidation_gaps(positions, [], "2026-08-26")
    assert [g["symbol"] for g in gaps] == ["ORCL"]
