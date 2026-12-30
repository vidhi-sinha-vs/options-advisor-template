"""Outcome scorer for the forecast ledger (audit 2026-11-24, phase 2).

Doctrine under test: the scorer is a SEPARATE writer from the one that made
the forecast. It (a) only ever appends to its own outcomes file, (b) scores
each row once and never again, (c) refuses to count a forecast that was not
on the record before its outcome was knowable, (d) scores the trades that
were rejected or passed over exactly like the ones proposed — that is what
makes a wrong rejection measurable — and (e) leaves a number blank rather
than invent the credit it was never given.
Every expected value below is worked out by hand in the comment beside it.
All fixtures synthetic.
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import ledger
import scorer
from test_ledger import write_calls

MON = "2026-03-02T15:00:00Z"        # a Monday
EXP = "2026-03-20"                  # the Friday eighteen days later
SRC = Path(scorer.__file__)


def _row(**over):
    row = {"label": "A", "type": "call", "side": "short", "strike": 110.0,
           "expiry": EXP, "p_itm": 0.20, "credit_est": 1.5,
           "credit_basis": "quote"}
    row.update(over)
    return row


def _rec(store, **over):
    kw = dict(kind="proposal", symbol="XYZ", structure="covered_call",
              rows=[_row()], made_at=MON)
    kw.update(over)
    return ledger.record_proposal(store, **kw)


def _closes(table):
    """A close_on callback over a fixed table; unknown dates return None."""
    return lambda symbol, day: table.get((symbol, day))


def _one(store, close, today="2026-03-23", **over):
    _rec(store, **over)
    (out,) = scorer.score(store, _closes({("XYZ", EXP): close}), today)
    return out


# ------------------------------------------------------------ the arithmetic

def test_short_call_expiring_out_of_the_money_keeps_the_credit(tmp_path):
    o = _one(tmp_path, 108.0)
    assert o["S_T"] == 108.0
    assert o["itm"] is False                       # 108 is not above 110
    assert o["assigned"] is False
    assert o["pnl_per_share"] == pytest.approx(1.5)   # 1.5 - max(0, 108-110)
    assert o["vs_no_write"] == pytest.approx(1.5)
    assert "unscorable" not in o and "invalid" not in o


def test_short_call_expiring_in_the_money(tmp_path):
    o = _one(tmp_path, 113.0)
    assert o["itm"] is True                        # 113 > 110
    assert o["assigned"] is True
    assert o["pnl_per_share"] == pytest.approx(-1.5)  # 1.5 - (113 - 110)
    assert o["vs_no_write"] == pytest.approx(-1.5)


def test_a_close_exactly_at_the_strike_is_not_in_the_money(tmp_path):
    o = _one(tmp_path, 110.0)
    assert o["itm"] is False and o["assigned"] is False
    assert o["pnl_per_share"] == pytest.approx(1.5)


def test_vs_no_write_is_negative_on_a_called_away_winner(tmp_path):
    """The covered position made money, yet the overlay LOST against simply
    holding the shares: rent 1.5 collected, 15 of upside given away."""
    o = _one(tmp_path, 125.0)
    assert o["assigned"] is True
    assert o["vs_no_write"] == pytest.approx(-13.5)   # 1.5 - (125 - 110)
    assert o["vs_no_write"] < 0


def test_short_put_arithmetic(tmp_path):
    put = _row(type="put", strike=95.0, credit_est=2.0)
    o = _one(tmp_path, 91.0, rows=[put], structure="cash_secured_put")
    assert o["itm"] is True                        # 91 < 95
    assert o["assigned"] is True
    assert o["pnl_per_share"] == pytest.approx(-2.0)  # 2.0 - (95 - 91)
    assert o["vs_no_write"] is None                # only a short call has one


def test_short_put_expiring_worthless(tmp_path):
    put = _row(type="put", strike=95.0, credit_est=2.0)
    o = _one(tmp_path, 97.0, rows=[put])
    assert o["itm"] is False and o["assigned"] is False
    assert o["pnl_per_share"] == pytest.approx(2.0)   # 2.0 - max(0, 95-97)


def test_long_call_arithmetic(tmp_path):
    leap = _row(side="long", strike=100.0, credit_est=6.0)   # 6.0 is the debit
    o = _one(tmp_path, 109.0, rows=[leap], structure="pmcc")
    assert o["itm"] is True
    assert o["assigned"] is False                  # a long is never assigned
    assert o["pnl_per_share"] == pytest.approx(3.0)   # (109 - 100) - 6.0
    assert o["vs_no_write"] is None


def test_long_call_expiring_worthless_loses_the_debit(tmp_path):
    leap = _row(side="long", strike=100.0, credit_est=6.0)
    o = _one(tmp_path, 98.0, rows=[leap])
    assert o["pnl_per_share"] == pytest.approx(-6.0)  # 0 - 6.0


def test_long_put_arithmetic(tmp_path):
    hedge = _row(type="put", side="long", strike=100.0, credit_est=3.0)
    o = _one(tmp_path, 92.0, rows=[hedge])
    assert o["itm"] is True
    assert o["pnl_per_share"] == pytest.approx(5.0)   # (100 - 92) - 3.0


def test_a_row_without_a_credit_is_marked_unscorable_not_guessed(tmp_path):
    o = _one(tmp_path, 113.0, rows=[_row(credit_est=None, credit_basis=None)])
    assert o["itm"] is True and o["assigned"] is True   # still known
    assert o["pnl_per_share"] is None
    assert o["vs_no_write"] is None
    assert o["unscorable"] == "no credit on the row"


def test_outcome_row_says_what_it_scored(tmp_path):
    o = _one(tmp_path, 108.0)
    assert o["proposal_id"] == "20260302-XYZ-1" and o["label"] == "A"
    assert o["kind"] == "proposal" and o["symbol"] == "XYZ"
    assert o["outcome_date"] == EXP and o["scored_on"] == "2026-03-23"
    assert (o["type"], o["side"], o["strike"]) == ("call", "short", 110.0)


# -------------------------------------------------- what gets scored, and when

def test_every_row_and_the_mechanical_control_are_scored(tmp_path):
    _rec(tmp_path, rows=[_row(), _row(label="B", strike=115.0, credit_est=0.8),
                         {"label": "stock", "type": "shares", "side": "long"}],
         default_label="A",
         controls={"mechanical": _row(label="m", strike=112.0, credit_est=1.1),
                   "no_write": True})
    out = scorer.score(tmp_path, _closes({("XYZ", EXP): 113.0}), "2026-03-23")
    by = {o["label"]: o for o in out}
    assert sorted(by) == ["A", "B", "control:mechanical"]   # shares: no expiry
    assert by["B"]["pnl_per_share"] == pytest.approx(0.8)   # 113 < 115
    assert by["control:mechanical"]["control"] is True
    assert by["control:mechanical"]["pnl_per_share"] == pytest.approx(0.1)  # 1.1-1
    assert "control" not in by["A"]


@pytest.mark.parametrize("kind", ["gate_reject", "search_candidate"])
def test_rejected_and_passed_over_trades_are_scored_like_proposals(tmp_path, kind):
    gate = {"verdict": "reject", "reasons": ["rent below floor"]}
    _rec(tmp_path, kind=kind, gate=gate if kind == "gate_reject" else None)
    (o,) = scorer.score(tmp_path, _closes({("XYZ", EXP): 108.0}), "2026-03-23")
    assert o["kind"] == kind
    assert o["itm"] is False
    assert o["pnl_per_share"] == pytest.approx(1.5)   # it would have kept it all


def test_nothing_is_scored_before_expiry(tmp_path):
    _rec(tmp_path)
    closes = _closes({("XYZ", EXP): 108.0})
    assert scorer.score(tmp_path, closes, "2026-03-19") == []
    assert scorer.pending(tmp_path, "2026-03-19") == []     # not due yet
    assert len(scorer.score(tmp_path, closes, EXP)) == 1    # due on the day


def test_unknown_close_writes_nothing_and_shows_up_as_pending(tmp_path):
    pid = _rec(tmp_path)
    assert scorer.score(tmp_path, _closes({}), "2026-03-23") == []
    assert ledger.read_outcomes(tmp_path) == []
    (p,) = scorer.pending(tmp_path, "2026-03-23")
    assert (p["proposal_id"], p["label"], p["symbol"], p["outcome_date"]) == (
        pid, "A", "XYZ", EXP)
    # the close arrives; the retry scores it and the pending list empties
    assert len(scorer.score(tmp_path, _closes({("XYZ", EXP): 108.0}),
                            "2026-03-24")) == 1
    assert scorer.pending(tmp_path, "2026-03-24") == []


def test_scoring_is_idempotent_byte_for_byte(tmp_path):
    _rec(tmp_path, controls={"mechanical": _row(label="m", strike=112.0)})
    _rec(tmp_path, kind="ruling",
         rows=[{"label": "hold", "ref_price": 100.0, "review_date": "2026-03-16"}])
    closes = _closes({("XYZ", EXP): 113.0, ("XYZ", "2026-03-16"): 104.0})
    first = scorer.score(tmp_path, closes, "2026-03-23")
    assert len(first) == 3
    path = tmp_path / "ledger" / "outcomes.jsonl"
    before = path.read_bytes()
    # a changed close must not rescore a row that is already on the record
    moved = _closes({("XYZ", EXP): 90.0, ("XYZ", "2026-03-16"): 90.0})
    assert scorer.score(tmp_path, moved, "2026-03-24") == []
    assert path.read_bytes() == before
    assert ledger.verify_chain(tmp_path) == []


def test_scorer_never_touches_proposals_or_resolutions(tmp_path):
    pid = _rec(tmp_path)
    ledger.record_resolution(tmp_path, pid, "followed", label="A", at=MON)
    d = tmp_path / "ledger"
    before = {n: (d / n).read_bytes() for n in ("proposals.jsonl",
                                                "resolutions.jsonl")}
    scorer.score(tmp_path, _closes({("XYZ", EXP): 113.0}), "2026-03-23")
    scorer.pending(tmp_path, "2026-03-23")
    assert {n: (d / n).read_bytes() for n in before} == before
    src = SRC.read_text()
    assert write_calls(src, allow_append=True) == []
    targets = re.findall(r"ledger\.append\(\s*[^,]+,\s*([^,]+),", src)
    assert targets and set(targets) == {"ledger.OUTCOMES"}


# ------------------------------------------------------------ freeze integrity

def test_a_forecast_recorded_on_the_outcome_day_is_invalid(tmp_path):
    """Made on expiry day: the close was already knowable. It is written down
    as invalid — with no result attached — so it can never enter a statistic."""
    _rec(tmp_path, made_at="2026-03-20T13:00:00Z")
    (o,) = scorer.score(tmp_path, _closes({("XYZ", EXP): 108.0}), "2026-03-23")
    assert o["invalid"] == "forecast not frozen before outcome"
    assert "pnl_per_share" not in o and "itm" not in o
    assert scorer.score(tmp_path, _closes({("XYZ", EXP): 108.0}),
                        "2026-03-24") == []                 # and only once


def test_a_forecast_recorded_after_the_outcome_is_invalid(tmp_path):
    _rec(tmp_path, made_at="2026-03-23T15:00:00Z")
    (o,) = scorer.score(tmp_path, _closes({("XYZ", EXP): 108.0}), "2026-03-23")
    assert o["invalid"] == "forecast not frozen before outcome"


def test_a_forecast_recorded_the_day_before_is_valid(tmp_path):
    _rec(tmp_path, made_at="2026-03-19T20:00:00Z")
    (o,) = scorer.score(tmp_path, _closes({("XYZ", EXP): 108.0}), "2026-03-23")
    assert "invalid" not in o and o["pnl_per_share"] == pytest.approx(1.5)


def test_a_ruling_reviewed_on_the_day_it_was_made_is_invalid(tmp_path):
    _rec(tmp_path, kind="ruling",
         rows=[{"label": "hold", "ref_price": 100.0, "review_date": "2026-03-02"}])
    (o,) = scorer.score(tmp_path, _closes({("XYZ", "2026-03-02"): 104.0}),
                        "2026-03-23")
    assert o["invalid"] == "forecast not frozen before outcome"
    assert "ruling_helped" not in o


# -------------------------------------------------------------------- rulings

@pytest.mark.parametrize("label, close, move, helped", [
    # ref 100 -> 104 is +4%: staying in was right, getting out was not
    ("hold", 104.0, 0.04, True),
    ("roll", 104.0, 0.04, True),
    ("exit", 104.0, 0.04, False),
    ("close", 104.0, 0.04, False),
    # ref 100 -> 96 is -4%: the reverse
    ("hold", 96.0, -0.04, False),
    ("roll", 96.0, -0.04, False),
    ("exit", 96.0, -0.04, True),
    ("close", 96.0, -0.04, True),
    # flat: hold/roll count >= 0 as right; exit/close need a real fall
    ("hold", 100.0, 0.0, True),
    ("exit", 100.0, 0.0, False),
])
def test_ruling_scoring(tmp_path, label, close, move, helped):
    pid = _rec(tmp_path, kind="ruling",
               rows=[{"label": label, "ref_price": 100.0,
                      "review_date": "2026-03-16"}])
    (o,) = scorer.score(tmp_path, _closes({("XYZ", "2026-03-16"): close}),
                        "2026-03-23")
    assert (o["proposal_id"], o["label"], o["kind"]) == (pid, label, "ruling")
    assert o["outcome_date"] == "2026-03-16"
    assert o["ref_price"] == 100.0 and o["close"] == close
    assert o["move_pct"] == pytest.approx(move)
    assert o["ruling_helped"] is helped


def test_ruling_is_scored_whether_or_not_she_acted(tmp_path):
    pid = _rec(tmp_path, kind="ruling",
               rows=[{"label": "exit", "ref_price": 100.0,
                      "review_date": "2026-03-16"}])
    ledger.record_resolution(tmp_path, pid, "declined", at=MON)
    (o,) = scorer.score(tmp_path, _closes({("XYZ", "2026-03-16"): 96.0}),
                        "2026-03-23")
    assert o["ruling_helped"] is True


def test_ruling_without_a_review_date_uses_the_session_horizon(tmp_path):
    """21 weekdays after Monday 2026-03-02: 3-6 Mar is 4, the next three full
    weeks add 15 (to 27 Mar), then Mon 30 and Tue 31 make 21."""
    _rec(tmp_path, kind="ruling", rows=[{"label": "hold", "ref_price": 100.0}])
    assert scorer.add_sessions("2026-03-02", 21) == "2026-03-31"
    assert scorer.add_sessions("2026-03-06", 1) == "2026-03-09"   # Fri -> Mon
    closes = _closes({("XYZ", "2026-03-31"): 110.0, ("XYZ", "2026-03-09"): 99.0})
    assert scorer.score(tmp_path, closes, "2026-03-30") == []
    (o,) = scorer.score(tmp_path, closes, "2026-04-01")
    assert o["outcome_date"] == "2026-03-31"
    assert o["move_pct"] == pytest.approx(0.10)


def test_horizon_is_adjustable(tmp_path):
    _rec(tmp_path, kind="ruling", rows=[{"label": "hold", "ref_price": 100.0}])
    (o,) = scorer.score(tmp_path, _closes({("XYZ", "2026-03-09"): 99.0}),
                        "2026-03-10", horizon_sessions=5)
    assert o["outcome_date"] == "2026-03-09"
    assert o["ruling_helped"] is False


def test_a_weekend_review_date_rolls_to_monday(tmp_path):
    _rec(tmp_path, kind="ruling",
         rows=[{"label": "hold", "ref_price": 100.0,
                "review_date": "2026-03-14"}])              # a Saturday
    (o,) = scorer.score(tmp_path, _closes({("XYZ", "2026-03-16"): 101.0}),
                        "2026-03-23")
    assert o["outcome_date"] == "2026-03-16"


def test_ruling_on_an_option_price_is_unscorable_from_underlying_closes(tmp_path):
    """The scorer is only given the underlying's close. Dividing that by an
    option's price would produce a confident, meaningless number."""
    _rec(tmp_path, kind="ruling",
         rows=[{"label": "hold", "ref_price": 2.4, "ref_kind": "option",
                "review_date": "2026-03-16"}])
    (o,) = scorer.score(tmp_path, _closes({("XYZ", "2026-03-16"): 104.0}),
                        "2026-03-23")
    assert o["move_pct"] is None and o["ruling_helped"] is None
    assert "unscorable" in o


