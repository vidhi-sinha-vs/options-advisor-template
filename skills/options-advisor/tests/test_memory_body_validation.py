"""Write-time validation of machine-parsed fact bodies (audit 2026-08-07, F-B5).

Doctrine under test: a fact whose body is a parser input must fail AT WRITE
TIME, never at the next scan — three silent lens outages
came from prose stored into parser-input bodies, each "protected" only by a
warning in its own description. Also pins the dialect unification: `#` comment
lines are legal in EVERY fact parser, including the two that rejected them.
All fixtures synthetic.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

import bookrisk
import screener
import usermemory


GOOD_CSP = "own_worthy: AAPL, MSFT\ncap_usd: 10000\niv_ceiling_pct: 80\n"


def test_malformed_csp_lens_body_is_refused_at_write(tmp_path):
    with pytest.raises(ValueError, match="csp-lens-params.*parser"):
        usermemory.write_fact(tmp_path, "csp-lens-params", "d",
                              "a prose sentence, not key: value pairs",
                              source="stated")
    assert not (tmp_path / "csp-lens-params.md").exists()


def test_wellformed_csp_lens_body_writes(tmp_path):
    usermemory.write_fact(tmp_path, "csp-lens-params", "d", GOOD_CSP,
                          source="stated")
    assert (tmp_path / "csp-lens-params.md").exists()


def test_unregistered_fact_bodies_stay_free_text(tmp_path):
    usermemory.write_fact(tmp_path, "some-preference", "d",
                          "Any prose at all is fine here.", source="stated")
    assert (tmp_path / "some-preference.md").exists()


def test_comment_line_no_longer_breaks_csp_lens_parser():
    """The exact breakage: a `#` annotation in csp-lens-params."""
    parsed = screener.parse_csp_lens_params(
        "# cap re-indexed 2026-08-04 at the live re-mark\n" + GOOD_CSP)
    assert parsed["cap_usd"] == 10000.0


def test_comment_line_no_longer_breaks_book_risk_parser():
    parsed = bookrisk.parse_book_risk_params(
        "# annotated 2026-08-07\n"
        "cluster_shortput_cap_pct: 25\ncluster_leap_cap_pct: 35\n"
        "cluster_semis: NVDA, AMD\n")
    assert parsed["clusters"]["semis"] == ["NVDA", "AMD"]


def test_non_comment_prose_still_raises():
    """Comments are legal; bare prose is still refused, still naming the line."""
    with pytest.raises(ValueError, match="line 1"):
        screener.parse_csp_lens_params("never append prose here\n" + GOOD_CSP)


def test_earnings_calendar_body_gate(tmp_path):
    with pytest.raises(ValueError, match="earnings-calendar.*parser"):
        usermemory.write_fact(tmp_path, "earnings-calendar", "d",
                              "NVDA prints in late August probably",
                              source="stated")


def test_price_levels_body_gate(tmp_path):
    with pytest.raises(ValueError, match="price-levels.*parser"):
        usermemory.write_fact(tmp_path, "price-levels", "d",
                              "GLD: watch 363; also FN looks weak lately",
                              source="stated")


def test_account_approvals_body_gate(tmp_path):
    with pytest.raises(ValueError, match="account-approvals.*parser"):
        usermemory.write_fact(tmp_path, "account-approvals", "d",
                              "fidelity is not allowing options on blink",
                              source="stated")
    usermemory.write_fact(tmp_path, "account-approvals", "d",
                          "# confirmed with the broker\nfidelity-blink: no",
                          source="stated")
    assert (tmp_path / "account-approvals.md").exists()


def test_assignment_rulings_body_is_validated_at_write_time(tmp_path):
    """The standing assignment answers are read by code (advise.build_candidate),
    so a malformed line must fail at the write, not at the next question
    (audit 2026-11-24: the rulings lived in two prose facts no code could read)."""
    import pytest
    import usermemory
    usermemory.write_fact(str(tmp_path), "assignment-rulings", "per-account assignment rulings",
                          "robinhood MU: yes  # stated\nfidelity TSLA: yes\n# a comment\n",
                          source="inferred")
    with pytest.raises(ValueError, match="assignment-rulings"):
        usermemory.write_fact(str(tmp_path), "assignment-rulings", "per-account assignment rulings",
                              "MU is fine on Robinhood\n", source="inferred")
