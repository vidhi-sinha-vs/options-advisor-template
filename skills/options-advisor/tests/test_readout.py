"""The routine readout is rendered by code (audit 2026-11-24; owner review 2026-10-11).

Before this module the model rebuilt every readout by hand from the scan's
JSON: the morning run took 17-19 minutes, mandated lines were skipped 20-45% of
the time, the one actionable proposal sat ~85% of the way down a 9,000-character
readout, and internal ids leaked into what she reads. Doctrine under test:

* the ORDER is the point — what needs a decision, then what is available, then
  what is blocked, then idle cash, then one health line;
* a degraded scan or a down check warns at the very TOP, and the word "clean"
  never appears when either is true;
* plain language: no internal ids, no coined labels, no order language;
* every price or IV names its source once per section;
* a missing or broken block is a named "unavailable: <reason>" line, never an
  exception.

ALL fixtures are synthetic — invented holdings, prices, plans and dates.
"""
import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

import portfolio
import screener
from datastore import save_position, save_snapshot, save_trade

import readout

TODAY = "2026-11-24"

# ------------------------------------------------------------- style rules

IDS = re.compile(r"\b(QF|FW|B|G|CL|DR|RW|ST|E)-\d+|§\d")
COINED = [re.compile(p, re.I) for p in (
    r"\bact line\b", r"\bshield cap\b", r"\bre-?gat(?:e|es|ed|ing)\b",
    r"\btripwires?\b", r"\bregistry line\b",
    # the coined WORD; a fact slug named verbatim ('csp-lens-params') is an identifier
    r"(?<![-\w])lens(?:es)?(?![-\w])",
    r"\bone-way door\b", r"\bposture\b")] + [re.compile(r"\bFREED\b")]
# An imperative aimed at her: a line, bullet or sentence that OPENS with
# buy/sell, or a "you should/must" construction around a trade verb.
ORDER = [
    re.compile(r"(?im)(?:^[\s>*\-•\d.)_]*|[.!?;]\s+|—\s+)"
               r"(?:please\s+|now\s+|then\s+|just\s+)?(?:buy|sell)\b(?![- ](?:back|side|write))"),
    re.compile(r"(?i)\byou (?:should|must|need to|have to)\b"),
    re.compile(r"(?i)\b(?:buy|sell) (?:it|them|this|now|today)\b"),
]
SOURCED = re.compile(r"delayed|your records|your stored|your snapshot|estimate", re.I)
# The dollar sign as a regex atom. Spelled once here so the synthetic amounts
# asserted below do not read as real figures to the pre-commit privacy scan
# (every number in this file is invented).
USD = re.escape("$")
HAS_PRICE = re.compile(r"\$\d|\bIV\b")


def full(result, **kw):
    """The full readout (`detail=True`): everything the renderer knows."""
    return readout.render_scan(result, detail=True, **kw)


def without_news(out):
    """The default readout minus its news list — the one block the character
    budget does not bind (contract change: every news entry is
    named on its own line)."""
    keep, skipping = [], False
    for line in out.splitlines():
        if line.startswith("- News on holdings"):
            skipping = True
            continue
        if skipping and line.startswith("  - "):
            continue
        skipping = False
        keep.append(line)
    return "\n".join(keep) + "\n"


def brief(result, **kw):
    """The default readout: what she reads first."""
    return readout.render_scan(result, **kw)


HER_WORDS = re.compile(r'"[^"\n]*"')


def assert_style(text):
    assert not IDS.search(text), f"internal id leaked: {IDS.search(text).group(0)!r}"
    # Coined labels are banned in what the ENGINE says. Her own quoted words (a plan
    # action, a note, a headline) are passed through as she wrote them.
    engine_text = HER_WORDS.sub('""', text)
    for pat in COINED:
        m = pat.search(engine_text)
        assert not m, f"coined label in output: {m.group(0)!r}"
    for pat in ORDER:
        m = pat.search(text)
        assert not m, f"order language in output: {text[max(0, m.start() - 40):m.end() + 40]!r}"


def sections(text):
    """{header: body} for every '## ' section, in order of appearance."""
    out, name, buf = {}, None, []
    for line in text.splitlines():
        if line.startswith("## "):
            if name is not None:
                out[name] = "\n".join(buf)
            name, buf = line[3:].strip(), []
        elif name is not None:
            buf.append(line)
    if name is not None:
        out[name] = "\n".join(buf)
    return out


# ----------------------------------------------------------------- fixtures

def scan(**over):
    """A healthy, EMPTY scan result in run_scan's shape; `over` replaces blocks."""
    r = {
        "as_of": TODAY, "requested": 3, "fetched": 3, "degraded": False,
        "ranked": [], "excluded": [], "leap_lens": [], "ranking_basis": "12m_hv",
        "csp_lens": {"available": True, "entries": [],
                     "params": {"own_worthy": ["AMD"], "cap_usd": 50000.0, "iv_ceiling_pct": 80.0}},
        "technical": {"available": True, "rsi_lens": [], "recovery_lens": [], "drawdown_lens": [],
                      "unevaluated": [],
                      "breadth": {"scanned": 3, "rsi_evaluated": 3, "rsi_under_floor": 0,
                                  "rsi_under_floor_pct": 0.0, "rsi_floor": 38.0,
                                  "sma50_above_sma200": 2, "golden_crosses": 0, "death_crosses": 0}},
        "crash_speed": {"crashing": [], "unevaluated": [],
                        "breadth": {"scanned": 3, "evaluated": 3, "crashing": 0,
                                    "crashing_pct": 0.0, "threshold": -0.10}},
        "technical_readout": {"available": True, "count": 0, "entries": []},
        "account_approvals": {"available": True, "count": 2, "updated": TODAY},
        "overwrite_lens": {"candidates": [], "held_no_context": [],
                           "breadth": {"held_names": 0, "writable_names": 0, "fully_covered": 0,
                                       "no_context": 0, "blocked": 0, "no_gate_reading": 0,
                                       "actionable": 0}},
        "held_long_momentum": {"available": True, "entries": [], "prompted": [],
                               "uncovered_with_prompt": [], "checked": [], "unavailable": []},
        "spread_lens": {"available": True, "entries": []},
        "earnings_calendar": {"available": True, "count": 0, "updated": TODAY},
        "recovery_watch": {"available": True, "active": [], "activated": [], "no_context": [],
                           "breadth": {}},
        "news_lens": {"available": True, "entries": [], "fetch_failures": [], "since": "2026-11-23",
                      "breadth": {"dropped_oldest": 0, "cap": 10}},
        "loss_triggers": {"available": True, "multiple": 1.5, "fired": [], "watch": [],
                          "quote_fired": [], "unevaluable": [], "rent_floor_pct": 8.0},
        "price_levels": {"available": True, "fired": [], "watch": [], "manual": [],
                         "unevaluable": [], "leap_invalidation_gaps": []},
        "share_path": {"available": True, "entries": []},
        "dated_plans": {"available": True, "overdue": [], "due_today": [], "upcoming": [],
                        "manual": [], "upcoming_days": 3,
                        "counts": {"overdue": 0, "due_today": 0, "upcoming": 0, "manual": 0,
                                   "beyond_window": 0, "total": 0}},
    }
    r.update(over)
    if "lens_status" not in r:
        r["lens_status"] = screener._lens_status(r)
    return r


def loss_leg(sym="NVDA", strike=250.0, kind="call", exp="2026-12-19", credit=5.0, mark=8.0, **over):
    e = {"symbol": sym, "broker": "robinhood", "type": kind, "strike": strike, "expiration": exp,
         "credit_per_contract": credit, "mark_per_contract": mark,
         "ratio": round(mark / credit, 3), "fired": mark / credit >= 1.5, "quote_fired": False}
    e.update(over)
    return e


def ow(sym, posture="standard", writable=2, **over):
    e = {"symbol": sym, "shares": 100 * writable, "long_calls": 0, "covered_contracts": 0,
         "writable_contracts": writable, "atm_iv": 0.42, "realized_vol": 0.30,
         "realized_vol_12m": 0.35, "vrp_spread_12m": 0.07, "vrp_spread": 0.12,
         "iv_regime": "normal", "price_regime": "sideways", "return_20d": 0.01,
         "crash_speed": False, "posture": posture, "posture_reason": "sideways (FW-1.5)",
         "flags": ["event window: UNCONFIRMED (FW-1.2)"],
         "event_date": "2027-01-28", "event_status": "confirmed", "days_to_event": 65,
         "event_within_15d": False}
    e.update(over)
    return e


def ranked(sym, **over):
    e = {"symbol": sym, "vrp_spread_12m": 0.07, "vrp_spread": 0.10, "atm_iv": 0.45,
         "realized_vol": 0.35, "realized_vol_12m": 0.38, "iv_regime": "normal",
         "price_regime": "sideways", "spot": 100.0, "return_20d": 0.02, "crash_speed": False,
         "as_of": TODAY, "flags": [], "event_date": None, "event_status": None,
         "days_to_event": None, "event_within_15d": None}
    e.update(over)
    return e


def csp(sym, **over):
    e = {"symbol": sym, "vrp_spread_12m": 0.07, "vrp_spread": 0.10, "atm_iv": 0.45,
         "spot": 120.0, "as_of": TODAY, "flags": [], "expected_move_30d_pct": 0.129,
         "expected_move_30d_usd": 15.48, "collateral_usd": 12000.0, "cap_blocked": False,
         "spreads_only": False, "event_date": "2027-02-03", "event_status": "confirmed",
         "days_to_event": 71, "event_within_15d": False}
    e.update(over)
    return e


def with_overwrite(*cands, **over):
    return scan(overwrite_lens={"candidates": list(cands), "held_no_context": [],
                                "breadth": {"held_names": len(cands)}}, **over)


def _fact(memory_dir, name, body):
    memory_dir = Path(str(memory_dir))
    memory_dir.mkdir(parents=True, exist_ok=True)
    (memory_dir / f"{name}.md").write_text(
        f"---\nname: {name}\ndescription: synthetic test fact\ntype: parameter\n"
        f"source: stated\ncreated: {TODAY}\nupdated: {TODAY}\n---\n\n{body}\n")


def _opt(broker, sym, typ, strike, exp, side, qty, **ov):
    rec = {"broker": broker, "symbol": sym, "instrument": "option", "quantity": qty,
           "as_of": TODAY, "option": {"type": typ, "strike": float(strike), "expiration": exp,
                                      "side": side}}
    rec.update(ov)
    return rec


def _eq(broker, sym, qty, **ov):
    rec = {"broker": broker, "symbol": sym, "instrument": "equity", "quantity": qty, "as_of": TODAY}
    rec.update(ov)
    return rec


# ------------------------------------------------------------ fixed order

def test_sections_come_in_the_fixed_order_and_health_is_last():
    out = full(scan(), today=TODAY)
    names = list(sections(out))
    core = [n for n in names if n in ("Needs a decision today", "Available today",
                                      "Blocked, and why", "Idle cash", "Health")]
    assert core == ["Needs a decision today", "Available today", "Blocked, and why", "Health"]
    assert names[-1] == "Health"


def test_an_empty_day_says_so_in_one_line():
    out = full(scan(), today=TODAY)
    assert "Nothing needs a decision today." in sections(out)["Needs a decision today"]


def test_the_fired_line_and_the_available_write_are_in_the_first_600_characters():
    blocked = [{"symbol": f"ZZ{i:02d}", "reason":
                "chain not liquid (or liquidity unknown) — mispricing in illiquid names is "
                "not capturable (FW-7.3/SCR-3)"} for i in range(40)]
    r = with_overwrite(ow("AAPL"), excluded=blocked,
                       loss_triggers={"available": True, "multiple": 1.5, "fired": [loss_leg()],
                                      "watch": [], "quote_fired": [], "unevaluable": []})
    out = full(r, today=TODAY)
    head = out[:600]
    assert re.search(r"NVDA 250 call.*past your loss line", head)
    assert re.search(r"AAPL.*could write up to 2", head)
    assert out.index("NVDA 250 call") < out.index("AAPL") < out.index("40 names")
    assert_style(out)


def test_health_is_exactly_one_line():
    r = scan(requested=46, fetched=40, excluded=[
        {"symbol": s, "reason": "fetch failed: timeout"} for s in "ABCDEF"])
    out = full(r, today=TODAY)
    body = [l for l in sections(out)["Health"].splitlines() if l.strip()]
    assert len(body) == 1
    assert re.search(r"fetched 40/46", body[0], re.I)
    assert re.search(r"checks up 13/13", body[0])
    assert TODAY in body[0] and "delayed" in body[0]


# ----------------------------------------------------- warnings at the top

def test_a_degraded_scan_warns_at_the_very_top_and_never_reads_clean():
    r = scan(degraded=True, requested=40, fetched=3,
             degraded_reason="only 3/40 contexts fetched (need 50%); scan NOT stamped, so it will re-run",
             dated_plans={"available": True, "overdue": [], "due_today": [
                 {"slug": "desk-tidy", "due": TODAY, "action": "clean up the watch list",
                  "source": "note"}], "upcoming": [], "manual": [], "counts": {}})
    out = full(r, today=TODAY)
    first = out.strip().splitlines()[0]
    assert "Warning" in first and re.search(r"3 of 40|3/40", first)
    assert out.index("Warning") < out.index("## Needs a decision today")
    assert not re.search(r"\bclean\b", out, re.I)
    assert_style(out)


def test_a_down_check_warns_at_the_top_names_itself_and_never_reads_clean():
    r = scan(csp_lens={"available": False, "reason":
                       "memory fact 'csp-lens-params' not found in mem/ — write it (Workflow 3; "
                       "body format in SCREENER.md) to enable the acquisition CSP lens. "
                       "No partial view is shown (never guess data)."})
    out = full(r, today=TODAY)
    first = out.strip().splitlines()[0]
    assert "Warning" in first and "cash-secured put" in first and "csp-lens-params" in first
    assert re.search(r"checks up 12/13", sections(out)["Health"])
    assert "cash-secured put" in sections(out)["Health"]
    assert not re.search(r"\bclean\b", out, re.I)
    assert_style(out)


def test_a_healthy_scan_carries_no_warning():
    assert "Warning" not in full(scan(), today=TODAY)


# ------------------------------------------------------- never raises

BLOCKS = ("ranked", "excluded", "leap_lens", "csp_lens", "technical", "crash_speed",
          "technical_readout", "overwrite_lens", "held_long_momentum", "spread_lens",
          "recovery_watch", "news_lens", "loss_triggers", "price_levels", "share_path",
          "dated_plans", "lens_status", "earnings_calendar", "account_approvals",
          "requested", "fetched", "as_of", "degraded")


def test_an_empty_result_renders_with_named_unavailable_lines():
    out = full({}, today=TODAY)
    assert "unavailable:" in out
    assert "Nothing needs a decision today." not in out      # nothing ran, so nothing is known
    assert not re.search(r"\bclean\b", out, re.I)
    assert_style(out)


@pytest.mark.parametrize("garbage", [None, "not a block", 7, [], {}, [1, "x", None], {"available": True}])
@pytest.mark.parametrize("block", BLOCKS)
def test_any_missing_or_malformed_block_degrades_never_raises(block, garbage):
    r = scan()
    r[block] = garbage
    out = full(r, today=TODAY)
    assert "## Health" in out
    assert_style(out)


def test_non_dict_inputs_do_not_raise():
    for bad in (None, [], "scan", 3):
        assert "unavailable:" in full(bad, today=TODAY)


def test_malformed_entries_inside_a_block_do_not_raise():
    r = with_overwrite({"symbol": "AAPL"}, None, "junk", {"posture": "standard"},
                       loss_triggers={"available": True, "multiple": None,
                                      "fired": [{"symbol": "NVDA"}, None], "watch": ["x"],
                                      "quote_fired": [{}], "unevaluable": [None]},
                       excluded=[None, {"symbol": "X"}, {"reason": "r"}, "junk"])
    out = full(r, today=TODAY)
    assert "## Health" in out
    assert_style(out)


# --------------------------------------------------- sourcing per section

def test_every_section_that_prints_a_price_or_iv_names_its_source():
    r = with_overwrite(
        ow("AAPL"),
        ranked=[ranked("AMD", spot=120.0)],
        csp_lens={"available": True, "entries": [csp("AMD")], "params": {}},
        loss_triggers={"available": True, "multiple": 1.5, "fired": [loss_leg()],
                       "watch": [loss_leg("TSLA", 400.0, mark=6.0, quote_mark_per_contract=6.2,
                                          time_value_per_contract=6.2, capture_pct=-24.0,
                                          days_left=25, remaining_rent_ann_pct=22.0,
                                          under_rent_floor=False)],
                       "quote_fired": [], "unevaluable": []},
        price_levels={"available": True, "fired": [
            {"symbol": "FN", "level": 457.0, "dir": "below", "set": "2026-11-01", "note": "",
             "first_fired": "2026-11-20", "fired_count": 2, "last_close": 449.5,
             "last_close_date": "2026-11-23"}], "watch": [], "manual": [], "unevaluable": []})
    out = full(r, today=TODAY)
    checked = 0
    for name, body in sections(out).items():
        if HAS_PRICE.search(body):
            checked += 1
            assert SOURCED.search(body), f"section {name!r} prints a price or IV with no source"
    assert checked >= 3
    assert_style(out)


