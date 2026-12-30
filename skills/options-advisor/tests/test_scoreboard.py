"""Monthly scoreboard over the forecast ledger (audit 2026-11-24, phase 2).

Doctrine under test: the scoreboard answers "is the advice any good, and are
the rejections any good" from the frozen record alone, and is HONEST about
what the sample can support. So it must (a) reproduce hand-computed figures
exactly, (b) show every figure with its n, (c) withhold what the n cannot
carry and say how far short it is, (d) exclude anything not frozen in time,
and (e) never write, and never raise on an empty or one-row ledger.
Expected values are worked out by hand in the comments. All fixtures synthetic.
"""
import math
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import ledger
import scoreboard
import scorer
from test_ledger import write_calls

MON = "2026-03-02T15:00:00Z"
EXP = "2026-03-20"
TODAY = "2026-03-23"
SRC = Path(scoreboard.__file__)


def _short(store, strike, p_itm=0.2, credit=1.5, *, kind="proposal",
           type_="call", side="short", mech_credit=None, status=None,
           extra_rows=(), default_label=None, made_at=MON, symbol="XYZ"):
    row = {"label": "A", "type": type_, "side": side, "strike": strike,
           "expiry": EXP, "p_itm": p_itm, "credit_est": credit,
           "credit_basis": None if credit is None else "quote"}
    controls = None
    if mech_credit is not None:
        controls = {"mechanical": dict(row, label="m", credit_est=mech_credit,
                                       credit_basis="quote")}
    gate = ({"verdict": "reject", "reasons": ["synthetic"]}
            if kind == "gate_reject" else None)
    pid = ledger.record_proposal(
        store, kind=kind, symbol=symbol, structure="covered_call",
        rows=[row, *extra_rows], default_label=default_label, gate=gate,
        controls=controls, made_at=made_at)
    if status:
        ledger.record_resolution(store, pid, status, at=MON,
                                 label="A" if status == "followed" else None)
    return pid


def _ruling(store, label, **row):
    return ledger.record_proposal(
        store, kind="ruling", symbol="XYZ", structure="short_call",
        rows=[dict({"label": label, "ref_price": 100.0,
                    "review_date": "2026-03-16"}, **row)], made_at=MON)


def _score(store, close=110.0):
    return scorer.score(store, lambda symbol, day: close, TODAY)


# --------------------------------------------------------------------- counts

def test_counts_by_kind_and_latest_status(tmp_path):
    a = _short(tmp_path, 115, status="declined")
    ledger.record_resolution(tmp_path, a, "followed", label="A", at=MON)  # wins
    _short(tmp_path, 115, status="modified")
    _short(tmp_path, 115, status="declined")
    _short(tmp_path, 115, status="expired_unacted")
    _short(tmp_path, 115)
    _short(tmp_path, 115, kind="gate_reject", status="overridden")
    _short(tmp_path, 115, kind="search_candidate")
    _ruling(tmp_path, "hold")
    c = scoreboard.build(tmp_path)["counts"]
    assert c["total"] == 8
    assert c["by_kind"] == {"proposal": 5, "ruling": 1, "gate_reject": 1,
                            "search_candidate": 1}
    assert c["by_status"] == {"followed": 1, "modified": 1, "declined": 1,
                              "overridden": 1, "expired_unacted": 1,
                              "unresolved": 3}


def test_since_and_until_window_on_the_day_the_forecast_was_made(tmp_path):
    _short(tmp_path, 115, made_at="2026-02-27T15:00:00Z")
    _short(tmp_path, 115, made_at="2026-03-02T15:00:00Z")
    _short(tmp_path, 115, made_at="2026-03-05T15:00:00Z")
    assert scoreboard.build(tmp_path)["counts"]["total"] == 3
    assert scoreboard.build(tmp_path, since="2026-03-02")["counts"]["total"] == 2
    assert scoreboard.build(tmp_path, until="2026-03-02")["counts"]["total"] == 2
    assert scoreboard.build(tmp_path, since="2026-03-01",
                            until="2026-03-04")["counts"]["total"] == 1


# ---------------------------------------------------------------- calibration

def _four_rows(store):
    # close 110 -> a call struck at 105 or 100 finishes in the money
    _short(store, 115, p_itm=0.2)     # out  -> y=0, error (0.2-0)^2 = 0.04
    _short(store, 105, p_itm=0.3)     # in   -> y=1, error (0.3-1)^2 = 0.49
    _short(store, 100, p_itm=0.6)     # in   -> y=1, error (0.6-1)^2 = 0.16
    _short(store, 120, p_itm=0.1)     # out  -> y=0, error (0.1-0)^2 = 0.01
    _score(store)


