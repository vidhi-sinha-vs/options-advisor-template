"""G-042 (FW-5.5): the held-long momentum sweep runs BY CODE.

`marketdata.held_long_momentum` existed since July, but nothing in `run_scan`
called it — the daily sweep was hand-assembled, and one readout
said "zero flags" while a held name sat 9.5% under its 20-day SMA with
prompt=True. Same duty-without-sweep family QF-027 closed for LEAP
invalidation lines. These tests pin:

* the held-long join reuses `_held_capacity` (B-018) — shares > 0 OR long
  calls > 0 counts; short-only and zero-quantity records never do;
* `checked` names EVERY held long the sweep looked at, so "zero flags" is
  falsifiable, and a held long with no context (or too few closes) lands in
  `unavailable` WITH a reason — reported, never dropped;
* the volume half runs only when every row carries a volume AND >= 51 rows
  exist, otherwise `volume_leg` says why (SKILL.md: "say so");
* `uncovered_with_prompt` — prompt live AND no written short call — is the
  readout's lead line (SCREENER.md), never a gate, size, or rank input.
"""
import json
from datetime import date, timedelta

import pytest

import screener
from datastore import save_position
from screener import held_long_momentum_sweep, run_scan


# --- fixtures ----------------------------------------------------------------

def pos(symbol, instrument="equity", qty=100, **over):
    r = {"symbol": symbol, "instrument": instrument, "quantity": qty,
         "broker": "fidelity", "as_of": "2026-09-17"}
    r.update(over)
    return r


def shortcall(symbol, n=1, strike=210.0, exp="2026-10-16"):
    return pos(symbol, "option", n,
               option={"side": "short", "type": "call", "strike": strike, "expiration": exp})


def longcall(symbol, n=1, strike=150.0, exp="2028-01-21"):
    return pos(symbol, "option", n,
               option={"side": "long", "type": "call", "strike": strike, "expiration": exp})


def rows(closes, volumes=None, end="2026-09-17"):
    """daily_closes rows in the build_market_context shape (dated, oldest first)."""
    end = date.fromisoformat(end)
    n = len(closes)
    out = []
    for i, c in enumerate(closes):
        row = {"date": (end - timedelta(days=n - 1 - i)).isoformat(), "close": c}
        if volumes is not None:
            row["volume"] = volumes[i]
        out.append(row)
    return out


def ctx(symbol, closes, volumes=None, **over):
    base = {
        "symbol": symbol,
        "as_of": "2026-09-17",
        "spot": closes[-1] if closes else None,
        "price_regime": "sideways",
        "iv_regime": "high",
        "chain_liquid": True,
        "atm_iv": 0.40,
        "realized_vol": 0.30,
        "realized_vol_12m": 0.30,
        "return_20d": -0.05,
        "source": "polygon",
        "daily_closes": rows(closes, volumes),
    }
    base.update(over)
    return base


# 60 sessions sliding lower: every prefix >= 21 bars closes under its SMA20.
FALLING = [200.0 - i for i in range(60)]
# Flat tape: never under the SMA20.
FLAT = [100.0] * 60
VOLS = [1_000_000] * 60


# --- (a) uncovered held long under the SMA20 ---------------------------------

def test_uncovered_held_long_below_sma20_prompts_and_leads():
    out = held_long_momentum_sweep([pos("AAA", qty=100)],
                                   [ctx("AAA", FALLING, VOLS)], today="2026-09-17")
    assert out["available"] is True
    (e,) = out["entries"]
    assert e["symbol"] == "AAA"
    assert e["prompt"] is True
    assert e["below_20d_sma"] is True
    assert e["severity"] in ("basic", "elevated")
    assert e["volume_leg"] == "ok"
    assert e["distribution_day"] is not None          # the volume half RAN
    assert e["covered_contracts"] == 0
    assert e["writable_contracts"] == 1
    assert e["uncovered"] is True
    assert e["uncovered_with_prompt"] is True
    assert e["days_live"] >= 1
    assert e["prompt_since"] is not None
    assert "house heuristic" in e["note"]
    assert out["prompted"] == ["AAA"]
    assert out["uncovered_with_prompt"] == ["AAA"]
    assert out["checked"] == ["AAA"]
    assert out["unavailable"] == []