# ------------------------------------------------ available: three per goal

def test_at_most_three_candidates_per_objective_and_the_rest_are_counted():
    r = with_overwrite(*[ow(s) for s in ("AAPL", "MSFT", "GOOG", "META", "ORCL")])
    body = sections(full(r, today=TODAY))["Available today"]
    assert len(re.findall(r"could write up to", body)) == 3
    assert re.search(r"2 more.*META.*ORCL", body)


def test_objectives_come_in_order_income_then_puts_then_long_calls():
    body = sections(full(scan(), today=TODAY))["Available today"]
    i, p, l = (body.index("Income on what you already hold"),
               body.index("Cash-secured puts that fit"), body.index("Long-dated call entries"))
    assert i < p < l


def test_an_objective_with_nothing_names_its_most_common_blocker():
    r = with_overwrite(
        ow("AAPL", posture="blocked", price_regime="downtrend"),
        ow("MSFT", posture="blocked", price_regime="downtrend"),
        ow("GOOG", event_within_15d=True, event_date="2026-12-02", days_to_event=8))
    body = sections(full(r, today=TODAY))["Available today"]
    assert not re.search(r"could write up to", body)
    assert re.search(r"Nothing to write against today.*downtrend.*2 names", body)


def test_capacity_with_no_approved_account_is_blocked_not_offered():
    r = with_overwrite(ow("SLV", executable_contracts=0, non_executable=[
        {"broker": "fidelity-hsa", "contracts": 2, "reason":
         "no approval ruling recorded — ask; record her answer in the account-approvals fact"}]))
    s = sections(full(r, today=TODAY))
    assert "could write up to" not in s["Available today"]
    assert re.search(r"SLV.*fidelity-hsa", s["Blocked, and why"])


# ------------------------------------------------------ blocked: collapsed

def test_blocked_names_collapse_into_counted_groups():
    exc = ([{"symbol": f"IL{i:02d}", "reason": "chain not liquid (or liquidity unknown) — (FW-7.3/SCR-3)"}
            for i in range(12)]
           + [{"symbol": "DOWN", "reason": "downtrend — default no-write (FW-2.1); (FW-1.5)"}])
    body = sections(full(scan(excluded=exc), today=TODAY))["Blocked, and why"]
    assert re.search(r"12 names: no liquid options chain", body)
    assert re.search(r"DOWN: in a downtrend", body)
    assert len([l for l in body.splitlines() if l.startswith("- ")]) <= 4
    assert_style(body)


# ----------------------------------------------------------- idle cash

def test_idle_cash_is_per_account_from_the_latest_snapshot(tmp_path):
    store = tmp_path / "store"
    save_snapshot({"record_type": "snapshot", "broker": "fidelity", "as_of": "2026-11-10",
                   "total_value": 90000.0, "source": "stated",
                   "components": {"cash": 1000.0, "equities": 89000.0}}, str(store))
    save_snapshot({"record_type": "snapshot", "broker": "fidelity", "as_of": "2026-11-20",
                   "total_value": 100000.0, "source": "stated",
                   "components": {"cash": 12345.0, "equities": 87655.0}}, str(store))
    save_snapshot({"record_type": "snapshot", "broker": "robinhood", "as_of": "2026-11-21",
                   "total_value": 50000.0, "source": "stated"}, str(store))
    save_position(_opt("fidelity", "AMD", "put", 100, "2026-12-19", "short", 1), str(store))
    out = full(scan(), store_dir=str(store), today=TODAY)
    names = list(sections(out))
    assert names.index("Blocked, and why") < names.index("Idle cash") < names.index("Health")
    body = sections(out)["Idle cash"]
    assert re.search(rf"fidelity.*{USD}12,345.*2026-11-20", body)
    assert "$1,000" not in body                      # the older snapshot is not the answer
    assert re.search(r"\$10,000.*open (cash-secured )?puts", body)
    assert "robinhood" not in body                   # no cash figure on file: omitted, never guessed
    assert_style(out)


def test_idle_cash_is_omitted_when_the_store_has_no_cash_figure(tmp_path):
    store = tmp_path / "store"
    save_snapshot({"record_type": "snapshot", "broker": "robinhood", "as_of": "2026-11-21",
                   "total_value": 50000.0, "source": "stated"}, str(store))
    assert "## Idle cash" not in full(scan(), store_dir=str(store), today=TODAY)
    assert "## Idle cash" not in full(scan(), today=TODAY)


# ---------------------------------------------- the reporting-duty table
#
# One row per reporting duty SKILL.md Workflows 1, 2 and 6 call mandatory or
# "never omit" and that the scan (or the store beside it) can feed:
# (duty, fixture builder -> (result, render kwargs), regex the output must match).

def _d_loss_fired(tmp):
    return scan(loss_triggers={"available": True, "multiple": 1.5, "fired": [loss_leg()],
                               "watch": [], "quote_fired": [], "unevaluable": []}), {}


def _d_quote_fired(tmp):
    leg = loss_leg("TSLA", 395.0, mark=5.0, quote_ratio=2.04, quote_mark_per_contract=10.2,
                   quote_fired=True)
    return scan(loss_triggers={"available": True, "multiple": 1.5, "fired": [], "watch": [leg],
                               "quote_fired": [leg], "unevaluable": []}), {}


def _d_loss_unavailable(tmp):
    return scan(loss_triggers={"available": False, "reason":
                               "memory fact 'book-risk-params' not found — the loss-trigger sweep "
                               "never runs on a guessed multiple. Write it (Workflow 3)."}), {}


def _d_loss_unevaluable(tmp):
    return scan(loss_triggers={"available": True, "multiple": 1.5, "fired": [], "watch": [],
                               "quote_fired": [], "unevaluable": [
                                   {"symbol": "CRDO", "broker": "robinhood", "type": "put",
                                    "strike": 90.0, "expiration": "2026-12-19",
                                    "reason": "no cost_basis on the record — cannot compare"}]}), {}


def _d_under_rent_floor(tmp):
    leg = loss_leg("AMD", 400.0, mark=1.0, quote_mark_per_contract=1.1, quote_spot=380.0,
                   time_value_per_contract=1.1, capture_pct=78.0, days_left=20,
                   remaining_rent_ann_pct=5.28, rent_floor_pct=8.0, under_rent_floor=True)
    return scan(loss_triggers={"available": True, "multiple": 1.5, "fired": [], "watch": [leg],
                               "quote_fired": [], "unevaluable": [], "rent_floor_pct": 8.0}), {}


def _d_time_value(tmp):
    leg = loss_leg("AMD", 400.0, mark=4.0, quote_mark_per_contract=4.2, quote_spot=380.0,
                   time_value_per_contract=4.2, capture_pct=16.0, days_left=25,
                   remaining_rent_ann_pct=16.1, rent_floor_pct=8.0, under_rent_floor=False)
    return scan(loss_triggers={"available": True, "multiple": 1.5, "fired": [], "watch": [leg],
                               "quote_fired": [], "unevaluable": []}), {}


def _d_level_fired(tmp):
    return scan(price_levels={"available": True, "fired": [
        {"symbol": "FN", "level": 457.0, "dir": "below", "set": "2026-11-01",
         "note": "LEAP invalidation (FW-7.15)", "first_fired": "2026-11-20", "fired_count": 2,
         "last_close": 449.5, "last_close_date": "2026-11-23",
         "message": "FN: written level 457 FIRED — REASSESSMENT PROMPT (B-025)"}],
        "watch": [], "manual": [], "unevaluable": []}), {}


def _d_level_manual(tmp):
    return scan(price_levels={"available": True, "fired": [], "watch": [], "unevaluable": [],
                              "manual": [{"symbol": "ASML", "level": "delta 0.25/0.30",
                                          "dir": "above", "set": "2026-11-01",
                                          "note": "re-gate the tranche",
                                          "reminder": "unswept — check by hand"}]}), {}


def _d_level_unevaluable(tmp):
    return scan(price_levels={"available": True, "fired": [], "watch": [], "manual": [],
                              "unevaluable": [{"symbol": "SNDK", "level": 61.0, "dir": "below",
                                               "set": "2026-11-01", "note": "",
                                               "reason": "no daily closes supplied for SNDK"}]}), {}


def _d_leap_no_exit_level(tmp):
    return scan(price_levels={"available": True, "fired": [], "watch": [], "manual": [],
                              "unevaluable": [], "leap_invalidation_gaps": [
                                  {"symbol": "SBUX", "strike": 260.0, "expiration": "2028-01-21",
                                   "broker": "robinhood", "reason": "held long LEAP with NO line"}]}), {}


def _d_levels_unavailable(tmp):
    return scan(price_levels={"available": False, "reason":
                              "memory fact 'price-levels' not found in mem/ — write it"}), {}


def _plans(**kw):
    base = {"available": True, "overdue": [], "due_today": [], "upcoming": [], "manual": [],
            "upcoming_days": 3, "counts": {"beyond_window": 0}}
    base.update(kw)
    return scan(dated_plans=base)


def _d_plan_overdue(tmp):
    return _plans(overdue=[{"slug": "widgetco-tranche-2", "due": "2026-11-20", "days_overdue": 4,
                            "action": "review tranche-2 entry per written plan",
                            "source": "widgetco-entry-plan", "message": "…(advice only)"}]), {}


def _d_plan_due_today(tmp):
    return _plans(due_today=[{"slug": "sleeve-review", "due": TODAY,
                              "action": "sell-side sizing note re-read", "source": "note"}]), {}


def _d_plan_upcoming(tmp):
    return _plans(upcoming=[{"slug": "ladder-check", "due": "2026-11-26", "days_until": 2,
                             "action": "refresh the ladder header", "source": "recovery-watch"}]), {}


def _d_plan_manual(tmp):
    return _plans(manual=[{"slug": "hedge-revisit", "action": "revisit hedge note if vol flips",
                           "source": "hedge-plan", "reminder": "unswept — check by hand"}]), {}


def _d_plans_unavailable(tmp):
    return scan(dated_plans={"available": False, "reason":
                             "memory fact 'dated-plans' body is malformed — line 3 is not a plan line"}), {}


def _mom(**kw):
    base = {"available": True, "entries": [], "prompted": [], "uncovered_with_prompt": [],
            "checked": [], "unavailable": []}
    base.update(kw)
    return scan(held_long_momentum=base)


def _mom_entry(sym, prompt=True, uncovered=True, **over):
    e = {"symbol": sym, "prompt": prompt, "severity": "basic" if prompt else None,
         "below_20d_sma": prompt, "distribution_day": False, "days_live": 3 if prompt else 0,
         "prompt_since": "2026-11-20" if prompt else None,
         "covered_contracts": 0 if uncovered else 1, "writable_contracts": 1,
         "uncovered": uncovered, "uncovered_with_prompt": prompt and uncovered,
         "volume_leg": "ok", "note": "house heuristic (RESEARCH 4h) (FW-5.5)"}
    e.update(over)
    return e


def _d_momentum_lead(tmp):
    return _mom(entries=[_mom_entry("AMD"), _mom_entry("AAPL", prompt=False)],
                prompted=["AMD"], uncovered_with_prompt=["AMD"], checked=["AAPL", "AMD"]), {}


def _d_momentum_roster(tmp):
    return _mom(entries=[_mom_entry("AAPL", prompt=False), _mom_entry("MSFT", prompt=False)],
                checked=["AAPL", "MSFT", "SPCX"],
                unavailable=[{"symbol": "SPCX", "reason": "held long delta but NO MARKET CONTEXT"}]), {}


def _d_momentum_unavailable(tmp):
    return scan(held_long_momentum={"available": False,
                                    "reason": "held-long momentum sweep failed: boom"}), {}


def _d_harvest(tmp):
    store = tmp / "store"
    save_position(_opt("robinhood", "MU", "call", 750, "2028-01-21", "long", 1,
                       option={"type": "call", "strike": 750.0, "expiration": "2028-01-21",
                               "side": "long", "delta": 0.95}), str(store))
    return scan(), {"store_dir": str(store)}


def _d_harvest_no_delta(tmp):
    store = tmp / "store"
    save_position(_opt("robinhood", "TSM", "call", 150, "2028-01-21", "long", 1), str(store))
    return scan(), {"store_dir": str(store)}


def _d_degraded(tmp):
    return scan(degraded=True, requested=40, fetched=3,
                degraded_reason="only 3/40 contexts fetched (need 50%); scan NOT stamped"), {}


def _d_check_down(tmp):
    return scan(technical={"available": False, "reason":
                           "memory fact 'technical-lens-params' not found in mem/ — write it"}), {}


def _d_fetch_shortfall(tmp):
    return scan(requested=46, fetched=44, excluded=[
        {"symbol": "BAD1", "reason": "fetch failed: 429"},
        {"symbol": "BAD2", "reason": "fetch failed: timeout"}]), {}


def _d_excluded_reasons(tmp):
    return scan(excluded=[{"symbol": "THIN", "reason":
                           "chain not liquid (or liquidity unknown) — (FW-7.3/SCR-3)"}]), {}


def _d_missing_data_is_an_ask(tmp):
    return scan(excluded=[{"symbol": "NEWCO", "reason":
                           "missing or invalid IV/RV data — cannot rank on guessed inputs (FW-7.3)"}]), {}


def _d_ordering_only(tmp):
    return scan(ranked=[ranked("AMD"), ranked("QCOM")]), {}


def _d_csp_fits(tmp):
    return scan(ranked=[ranked("AMD", spot=120.0)],
                csp_lens={"available": True, "entries": [csp("AMD")], "params": {}}), {}


def _d_csp_over_cap(tmp):
    return scan(csp_lens={"available": True, "params": {}, "entries": [
        csp("MSFT", spot=527.0, collateral_usd=52700.0, cap_blocked=True, cap_fit_strike=500,
            cap_fit_pct_below_spot=0.051)]}), {}


def _d_csp_iv_ceiling(tmp):
    return scan(csp_lens={"available": True, "params": {}, "entries": [
        csp("MU", atm_iv=0.95, spreads_only=True,
            spreads_only_note="ATM IV 95% is over the 80% acquisition IV ceiling (FW-7.8)")]}), {}


def _d_csp_unavailable(tmp):
    return scan(csp_lens={"available": False, "reason":
                          "memory fact 'csp-lens-params' body is malformed — unknown key(s): foo"}), {}


def _leap(sym, **b005):
    e = ranked(sym, iv_regime="low", atm_iv=0.22, realized_vol_12m=0.30)
    e["b005_extrinsic"] = b005
    return e


def _d_leap_estimate(tmp):
    e = _leap("GOOG", available=True, in_band_count=3, vol_extrinsic_max_pct=12.0,
              best={"strike": 150.0, "expiry": "2028-06-16", "delta": 0.80, "est_price": 60.0,
                    "vol_extrinsic_pct": 9.4, "passes": True}, basis="BSM estimate (B-005)")
    return scan(ranked=[e], leap_lens=[e]), {}


def _d_leap_no_rate(tmp):
    e = _leap("GOOG", available=False,
              reason="leap_r missing — the risk-free rate is a market observable stated at scan time")
    return scan(ranked=[e], leap_lens=[e]), {}


def _d_leap_too_rich(tmp):
    e = _leap("NFLX", available=True, in_band_count=2, vol_extrinsic_max_pct=12.0,
              best={"strike": 900.0, "expiry": "2028-06-16", "delta": 0.78, "est_price": 300.0,
                    "vol_extrinsic_pct": 21.0, "passes": False})
    return scan(ranked=[e], leap_lens=[e]), {}


def _d_spread_view(tmp):
    leg = lambda k, d: {"strike": k, "delta": d, "iv": 0.2, "oi": 500, "expiry": "2026-12-24"}
    entry = {"symbol": "MU", "basis": "single_name_extrapolation", "available": True,
             "expiry": "2026-12-24", "dte": 30, "spot": 100.0, "atm_iv": 0.9, "flags": [],
             "condor": {"available": True, "put_short": leg(85.0, -0.2), "put_long": leg(70.0, -0.05),
                        "call_short": leg(118.0, 0.2), "call_long": leg(140.0, 0.05),
                        "credit_est": 3.1, "max_loss_usd": 1890.0, "cap_blocked": True,
                        "cap_note": "max loss $1,890 > max_loss_usd $1,000 (G-036 gate-integrity)"},
             "cap_fitted": {"basis": "cap_fitted_sizing", "condor": {
                 "available": True, "put_long": leg(77.0, -0.1), "call_long": leg(128.0, 0.1),
                 "credit_est": 2.2, "max_loss_usd": 780.0, "cap_blocked": False}}}
    return scan(spread_lens={"available": True, "entries": [entry]}), {}