def test_calibration_matches_a_hand_computed_brier(tmp_path):
    _four_rows(tmp_path)
    cal = scoreboard.build(tmp_path)["calibration"]
    assert cal["n"] == 4
    assert cal["mean_p_itm"] == pytest.approx(0.30)        # 1.2 / 4
    assert cal["realized_itm_rate"] == pytest.approx(0.50)  # 2 of 4
    assert cal["brier"] == pytest.approx(0.175)            # 0.70 / 4
    assert cal["base_brier"] == pytest.approx(0.25)        # 0.5 * (1 - 0.5)
    assert cal["brier_skill"] == pytest.approx(0.30)       # 1 - 0.175 / 0.25


def test_calibration_uses_only_valid_short_rows_with_stated_odds(tmp_path):
    _four_rows(tmp_path)
    _short(tmp_path, 105, p_itm=None)                      # no stated odds
    _short(tmp_path, 105, p_itm=0.9, side="long")          # not a short
    _short(tmp_path, 105, p_itm=0.9, mech_credit=1.0)      # +1 row; control is not
    _short(tmp_path, 105, p_itm=0.9, made_at="2026-03-20T10:00:00Z")  # not frozen
    _score(tmp_path)
    board = scoreboard.build(tmp_path)
    assert board["calibration"]["n"] == 5
    assert board["integrity"]["invalid"] == 1


def test_calibration_says_how_many_separate_outcomes_stand_behind_n(tmp_path):
    """Four rows on one symbol and one expiry are settled by ONE close. The
    row count overstates the evidence, so the distinct count sits beside it."""
    _four_rows(tmp_path)
    cal = scoreboard.build(tmp_path)["calibration"]
    assert (cal["n"], cal["n_events"]) == (4, 1)
    assert "1 separate" in scoreboard.format_text(scoreboard.build(tmp_path))
    _short(tmp_path, 115, symbol="ABC")
    _score(tmp_path)
    cal = scoreboard.build(tmp_path)["calibration"]
    assert (cal["n"], cal["n_events"]) == (5, 2)
    assert scoreboard.build(tmp_path / "nowhere")["calibration"]["n_events"] == 0


def test_reliability_is_withheld_below_fifty(tmp_path):
    _four_rows(tmp_path)
    cal = scoreboard.build(tmp_path)["calibration"]
    assert cal["reliability"] is None
    assert cal["reliability_note"] == "n=4 of 50 needed"
    assert cal["decidable"] is False


GROUPS = [(0.05, 0), (0.1, 1), (0.25, 3), (0.3, 4), (0.5, 6)]  # (stated, in-money of 10)


def _fifty(store, drop=0):
    made = 0
    for p, hits in GROUPS:
        for i in range(10):
            if made == 50 - drop:
                break
            _short(store, 105 if i < hits else 115, p_itm=p)
            made += 1
    _score(store)


def test_reliability_still_withheld_at_forty_nine(tmp_path):
    _fifty(tmp_path, drop=1)
    cal = scoreboard.build(tmp_path)["calibration"]
    assert cal["n"] == 49
    assert cal["reliability"] is None
    assert cal["reliability_note"] == "n=49 of 50 needed"


def test_reliability_bins_appear_at_fifty(tmp_path):
    _fifty(tmp_path)
    cal = scoreboard.build(tmp_path)["calibration"]
    assert cal["n"] == 50
    assert cal["reliability_note"] is None and cal["decidable"] is True
    bins = cal["reliability"]
    assert [(b["lo"], b["hi"]) for b in bins] == [
        (0.0, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 0.5), (0.5, 1.0)]
    assert [b["n"] for b in bins] == [10, 10, 10, 10, 10]   # 0.1 and 0.3 go UP
    assert [b["mean_p_itm"] for b in bins] == pytest.approx(
        [0.05, 0.1, 0.25, 0.3, 0.5])
    assert [b["realized_itm_rate"] for b in bins] == pytest.approx(
        [0.0, 0.1, 0.3, 0.4, 0.6])
    assert cal["realized_itm_rate"] == pytest.approx(0.28)  # 14 of 50
    assert cal["mean_p_itm"] == pytest.approx(0.24)