def test_an_unscorable_ruling_does_not_wait_for_a_close_it_cannot_use(tmp_path):
    _rec(tmp_path, kind="ruling",
         rows=[{"label": "exit", "ref_price": 2.4, "ref_kind": "option",
                "review_date": "2026-03-16"}])
    (o,) = scorer.score(tmp_path, _closes({}), "2026-03-23")
    assert "unscorable" in o and o["close"] is None
    assert scorer.pending(tmp_path, "2026-03-23") == []


def test_pending_lists_rulings_too(tmp_path):
    pid = _rec(tmp_path, kind="ruling",
               rows=[{"label": "hold", "ref_price": 100.0,
                      "review_date": "2026-03-16"}])
    (p,) = scorer.pending(tmp_path, "2026-03-23")
    assert (p["proposal_id"], p["label"], p["outcome_date"]) == (
        pid, "hold", "2026-03-16")


# ----------------------------------------------------------------- boundaries

def test_today_must_be_a_date(tmp_path):
    _rec(tmp_path)
    with pytest.raises(ValueError) as e:
        scorer.score(tmp_path, _closes({}), "next friday")
    assert "today" in str(e.value)


@pytest.mark.parametrize("junk", ["108.00", True, float("nan"), -3.0, 0])
def test_a_close_that_is_not_a_price_is_refused_not_scored(tmp_path, junk):
    _rec(tmp_path)
    with pytest.raises(ValueError) as e:
        scorer.score(tmp_path, lambda symbol, day: junk, "2026-03-23")
    assert "close_on" in str(e.value)
    assert ledger.read_outcomes(tmp_path) == []


def test_empty_ledger_scores_nothing_and_creates_nothing(tmp_path):
    assert scorer.score(tmp_path, _closes({}), "2026-03-23") == []
    assert scorer.pending(tmp_path, "2026-03-23") == []
    assert list(tmp_path.rglob("*")) == []


def test_scorer_writes_only_its_outcomes_file(tmp_path, monkeypatch):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    store = tmp_path / "store"
    _rec(store)
    scorer.score(store, _closes({("XYZ", EXP): 108.0}), "2026-03-23")
    files = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*")
                   if p.is_file())
    assert files == ["store/ledger/outcomes.jsonl",
                     "store/ledger/proposals.jsonl"]