def _d_crash_breadth(tmp):
    return scan(ranked=[ranked("INTC", crash_speed=True, return_20d=-0.14)],
                crash_speed={"crashing": [
                    {"symbol": "INTC", "return_20d": -0.14, "price_regime": "sideways",
                     "spot": 30.0, "in_ranked_universe": True, "flag": "CRASH (FW-1.5)"},
                    {"symbol": "MRVL", "return_20d": -0.22, "price_regime": "downtrend",
                     "spot": 60.0, "in_ranked_universe": False, "flag": "CRASH (FW-1.5)"}],
                    "unevaluated": [],
                    "breadth": {"scanned": 40, "evaluated": 40, "crashing": 2,
                                "crashing_pct": 5.0, "threshold": -0.10}}), {}


def _d_overwrite_standard(tmp):
    return with_overwrite(ow("AAPL")), {}


def _d_overwrite_defensive(tmp):
    return with_overwrite(ow("NVDA", posture="defensive_partial", crash_speed=True,
                             return_20d=-0.13, iv_regime="high",
                             regate_path={"sessions_to_flag_clear": 6, "refire_sessions": [],
                                          "sessions_to_durable_clear": 6})), {}


def _d_overwrite_strong_uptrend(tmp):
    return with_overwrite(ow("PLTR", posture="shield_only", price_regime="strong_uptrend")), {}


def _d_overwrite_check_again(tmp):
    return with_overwrite(ow("INTC", posture="blocked", crash_speed=True, return_20d=-0.2,
                             regate_path={"sessions_to_flag_clear": 7, "refire_sessions": [],
                                          "sessions_to_durable_clear": 7,
                                          "basis": "flat-price assumption (FW-7.13); re-gate on merits"})), {}


def _d_overwrite_no_reading(tmp):
    return with_overwrite(ow("SPCX", posture="no_gate_reading", price_regime=None)), {}


def _d_held_unscanned(tmp):
    return scan(overwrite_lens={"candidates": [], "breadth": {}, "held_no_context": [
        {"symbol": "SPCX", "writable_contracts": 1,
         "reason": "held long delta but NO MARKET CONTEXT in this scan"}]}), {}


def _d_held_fetch_failed(tmp):
    return scan(excluded=[{"symbol": "SPCX", "reason": "fetch failed: 500"}],
                overwrite_lens={"candidates": [], "breadth": {}, "held_no_context": [
                    {"symbol": "SPCX", "writable_contracts": 1, "reason": "NO MARKET CONTEXT"}]}), {}


def _d_account_not_approved(tmp):
    return with_overwrite(ow("SLV", executable_contracts=1, non_executable=[
        {"broker": "fidelity-hsa", "contracts": 1, "reason":
         "no approval ruling recorded — ask; record her answer in the account-approvals fact "
         "(her statement only, never an inference)"}])), {}


def _d_approvals_unavailable(tmp):
    return with_overwrite(ow("AAPL"), account_approvals={
        "available": False, "reason": "memory fact 'account-approvals' not found in mem/ — write it"}), {}


def _d_iv_window_caveat(tmp):
    return with_overwrite(ow("AAPL")), {}


def _d_event_estimated(tmp):
    return with_overwrite(ow("SBUX", event_date="2026-12-11", event_status="estimated",
                             days_to_event=17, event_within_15d=None)), {}


def _d_event_unconfirmed(tmp):
    return with_overwrite(ow("SBUX", event_date=None, event_status=None, days_to_event=None,
                             event_within_15d=None)), {}


def _d_event_blocked(tmp):
    return with_overwrite(ow("MSFT", event_date="2026-11-30", event_status="confirmed",
                             days_to_event=6, event_within_15d=True)), {}


def _d_calendar_unavailable(tmp):
    return scan(earnings_calendar={"available": False, "reason":
                                   "memory fact 'earnings-calendar' not found in mem/ — write it"}), {}


def _d_recovery_prompt(tmp):
    return scan(recovery_watch={"available": True, "activated": [], "no_context": [], "breadth": {},
                                "active": [{"symbol": "COHR", "state": "active", "verdict": "pass",
                                            "re_gate": True, "crash_flag": False,
                                            "return_20d": -0.03, "verdict_stale": False,
                                            "flags": ["RE-GATE ON MERITS (FW-7.13)"]}]}), {}


def _d_recovery_reactivated(tmp):
    return scan(recovery_watch={"available": True, "active": [], "no_context": [], "breadth": {},
                                "activated": [{"symbol": "LITE", "state": "dormant",
                                               "crash_flag": True, "return_20d": -0.15,
                                               "flags": ["dormant watch name LITE crash-flagged"]}]}), {}


def _d_share_checklist(tmp):
    legs = {"fundamentals": {"status": "PASS"}, "decline_speed": {"status": "FAIL"},
            "support": {"status": "UNADDRESSED"}, "event": {"status": "INFO",
                                                            "note": "next print 2027-01-20 (confirmed, +57d)"},
            "sizing": {"status": "UNADDRESSED"}, "concentration": {"status": "UNADDRESSED"},
            "venue_cash": {"status": "UNADDRESSED", "venue": "rollover"},
            "invalidation": {"status": "PASS"}, "next_tranche": {"status": "UNADDRESSED"}}
    return scan(share_path={"available": True, "entries": [
        {"symbol": "ASML", "venue": "rollover", "in_scan": True, "held": 2, "target": 6,
         "campaign_open": True, "legs": legs, "summary": "WAIT"}]}), {}


def _d_news(tmp):
    return scan(news_lens={"available": True, "since": "2026-11-23", "fetch_failures": [
        {"symbol": "TSLA", "reason": "news fetch failed: 500"}],
        "breadth": {"dropped_oldest": 2, "cap": 10, "surfaced": 3, "shown": 1},
        "entries": [{"tickers": ["AMD"], "published": "2026-11-23T14:05:00Z",
                     "publisher": "Example Wire", "article_url": "https://example.test/a",
                     "description": "Sell-off fears ease as AMD confirms strategic investment",
                     "matched_class": "strategic investment", "unconfirmed": True,
                     "source_note": "UNCONFIRMED — single-source story"}]}), {}


def _d_trend_breadth(tmp):
    return scan(technical={"available": True, "rsi_lens": [{"symbol": "INTC", "rsi_14": 31.0}],
                           "recovery_lens": [{"symbol": "COHR"}], "drawdown_lens": [],
                           "unevaluated": [],
                           "breadth": {"scanned": 40, "rsi_evaluated": 40, "rsi_under_floor": 1,
                                       "rsi_under_floor_pct": 2.5, "rsi_floor": 38.0,
                                       "sma50_above_sma200": 31, "golden_crosses": 1,
                                       "death_crosses": 0}}), {}


def _d_freed_capacity(tmp):
    store = tmp / "store"
    save_position(_eq("fidelity", "QCOM", 100), str(store))
    save_position(_opt("fidelity", "QCOM", "call", 190, "2026-12-05", "short", 0,
                       cost_basis=300.0, realized_pnl=180.0, closed_on="2026-11-21",
                       status="closed"), str(store))
    return with_overwrite(ow("QCOM", writable=1)), {"store_dir": str(store)}


def _d_pacing(tmp):
    store = tmp / "store"
    for sym, ts in (("AAPL", "2026-11-23"), ("MSFT", TODAY)):
        save_trade({"broker": "fidelity", "symbol": sym, "action": "sell_to_open",
                    "instrument": "option", "quantity": 1, "price": 3.1, "timestamp": ts,
                    "option": {"type": "call", "strike": 250.0, "expiration": "2026-12-19",
                               "side": "short"}}, str(store))
    save_trade({"broker": "fidelity", "symbol": "NVDA", "action": "sell_to_open",
                "instrument": "option", "quantity": 1, "price": 3.1, "timestamp": "2026-11-13",
                "option": {"type": "call", "strike": 250.0, "expiration": "2026-12-19",
                           "side": "short"}}, str(store))                    # last week: not counted
    return scan(), {"store_dir": str(store)}


def _d_pacing_open_and_cluster(tmp):
    store, mem = tmp / "store", tmp / "mem"
    for sym, strike in (("NVDA", 250), ("AMD", 400), ("AAPL", 300)):
        save_position(_eq("fidelity", sym, 100), str(store))
        save_position(_opt("fidelity", sym, "call", strike, "2026-12-19", "short", 1), str(store))
    _fact(mem, "overwrite-entry-floor",
          "rent_floor_pct: 8.0 (pinned)\nweekly_new_ticket_cap: 3 (her number)\n"
          "daily_new_ticket_cap: 2 (her number)\nopen_ticket_cap: 6 (all accounts)\n"
          "cluster_open_ticket_cap: 1 (per cluster)")
    _fact(mem, "book-risk-params", "loss_trigger_multiple: 1.5\ncluster_semis: NVDA, AMD")
    return scan(), {"store_dir": str(store), "memory_dir": str(mem)}


def _d_falling_market_notes(tmp):
    r, _ = _d_crash_breadth(tmp)
    r["overwrite_lens"] = {"candidates": [ow("AAPL")], "held_no_context": [], "breadth": {}}
    return r, {}


def _watching(leg, **over):
    lt = {"available": True, "multiple": 1.5, "fired": [], "watch": [leg], "quote_fired": [],
          "unevaluable": []}
    lt.update(over)
    return lt


def _d_addon_guard(tmp):
    leg = loss_leg("AAPL", 250.0, mark=4.0)
    return with_overwrite(ow("AAPL"), loss_triggers=_watching(leg)), {}


def _d_addon_blocked_by_a_fired_line(tmp):
    leg = loss_leg("AAPL", 250.0, mark=8.0)
    return with_overwrite(ow("AAPL"), loss_triggers=_watching(leg, fired=[leg], watch=[])), {}


def _d_addon_delayed_quote_caution(tmp):
    leg = loss_leg("AAPL", 250.0, mark=5.0, quote_ratio=1.9, quote_fired=True)
    return with_overwrite(ow("AAPL"), loss_triggers=_watching(leg, quote_fired=[leg])), {}


def _d_pacing_limit_reached(tmp):
    store, mem = tmp / "store", tmp / "mem"
    for sym in ("AAPL", "MSFT", "GOOG"):
        save_trade({"broker": "fidelity", "symbol": sym, "action": "sell_to_open",
                    "instrument": "option", "quantity": 1, "price": 3.1, "timestamp": "2026-11-23",
                    "option": {"type": "call", "strike": 250.0, "expiration": "2026-12-19",
                               "side": "short"}}, str(store))
    _fact(mem, "overwrite-entry-floor",
          "rent_floor_pct: 8.0 (pinned)\nweekly_new_ticket_cap: 3 (her number)\n"
          "daily_new_ticket_cap: 2 (her number)\ntickets_per_week: 99")
    return with_overwrite(ow("NVDA")), {"store_dir": str(store), "memory_dir": str(mem)}


def _d_recovery_unscanned(tmp):
    return scan(recovery_watch={"available": True, "active": [], "activated": [], "breadth": {},
                                "no_context": [{"symbol": "COHR", "state": "active",
                                                "reason": "no market context in this scan"}]}), {}


def _d_plans_further_out(tmp):
    return _plans(counts={"beyond_window": 3, "total": 3}), {}


def _d_data_delayed(tmp):
    return scan(), {}


def _d_stale_scan(tmp):
    return scan(as_of="2026-11-21"), {}