def test_days_live_counts_consecutive_prompting_sessions():
    # 40 flat sessions, 5 rising (above the SMA20), then 15 sliding lower: the
    # slide crosses the SMA20 at some session and stays under it — days_live
    # must equal the number of consecutive prompting sessions ending today
    # (strictly fewer than the 20 non-flat sessions), and prompt_since its date.
    closes = (FLAT[:40] + [100.0 + i for i in range(1, 6)]
              + [105.0 - 3 * i for i in range(1, 16)])
    (e,) = held_long_momentum_sweep([pos("AAA")], [ctx("AAA", closes, VOLS)])["entries"]
    from marketdata import held_long_momentum
    expected = 0
    for k in range(len(closes)):
        prefix = closes[:len(closes) - k]
        r = held_long_momentum(prefix, None)
        if not (r and r["prompt"]):
            break
        expected += 1
    assert 1 <= expected < 20
    assert e["days_live"] == expected
    assert e["prompt_since"] == rows(closes)[len(closes) - expected]["date"]


def test_not_prompting_reads_days_live_zero():
    (e,) = held_long_momentum_sweep([pos("AAA")], [ctx("AAA", FLAT, VOLS)])["entries"]
    assert e["prompt"] is False
    assert e["days_live"] == 0
    assert e["prompt_since"] is None
    assert e["uncovered"] is True
    assert e["uncovered_with_prompt"] is False
    out = held_long_momentum_sweep([pos("AAA")], [ctx("AAA", FLAT, VOLS)])
    assert out["prompted"] == [] and out["uncovered_with_prompt"] == []
    assert out["checked"] == ["AAA"]


# --- (b) the same name with a written short call -----------------------------

def test_covered_name_prompts_but_is_not_uncovered_with_prompt():
    out = held_long_momentum_sweep([pos("AAA", qty=200), shortcall("AAA", 1)],
                                   [ctx("AAA", FALLING, VOLS)])
    (e,) = out["entries"]
    assert e["prompt"] is True
    assert e["covered_contracts"] == 1
    assert e["writable_contracts"] == 1
    assert e["uncovered"] is False
    assert e["uncovered_with_prompt"] is False
    assert out["prompted"] == ["AAA"]
    assert out["uncovered_with_prompt"] == []


# --- (c) held long with no context: reported, never dropped ------------------

def test_held_long_with_no_context_is_checked_and_unavailable():
    out = held_long_momentum_sweep([pos("AAA"), longcall("LPC")],
                                   [ctx("AAA", FALLING, VOLS)])
    assert out["checked"] == ["AAA", "LPC"]
    assert [e["symbol"] for e in out["entries"]] == ["AAA"]
    (u,) = out["unavailable"]
    assert u["symbol"] == "LPC"
    assert "no market context" in u["reason"].lower()


# --- (d) the volume half: absent volumes or < 51 rows ------------------------

def test_rows_without_volume_leave_the_volume_half_unrun():
    (e,) = held_long_momentum_sweep([pos("AAA")], [ctx("AAA", FALLING)])["entries"]
    assert e["prompt"] is True                     # the SMA half still runs
    assert e["distribution_day"] is None
    assert e["volume_leg"].startswith("unavailable")
    assert e["severity"] == "basic"


def test_partial_volume_coverage_leaves_the_volume_half_unrun():
    vols = list(VOLS)
    vols[7] = None
    (e,) = held_long_momentum_sweep([pos("AAA")], [ctx("AAA", FALLING, vols)])["entries"]
    assert e["distribution_day"] is None
    assert e["volume_leg"].startswith("unavailable")


def test_fewer_than_51_rows_leaves_the_volume_half_unrun():
    (e,) = held_long_momentum_sweep([pos("AAA")], [ctx("AAA", FALLING[:30], VOLS[:30])])["entries"]
    assert e["prompt"] is True
    assert e["distribution_day"] is None
    assert e["volume_leg"].startswith("unavailable")
    assert "51" in e["volume_leg"]


# --- (e) short-only and zero-quantity records are not held long delta --------

def test_short_only_and_zero_quantity_records_are_ignored():
    out = held_long_momentum_sweep(
        [shortcall("SHT", 2), pos("ZED", qty=0), longcall("ZLC", n=0), pos("AAA")],
        [ctx(s, FALLING, VOLS) for s in ("SHT", "ZED", "ZLC", "AAA")])
    assert out["checked"] == ["AAA"]
    assert [e["symbol"] for e in out["entries"]] == ["AAA"]
    assert out["unavailable"] == []


def test_long_call_only_is_held_long_delta():
    out = held_long_momentum_sweep([longcall("LPC", n=2)], [ctx("LPC", FALLING, VOLS)])
    (e,) = out["entries"]
    assert e["writable_contracts"] == 2
    assert e["uncovered_with_prompt"] is True