def test_an_empty_reliability_bin_reports_n_zero_not_a_rate(tmp_path):
    for _ in range(50):
        _short(tmp_path, 115, p_itm=0.2)
    _score(tmp_path)
    cal = scoreboard.build(tmp_path)["calibration"]
    empty = cal["reliability"][0]
    assert empty["n"] == 0 and empty["realized_itm_rate"] is None
    assert cal["base_brier"] == 0.0 and cal["brier_skill"] is None  # no variance


# ------------------------------------------------------- type 1 / type 2 errors

def test_type1_is_the_in_the_money_share_of_followed_shorts(tmp_path):
    _short(tmp_path, 105, p_itm=0.2, status="followed")     # in
    _short(tmp_path, 115, p_itm=0.3, status="followed")     # out
    _short(tmp_path, 115, p_itm=0.1, status="followed")     # out
    _short(tmp_path, 105, p_itm=None, status="followed")    # in, no stated odds
    _short(tmp_path, 105, p_itm=0.9, status="declined")     # not followed
    _short(tmp_path, 105, p_itm=0.9)                        # unresolved
    _short(tmp_path, 105, p_itm=0.9, side="long", status="followed")  # not short
    _score(tmp_path)
    t1 = scoreboard.build(tmp_path)["type1"]
    assert t1["n"] == 4
    assert t1["rate"] == pytest.approx(0.5)                 # 2 of 4
    assert t1["reference_rate"] == pytest.approx(0.2)       # (0.2+0.3+0.1)/3
    assert t1["reference_n"] == 3
    assert t1["decidable"] is False


def test_type1_reference_is_none_when_no_odds_were_stated(tmp_path):
    _short(tmp_path, 105, p_itm=None, status="followed")
    _score(tmp_path)
    t1 = scoreboard.build(tmp_path)["type1"]
    assert (t1["n"], t1["rate"]) == (1, 1.0)
    assert t1["reference_rate"] is None and t1["reference_n"] == 0


def test_type2_is_the_out_of_the_money_share_of_gate_rejections(tmp_path):
    _short(tmp_path, 115, p_itm=0.4, kind="gate_reject")    # out: a wrong "no"
    _short(tmp_path, 115, p_itm=0.3, kind="gate_reject")    # out: a wrong "no"
    _short(tmp_path, 105, p_itm=0.2, kind="gate_reject")    # in: a right "no"
    _short(tmp_path, 115, p_itm=0.2)                        # a proposal, not a reject
    _short(tmp_path, 115, p_itm=0.2, kind="search_candidate")
    _score(tmp_path)
    t2 = scoreboard.build(tmp_path)["type2"]
    assert t2["n"] == 3
    assert t2["rate"] == pytest.approx(2 / 3)
    assert t2["reference_rate"] == pytest.approx(0.7)       # 1 - (0.4+0.3+0.2)/3
    assert t2["reference_n"] == 3
    assert t2["decidable"] is False


def test_binomial_p_value_against_hand_computed_cases():
    # one trial at 20%: seeing the hit has probability 0.2; the miss (0.8) is
    # likelier, so only the hit counts as "at least this surprising"
    assert scoreboard.binomial_p_value(1, 1, 0.2) == pytest.approx(0.2)
    # ten fair flips, zero heads: 0 and 10 heads are equally rare, 2 / 1024
    assert scoreboard.binomial_p_value(0, 10, 0.5) == pytest.approx(2 / 1024)
    # ten fair flips, five heads: the likeliest result, nothing is less surprising
    assert scoreboard.binomial_p_value(5, 10, 0.5) == pytest.approx(1.0)


def test_a_rate_becomes_decidable_only_when_chance_is_an_unlikely_story():
    yes = scoreboard.rate_verdict(18, 20, 0.2)
    assert yes["decidable"] is True and "n=20" in yes["decidable_note"]
    no = scoreboard.rate_verdict(1, 1, 0.2)        # one assignment proves nothing
    assert no["decidable"] is False and "n=1" in no["decidable_note"]
    none = scoreboard.rate_verdict(0, 0, 0.2)
    assert none["decidable"] is False
    blind = scoreboard.rate_verdict(3, 4, None)    # nothing to compare against
    assert blind["decidable"] is False


# ------------------------------------------------------ advisor vs mechanical