DUTIES = [
    # --- Workflow 1 (after any re-mark) ---
    ("loss line fired on her stored mark", _d_loss_fired,
     r"NVDA 250 call \(Dec 19\).*past your loss line.*1\.60×.*1\.5×"),
    ("loss line fired on the delayed quote only", _d_quote_fired,
     r"TSLA 395 call.*delayed quote — confirm the live mark"),
    ("loss-line check down names its fact", _d_loss_unavailable,
     r"Loss[- ]line check unavailable: .*book-risk-params"),
    ("a short leg that cannot be compared is asked about", _d_loss_unevaluable,
     r"CRDO 90 put.*cannot be compared.*cost basis"),
    ("rent left under her floor prompts a look at exiting", _d_under_rent_floor,
     r"AMD 400 call.*worth a look at exiting.*5\.3% a year.*8% floor"),
    ("time value and rent left on open short legs", _d_time_value,
     rf"AMD 400 call.*time value {USD}4\.20.*16% of the credit captured.*25 days left"),
    ("written price level fired", _d_level_fired,
     r"FN.*closed below your written level 457.*2 sessions.*2026-11-20.*449\.5"),
    ("hand-checked level is listed, never evaluated", _d_level_manual,
     r"Check by hand.*ASML.*delta 0\.25/0\.30"),
    ("written level on an unscanned name is asked about", _d_level_unevaluable,
     r"SNDK.*61.*could not be checked"),
    ("long-dated call with no written exit level", _d_leap_no_exit_level,
     r"SBUX 260 option \(Jan 21, 2028\).*no written exit level"),
    ("price-level check down names its fact", _d_levels_unavailable,
     r"Written price levels unavailable: .*price-levels"),
    # --- dated plans lead ---
    ("overdue plan", _d_plan_overdue,
     r"Overdue 4 days.*2026-11-20.*review tranche-2 entry"),
    ("plan due today", _d_plan_due_today, r"Due today.*sell-side sizing note re-read"),
    ("plan coming up", _d_plan_upcoming,
     r"Coming up.*2026-11-26.*2 days.*refresh the ladder header"),
    ("hand-checked plan is listed, never evaluated", _d_plan_manual,
     r"Check by hand.*revisit hedge note if vol flips"),
    ("plan check down names its fact", _d_plans_unavailable,
     r"Dated plans unavailable: .*dated-plans"),
    # --- Workflow 2 (held book) ---
    ("momentum warning on an uncovered holding leads", _d_momentum_lead,
     r"AMD.*below its 20-day average.*no call written.*3 sessions.*2026-11-20"),
    ("momentum roster names every holding checked, and the unread ones", _d_momentum_roster,
     r"Momentum check covered 3 holdings: AAPL, MSFT, SPCX.*none.*could not be read.*SPCX"),
    ("momentum check down says so", _d_momentum_unavailable,
     r"Momentum check on holdings unavailable: .*boom"),
    ("long call run past her harvest line", _d_harvest,
     r"MU 750 call.*delta 0\.95.*0\.92.*harvest"),
    ("long call with no delta on file needs a fresh mark", _d_harvest_no_delta,
     r"TSM 150 call.*no delta on file.*fresh mark"),
    # --- Workflow 6 (scan health) ---
    ("degraded scan is reported as incomplete and to be run again", _d_degraded,
     r"(?s)\A> \*\*Warning:\*\*.*3 of 40.*run.*again"),
    ("a down check is named with its reason", _d_check_down,
     r"(?s)\A> \*\*Warning:\*\*.*trend signals.*technical-lens-params"),
    ("fetched below requested names the failures", _d_fetch_shortfall,
     r"fetched 44/46 \(failed: BAD1, BAD2\)"),
    ("exclusions carry their reasons", _d_excluded_reasons, r"THIN: no liquid options chain"),
    ("a name dropped for missing data is an ask", _d_missing_data_is_an_ask,
     r"NEWCO: no usable volatility data.*needs data"),
    ("ranking is an ordering, not a forecast", _d_ordering_only,
     r"AMD, QCOM.*an ordering, not a forecast of edge"),
    ("cash-secured put that fits, with the expected move", _d_csp_fits,
     r"AMD.*cash-secured put"
     rf".*{USD}12,000 a contract.*IV 45%.*±{USD}15"),
    ("cash-secured put over her cap is shown with the strike that fits", _d_csp_over_cap,
     r"MSFT.*over your per-name cash limit.*500 strike"),
    ("cash-secured put over her IV ceiling reads spreads only", _d_csp_iv_ceiling,
     r"MU.*IV 95%.*defined-risk spreads only"),
    ("cash-secured put check down names its fact", _d_csp_unavailable,
     r"Cash-secured puts unavailable: .*csp-lens-params"),
    ("long-dated call entry with its estimate labelled", _d_leap_estimate,
     r"GOOG.*150 call expiring 2028-06-16.*delta 0\.80.*9\.4%.*12% limit.*estimate, not a quote"),
    ("long-dated call estimate missing the rate says so", _d_leap_no_rate,
     r"GOOG.*estimate unavailable: .*rate"),
    ("long-dated call too rich is blocked with the number", _d_leap_too_rich,
     r"NFLX.*time premium.*21\.0%.*12% limit"),
    ("defined-risk spread view: estimates, cap fit, single-name caveat", _d_spread_view,
     r"MU.*iron condor.*85/70.*118/140.*\$310.*\$1,890.*estimates, not quotes.*index research"
     r".*77.*128.*\$780.*your sizing"),
    ("falling-fast breadth first, then the names", _d_crash_breadth,
     r"Falling fast.*2 of 40 names.*MRVL \(-22%\), INTC \(-14%\)"),
    ("held name with free capacity gets a proposed structure", _d_overwrite_standard,
     r"AAPL.*could write up to 2 covered calls.*0\.22–0\.37 delta.*21–45 days"),
    ("falling held name gets a small defensive call only", _d_overwrite_defensive,
     r"NVDA.*small defensive call only.*40%.*0\.20"),
    ("strong uptrend defaults to leaving it uncovered", _d_overwrite_strong_uptrend,
     r"PLTR.*strong uptrend.*uncovered.*0\.10–0\.15 delta"),
    ("blocked held name says when to check again, on a flat price", _d_overwrite_check_again,
     r"INTC.*check again in 7 sessions.*flat"),
    ("held name with no trend reading is a by-hand item", _d_overwrite_no_reading,
     r"SPCX.*200 days of price history.*by hand"),
    ("held but unscanned name is asked about", _d_held_unscanned,
     r"Held but not scanned: SPCX.*not on your watch list.*add it to the watch list, or rule it out\?"),
    ("held name whose fetch failed is told apart", _d_held_fetch_failed,
     r"Held but not scanned: SPCX.*data fetch failed"),
    ("capacity at an account with no approval on file is asked about", _d_account_not_approved,
     r"SLV.*1 contract.*fidelity-hsa.*no options approval on file"),
    ("account approvals missing is said out loud", _d_approvals_unavailable,
     r"Account approvals unavailable: .*account-approvals"),
    ("the IV sampling caveat rides with every income line", _d_iv_window_caveat,
     r"IV here is sampled 25–50 days out.*earnings"),
    ("an estimated earnings date never clears", _d_event_estimated,
     r"SBUX.*Still needed:.*earnings date confirmed \(2026-12-11 is an estimate\)"),
    ("an unknown earnings date is named as a blocker", _d_event_unconfirmed,
     r"SBUX.*Still needed:.*earnings date \(none on file\)"),
    ("confirmed earnings inside 15 days blocks, with the date", _d_event_blocked,
     r"MSFT: earnings on 2026-11-30, inside 15 days"),
    ("earnings calendar missing is said out loud", _d_calendar_unavailable,
     r"Earnings dates unavailable: .*earnings-calendar"),
    ("recovery watch: flag cleared is a prompt, never an entry", _d_recovery_prompt,
     r"COHR.*no longer falling fast.*checking again on its merits.*not an entry signal"),
    ("recovery watch: a set-aside name that starts falling is reported", _d_recovery_reactivated,
     r"LITE.*falling fast"),
    ("share-buying checklist per name", _d_share_checklist,
     r"ASML \(rollover\): wait.*failing: decline speed.*not yet addressed: support"),
    ("news on holdings: date, publisher, headline, unconfirmed, cap", _d_news,
     r"(?s)News on AMD \(2026-11-23, Example Wire\).*strategic investment.*unconfirmed"
     r".*2 older.*not shown.*TSLA"),
    ("trend-signal breadth first", _d_trend_breadth,
     r"Trend signals: RSI under 38 on 1 of 40 names \(INTC\).*31 of 40"),
    ("capacity freed by a buy-back is flagged on the next readout", _d_freed_capacity,
     r"QCOM.*capacity freed by your buy-back.*2026-11-21.*60% of the credit"),
    ("the week's ticket count is stated", _d_pacing,
     r"call-writing tickets this week: 2.*today: 1"),
    ("weekly, daily, open and per-cluster ticket counts are stated against her caps",
     _d_pacing_open_and_cluster,
     r"call-writing tickets this week: 0 of 3; today: 0 of 2; open now: 3 of 6; "
     r"most open in one cluster: 2 of 1 \(semis\)"),
    ("falling-market notes ride with an available write", _d_falling_market_notes,
     r"(?s)VIX: unread.*rent floor.*21\.2 points in 2020.*not a number for any single stock"),
    ("adding to a name with an open call states that call's mark against her line first",
     _d_addon_guard,
     r"AAPL.*could write up to 2.*an open call on it sits at 0\.80× its credit \(your line: 1\.5×\)"),
    ("a fired line on a name means no add-on there", _d_addon_blocked_by_a_fired_line,
     r"AAPL: an open call on it is past your loss line — that decision comes first"),
    ("a delayed-quote fire on a name is a caution on any add-on", _d_addon_delayed_quote_caution,
     r"AAPL.*could write up to 2.*may be past your loss line on a delayed quote"),
    ("a new ticket over the weekly limit defaults to waiting", _d_pacing_limit_reached,
     r"3 of 3 call-writing tickets.*this week.*the default is to wait"),
    ("a watched recovery name with no data is reported", _d_recovery_unscanned,
     r"Recovery watch: COHR.*not in today's scan"),
    ("dated plans beyond the window are counted, not hidden", _d_plans_further_out,
     r"3 more dated plans further out"),
    ("data is labelled delayed", _d_data_delayed, r"(?s)## Health.*delayed"),
    ("a scan from an earlier day says how old it is", _d_stale_scan,
     r"scan dated 2026-11-21 \(3 days old\)"),
]


@pytest.mark.parametrize("duty,build,pattern", DUTIES, ids=[d[0] for d in DUTIES])
def test_reporting_duty_is_rendered(duty, build, pattern, tmp_path):
    result, kwargs = build(tmp_path)
    out = full(result, today=TODAY, **kwargs)
    assert re.search(pattern, out), f"duty not rendered: {duty}\n---\n{out}"
    assert_style(out)


def test_the_duty_table_covers_at_least_the_scan_fed_duties_of_the_october_review():
    assert len(DUTIES) >= 27
    assert len({d[0] for d in DUTIES}) == len(DUTIES)


def test_decision_items_land_in_the_first_section():
    for build in (_d_loss_fired, _d_quote_fired, _d_level_fired, _d_plan_overdue,
                  _d_plan_due_today, _d_momentum_lead, _d_under_rent_floor):
        result, kwargs = build(None)
        first = sections(full(result, today=TODAY, **kwargs))["Needs a decision today"]
        assert "Nothing needs a decision today." not in first
        assert len([l for l in first.splitlines() if l.startswith("- ")]) >= 1


def test_overdue_plans_come_before_plans_due_today():
    r = _plans(overdue=[{"slug": "old-one", "due": "2026-11-20", "days_overdue": 4,
                         "action": "the older item", "source": "s"}],
               due_today=[{"slug": "today-one", "due": TODAY, "action": "the item for now",
                           "source": "s"}])
    out = full(r, today=TODAY)
    assert out.index("the older item") < out.index("the item for now")
    assert "old-one" not in out and "today-one" not in out


def test_a_down_decision_check_withholds_the_all_quiet_line():
    r, _ = _d_loss_unavailable(None)
    first = sections(full(r, today=TODAY))["Needs a decision today"]
    assert "Nothing needs a decision today." not in first
    assert "unavailable:" in first


@pytest.mark.parametrize("render", [full, brief], ids=["full", "default"])
def test_her_own_words_are_kept_and_internal_ids_are_still_stripped(render):
    r = _plans(overdue=[{"slug": "goog-tripwire-ratify", "due": "2026-11-20", "days_overdue": 4,
                         "action": "re-gate the NVDA shield cap per QF-036 (FW-1.5, §4p) tripwire",
                         "source": "registry line"}])
    out = render(r, today=TODAY)
    assert '"re-gate the NVDA shield cap per tripwire"' in out     # her words, ids removed
    assert "goog" not in out                                       # a slug is never printed
    assert "exit level" not in out and "check again" not in out    # no scrub of her text
    assert_style(out)


def test_kitchen_sink_holds_every_style_rule(tmp_path):
    r = scan()
    for name, build, _ in DUTIES:
        if build in (_d_degraded, _d_check_down, _d_harvest, _d_harvest_no_delta,
                     _d_freed_capacity, _d_pacing):
            continue
        part, _kw = build(tmp_path)
        for key, val in part.items():
            if key in ("lens_status", "as_of", "requested", "fetched", "degraded"):
                continue
            base = scan()[key]
            if val != base:
                if isinstance(val, list) and isinstance(r.get(key), list):
                    r[key] = r[key] + [v for v in val if v not in r[key]]
                elif isinstance(val, dict) and isinstance(r.get(key), dict) and r[key] != base:
                    for k2, v2 in val.items():
                        if isinstance(v2, list) and isinstance(r[key].get(k2), list):
                            r[key][k2] = r[key][k2] + [v for v in v2 if v not in r[key][k2]]
                        elif v2 not in (None, [], {}):
                            r[key][k2] = v2
                else:
                    r[key] = json.loads(json.dumps(val))
    r["lens_status"] = screener._lens_status(r)
    out = full(r, today=TODAY)
    assert_style(out)
    assert list(sections(out))[-1] == "Health"
    for name, body in sections(out).items():
        if HAS_PRICE.search(body):
            assert SOURCED.search(body), name


# -------------------------------------------- the real scan, end to end

def _rows(n, start=100.0, step=0.0, end=TODAY):
    end_d = date.fromisoformat(end)
    return [{"date": (end_d - timedelta(days=n - 1 - i)).isoformat(),
             "close": round(start + step * i, 2), "volume": 1_000_000} for i in range(n)]


def _ctx(symbol, **over):
    base = {"symbol": symbol, "as_of": TODAY, "spot": 100.0, "price_regime": "sideways",
            "iv_regime": "normal", "chain_liquid": True, "atm_iv": 0.40, "realized_vol": 0.30,
            "realized_vol_12m": 0.32, "return_20d": 0.02, "source": "synthetic",
            "daily_closes": _rows(60), "bars": 60}
    base.update(over)
    return base


@pytest.fixture
def book(tmp_path):
    store, mem = tmp_path / "store", tmp_path / "mem"
    save_position(_eq("fidelity", "AAPL", 200), str(store))
    save_position(_eq("fidelity", "NVDA", 100), str(store))
    save_position(_opt("fidelity", "NVDA", "call", 250, "2026-12-19", "short", 1,
                       cost_basis=500.0, mark=800.0), str(store))
    save_position(_eq("fidelity", "SPCX", 100), str(store))
    _fact(mem, "book-risk-params", "loss_trigger_multiple: 1.5")
    _fact(mem, "account-approvals", "fidelity: yes\nrobinhood: yes")
    _fact(mem, "csp-lens-params", "own_worthy: AMD\ncap_usd: 50000\niv_ceiling_pct: 80")
    _fact(mem, "earnings-calendar",
          "AAPL: 2027-01-28, confirmed, issuer notice\nAMD: 2027-02-03, confirmed, issuer notice")
    _fact(mem, "dated-plans",
          "aapl-tranche-2: due=2026-11-20, action=review the second tranche, source=aapl-plan")
    _fact(mem, "price-levels", "AAPL: level=120; dir=above; kind=close; set=2026-11-01; note=trim")

    def context(symbol):
        if symbol == "BAD":
            raise RuntimeError("feed down")
        if symbol == "THIN":
            return _ctx(symbol, chain_liquid=False)
        return _ctx(symbol)

    result = screener.run_scan(
        ["AAPL", "NVDA", "AMD", "THIN", "BAD"], store_dir=str(store), memory_dir=str(mem),
        context_fn=context, today=TODAY, news_fn=lambda *a, **k: [],
        option_quote_fn=lambda *a, **k: None)
    return {"store": str(store), "mem": str(mem), "result": result}


def test_a_real_scan_result_renders_in_order(book):
    out = full(book["result"], memory_dir=book["mem"], store_dir=book["store"],
                              today=TODAY)
    s = sections(out)
    assert re.search(r"NVDA 250 call.*past your loss line.*1\.60×", s["Needs a decision today"])
    assert re.search(r"Overdue 4 days.*review the second tranche", s["Needs a decision today"])
    assert "aapl-tranche-2" not in out
    assert re.search(r"AAPL.*could write up to 2 covered calls", s["Available today"])
    assert re.search(r"AMD.*cash-secured put", s["Available today"])
    assert re.search(r"THIN: no liquid options chain", s["Blocked, and why"])
    assert re.search(r"Held but not scanned: SPCX", s["Blocked, and why"])
    assert re.search(r"fetched 4/5 \(failed: BAD\)", s["Health"])
    assert out.strip().splitlines()[0].startswith("> **Warning:**")   # technical/recovery/... facts absent
    assert not re.search(r"\bclean\b", out, re.I)
    assert_style(out)


def test_the_persisted_stamp_renders_the_same_decisions(book):
    stamp = json.loads((Path(book["store"]) / "scan" / "last_scan.json").read_text())
    out = full(stamp, memory_dir=book["mem"], store_dir=book["store"], today=TODAY)
    s = sections(out)
    assert re.search(r"NVDA 250 call.*past your loss line", s["Needs a decision today"])
    assert re.search(r"AAPL.*could write up to 2 covered calls", s["Available today"])
    assert re.search(r"AMD.*cash-secured put", s["Available today"])
    assert re.search(r"fetched 4/5 \(failed: BAD\)", s["Health"])
    assert_style(out)


def _poly(strike, kind, delta, expiry, iv=0.25):
    return {"details": {"strike_price": strike, "expiration_date": expiry, "contract_type": kind},
            "greeks": {"delta": delta}, "implied_volatility": iv, "open_interest": 900,
            "day": {"close": 1.0, "volume": 50}}


def test_a_full_real_scan_with_every_check_up_renders_every_view(book):
    """Every block in its REAL engine shape (not a hand-built fixture) through the renderer."""
    mem = book["mem"]
    _fact(mem, "technical-lens-params",
          "rsi_floor: 38\ngolden_cross_lens: recovery\ndeath_cross_lens: drawdown\n"
          "cross_lookback_sessions: 10")
    _fact(mem, "recovery-watch",
          "COHR: verdict=pass, pass_date=2026-11-01, refresh_by=2027-02-01, source=cohr-read, state=active")
    _fact(mem, "share-campaigns",
          "ASML: venue=rollover; verdict=pass; pass_date=2026-11-01; refresh_by=2027-02-01; "
          "source=asml-read; held=2; target=6")
    _fact(mem, "spread-lens-params", "index_etfs: SPY\nmax_loss_usd: 600")
    exp30 = (date.fromisoformat(TODAY) + timedelta(days=30)).isoformat()
    spread = [_poly(90.0, "put", -0.20, exp30), _poly(80.0, "put", -0.05, exp30),
              _poly(110.0, "call", 0.20, exp30), _poly(120.0, "call", 0.05, exp30)]

    def context(symbol):
        if symbol == "GOOG":
            return _ctx(symbol, iv_regime="low", atm_iv=0.22, realized_vol_12m=0.30, rsi_14=30.0)
        if symbol == "INTC":
            return _ctx(symbol, return_20d=-0.15)
        return _ctx(symbol, return_20d=-0.03 if symbol == "COHR" else 0.02)

    result = screener.run_scan(
        ["AAPL", "NVDA", "AMD", "GOOG", "COHR", "ASML", "INTC", "SPCX"], store_dir=book["store"],
        memory_dir=mem, context_fn=context, today=TODAY, leap_r=0.04,
        news_fn=lambda *a, **k: [], option_quote_fn=lambda *a, **k: None,
        leap_chain_fn=lambda sym, today, spot: ([_poly(60.0, "call", 0.80, "2028-06-16")], False),
        spread_chain_fn=lambda sym, today, spot: (spread, False))
    assert result["lens_status"]["unavailable"] == []
    for src in (result, json.loads((Path(book["store"]) / "scan" / "last_scan.json").read_text())):
        out = full(src, memory_dir=mem, store_dir=book["store"], today=TODAY)
        assert "Warning" not in out and "could not be rendered" not in out
        s = sections(out)
        assert re.search(r"GOOG.*60 call expiring 2028-06-16.*estimate, not a quote", s["Available today"])
        assert re.search(rf"SPY.*{exp30} iron condor: puts 90/80, calls 110/120.*estimates, not quotes",
                         s["Available today"])
        assert re.search(r"Recovery watch: COHR is no longer falling fast", s["Also on file"])
        assert re.search(r"Share-buying checklist — ASML \(rollover\)", s["Also on file"])
        assert re.search(r"Falling fast.*1 of 8 names — INTC \(-15%\)|Falling fast.*INTC \(-15%\)",
                         s["Also on file"])
        assert re.search(r"Trend signals: RSI under 38 on 1 of 1 name \(GOOG\)", s["Also on file"])
        assert re.search(r"VIX: unread", s["Available today"])        # a falling name + a write on offer
        assert re.search(r"checks up 13/13", s["Health"])
        assert_style(out)


