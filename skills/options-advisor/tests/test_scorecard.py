"""Tests for the edge/risk scorecard math (reference/FRAMEWORK.md §Risk scorecard)."""
import math

import pytest

from scorecard import (
    expected_value_per_trade,
    premium_capture,
    realized_overwrite_drag,
    sharpe,
    sortino,
)


def test_expected_value_is_net_of_costs():
    # 0.65*1.0 - 0.35*2.0 - 0.10 = 0.65 - 0.70 - 0.10 = -0.15
    ev = expected_value_per_trade(p_win=0.65, avg_win=1.0, p_loss=0.35, avg_loss=2.0, costs=0.10)
    assert ev == pytest.approx(-0.15)


def test_premium_capture_is_kept_over_initial():
    assert premium_capture(credit_kept=0.5, initial_credit=2.0) == pytest.approx(0.25)


def test_premium_capture_zero_initial_raises():
    with pytest.raises(ValueError):
        premium_capture(credit_kept=0.5, initial_credit=0.0)


def test_overwrite_drag_is_stock_minus_covered_call():
    # If stock-only beat the covered call, drag is positive (you gave up return).
    assert realized_overwrite_drag(stock_only_return=0.20, covered_call_return=0.12) == pytest.approx(0.08)


def test_sharpe_excess_return_over_vol():
    assert sharpe(ann_return=0.104, rf=0.04, ann_vol=0.129) == pytest.approx(0.4961, abs=1e-3)


def test_sharpe_zero_vol_raises():
    with pytest.raises(ValueError):
        sharpe(ann_return=0.1, rf=0.04, ann_vol=0.0)


def test_sortino_uses_downside_deviation():
    assert sortino(ann_return=0.104, rf=0.04, downside_dev=0.09) == pytest.approx(0.7111, abs=1e-3)


def test_sortino_zero_downside_raises():
    with pytest.raises(ValueError):
        sortino(ann_return=0.1, rf=0.04, downside_dev=0.0)