def _pairs(store):
    # close 100, every strike 110: all expire worthless, so P&L = the credit.
    # advisor credits 2, 1, 3, 2 against a control credit of 1 each:
    # differences 1, 0, 2, 1
    _short(store, 110, credit=2.0, mech_credit=1.0, default_label="A")
    _short(store, 110, credit=1.0, mech_credit=1.0, default_label="A")
    _short(store, 110, credit=3.0, mech_credit=1.0)   # one row: it IS the default
    _short(store, 110, credit=2.0, mech_credit=1.0)


def test_advisor_vs_mechanical_n_needed_arithmetic(tmp_path):
    _pairs(tmp_path)
    _score(tmp_path, close=100.0)
    avm = scoreboard.build(tmp_path)["advisor_vs_mechanical"]
    assert avm["n"] == 4
    assert avm["mean_diff"] == pytest.approx(1.0)            # (1+0+2+1)/4
    # deviations 0, -1, 1, 0 -> sum of squares 2 -> sd = sqrt(2/3)
    assert avm["sd_diff"] == pytest.approx(math.sqrt(2 / 3))
    assert avm["mean_control_pnl"] == pytest.approx(1.0)
    assert avm["delta"] == pytest.approx(0.25)               # 0.25 * |1.0|
    # (2.8 * 0.81650 / 0.25)^2 = 9.14476^2 = 83.63 -> 84
    assert avm["n_needed"] == 84
    assert avm["decidable"] is False
    assert avm["decidable_note"] == (
        "n=4 of ~84 needed to detect a 25% difference — not decidable yet")
    assert "2.8" in avm["formula"] and "ceil" in avm["formula"]
    assert "0.25" in avm["formula"]


def test_n_needed_formula_directly():
    assert scoreboard.n_needed(1.0, 0.5) == 32        # (2.8*1/0.5)^2 = 31.36
    assert scoreboard.n_needed(2.0, 0.28) == 400      # (2.8*2/0.28)^2 = 400
    assert scoreboard.n_needed(None, 0.5) is None     # one pair has no spread
    assert scoreboard.n_needed(1.0, 0.0) is None      # nothing to detect against


def test_pairs_need_both_a_default_row_and_a_scored_control(tmp_path):
    _pairs(tmp_path)
    b_row = {"label": "B", "type": "call", "side": "short", "strike": 112,
             "expiry": EXP, "credit_est": 1.2, "credit_basis": "quote"}
    _short(tmp_path, 110, credit=9.0, mech_credit=1.0, extra_rows=[b_row])  # no default named
    _short(tmp_path, 110, credit=9.0)                                       # no control
    _short(tmp_path, 110, credit=None, mech_credit=1.0)                     # no credit
    _short(tmp_path, 110, credit=9.0, mech_credit=1.0, kind="gate_reject")  # not advice
    _score(tmp_path, close=100.0)
    assert scoreboard.build(tmp_path)["advisor_vs_mechanical"]["n"] == 4


def test_one_pair_has_no_spread_and_says_so(tmp_path):
    _short(tmp_path, 110, credit=2.0, mech_credit=1.0)
    _score(tmp_path, close=100.0)
    avm = scoreboard.build(tmp_path)["advisor_vs_mechanical"]
    assert avm["n"] == 1 and avm["mean_diff"] == pytest.approx(1.0)
    assert avm["sd_diff"] is None and avm["n_needed"] is None
    assert avm["decidable"] is False
    assert "n=1" in avm["decidable_note"]


def test_enough_pairs_makes_the_comparison_decidable(tmp_path):
    # control 2.0 each -> delta 0.5; differences alternate 0.9 / 1.1 over 8
    # pairs -> sd = sqrt(8 * 0.01 / 7) = 0.1069 -> (2.8 * 0.1069 / 0.5)^2 = 0.36 -> 1
    for i in range(8):
        _short(tmp_path, 110, credit=2.9 if i % 2 else 3.1, mech_credit=2.0)
    _score(tmp_path, close=100.0)
    avm = scoreboard.build(tmp_path)["advisor_vs_mechanical"]
    assert avm["n"] == 8 and avm["n_needed"] == 1
    assert avm["decidable"] is True
    assert avm["decidable_note"].endswith("decidable")
    assert "not decidable" not in avm["decidable_note"]


# ------------------------------------------------------- overlay vs no-write