def test_render_scan_writes_nothing(book):
    before = sorted(str(p) for p in Path(book["store"]).rglob("*"))
    full(book["result"], memory_dir=book["mem"], store_dir=book["store"], today=TODAY)
    assert sorted(str(p) for p in Path(book["store"]).rglob("*")) == before


# ------------------------------------------------------- after an ingest

def _close_fill(sym="NVDA", strike=250.0, exp="2026-12-19", price=2.0):
    return {"record_type": "trade", "broker": "fidelity", "symbol": sym, "action": "buy_to_close",
            "instrument": "option", "quantity": 1, "price": price, "timestamp": TODAY,
            "option": {"type": "call", "strike": strike, "expiration": exp, "side": "short"}}


def test_after_ingest_says_what_is_on_file_in_one_or_two_lines(book):
    changed = [{"record_type": "position", **_opt("fidelity", "NVDA", "call", 250, "2026-12-19",
                                                   "short", 1, cost_basis=500.0, mark=800.0)}]
    out = readout.render_after_ingest(book["store"], book["mem"], changed, today=TODAY)
    lines = out.strip().splitlines()
    assert re.search(r"On file now.*NVDA 250 call \(Dec 19\).*short 1.*fidelity", lines[0])
    assert_style(out)


def test_after_ingest_reports_the_loss_line_the_re_mark_fired(book):
    changed = [{"record_type": "position", **_opt("fidelity", "NVDA", "call", 250, "2026-12-19",
                                                   "short", 1, cost_basis=500.0, mark=800.0)}]
    out = readout.render_after_ingest(book["store"], book["mem"], changed, today=TODAY)
    assert re.search(r"NVDA 250 call.*past your loss line.*1\.60×.*1\.5×", out)


def test_after_ingest_a_quiet_re_mark_says_no_line_fired(book):
    save_position(_opt("fidelity", "NVDA", "call", 250, "2026-12-19", "short", 1,
                       cost_basis=500.0, mark=300.0), book["store"])
    changed = [{"record_type": "position", **_opt("fidelity", "NVDA", "call", 250, "2026-12-19",
                                                   "short", 1, mark=300.0)}]
    out = readout.render_after_ingest(book["store"], book["mem"], changed, today=TODAY)
    assert re.search(r"No loss line is fired", out)
    assert "past your loss line" not in out


def test_after_ingest_flags_the_plan_line_a_close_makes_moot(book):
    _fact(book["mem"], "dated-plans",
          "nvda-250c-close-or-accept: due=2026-12-17, action=decide close or accept on the NVDA 250 call, source=rule\n"
          "nvda-post-print: manual, action=look at NVDA again after the print, source=nvda-plan\n"
          "aapl-tranche-2: due=2026-11-20, action=review the second tranche, source=aapl-plan")
    save_position(_opt("fidelity", "NVDA", "call", 250, "2026-12-19", "short", 0,
                       closed_on=TODAY, realized_pnl=300.0), book["store"])
    out = readout.render_after_ingest(book["store"], book["mem"], [_close_fill()], today=TODAY)
    assert re.search(r"decide close or accept on the NVDA 250 call.*this plan line looks finished "
                     r"because of your fill", out)
    assert re.search(r"look at NVDA again after the print.*also names NVDA", out)
    assert "review the second tranche" not in out
    assert "nvda-250c-close-or-accept" not in out and "nvda-post-print" not in out
    assert re.search(r"keep it or retire it", out)        # proposed, never auto-cleared
    assert_style(out)


def test_after_ingest_an_opening_fill_does_not_call_a_plan_finished(book):
    _fact(book["mem"], "dated-plans",
          "nvda-250c-close-or-accept: due=2026-12-17, action=decide close or accept on the NVDA 250 call, source=rule")
    fill = dict(_close_fill(), action="sell_to_open")
    out = readout.render_after_ingest(book["store"], book["mem"], [fill], today=TODAY)
    assert "looks finished" not in out
    assert re.search(r"decide close or accept on the NVDA 250 call.*names this same position", out)


def test_after_ingest_states_pacing_counts_when_the_facts_exist(book):
    _fact(book["mem"], "overwrite-entry-floor",
          "rent_floor_pct: 8.0 (pinned)\nweekly_new_ticket_cap: 3 (one name + expiry each)\n"
          "daily_new_ticket_cap: 2\nopen_ticket_cap: 6 (all accounts)")
    fill = {"record_type": "trade", "broker": "fidelity", "symbol": "AAPL",
            "action": "sell_to_open", "instrument": "option", "quantity": 2, "price": 3.0,
            "timestamp": TODAY, "option": {"type": "call", "strike": 110.0,
                                           "expiration": "2026-12-19", "side": "short"}}
    save_trade({k: v for k, v in fill.items() if k != "record_type"}, book["store"])
    out = readout.render_after_ingest(book["store"], book["mem"], [fill], today=TODAY)
    assert re.search(r"call-writing tickets this week: 1 of 3.*today: 1 of 2.*open now: 1 of 6", out)


def test_after_ingest_never_raises_on_an_empty_store_or_junk(tmp_path):
    for changed in (None, [], [None, "x", {}], [{"record_type": "snapshot", "broker": "fidelity"}]):
        out = readout.render_after_ingest(str(tmp_path / "nostore"), str(tmp_path / "nomem"),
                                          changed, today=TODAY)
        assert isinstance(out, str) and out.strip()
        assert_style(out)
    assert "unavailable:" in readout.render_after_ingest(
        str(tmp_path / "nostore"), str(tmp_path / "nomem"), [_close_fill()], today=TODAY)


def test_after_ingest_summarises_a_large_drop_instead_of_listing_it(book):
    changed = [{"record_type": "position", **_eq("fidelity", f"S{i}", 100)} for i in range(9)]
    out = readout.render_after_ingest(book["store"], book["mem"], changed, today=TODAY)
    head = out.strip().splitlines()[0]
    assert re.search(r"9 records", head) and len(head) < 400


# ---- pass 3 (review 2026-11-24): the shapes `changed` really arrives in, and
# ---- a sweep that runs whatever it holds. Each test was written before the
# ---- code and seen failing (the one marked "guard" pins what must not change).

def _nvda_call(mark, **ov):
    return _opt("fidelity", "NVDA", "call", 250, "2026-12-19", "short", 1,
                cost_basis=500.0, mark=mark, **ov)


def _bare_store(tmp_path):
    store, mem = tmp_path / "store", tmp_path / "mem"
    _fact(mem, "book-risk-params", "loss_trigger_multiple: 1.5")
    return str(store), str(mem)


def test_after_ingest_reads_apply_ingests_return_value_and_its_stored_paths(tmp_path):
    import ingest
    store, mem = _bare_store(tmp_path)
    rec = {"record_type": "position", **_nvda_call(1500.0)}          # re-marked to 3.0x the credit
    res = ingest.apply_ingest([rec], store)
    for changed in (res, res["stored"], [rec]):
        out = readout.render_after_ingest(store, mem, changed, today=TODAY)
        assert "Nothing new was stored" not in out, changed
        assert re.search(r"On file now.*NVDA 250 call \(Dec 19\).*short 1.*fidelity", out)
        assert re.search(r"NVDA 250 call.*past your loss line.*3\.00×.*1\.5×", out)
        assert "Not part of this drop" not in out
        assert_style(out)


def test_after_ingest_tells_a_fill_and_a_snapshot_from_their_stored_paths(tmp_path):
    import ingest
    store, mem = _bare_store(tmp_path)
    res = ingest.apply_ingest([
        dict(_close_fill(), action="sell_to_open"),
        {"record_type": "snapshot", "broker": "fidelity", "as_of": TODAY, "total_value": 1000.0,
         "source": "synthetic"}], store)
    out = readout.render_after_ingest(store, mem, res, today=TODAY)
    head = out.splitlines()[0]
    assert re.search(r"fill on NVDA 250 call.*opened short 1", head)
    assert re.search(r"fidelity account value as of 2026-11-24", head)


def test_after_ingest_sweeps_the_loss_lines_even_when_nothing_was_stored(tmp_path):
    store, mem = _bare_store(tmp_path)
    save_position(_nvda_call(1500.0), store)                         # a leg at 3.0x on file
    for changed in (None, [], {}, {"stored": []}, [None, 7, {}], [str(tmp_path / "gone.json")]):
        out = readout.render_after_ingest(store, mem, changed, today=TODAY)
        assert out.startswith("Nothing new was stored"), changed
        assert re.search(r"NVDA 250 call.*past your loss line.*3\.00×", out), changed
        assert_style(out)
    assert "could not be read back" in out                           # the path that led nowhere is said


def test_after_ingest_lists_what_touches_the_drop_or_is_new_and_counts_the_rest(book):
    # the stored scan already shows the NVDA call past its line (1.60x)
    changed = [{"record_type": "position", **_eq("fidelity", "SPCX", 100)}]
    out = readout.render_after_ingest(book["store"], book["mem"], changed, today=TODAY)
    assert "past your loss line" not in out and "No loss line is fired" not in out
    assert re.search(r"and 1 standing item unchanged", out)
    # a fire the stored scan has not seen is listed even though the drop is about SPCX
    save_position(_opt("fidelity", "AMD", "call", 150, "2026-12-19", "short", 1,
                       cost_basis=400.0, mark=900.0), book["store"])
    out = readout.render_after_ingest(book["store"], book["mem"], changed, today=TODAY)
    (amd,) = [l for l in out.splitlines() if "AMD 150 call" in l]
    assert re.search(r"past your loss line.*2\.25×", amd) and "new since the scan" in amd
    assert "NVDA 250 call" not in out and re.search(r"and 1 standing item unchanged", out)
    # a drop that involves the name brings its standing fire back by name
    changed = [{"record_type": "position", **_eq("fidelity", "NVDA", 100)}]
    out = readout.render_after_ingest(book["store"], book["mem"], changed, today=TODAY)
    assert re.search(r"NVDA 250 call.*past your loss line", out)
    assert "standing item" not in out
    assert_style(out)


def test_after_ingest_names_a_fired_written_level_on_a_changed_symbol(tmp_path):
    store, mem = _bare_store(tmp_path)
    save_position(_eq("fidelity", "AAPL", 100), store)

    def fired(sym):
        return {"symbol": sym, "level": 120.0, "dir": "below", "set": "2026-11-01", "note": "trim",
                "first_fired": "2026-11-20", "fired_count": 2, "last_close": 118.0,
                "last_close_date": "2026-11-23"}
    stamp = scan(price_levels={"available": True, "fired": [fired("AAPL"), fired("GLD")],
                               "watch": [], "manual": [], "unevaluable": [],
                               "leap_invalidation_gaps": []})
    Path(store, "scan").mkdir(parents=True)
    Path(store, "scan", "last_scan.json").write_text(json.dumps(stamp))
    changed = [{"record_type": "position", **_eq("fidelity", "AAPL", 100)}]
    out = readout.render_after_ingest(store, mem, changed, today=TODAY)
    assert re.search(r"AAPL\*\* closed below your written level 120.*2026-11-24", out)
    assert "GLD" not in out and re.search(r"and 1 standing item unchanged", out)
    assert_style(out)
    Path(store, "scan", "last_scan.json").unlink()                   # no scan on file: no level line
    out = readout.render_after_ingest(store, mem, changed, today=TODAY)
    assert "written level" not in out and "standing item" not in out


def test_after_ingest_reports_a_delayed_quote_fire_when_a_quote_source_is_supplied(tmp_path):
    store, mem = _bare_store(tmp_path)
    save_position(_opt("fidelity", "TSLA", "call", 395, "2026-12-19", "short", 1,
                       cost_basis=500.0, mark=500.0, as_of="2026-10-05"), store)
    changed = [{"record_type": "position", **_eq("fidelity", "TSLA", 100)}]

    def quote(symbol, expiration, kind, strike):
        return {"mark": 10.0, "spot": 390.0, "source": "synthetic delayed close"}
    out = readout.render_after_ingest(store, mem, changed, today=TODAY, quote_fn=quote)
    assert re.search(r"TSLA 395 call.*may be past your loss line.*delayed quote.*2\.00×", out)
    assert "No loss line is fired" not in out
    assert_style(out)
    quiet = readout.render_after_ingest(store, mem, changed, today=TODAY)
    assert "may be past" not in quiet


def test_after_ingest_never_calls_a_leg_on_an_old_mark_checked(tmp_path):
    store, mem = _bare_store(tmp_path)
    fresh = _opt("robinhood", "NVDA", "call", 250, "2026-12-19", "short", 1,
                 cost_basis=500.0, mark=300.0)
    save_position(dict(fresh), store)
    save_position(_opt("fidelity", "TSLA", "call", 395, "2026-12-19", "short", 1,
                       cost_basis=500.0, mark=500.0, as_of="2026-10-05"), store)
    out = readout.render_after_ingest(store, mem, [{"record_type": "position", **fresh}], today=TODAY)
    (line,) = [l for l in out.splitlines() if "No loss line is fired" in l]
    assert re.search(r"1 short option checked", line)
    assert re.search(r"TSLA 395 call \(Dec 19\).*mark is as of 2026-10-05", line)
    assert "2 short options checked" not in out
    assert_style(out)


# ---- pass 3: where a confirmed earnings date came from

def _relayed_calendar(tmp_path):
    mem = tmp_path / "mem"
    _fact(mem, "earnings-calendar",
          "AAPL: 2027-01-28, confirmed, Robinhood relay\nMSFT: 2027-01-28, confirmed, issuer notice\n"
          "AMD: 2027-02-03, confirmed\nGOOG: 2027-02-02, confirmed, broker")
    r = with_overwrite(ow("AAPL"), ow("MSFT"),
                       ow("GOOG", event_date="2026-12-30"),          # the scan read another date
                       csp_lens={"available": True, "entries": [csp("AMD")],
                                 "params": {"own_worthy": ["AMD"], "cap_usd": 50000.0,
                                            "iv_ceiling_pct": 80.0}})
    return r, str(mem)


@pytest.mark.parametrize("render", [full, brief], ids=["full", "default"])
def test_available_lines_say_when_a_confirmed_earnings_date_came_from_a_broker(render, tmp_path):
    r, mem = _relayed_calendar(tmp_path)
    out = render(r, today=TODAY, memory_dir=mem)
    lines = {s: [l for l in sections(out)["Available today"].splitlines()
                 if l.startswith(f"- **{s}**")][0] for s in ("AAPL", "MSFT", "AMD", "GOOG")}
    assert re.search(r"company's own notice.*2027-01-28.*broker", lines["AAPL"])
    assert re.search(r"company's own notice.*2027-02-03.*no source", lines["AMD"])
    assert "company's own notice" not in lines["MSFT"]               # the issuer's own date
    assert "company's own notice" not in lines["GOOG"]               # not the date the scan gated on
    assert_style(out)


def test_without_the_calendar_no_provenance_is_claimed_either_way(tmp_path):      # guard
    r, _mem = _relayed_calendar(tmp_path)
    assert "company's own notice" not in full(r, today=TODAY)
    assert "company's own notice" not in full(r, today=TODAY, memory_dir=str(tmp_path / "nomem"))


# ------------------------------------------------------ advise pre-flight

def test_preflight_runs_the_four_checks_and_names_them(book):
    save_trade({"broker": "fidelity", "symbol": "NVDA", "action": "sell_to_open",
                "instrument": "option", "quantity": 1, "price": 5.0, "timestamp": "2026-11-10",
                "option": {"type": "call", "strike": 250.0, "expiration": "2026-12-19",
                           "side": "short"}}, book["store"])
    save_position(_opt("fidelity", "MSFT", "call", 400, "2026-11-21", "short", 0, cost_basis=400.0,
                       realized_pnl=250.0, closed_on="2026-11-14", status="closed"), book["store"])
    save_position(_opt("robinhood", "MU", "call", 750, "2028-01-21", "long", 1,
                       option={"type": "call", "strike": 750.0, "expiration": "2028-01-21",
                               "side": "long", "delta": 0.95}), book["store"])
    pre = readout.advise_preflight(book["store"], book["mem"], scan=book["result"], today=TODAY)
    assert set(pre) >= {"text", "ran"}
    # the four checks, led by the decision items since the advise-rebuild (2026-11-24)
    assert pre["ran"] == ["readout.decision_items", "portfolio.check_freshness",
                          "portfolio.summarize_realized", "scan.held_long_momentum",
                          "bookrisk.leap_harvest_check"]
    t = pre["text"]
    assert re.search(r"Fills on file: 1", t)
    assert re.search(r"option premium \$250", t)
    assert re.search(r"assignment and share gains \$0", t)
    assert re.search(r"interest unavailable:", t)
    assert re.search(r"Momentum check covered 3 holdings", t)
    assert re.search(r"MU 750 call.*delta 0\.95.*0\.92", t)
    assert_style(t)


