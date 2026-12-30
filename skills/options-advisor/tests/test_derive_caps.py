"""The dollar caps are sized from the user's own account value, never shipped.

`starter/derive_caps.py` turns the shares of the account stated in
`reference/RISK-LEVELS.md` into dollars and records them in three memory facts.
"""
import importlib.util
import re
from pathlib import Path

import pytest

import screener
import usermemory

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("derive_caps", ROOT / "starter" / "derive_caps.py")
dc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dc)

RISK_LEVELS = (ROOT / "skills/options-advisor/reference/RISK-LEVELS.md").read_text()
CSP_BODY = "# your names\nown_worthy: AAA, BBB\ncap_usd: 1\niv_ceiling_pct: 120\n"
SPREAD_BODY = "index_etfs: SPY, QQQ, IWM\nmax_loss_usd: 1\nmax_loss_usd_single_name: 1\n"


@pytest.fixture
def memory(tmp_path):
    usermemory.write_fact(str(tmp_path), "csp-lens-params", "Put settings.", CSP_BODY,
                          source="stated")
    usermemory.write_fact(str(tmp_path), "spread-lens-params", "Spread settings.", SPREAD_BODY,
                          source="inferred")
    return tmp_path


def test_caps_scale_with_the_account():
    caps = dc.derive(100_000)
    assert caps["per_name_collateral"] == 20_000 and caps["total_collateral"] == 40_000
    assert caps["l3_per_trade"] == 1_000 and caps["l3_weekly"] == 2_000
    assert caps["l5_per_trade"] == 2_500 and caps["l34_combined"] == 5_000
    double = dc.derive(200_000)
    assert all(double[k] == 2 * v for k, v in caps.items())


def test_caps_round_down_never_up():
    caps = dc.derive(83_456.78)
    assert caps["l3_per_trade"] == 834            # 834.57 -> 834
    assert caps["per_name_collateral"] == 16_691  # 16,691.36 -> 16,691


def test_the_risk_unit_is_the_one_knob():
    half = dc.derive(100_000, unit_pct=0.5)
    assert half["l3_per_trade"] == 500 and half["l5_weekly"] == 2_000
    assert half["per_name_collateral"] == 20_000  # collateral lines do not move with it


@pytest.mark.parametrize("value", [0, -5, float("nan"), float("inf"), "80000", None])
def test_a_bad_account_value_is_refused(value):
    with pytest.raises(ValueError):
        dc.derive(value)


def test_the_ladder_orders_as_the_levels_do():
    caps = dc.derive(50_000)
    assert caps["learning_position"] < caps["l3_per_trade"] < caps["l4_per_trade"] < caps["l5_per_trade"]
    assert caps["l3_weekly"] < caps["l4_weekly"] < caps["l5_weekly"]
    assert caps["small_sleeve_position"] < caps["small_sleeve_total"] <= caps["full_size_threshold"]
    assert caps["full_size_threshold"] < caps["per_name_collateral"] < caps["total_collateral"]


def test_every_share_the_script_uses_is_stated_in_the_rules_file():
    """The script and RISK-LEVELS.md state the same table; neither drifts alone."""
    table = RISK_LEVELS.split("## Your dollar caps", 1)[1].split("\n---", 1)[0]
    for _, label, pct in dc.COLLATERAL_PCT:
        assert f"| {pct:g}% of the account |" in table, label
    for _, label, mult in dc.LOSS_UNITS:
        assert f"| {mult:g} × the risk unit |" in table, label
    assert f"**{dc.UNIT_PCT_DEFAULT:g}% of the account**" in table


def test_no_dollar_cap_is_shipped_in_the_rules_file():
    ladder = RISK_LEVELS.split("## The Five Levels", 1)[1].split("## Core LEAP Sleeve", 1)[0]
    assert re.findall(r"\$\s?[1-9][\d,]*", ladder) == []


def test_write_records_the_caps_and_keeps_her_own_lines(memory):
    names = dc.write(memory, 80_000, today="2027-01-04")
    assert names == ["risk-caps", "csp-lens-params", "spread-lens-params"]
    csp = usermemory.get_fact(str(memory), "csp-lens-params")
    assert screener.parse_csp_lens_params(csp["body"]) == {
        "own_worthy": ["AAA", "BBB"], "cap_usd": 16_000.0, "iv_ceiling_pct": 120.0}
    assert "# your names" in csp["body"]
    spread = screener.parse_spread_lens_params(
        usermemory.get_fact(str(memory), "spread-lens-params")["body"])
    assert spread["max_loss_usd"] == 800.0 and spread["max_loss_usd_single_name"] == 800.0
    caps = usermemory.get_fact(str(memory), "risk-caps")
    assert "basis_account_value: 80000" in caps["body"] and "l3_per_trade: 800" in caps["body"]


def test_written_caps_are_inferred_until_she_confirms(memory):
    dc.write(memory, 80_000)
    for name in ("risk-caps", "csp-lens-params", "spread-lens-params"):
        assert usermemory.get_fact(str(memory), name)["source"] == "inferred", name
    assert "risk-caps" in {f["name"] for f in usermemory.unratified_facts(str(memory))}


def test_no_figure_reaches_the_published_index(memory):
    dc.write(memory, 80_000)
    index = (memory / "INDEX.md").read_text()
    assert "80000" not in index and "80,000" not in index and "16000" not in index
    assert "$" not in dc.CAPS_DESCRIPTION


def test_a_rerun_resizes_the_same_lines(memory):
    dc.write(memory, 80_000)
    dc.write(memory, 120_000)
    body = usermemory.get_fact(str(memory), "csp-lens-params")["body"]
    assert body.count("cap_usd:") == 1 and "cap_usd: 24000" in body


def test_a_missing_lens_fact_stops_before_anything_is_written(tmp_path):
    with pytest.raises(SystemExit):
        dc.write(tmp_path, 80_000)
    assert usermemory.get_fact(str(tmp_path), "risk-caps") is None