def test_overlay_vs_no_write_over_followed_short_calls(tmp_path):
    # close 125
    _short(tmp_path, 130, credit=1.5, status="followed")    # out: +1.5
    _short(tmp_path, 110, credit=1.5, status="followed")    # 1.5 - 15 = -13.5
    _short(tmp_path, 130, credit=2.0, status="followed")    # out: +2.0
    _short(tmp_path, 110, credit=1.5, status="declined")    # not followed
    _short(tmp_path, 120, credit=3.0, type_="put", status="followed")  # not a call
    _score(tmp_path, close=125.0)
    ov = scoreboard.build(tmp_path)["overlay_vs_no_write"]
    assert ov["n"] == 3
    assert ov["sum"] == pytest.approx(-10.0)
    assert ov["mean"] == pytest.approx(-10.0 / 3)
    assert ov["share_negative"] == pytest.approx(1 / 3)
    assert ov["decidable"] is False


# -------------------------------------------------------------------- rulings

def test_rulings_share_helped(tmp_path):
    _ruling(tmp_path, "hold")                # close 104 vs 100: right
    _ruling(tmp_path, "roll")                # right
    _ruling(tmp_path, "exit")                # wrong
    _ruling(tmp_path, "hold")                # right
    _ruling(tmp_path, "hold", ref_price=2.0, ref_kind="option")   # unscorable
    _score(tmp_path, close=104.0)
    board = scoreboard.build(tmp_path)
    assert board["rulings"]["n"] == 4
    assert board["rulings"]["share_helped"] == pytest.approx(0.75)
    assert board["rulings"]["decidable"] is False
    assert board["integrity"]["unscorable"] == 1


# ------------------------------------------------------------------ integrity

def test_integrity_reports_chain_problems_invalid_and_unscorable(tmp_path):
    _short(tmp_path, 115)
    _short(tmp_path, 115, credit=None)                              # unscorable
    _short(tmp_path, 115, made_at="2026-03-20T10:00:00Z")           # not frozen
    _score(tmp_path)
    clean = scoreboard.build(tmp_path)["integrity"]
    assert clean == {"chain_problems": [], "invalid": 1, "unscorable": 1}
    path = tmp_path / "ledger" / "proposals.jsonl"
    path.write_bytes(path.read_bytes().replace(b'"p_itm": 0.2', b'"p_itm": 0.9', 1))
    problems = scoreboard.build(tmp_path)["integrity"]["chain_problems"]
    assert problems == ledger.verify_chain(tmp_path) and problems


def test_not_frozen_rows_enter_no_statistic(tmp_path):
    late = "2026-03-20T10:00:00Z"
    _short(tmp_path, 105, p_itm=0.2, mech_credit=1.0, status="followed",
           made_at=late)
    _short(tmp_path, 115, p_itm=0.2, kind="gate_reject", made_at=late)
    _score(tmp_path)
    b = scoreboard.build(tmp_path)
    assert b["calibration"]["n"] == 0
    assert b["type1"]["n"] == 0 and b["type2"]["n"] == 0
    assert b["advisor_vs_mechanical"]["n"] == 0
    assert b["overlay_vs_no_write"]["n"] == 0
    assert b["integrity"]["invalid"] == 3      # two rows and one control


# ------------------------------------------------------- empty and tiny ledgers

def test_empty_ledger_builds_and_says_so_in_one_line(tmp_path):
    board = scoreboard.build(tmp_path / "nowhere")
    assert board["counts"]["total"] == 0
    assert board["calibration"]["n"] == 0 and board["calibration"]["brier"] is None
    assert board["type1"]["rate"] is None and board["type2"]["rate"] is None
    assert board["advisor_vs_mechanical"]["mean_diff"] is None
    assert board["overlay_vs_no_write"]["mean"] is None
    assert board["rulings"]["share_helped"] is None
    text = scoreboard.format_text(board)
    assert len(text.splitlines()) == 1
    assert "nothing" in text.lower()


def test_unscored_ledger_does_not_raise(tmp_path):
    _short(tmp_path, 115, mech_credit=1.0, status="followed")
    _ruling(tmp_path, "hold")
    text = scoreboard.format_text(scoreboard.build(tmp_path))   # nothing scored
    assert "n=0" in text


def test_one_row_of_everything_does_not_raise(tmp_path):
    _short(tmp_path, 105, mech_credit=1.0, status="followed")
    _short(tmp_path, 115, kind="gate_reject")
    _ruling(tmp_path, "hold")
    _score(tmp_path)
    board = scoreboard.build(tmp_path)
    assert board["calibration"]["n"] == 2
    assert board["type1"]["n"] == board["type2"]["n"] == 1
    assert board["overlay_vs_no_write"]["n"] == 1
    scoreboard.format_text(board)