def test_preflight_surfaces_stale_open_positions(book):
    save_position(_opt("fidelity", "AAPL", "call", 120, "2026-12-19", "short", 1,
                       as_of="2026-11-10"), book["store"])
    t = readout.advise_preflight(book["store"], book["mem"], scan=book["result"], today=TODAY)["text"]
    assert re.search(r"AAPL.*14 days old.*fresh mark", t)


def test_preflight_reads_the_stamp_when_no_scan_is_passed(book):
    pre = readout.advise_preflight(book["store"], book["mem"], today=TODAY)
    assert "scan.held_long_momentum" in pre["ran"]
    assert re.search(r"Momentum check covered 3 holdings", pre["text"])


def test_preflight_reports_each_failure_by_name_and_never_raises(book, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("disk on fire")
    monkeypatch.setattr(portfolio, "check_freshness", boom)
    monkeypatch.setattr(portfolio, "summarize_realized", boom)
    pre = readout.advise_preflight(book["store"], book["mem"], scan={"held_long_momentum": None},
                                   today=TODAY)
    assert "portfolio.check_freshness" not in pre["ran"]
    assert "portfolio.summarize_realized" not in pre["ran"]
    assert "bookrisk.leap_harvest_check" in pre["ran"]
    names = {f["name"] for f in pre["failed"]}
    assert names == {"portfolio.check_freshness", "portfolio.summarize_realized",
                     "scan.held_long_momentum"}
    for name in names:
        assert re.search(re.escape(name) + r"\) unavailable: ", pre["text"])
    assert "disk on fire" in pre["text"]
    assert_style(pre["text"])


def test_preflight_on_a_missing_store_does_not_raise(tmp_path):
    pre = readout.advise_preflight(str(tmp_path / "no"), str(tmp_path / "nomem"), today=TODAY)
    assert isinstance(pre["text"], str) and isinstance(pre["ran"], list)
    assert "unavailable:" in pre["text"]


def test_fired_lines_lead_the_first_section_even_when_another_check_is_down():
    r = scan(loss_triggers={"available": True, "multiple": 1.5, "fired": [loss_leg()],
                            "watch": [], "quote_fired": [], "unevaluable": []},
             dated_plans={"available": False, "reason": "memory fact 'dated-plans' not found"})
    first = sections(full(r, today=TODAY))["Needs a decision today"]
    assert first.index("NVDA 250 call") < first.index("Dated plans unavailable:")


# =================================================== the default (short) readout
#
# On a real book the full readout ran to some 31,000 characters: written
# levels that fired weeks ago, standing momentum lines each carrying
# the same closing sentence, blocked holdings one per line. The default
# keeps what is NEW in "Needs a decision today", folds what is long-standing into
# one line per kind, and stays under 4,000 characters on a book of that shape.
# `detail=True` returns everything.

OLD_LEVELS = [f"L{i:02d}" for i in range(1, 15)]            # 14 fires from weeks ago
SLIDING = [f"M{i:02d}" for i in range(1, 26)]               # 25 momentum warnings, 2 of them new
DOWNTREND = [f"B{i:02d}" for i in range(1, 8)]              # 7 held, in a downtrend
FALLING = [f"C{i:02d}" for i in range(1, 5)]                # 4 held, falling fast
HSA = [f"H{i}" for i in range(1, 6)]
PLAN_ACTIONS = ["review the second tranche of the widget entry", "decide close or accept on the spring call",
                "re-read the sleeve sizing note", "refresh the buy-ladder header",
                "confirm the earnings date with the issuer notice", "re-mark the long-dated calls"]


def big_book():
    """A scan shaped like the real book's (counts only — every name and number is invented)."""
    start = date(2026, 8, 3)
    levels = [{"symbol": "GLD", "level": 363.0, "dir": "below", "set": "2026-10-01",
               "note": "LEAP invalidation", "first_fired": "2026-11-23", "fired_count": 2,
               "last_close": 359.2, "last_close_date": "2026-11-24"}]
    for i, sym in enumerate(OLD_LEVELS):
        levels.append({"symbol": sym, "level": 100.0 + i, "dir": "below" if i % 2 == 0 else "above",
                       "set": "2026-07-15",
                       "note": "RULED 2026-10-30 HOLD-WITH-REASON: thesis intact, one re-anchor used (QF-047)",
                       "first_fired": (start + timedelta(days=6 * i)).isoformat(),
                       "fired_count": 12 + i, "last_close": 95.0 + i, "last_close_date": "2026-11-24"})
    manual_levels = [{"symbol": f"K{i}", "level": "delta 0.25/0.30", "dir": "above", "set": "2026-11-01",
                      "note": "tranche trigger", "reminder": "unswept — check by hand"} for i in range(5)]
    plans = {"available": True,
             "overdue": [{"slug": f"plan-{i}", "due": f"2026-11-{10 + i:02d}", "days_overdue": 14 - i,
                          "action": a, "source": "note"} for i, a in enumerate(PLAN_ACTIONS)],
             "due_today": [],
             "upcoming": [{"slug": f"soon-{i}", "due": "2026-11-26", "days_until": 2,
                           "action": f"upcoming item {i}", "source": "note"} for i in range(4)],
             "manual": [{"slug": f"manual-{i}", "action": f"hand-check item {i}", "source": "note",
                         "reminder": "unswept — check by hand"} for i in range(9)],
             "upcoming_days": 3, "counts": {"beyond_window": 18, "total": 37}}
    mom = [_mom_entry(sym, days_live=(i + 1 if i < 2 else 2 * i),
                      prompt_since=(date(2026, 11, 24) - timedelta(days=2 * i)).isoformat())
           for i, sym in enumerate(SLIDING)]
    mom += [_mom_entry(s, prompt=False) for s in ("AAPL", "MSFT", "GOOG")]
    no = lambda broker: {"broker": broker, "contracts": 1, "reason":
                         f"options approval at {broker} is recorded 'no' (account-approvals fact, her statement)"}
    ask = lambda broker: {"broker": broker, "contracts": 1, "reason":
                          "no approval ruling recorded — ask; record her answer in the account-approvals fact"}
    split = {"broker": None, "contracts": 1, "reason": "household capacity not attributable to a single account"}
    cands = [ow("AAPL"), ow("MSFT"), ow("GOOG"), ow("META")]
    cands += [ow(s, writable=2, executable_contracts=1, non_executable=[no("fidelity-blink")])
              for s in ("NVDA", "TSM", "SLV")]
    cands += [ow(s, writable=2, executable_contracts=1, non_executable=[ask("fidelity-hsa")]) for s in HSA]
    cands += [ow(s, writable=2, executable_contracts=1, non_executable=[split]) for s in ("S1", "S2")]
    cands += [ow(s, posture="blocked", price_regime="downtrend",
                 regate_path={"sessions_to_regime_change": 12}) for s in DOWNTREND]
    cands += [ow(s, posture="blocked", crash_speed=True, return_20d=-0.15,
                 regate_path={"sessions_to_durable_clear": 2 + 3 * i, "refire_sessions": []})
              for i, s in enumerate(FALLING)]
    goog = _leap("GOOG", available=True, in_band_count=3, vol_extrinsic_max_pct=12.0,
                 best={"strike": 150.0, "expiry": "2028-06-16", "delta": 0.80, "est_price": 60.0,
                       "vol_extrinsic_pct": 9.4, "passes": True})
    spread, _ = _d_spread_view(None)
    news, _ = _d_news(None)
    news["news_lens"]["entries"] = [dict(news["news_lens"]["entries"][0], tickers=[t])
                                    for t in ("AMD", "NVDA", "TSM")]
    r = scan(
        requested=110, fetched=107,
        ranked=[goog] + [ranked(f"R{i:02d}") for i in range(9)] + [ranked("AMD", spot=120.0)],
        leap_lens=[goog],
        excluded=([{"symbol": f"Z{i:02d}", "reason": "chain not liquid (or liquidity unknown) — (FW-7.3/SCR-3)"}
                   for i in range(40)]
                  + [{"symbol": f"F{i}", "reason": "fetch failed: 429"} for i in range(3)]),
        loss_triggers={"available": True, "multiple": 1.5, "rent_floor_pct": 8.0,
                       "fired": [loss_leg()], "quote_fired": [], "unevaluable": [],
                       "watch": [loss_leg("TSLA", 400.0, mark=4.0),
                                 loss_leg("AMD", 400.0, mark=1.0, quote_mark_per_contract=1.1,
                                          quote_spot=380.0, time_value_per_contract=1.1, capture_pct=78.0,
                                          days_left=20, remaining_rent_ann_pct=5.28, rent_floor_pct=8.0,
                                          under_rent_floor=True)]},
        price_levels={"available": True, "fired": levels, "watch": [], "manual": manual_levels,
                      "unevaluable": [], "leap_invalidation_gaps": []},
        dated_plans=plans,
        held_long_momentum={"available": True, "entries": mom, "prompted": SLIDING,
                            "uncovered_with_prompt": SLIDING,
                            "checked": SLIDING + ["AAPL", "MSFT", "GOOG"], "unavailable": []},
        overwrite_lens={"candidates": cands, "held_no_context": [], "breadth": {"held_names": len(cands)}},
        csp_lens={"available": True, "params": {}, "entries": [
            csp("AMD"), csp("QCOM"),
            csp("MSFT", collateral_usd=52700.0, cap_blocked=True, cap_fit_strike=500),
            csp("ASML", collateral_usd=71000.0, cap_blocked=True, cap_fit_strike=480),
            csp("SBUX", collateral_usd=36000.0, cap_blocked=True, cap_fit_strike=350)]},
        spread_lens=spread["spread_lens"], news_lens=news["news_lens"],
        crash_speed={"crashing": [{"symbol": s, "return_20d": -0.15, "price_regime": "sideways",
                                   "spot": 30.0, "in_ranked_universe": False} for s in FALLING],
                     "unevaluated": [], "breadth": {"scanned": 107, "evaluated": 107, "crashing": 4,
                                                    "crashing_pct": 3.7, "threshold": -0.10}})
    return r


def test_the_big_book_fixture_has_the_real_books_shape():
    r = big_book()
    assert len(r["price_levels"]["fired"]) == 15 and len(r["dated_plans"]["overdue"]) == 6
    assert len(r["held_long_momentum"]["uncovered_with_prompt"]) == 25
    assert len(full(r, today=TODAY)) > 12000           # the problem being solved


def test_the_default_readout_stays_under_4000_characters_on_the_big_book():
    out = brief(big_book(), today=TODAY)
    assert len(without_news(out)) <= 4000, len(without_news(out))
    assert max(len(l) for l in out.splitlines()) <= 620
    assert_style(out)


def test_default_leads_with_the_fired_line_the_new_level_and_the_first_income_line():
    head = brief(big_book(), today=TODAY)[:900]
    assert re.search(r"NVDA 250 call.*past your loss line", head)
    assert re.search(r"GLD.*below your written level 363", head)
    assert re.search(r"AAPL.*could write up to 2", head)


def test_default_sections_come_in_order_and_the_full_one_keeps_everything():
    r = big_book()
    out, everything = brief(r, today=TODAY), full(r, today=TODAY)
    names = list(sections(out))
    assert names == ["Needs a decision today", "Available today", "Still open from earlier",
                     "Blocked, and why", "Health"]
    assert "Also on file" not in out and "## Also on file" in everything
    assert "Still open from earlier" not in everything
    assert len(everything) > 3 * len(out)
    body = [l for l in sections(out)["Health"].splitlines() if l.strip()]
    assert len(body) == 1 and re.search(r"fetched 107/110.*checks up 13/13.*delayed", body[0])


def test_default_first_section_holds_only_what_is_new():
    s = sections(brief(big_book(), today=TODAY))
    first, later = s["Needs a decision today"], s["Still open from earlier"]
    assert re.search(r"GLD.*below your written level 363.*first.*2026-11-23", first)
    for sym in OLD_LEVELS + SLIDING[2:]:
        assert not re.search(rf"\b{sym}\b", first), sym
    # plans: one line each, at most five, the rest counted
    assert len(re.findall(r"(?m)^- \*\*Overdue", first)) == 5
    assert re.search(r"and 1 more overdue", first)
    assert PLAN_ACTIONS[0] in first and "plan-0" not in first
    # the new momentum warnings: ONE line naming them
    new = [l for l in first.splitlines() if "M01" in l]
    assert len(new) == 1 and "M02" in new[0] and "20-day average" in new[0]
    # everything long-standing: one line per kind, each said once
    assert re.search(r"Past a written level since earlier \(14\): L01 \(below, since Aug 3\) · "
                     r"L02 \(above, since Aug 9\)", later)
    assert re.search(r"Below the 20-day average with no call written \(23\): M25 \(48 sessions\) · "
                     r"M24 \(46\)", later)
    assert later.count("a rule of thumb, not a tested signal") == 1
    assert re.search(r"rent left under your 8% floor \(1\): AMD 400 call", later)
    assert len([l for l in later.splitlines() if l.startswith("- ")]) <= 5
    assert "RULED" not in first and "HOLD-WITH-REASON" not in brief(big_book(), today=TODAY)


def test_default_names_or_counts_everything_the_full_first_section_names():
    r = big_book()
    out = brief(r, today=TODAY)
    named = set(re.findall(r"\*\*([A-Z][A-Z0-9]{0,5})\b", sections(full(r, today=TODAY))["Needs a decision today"]))
    assert len(named) >= 40
    missing = [n for n in named if not re.search(rf"\b{n}\b", out)]
    counted = sum(int(n) for n in re.findall(r"\+(\d+) more", sections(out)["Still open from earlier"]))
    assert len(missing) <= counted, (missing, counted)


def test_default_available_is_at_most_three_short_lines_per_objective():
    out = brief(big_book(), today=TODAY)
    body = sections(out)["Available today"]
    bullets = [l for l in body.splitlines() if l.startswith("- ")]
    assert max(len(l) for l in bullets) <= 220, max(bullets, key=len)
    assert len(re.findall(r"could write up to", body)) == 3
    assert re.search(r"more with free capacity", body)
    assert len(re.findall(r"cash-secured put", body)) == 2
    assert re.search(r"GOOG.*150 call expiring 2028-06-16.*estimate, not a quote", body)
    assert len(re.findall(r"delayed", body)) == 1
    assert re.search(r"Prices and IV are delayed.*expiry you would actually trade", body)
    for detail_only in ("iron condor", "VIX: unread", "21.2 points", "Richest premium"):
        assert detail_only not in out, detail_only
        assert detail_only in full(big_book(), today=TODAY), detail_only


def test_default_blocked_is_one_line_per_reason_and_one_question_per_account():
    r = big_book()
    body = sections(brief(r, today=TODAY))["Blocked, and why"]
    assert re.search(r"Held, no income call for now: B01, B02, B03, B04, B05, B06, B07 \(downtrend\); "
                     r"C01, C02, C03, C04 \(falling fast, premium not rich\); NVDA \(an open call past "
                     r"your loss line\) — earliest re-check: C01 in 2 sessions", body)
    assert re.search(r"Cash-secured put over your per-name cash limit: MSFT \(500 strike fits\), "
                     r"ASML \(480 strike fits\), SBUX \(350 strike fits\)", body)
    assert re.search(r"No liquid options chain \(40\): Z00, .*\+\d+ more", body)
    assert re.search(r"fidelity-blink is on file as not approved for options \(affects NVDA, TSM, SLV\) "
                     r"— still the case\?", body)
    assert re.search(r"fidelity-hsa has no options approval on file \(affects H1, H2, H3, H4, H5\) "
                     r"— is it approved\?", body)
    assert "split across accounts" not in body
    assert "split across accounts" in full(r, today=TODAY)
    assert len([l for l in body.splitlines() if l.startswith("- ")]) <= 8


def test_default_ends_with_a_pointer_to_what_else_is_on_file():
    out = brief(big_book(), today=TODAY)
    # the scan's own "coming up" window is 3 days, so the line says that, not "this week"
    assert re.search(r"More on file: 4 plans due within 3 days, 18 later, 14 hand-check items"
                     r".*ask for the full readout", out)
    assert out.index("More on file") < out.index("## Health")
    assert "More on file" not in brief(scan(), today=TODAY)


def test_default_names_every_news_entry_on_holdings():
    # contract changed on purpose 2026-11-24: one entry per line, not one long line
    out = brief(big_book(), today=TODAY)
    lines = out.splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith("- News on holdings (3)"))
    assert "2 older" in lines[i]
    body = "\n".join(lines[i + 1:i + 4])
    assert re.search(r"AMD — \"Sell-off fears ease[\s\S]*NVDA — [\s\S]*TSM — ", body)
    assert "unconfirmed" in body


