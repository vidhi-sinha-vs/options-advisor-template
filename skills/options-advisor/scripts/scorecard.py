"""Edge / risk scorecard math.

Pure functions for the post-trade and pre-trade quantitative metrics in the
research framework (reference/FRAMEWORK.md). No I/O.
"""


def expected_value_per_trade(p_win, avg_win, p_loss, avg_loss, costs):  # FW-4.1
    """EV = P(win)*avg_win - P(loss)*avg_loss - costs (net of frictions)."""
    return p_win * avg_win - p_loss * avg_loss - costs


def premium_capture(credit_kept, initial_credit):  # FW-4.2
    """Fraction of the initial short-call credit actually kept."""
    if initial_credit == 0:
        raise ValueError("initial_credit must be non-zero")
    return credit_kept / initial_credit


def realized_overwrite_drag(stock_only_return, covered_call_return):  # FW-4.3
    """Return given up by overwriting: positive means stock-only would have won."""
    return stock_only_return - covered_call_return


def sharpe(ann_return, rf, ann_vol):  # FW-4.4
    """Annualized excess return per unit of total volatility."""
    if ann_vol == 0:
        raise ValueError("ann_vol must be non-zero")
    return (ann_return - rf) / ann_vol


def sortino(ann_return, rf, downside_dev):  # FW-4.4
    """Annualized excess return per unit of downside deviation."""
    if downside_dev == 0:
        raise ValueError("downside_dev must be non-zero")
    return (ann_return - rf) / downside_dev