# --- (g) a context with too few closes -----------------------------------------

def test_fewer_than_21_closes_is_unavailable_with_reason():
    out = held_long_momentum_sweep([pos("AAA")], [ctx("AAA", FALLING[:20], VOLS[:20])])
    assert out["entries"] == []
    assert out["checked"] == ["AAA"]
    (u,) = out["unavailable"]
    assert u["symbol"] == "AAA"
    assert "21" in u["reason"]


def test_context_without_daily_closes_is_unavailable_with_reason():
    c = ctx("AAA", FALLING, VOLS)
    del c["daily_closes"]
    out = held_long_momentum_sweep([pos("AAA")], [c])
    assert out["entries"] == []
    (u,) = out["unavailable"]
    assert u["symbol"] == "AAA"
    assert "daily_closes" in u["reason"]


# --- per-name isolation ------------------------------------------------------

def test_one_malformed_context_never_kills_the_block():
    bad = ctx("BAD", FALLING, VOLS)
    bad["daily_closes"][-1]["close"] = "not-a-number"
    out = held_long_momentum_sweep([pos("BAD"), pos("AAA")], [bad, ctx("AAA", FALLING, VOLS)])
    assert [e["symbol"] for e in out["entries"]] == ["AAA"]
    (u,) = out["unavailable"]
    assert u["symbol"] == "BAD"
    assert out["checked"] == ["AAA", "BAD"]


def test_block_note_labels_it_readout_only():
    out = held_long_momentum_sweep([], [])
    assert out["available"] is True
    assert out["entries"] == [] and out["checked"] == []
    note = out["note"].lower()
    assert "house heuristic" in note
    assert "never" in note and "gate" in note
    assert "fw-5.5" in note


# --- (f) run_scan integration ----------------------------------------------------

def test_run_scan_attaches_the_block_and_persists_it(tmp_path):
    store = tmp_path / "store"
    save_position(pos("AAA", qty=100), store)
    result = run_scan(["AAA"], store_dir=str(store), today="2026-09-17",
                      context_fn=lambda s: ctx(s, FALLING, VOLS),
                      memory_dir=str(tmp_path / "mem"))
    block = result["held_long_momentum"]
    assert block["available"] is True
    assert block["checked"] == ["AAA"]
    assert block["uncovered_with_prompt"] == ["AAA"]
    assert "held_long_momentum" in screener._LENS_BLOCKS
    assert result["lens_status"]["held_long_momentum"] == {"available": True, "reason": None}
    stamp = json.loads((store / "scan" / "last_scan.json").read_text())
    assert stamp["held_long_momentum"]["uncovered_with_prompt"] == ["AAA"]
    assert stamp["held_long_momentum"]["checked"] == ["AAA"]


def test_run_scan_degrades_the_block_with_reason_never_the_scan(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("sweep exploded")
    monkeypatch.setattr(screener, "held_long_momentum_sweep", boom)
    result = run_scan(["AAA"], store_dir=str(tmp_path / "store"), today="2026-09-17",
                      context_fn=lambda s: ctx(s, FALLING, VOLS),
                      memory_dir=str(tmp_path / "mem"))
    block = result["held_long_momentum"]
    assert block["available"] is False
    assert "sweep exploded" in block["reason"]
    assert "held_long_momentum" in result["lens_status"]["unavailable"]
    assert result["ranked"]                       # the scan itself survived


# --- (h) build_market_context rows carry volume --------------------------------

def test_build_market_context_rows_carry_volume():
    from datetime import datetime, timezone
    from marketdata import build_market_context

    class Client:
        def previous_close(self, ticker):
            return {"c": 100.0}

        def daily_bars(self, ticker, from_date, to_date):
            start = datetime(2026, 6, 1, 5, 0, tzinfo=timezone.utc)
            out = []
            for i in range(60):
                bar = {"c": 100.0, "t": int((start + timedelta(days=i)).timestamp() * 1000)}
                if i != 3:                      # one bar without volume → None, never guessed
                    bar["v"] = 1_000_000 + i
                out.append(bar)
            return out

        def option_chain(self, ticker, exp_gte=None, exp_lte=None, contract_type="call", **_):
            return []

    c = build_market_context("MSFT", client=Client(), today="2026-07-30")
    r = c["daily_closes"]
    assert len(r) == 60
    assert r[0] == {"date": "2026-06-01", "close": 100.0, "volume": 1_000_000}
    assert r[3]["volume"] is None
    assert r[-1]["volume"] == 1_000_059