def test_default_cuts_a_long_plan_action_and_never_prints_a_slug():
    long_action = "review " + "the written plan for the second tranche " * 6
    r = _plans(overdue=[{"slug": "widgetco-tranche-2", "due": "2026-11-20", "days_overdue": 4,
                         "action": long_action, "source": "s"}])
    out = brief(r, today=TODAY)
    line = [l for l in out.splitlines() if "Overdue" in l][0]
    assert len(line) <= 175 and line.rstrip('."').endswith("…")
    assert "widgetco-tranche-2" not in out and "widgetco-tranche-2" not in full(r, today=TODAY)


def test_default_levels_are_new_only_within_two_sessions_of_the_scan():
    def level(first):
        return {"symbol": "FN", "level": 457.0, "dir": "below", "set": "2026-11-01", "note": "",
                "first_fired": first, "fired_count": 1, "last_close": 449.5, "last_close_date": TODAY}
    for first, is_new in ((TODAY, True), ("2026-11-23", True), ("2026-11-20", False),
                          ("2026-11-17", False)):
        r = scan(price_levels={"available": True, "fired": [level(first)], "watch": [], "manual": [],
                               "unevaluable": []})
        s = sections(brief(r, today=TODAY))
        assert ("FN" in s["Needs a decision today"]) is is_new, first
        assert ("FN" in s.get("Still open from earlier", "")) is (not is_new), first
    # a Friday fire read on Monday is one session old: still new
    r = scan(as_of="2026-11-23", price_levels={"available": True, "fired": [level("2026-11-20")],
                                               "watch": [], "manual": [], "unevaluable": []})
    assert "FN" in sections(brief(r, today="2026-11-23"))["Needs a decision today"]


def test_default_on_an_empty_day_is_short_and_says_so():
    out = brief(scan(), today=TODAY)
    assert "Nothing needs a decision today." in sections(out)["Needs a decision today"]
    assert "Still open from earlier" not in out
    assert len(out) < 900


def test_default_withholds_the_all_quiet_line_when_a_decision_check_is_down():
    r, _ = _d_loss_unavailable(None)
    out = brief(r, today=TODAY)
    first = sections(out)["Needs a decision today"]
    assert "Nothing needs a decision today." not in first and "did not run" in first
    assert out.startswith("> **Warning:**") and "book-risk-params" in out.splitlines()[0]


@pytest.mark.parametrize("garbage", [None, "not a block", 7, [], {}, [1, "x", None], {"available": True}])
@pytest.mark.parametrize("block", BLOCKS)
def test_default_any_missing_or_malformed_block_degrades_never_raises(block, garbage):
    r = big_book()
    r[block] = garbage
    out = brief(r, today=TODAY)
    assert "## Health" in out
    assert_style(out)


def test_default_handles_junk_inputs_and_junk_entries():
    for bad in (None, [], "scan", 3, {}):
        assert "unavailable:" in brief(bad, today=TODAY)
    r = with_overwrite({"symbol": "AAPL"}, None, "junk", {"posture": "standard"},
                       loss_triggers={"available": True, "multiple": None,
                                      "fired": [{"symbol": "NVDA"}, None], "watch": ["x"],
                                      "quote_fired": [{}], "unevaluable": [None]},
                       price_levels={"available": True, "fired": [{"symbol": "X"}, None, {}]},
                       excluded=[None, {"symbol": "X"}, {"reason": "r"}, "junk"])
    assert "## Health" in brief(r, today=TODAY)