# ----------------------------------------------------------------------- text

def _busy(store):
    _pairs(store)
    for strike, status in ((105, "followed"), (115, "followed"),
                           (115, "declined"), (105, "modified")):
        _short(store, strike, status=status)
    _short(store, 115, p_itm=0.4, kind="gate_reject")
    _short(store, 105, p_itm=0.3, kind="gate_reject", status="overridden")
    _short(store, 115, kind="search_candidate")
    _short(store, 115, credit=None)
    _ruling(store, "hold")
    _ruling(store, "exit")
    _short(store, 115, made_at="2026-03-20T10:00:00Z")      # recorded too late
    _score(store, close=108.0)


def test_text_is_short_plain_and_every_section_says_if_it_is_decidable(tmp_path):
    _busy(tmp_path)
    text = scoreboard.format_text(scoreboard.build(tmp_path))
    lines = text.splitlines()
    assert len(lines) <= 25
    assert not re.search(r"\d{8}-[A-Z]+-\d+", text)          # no internal ids
    for jargon in ("Brier", "brier", "control:", "gate_reject",
                   "search_candidate", "type1", "type 1", "type2", "type 2",
                   "p_itm", "vs_no_write", "pnl", "jsonl", "prev"):
        assert jargon not in text, jargon
    assert text.count("ecidable") >= 6                       # one per section
    assert "not decidable yet" in text
    assert "ceil" in text and "2.8" in text                  # formula is stated
    # every line that reports a rate or an average carries its n
    for line in lines:
        if "%" in line or "per share" in line:
            assert "n=" in line, line


def test_text_flags_broken_records_without_printing_ids(tmp_path):
    _busy(tmp_path)
    path = tmp_path / "ledger" / "proposals.jsonl"
    path.write_bytes(path.read_bytes().replace(b'"p_itm": 0.2', b'"p_itm": 0.9', 1))
    text = scoreboard.format_text(scoreboard.build(tmp_path))
    assert "altered" in text or "problem" in text
    assert not re.search(r"\d{8}-[A-Z]+-\d+", text)
    assert len(text.splitlines()) <= 25


def test_text_reports_the_reliability_table_once_there_are_fifty(tmp_path):
    _fifty(tmp_path)
    text = scoreboard.format_text(scoreboard.build(tmp_path))
    assert "n=50" in text
    assert len(text.splitlines()) <= 25


# -------------------------------------------------------------- never writes

def test_scoreboard_is_a_pure_reader(tmp_path):
    _busy(tmp_path)
    d = tmp_path / "ledger"
    before = {p.name: p.read_bytes() for p in d.iterdir()}
    scoreboard.format_text(scoreboard.build(tmp_path, since="2026-03-01"))
    assert {p.name: p.read_bytes() for p in d.iterdir()} == before
    assert write_calls(SRC.read_text(), allow_append=False) == []
    assert "ledger.append" not in SRC.read_text()


def test_no_function_in_the_three_modules_writes_outside_store_ledger(
        tmp_path, monkeypatch):
    """Run every public entry point end to end from an unrelated working
    directory; the only files that may exist afterwards are the three ledger
    files under <store_dir>/ledger/."""
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    store = tmp_path / "store"
    _busy(store)
    pid = _short(store, 115, mech_credit=1.0, made_at="2026-03-21T10:00:00Z")
    ledger.record_resolution(store, pid, "followed", label="A",
                             fill={"price": 1.4, "quantity": 1,
                                   "date": "2026-03-21"}, at=MON)
    ledger.read_proposals(store), ledger.read_resolutions(store)
    ledger.read_outcomes(store), ledger.latest_resolutions(store)
    ledger.status_of(store, pid), ledger.verify_chain(store)
    scorer.pending(store, "2026-04-30")
    scorer.score(store, lambda s, d: 108.0, "2026-04-30")
    scoreboard.format_text(scoreboard.build(store))
    with pytest.raises(ValueError):
        ledger.record_proposal(store, kind="nope", symbol="XYZ",
                               structure="x", rows=[])
    files = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*")
                   if p.is_file())
    assert files == ["store/ledger/outcomes.jsonl",
                     "store/ledger/proposals.jsonl",
                     "store/ledger/resolutions.jsonl"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cwd", "store"]
    assert list(cwd.iterdir()) == []