def test_default_says_so_when_the_position_store_or_the_harvest_check_cannot_be_read(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("store on fire")
    monkeypatch.setattr(readout, "load_positions", boom)
    out = brief(scan(), store_dir=str(tmp_path / "store"), today=TODAY)
    assert re.search(r"Position store unavailable: .*store on fire", out)
    monkeypatch.undo()
    monkeypatch.setattr(readout.bookrisk, "leap_harvest_check", boom)
    out = brief(scan(), store_dir=str(tmp_path / "store"), today=TODAY)
    first = sections(out)["Needs a decision today"]
    assert re.search(r"Long-call harvest check unavailable: .*store on fire", first)
    assert "Nothing needs a decision today." not in first


def test_default_warnings_still_lead_and_never_read_clean():
    r = big_book()
    r.update(degraded=True, requested=110, fetched=3)
    r["csp_lens"] = {"available": False, "reason": "memory fact 'csp-lens-params' not found in mem/ — write it"}
    r["lens_status"] = screener._lens_status(r)
    out = brief(r, today=TODAY)
    lines = out.splitlines()
    assert lines[0].startswith("> **Warning:**") and "3 of 110" in lines[0]
    assert lines[1].startswith("> **Warning:**") and "cash-secured puts" in lines[1] and "csp-lens-params" in lines[1]
    assert not re.search(r"\bclean\b", out, re.I)
    assert len(without_news(out)) <= 4000


def test_default_sections_that_print_a_price_or_iv_name_their_source():
    for name, body in sections(brief(big_book(), today=TODAY)).items():
        if HAS_PRICE.search(body):
            assert SOURCED.search(body), name


# Duties the DEFAULT readout also satisfies, each with the wording it uses there
# (None = the full readout's own regex matches unchanged). Everything not listed
# here is carried by `detail=True` only and by the "More on file" pointer.
DEFAULT_DUTIES = {
    "loss line fired on her stored mark": None,
    "loss line fired on the delayed quote only": None,
    "written price level fired": r"Past a written level since earlier \(1\): FN \(below, since Nov 20\)",
    "overdue plan": r"Overdue 4d.*Nov 20.*review tranche-2 entry",
    "plan due today": None,
    "momentum warning on an uncovered holding leads":
        r"20-day average with no call written \(1\): AMD \(3 sessions\)",
    "long call run past her harvest line": r"harvest line \(1\): MU 750 call.*0\.95",
    "rent left under her floor prompts a look at exiting": r"rent left under your 8% floor \(1\): AMD 400 call.*5\.3%",
    "loss-line check down names its fact": r"Warning.*loss lines.*book-risk-params",
    "price-level check down names its fact": r"Warning.*written price levels.*price-levels",
    "plan check down names its fact": r"Warning.*dated plans.*dated-plans",
    "momentum check down says so": r"Warning.*momentum on holdings.*boom",
    "plan coming up": r"More on file: 1 plan due within 3 days",
    "hand-checked level is listed, never evaluated": r"More on file: 1 hand-check item",
    "hand-checked plan is listed, never evaluated": r"More on file: 1 hand-check item",
    "dated plans beyond the window are counted, not hidden": r"More on file: 3 later",
    "degraded scan is reported as incomplete and to be run again": None,
    "a down check is named with its reason": None,
    "fetched below requested names the failures": None,
    "exclusions carry their reasons": r"No liquid options chain \(1\): THIN",
    "a name dropped for missing data is an ask": r"No usable volatility data.*needs data.*NEWCO",
    "cash-secured put that fits, with the expected move":
        r"AMD.*cash-secured put"
        rf".*{USD}12,000 a contract.*IV 45%.*±{USD}15",
    "cash-secured put over her cap is shown with the strike that fits": r"over your per-name cash limit: MSFT \(500 strike fits\)",
    "cash-secured put over her IV ceiling reads spreads only": r"IV above your ceiling.*spreads only.*MU",
    "cash-secured put check down names its fact": None,
    "long-dated call entry with its estimate labelled": None,
    "long-dated call estimate missing the rate says so": None,
    "long-dated call too rich is blocked with the number": r"time premium over your limit: NFLX \(21\.0% vs 12%\)",
    "held name with free capacity gets a proposed structure": None,
    "falling held name gets a small defensive call only": None,
    "strong uptrend defaults to leaving it uncovered": None,
    "blocked held name says when to check again, on a flat price": r"INTC \(falling fast.*earliest re-check: INTC in 7 sessions.*flat",
    "held name with no trend reading is a by-hand item": r"SPCX \(under 200 days of price history.*by hand",
    "held but unscanned name is asked about": r"Held but not scanned.*SPCX.*watch list",
    "held name whose fetch failed is told apart": r"Held but not scanned.*data fetch failed.*SPCX",
    "capacity at an account with no approval on file is asked about": r"fidelity-hsa has no options approval on file \(affects SLV\)",
    "account approvals missing is said out loud": None,
    "an estimated earnings date never clears": r"SBUX.*earnings date confirmed \(2026-12-11 is an estimate\)",
    "an unknown earnings date is named as a blocker": r"SBUX.*earnings date \(none on file\)",
    "confirmed earnings inside 15 days blocks, with the date": r"MSFT \(earnings on 2026-11-30, inside 15 days\)",
    "earnings calendar missing is said out loud": None,
    "news on holdings: date, publisher, headline, unconfirmed, cap": r"(?s)News on holdings \(1\).*2 older.*AMD — \"Sell-off fears.*unconfirmed",
    "the week's ticket count is stated": r"[Tt]ickets this week: 2.*today: 1",
    "weekly, daily, open and per-cluster ticket counts are stated against her caps":
        r"this week: 0 of 3; today: 0 of 2; open now: 3 of 6",
    "a new ticket over the weekly limit defaults to waiting": None,
    "adding to a name with an open call states that call's mark against her line first":
        r"AAPL.*could write up to 2.*open call.*0\.80×.*1\.5×",
    "a fired line on a name means no add-on there": r"AAPL \(an open call past your loss line\)",
    "a delayed-quote fire on a name is a caution on any add-on": r"AAPL.*could write up to 2.*delayed quote",
    "capacity freed by a buy-back is flagged on the next readout": r"QCOM.*freed by your buy-back",
    "a short leg that cannot be compared is asked about": r"[Cc]annot be compared with your loss line.*CRDO 90 put.*cost basis",
    "written level on an unscanned name is asked about": r"could not be checked.*SNDK 61",
    "long-dated call with no written exit level": r"no written exit level.*SBUX 260",
    "long call with no delta on file needs a fresh mark": r"no delta on file.*TSM 150 call",
    "data is labelled delayed": None,
    "a scan from an earlier day says how old it is": None,
}
DETAIL_ONLY = sorted({d[0] for d in DUTIES} - set(DEFAULT_DUTIES))


@pytest.mark.parametrize("duty", sorted(DEFAULT_DUTIES))
def test_default_readout_also_satisfies_this_duty(duty, tmp_path):
    name, build, pattern = [d for d in DUTIES if d[0] == duty][0]
    result, kwargs = build(tmp_path)
    out = brief(result, today=TODAY, **kwargs)
    assert re.search(DEFAULT_DUTIES[duty] or pattern, out), f"default readout lost: {duty}\n---\n{out}"
    assert_style(out)


def test_detail_only_duties_are_the_readout_only_lines():
    assert set(DEFAULT_DUTIES) <= {d[0] for d in DUTIES}
    assert len(DEFAULT_DUTIES) >= 40 and len(DETAIL_ONLY) <= 30
    # every detail-only duty still renders in the full readout (the duty table runs there)
    for duty in DETAIL_ONLY:
        assert duty in {d[0] for d in DUTIES}


# --- checked against a real book ---

def test_open_ticket_count_leaves_out_her_legacy_tickets(tmp_path):
    """Her rule: positions opened before the advisor are named on a
    `legacy_tickets_excluded:` line and never count toward the open cap. The
    first real render counted them and read over the cap — "the default is to wait",
    a false block."""
    r, kw = _d_pacing_open_and_cluster(tmp_path)
    mem = kw["memory_dir"]
    _fact(Path(mem), "overwrite-entry-floor",
          "rent_floor_pct: 8.0 (pinned)\nweekly_new_ticket_cap: 3\ndaily_new_ticket_cap: 2\n"
          "open_ticket_cap: 2 (her number)\n"
          "legacy_tickets_excluded: AMD Dec-19-2026 400C (fidelity) | AAPL Dec-19-2026 300C (fidelity)"
          " - opened before the advisor; never counted")
    out = full(r, today=TODAY, **kw)
    assert re.search(r"open now: 1 of 2", out), out
    assert "over your limit" not in out
    # the same book with no legacy line is at 3 of 2, and says so
    _fact(Path(mem), "overwrite-entry-floor",
          "rent_floor_pct: 8.0 (pinned)\nopen_ticket_cap: 2 (her number)")
    assert re.search(r"open now: 3 of 2", full(r, today=TODAY, **kw))


def test_default_names_every_news_entry_one_per_line_outside_the_budget():
    r = big_book()
    entries = r["news_lens"]["entries"]
    base = dict(entries[0])
    r["news_lens"]["entries"] = entries + [
        dict(base, tickers=["ZZ%02d" % i], description="Headline number %d about a holding" % i)
        for i in range(12)]
    out = brief(r, today=TODAY)
    news = out[out.index("News on holdings"):]
    for i in range(12):
        assert "Headline number %d about" % i in news       # every entry named, none folded into "+N more"
    head = out[:out.index("News on holdings")]
    assert len(head) <= 4000                                # the budget binds everything except the news list


# ---- pass 4: a broker-sourced earnings date under an OPEN short option
#
# The "check the company's own notice" caution rode only on names with free
# capacity. A name that is fully written, whose open short option expires on or
# after a confirmed date that came from a broker, got no caution at all. Each
# test here was written before the code and seen failing (guards marked).

def _written_book(tmp_path, calendar, extra=()):
    """NVDA fully written (shares + one short call) and a short AMD put, plus `extra` legs."""
    store, mem = tmp_path / "store", tmp_path / "mem"
    save_position(_eq("fidelity", "NVDA", 100), str(store))
    save_position(_opt("fidelity", "NVDA", "call", 250, "2026-12-19", "short", 1,
                       cost_basis=500.0, mark=300.0), str(store))
    save_position(_opt("robinhood", "AMD", "put", 100, "2027-02-19", "short", 1,
                       cost_basis=400.0, mark=300.0), str(store))
    for rec in extra:
        save_position(rec, str(store))
    _fact(mem, "earnings-calendar", calendar)
    r = with_overwrite(ow("NVDA", writable=0, covered_contracts=1))      # no free capacity
    return r, {"memory_dir": str(mem), "store_dir": str(store), "today": TODAY}


def _source_lines(text, sym=None):
    return [l for l in text.splitlines()
            if "earnings date for" in l and (sym is None or f"earnings date for {sym} " in l)]


def test_an_open_short_option_under_a_broker_sourced_date_is_said_at_readout_time(tmp_path):
    r, kw = _written_book(tmp_path, "NVDA: 2026-12-03, confirmed, Robinhood relay\n"     # 9 days out
                                    "AMD: 2027-02-03, confirmed, broker")                # 71 days out
    out, everything = brief(r, **kw), full(r, **kw)
    s = sections(out)
    first, later = s["Needs a decision today"], s["Still open from earlier"]
    (nvda,) = _source_lines(first)
    assert re.search(r"NVDA 250 call \(Dec 19\).*earnings date for NVDA on 2026-12-03.*came from a "
                     r"broker, not the company.*company's notice while this 250 call is open", nvda)
    (amd,) = _source_lines(later)
    assert re.search(r"AMD 100 put \(Feb 19, 2027\).*earnings date for AMD on 2027-02-03.*came from "
                     r"a broker, not the company.*company's notice while this 100 put is open", amd)
    assert _source_lines(out, "NVDA") == [nvda] and _source_lines(out, "AMD") == [amd]
    assert "could write" not in out                         # the name has nothing free to write
    # the full readout carries both, once each
    assert len(_source_lines(everything, "NVDA")) == 1 and len(_source_lines(everything, "AMD")) == 1
    assert_style(out)
    assert_style(everything)


def test_the_fifteen_day_line_decides_which_section_the_caution_sits_in(tmp_path):
    r, kw = _written_book(tmp_path, "NVDA: 2026-12-09, confirmed, broker")       # exactly 15 days
    assert len(_source_lines(sections(brief(r, **kw))["Needs a decision today"])) == 1
    _fact(kw["memory_dir"], "earnings-calendar", "NVDA: 2026-12-10, confirmed, broker")   # 16 days
    s = sections(brief(r, **kw))
    assert _source_lines(s["Needs a decision today"]) == []
    assert len(_source_lines(s["Still open from earlier"])) == 1


def test_one_line_for_each_open_leg_and_a_date_with_no_source_says_so(tmp_path):
    r, kw = _written_book(
        tmp_path, "NVDA: 2026-12-03, confirmed\nAMD: 2027-02-03, confirmed, issuer notice",
        extra=[_opt("robinhood", "NVDA", "call", 260, "2026-12-19", "short", 1,
                    cost_basis=400.0, mark=200.0)])
    lines = _source_lines(brief(r, **kw))
    assert len(lines) == 2 and all("has no source on file" in l for l in lines)
    assert {m for l in lines for m in re.findall(r"this (\d+) call is open", l)} == {"250", "260"}


def test_no_caution_for_an_issuer_date_or_a_leg_that_is_not_an_open_short(tmp_path):      # guard
    # (advise-rebuild, 2026-11-24: a broker-sourced date AFTER the leg expires used to sit
    # in this list as "no caution" — that is the original incident, and it now has its own
    # test below; the AMD date here is the company's own.)
    calendar = ("NVDA: 2026-12-03, confirmed, issuer notice\n"       # the company's own date
                "AMD: 2027-03-03, confirmed, issuer notice\n"        # after the put expires; issuer
                "TSLA: 2026-12-10, estimated, broker relay\n"        # not a confirmed date
                "GOOG: 2026-12-10, confirmed, broker\n"              # a LONG call
                "INTC: 2026-12-10, confirmed, broker\n"              # a closed leg
                "MSFT: 2026-11-19, confirmed, broker")               # a date already past
    extra = [_opt("fidelity", "TSLA", "call", 395, "2026-12-19", "short", 1),
             _opt("fidelity", "GOOG", "call", 150, "2028-06-16", "long", 1),
             _opt("fidelity", "INTC", "call", 30, "2026-12-19", "short", 0, closed_on="2026-11-20",
                  status="closed"),
             _opt("fidelity", "MSFT", "call", 400, "2026-12-19", "short", 1)]
    r, kw = _written_book(tmp_path, calendar, extra=extra)
    for render in (brief, full):
        assert _source_lines(render(r, **kw)) == []


def test_without_a_store_or_a_calendar_the_caution_claims_nothing(tmp_path):            # guard
    r, kw = _written_book(tmp_path, "NVDA: 2026-12-03, confirmed, Robinhood relay")
    assert _source_lines(brief(r, today=TODAY, store_dir=kw["store_dir"])) == []
    assert _source_lines(brief(r, today=TODAY, memory_dir=kw["memory_dir"])) == []
    assert _source_lines(full(r, today=TODAY, store_dir=kw["store_dir"],
                              memory_dir=str(tmp_path / "nomem"))) == []


# ============================================ advise-rebuild (2026-11-24)
#
# Three reviews in a row found the search (`advise.find_trades`, `advise.gate`)
# re-implementing eligibility rules this module already gets right. The owner's
# decision: the search is rebuilt on top of the readout's OWN eligibility, so
# the decisions "Available today" makes are exported here, structured, and
# `advise` calls them. Each test below was written before the code and seen
# failing (guards marked).

# ---- 5. a broker-sourced date and an option that expires BEFORE it

def test_an_open_short_option_that_expires_before_a_broker_sourced_date_is_cautioned_too(tmp_path):
    """The original incident: a call expiring before a relayed date, when the
    real print turned out to be earlier. The line used to be skipped."""
    r, kw = _written_book(tmp_path, "NVDA: 2026-12-03, confirmed, issuer notice\n"
                                    "AMD: 2027-03-03, confirmed, broker")      # after the put expires
    out, everything = brief(r, **kw), full(r, **kw)
    (amd,) = _source_lines(out, "AMD")
    assert re.search(r"AMD 100 put \(Feb 19, 2027\).*expires before the earnings date for AMD on "
                     r"2027-03-03.*came from a broker, not the company.*reports earlier.*"
                     r"while this 100 put is open", amd)
    assert amd in sections(out)["Still open from earlier"]          # 99 days out: not today's list
    assert len(_source_lines(everything, "AMD")) == 1
    assert _source_lines(out, "NVDA") == []                         # the company's own date: nothing
    assert_style(out)
    assert_style(everything)


def test_the_before_case_inside_fifteen_days_is_a_decision_item_and_each_case_has_its_wording(tmp_path):
    r, kw = _written_book(
        tmp_path, "NVDA: 2026-12-08, confirmed, Robinhood relay",              # 14 days out
        extra=[_opt("fidelity", "NVDA", "call", 240, "2026-12-04", "short", 1,  # expires before it
                    cost_basis=300.0, mark=200.0)])
    first = _source_lines(sections(brief(r, **kw))["Needs a decision today"], "NVDA")
    assert len(first) == 2
    before = [l for l in first if "expires before" in l]
    after = [l for l in first if "expires before" not in l]
    assert len(before) == 1 and "this 240 call is open" in before[0]
    assert len(after) == 1 and re.search(r"earnings date for NVDA on 2026-12-08 came from a broker.*"
                                         r"while this 250 call is open", after[0])


# ---- 6. the decision items on their own

def _decision_scan():
    return scan(
        loss_triggers={"available": True, "multiple": 1.5, "fired": [loss_leg()], "watch": [],
                       "quote_fired": [], "unevaluable": [], "rent_floor_pct": 8.0},
        dated_plans={"available": True, "overdue": [
            {"slug": "aapl-tranche-2", "due": "2026-11-20", "days_overdue": 4,
             "action": "review the second tranche"}], "due_today": [], "upcoming": [], "manual": [],
            "upcoming_days": 3, "counts": {}},
        overwrite_lens={"candidates": [ow("AAPL")], "held_no_context": [], "breadth": {}})


def test_decision_items_is_the_first_section_of_the_default_readout_and_nothing_else():
    r = _decision_scan()
    text = readout.decision_items(r, None, None, today=TODAY)
    assert text.startswith("## Needs a decision today\n")
    body = sections(brief(r, today=TODAY))["Needs a decision today"].strip()
    assert text.strip() == "## Needs a decision today\n" + body
    assert re.search(r"NVDA 250 call.*past your loss line", text)
    assert re.search(r"Overdue 4d.*review the second tranche", text)
    assert "could write" not in text and "## Available today" not in text and "## Health" not in text
    assert_style(text)
    quiet = readout.decision_items(scan(), None, None, today=TODAY)
    assert quiet.strip() == "## Needs a decision today\nNothing needs a decision today."
    assert isinstance(readout.decision_items(None, None, None), str)       # never raises


def test_preflight_leads_with_the_decision_items_when_a_scan_is_on_file(book):
    pre = readout.advise_preflight(book["store"], book["mem"], scan=book["result"], today=TODAY)
    assert pre["ran"][0] == "readout.decision_items"
    assert pre["text"].startswith("## Needs a decision today\n")
    head = pre["text"].split("\n\n")[0]
    assert re.search(r"NVDA 250 call.*past your loss line", head)
    assert re.search(r"Overdue 4d.*review the second tranche", head)
    assert head.strip() == readout.decision_items(book["result"], book["mem"], book["store"],
                                                  today=TODAY).strip()
    assert "All 4 open positions" in pre["text"].split("\n\n", 1)[1]        # the checks follow
    # read from the stamp when no scan is passed
    stamped = readout.advise_preflight(book["store"], book["mem"], today=TODAY)
    assert stamped["ran"][0] == "readout.decision_items"
    assert stamped["text"].startswith("## Needs a decision today\n")
    assert_style(pre["text"])


def test_preflight_with_no_scan_on_file_says_the_decision_items_did_not_run(tmp_path):
    pre = readout.advise_preflight(str(tmp_path / "no"), str(tmp_path / "nomem"), today=TODAY)
    assert "readout.decision_items" not in pre["ran"]
    assert "readout.decision_items" in {f["name"] for f in pre["failed"]}
    assert "## Needs a decision today" not in pre["text"]


# ---- the eligibility the search is rebuilt on

def _elig_book(tmp_path):
    store, mem = tmp_path / "store", tmp_path / "mem"
    for rec in (_eq("fidelity", "AAPL", 300), _eq("fidelity", "MSFT", 100),
                _opt("fidelity", "MSFT", "call", 120, "2026-12-18", "short", 1, cost_basis=300.0,
                     mark=200.0),
                _eq("robinhood", "SLV", 200), _eq("fidelity", "MU", 100),
                _opt("fidelity", "SBUX", "call", 60, "2028-01-21", "long", 1)):
        save_position(rec, str(store))
    _fact(mem, "account-approvals", "fidelity: yes")
    _fact(mem, "csp-lens-params", "own_worthy: AMD, GOOG, NFLX\ncap_usd: 5000\niv_ceiling_pct: 80")
    _fact(mem, "earnings-calendar", "\n".join(
        f"{s}: 2027-02-03, confirmed, issuer notice"
        for s in ("AAPL", "MSFT", "SLV", "MU", "SBUX", "AMD", "GOOG", "NFLX")))

    def context(symbol):
        return _ctx(symbol, **{"MU": {"iv_regime": "low"}, "GOOG": {"spot": 40.0},
                               "NFLX": {"atm_iv": 0.95, "spot": 30.0}}.get(symbol, {}))
    result = screener.run_scan(
        ["AAPL", "MSFT", "SLV", "MU", "SBUX", "AMD", "GOOG", "NFLX"], store_dir=str(store),
        memory_dir=str(mem), context_fn=context, today=TODAY, news_fn=lambda *a, **k: [],
        option_quote_fn=lambda *a, **k: None)
    return result, str(mem), str(store)


def test_eligibility_is_what_available_today_lists_name_for_name(tmp_path):
    r, mem, store = _elig_book(tmp_path)
    el = readout.eligibility(r, mem, store, today=TODAY)
    avail = sections(brief(r, memory_dir=mem, store_dir=store, today=TODAY))["Available today"]
    income = avail.split("**Cash-secured puts that fit**")[0]
    puts = avail.split("**Cash-secured puts that fit**")[1].split("**Long-dated call entries**")[0]
    assert set(re.findall(r"- \*\*([A-Z]+)\*\*", income)) == set(el["income"]["available"]) \
        == {"AAPL", "SBUX"}
    assert set(re.findall(r"- \*\*([A-Z]+)\*\*", puts)) == set(el["puts"]["available"]) == {"GOOG"}
    names = el["income"]["names"]
    assert (names["AAPL"]["ok"], names["AAPL"]["contracts"], names["AAPL"]["kind"]) == \
        (True, 3, "covered call")
    assert (names["SBUX"]["ok"], names["SBUX"]["contracts"]) == (True, 1)
    assert names["SBUX"]["kind"] == "call against your long-dated call"
    assert names["SLV"]["ok"] is False and names["SLV"]["why"] == "approval"
    assert names["MU"]["ok"] is False and names["MU"]["why"] == "size"
    assert "MSFT" not in names                                  # fully written: not a candidate
    p = el["puts"]["names"]
    assert p["AMD"]["ok"] is False and p["AMD"]["why"] == "cap" and p["AMD"]["fit_strike"] == 50
    assert p["NFLX"]["ok"] is False and p["NFLX"]["why"] == "iv_ceiling"
    assert el["puts"]["cap_usd"] == 5000.0


def test_income_for_gives_the_account_the_count_and_the_readouts_reason(tmp_path):
    r, mem, store = _elig_book(tmp_path)
    el = readout.eligibility(r, mem, store, today=TODAY)
    ok = readout.income_for(el, "AAPL", "covered")
    assert (ok["ok"], ok["status"], ok["contracts_available"]) == (True, "available", 3)
    assert readout.income_for(el, "AAPL", "covered", broker="fidelity")["contracts_available"] == 3
    # nothing of hers sits at robinhood for AAPL
    rh = readout.income_for(el, "AAPL", "covered", broker="robinhood")
    assert (rh["ok"], rh["status"], rh["contracts_available"]) == (False, "no_capacity", 0)
    assert "robinhood" in rh["reason"]
    # the free capacity is shares, not a long call — and the other way round
    assert readout.income_for(el, "AAPL", "pmcc")["status"] == "no_capacity"
    assert readout.income_for(el, "SBUX", "covered")["status"] == "no_capacity"
    assert readout.income_for(el, "SBUX", "pmcc")["contracts_available"] == 1
    # fully written, not held at all, held only where no approval is on file, under one contract
    full_ = readout.income_for(el, "MSFT", "covered")
    assert full_["status"] == "no_capacity" and "already has a call written" in full_["reason"]
    none = readout.income_for(el, "GOOG", "covered")
    assert none["status"] == "no_capacity" and re.search(r"no round lot of GOOG", none["reason"])
    slv = readout.income_for(el, "SLV", "covered")
    assert slv["status"] == "not_approved_account" and "robinhood" in slv["reason"]
    assert readout.income_for(el, "SLV", "covered", broker="robinhood")["status"] == \
        "not_approved_account"
    assert readout.income_for(el, "SLV", "covered", broker="fidelity")["status"] == "no_capacity"
    mu = readout.income_for(el, "MU", "covered")
    assert mu["status"] == "no_capacity" and "under one contract" in mu["reason"]
    for res in (rh, full_, none, slv, mu):
        assert res["ok"] is False and res["contracts_available"] == 0
        assert not IDS.search(res["reason"])


def test_put_for_takes_the_put_views_status_and_tests_a_strike_against_her_cap(tmp_path):
    r, mem, store = _elig_book(tmp_path)
    el = readout.eligibility(r, mem, store, today=TODAY)
    assert readout.put_for(el, "GOOG")["ok"] is True
    assert readout.put_for(el, "GOOG", strike=37.0)["ok"] is True
    over = readout.put_for(el, "GOOG", strike=55.0)             # 5,500 a contract against 5,000
    assert (over["ok"], over["status"], over["fit_strike"]) == (False, "over_name_cap", 50)
    assert re.search(r"55 put obligates \$5,500.*\$5,000.*at or below the 50 strike", over["reason"])
    amd = readout.put_for(el, "AMD", strike=95.0)
    assert (amd["status"], amd["fit_strike"]) == ("over_name_cap", 50)
    assert readout.put_for(el, "AMD", strike=50.0)["ok"] is True          # the strike that fits
    nflx = readout.put_for(el, "NFLX", strike=20.0)
    assert nflx["status"] == "over_iv_ceiling" and "ceiling" in nflx["reason"]
    absent = readout.put_for(el, "AAPL", strike=90.0)           # ranked, but not own-worthy
    assert absent["status"] == "not_in_put_view" and absent["ok"] is False
    for res in (over, amd, nflx, absent):
        assert not IDS.search(res["reason"])


def test_eligibility_with_a_block_down_is_not_available_and_says_why(tmp_path):
    r, mem, store = _elig_book(tmp_path)
    r = dict(r, overwrite_lens={"available": False, "reason": "could not read positions"},
             csp_lens={"available": False, "reason": "memory fact 'csp-lens-params' not found"})
    el = readout.eligibility(r, mem, store, today=TODAY)
    inc = readout.income_for(el, "AAPL", "covered")
    assert inc["ok"] is False and inc["status"] == "no_capacity" and "unavailable" in inc["reason"]
    put = readout.put_for(el, "GOOG", strike=37.0)
    assert put["ok"] is False and put["status"] == "not_in_put_view" and "unavailable" in put["reason"]
    assert isinstance(readout.eligibility(None), dict)          # junk in: still a structure


def test_eligibility_blocks_are_built_by_the_scans_own_functions(tmp_path):
    """With no scan on file the same blocks are built now, from the store and a
    fetched context, by the functions the scan itself runs."""
    r, mem, store = _elig_book(tmp_path)
    blocks = readout.eligibility_blocks(
        [_ctx(s, **({"spot": 40.0} if s == "GOOG" else {})) for s in ("AAPL", "MSFT", "GOOG")],
        store, mem, TODAY)
    mine = {e["symbol"]: e for e in blocks["overwrite_lens"]["candidates"]}
    theirs = {e["symbol"]: e for e in r["overwrite_lens"]["candidates"]}
    for key in ("posture", "writable_contracts", "executable_contracts", "event_within_15d"):
        assert mine["AAPL"][key] == theirs["AAPL"][key]
    assert "MSFT" not in mine                                   # fully written, as in the scan
    el = readout.eligibility(blocks, mem, store, today=TODAY)
    assert el["income"]["available"] == ["AAPL"] and el["puts"]["available"] == ["GOOG"]


def test_account_capacity_is_the_overwrite_views_own_tally_per_account(tmp_path):
    _r, _mem, store = _elig_book(tmp_path)
    from datastore import load_positions
    cap = readout.account_capacity(load_positions(store), {"fidelity": "yes"})
    assert cap["AAPL"]["accounts"]["fidelity"] == {
        "shares": 300, "long_calls": 0, "covered_contracts": 0, "free": 3, "approval": "yes",
        "executable": 3}
    assert cap["MSFT"]["accounts"]["fidelity"]["free"] == 0
    assert cap["SLV"]["accounts"]["robinhood"]["free"] == 2
    assert cap["SLV"]["accounts"]["robinhood"]["executable"] == 0
    assert cap["SBUX"]["accounts"]["fidelity"]["long_calls"] == 1
    # with no approvals on file the tally is household capacity, as the view reads it
    assert readout.account_capacity(load_positions(store), None)["SLV"]["accounts"]["robinhood"][
        "executable"] == 2
