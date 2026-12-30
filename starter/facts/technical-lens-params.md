---
name: technical-lens-params
description: MACHINE-READ technical-lens settings: the RSI floor and the two moving-average crossover lenses (golden cross as a recovery lens, death cross as a drawdown lens). Owner parameters, not research findings.
type: parameter
kind: params
---

rsi_floor: 38
golden_cross_lens: recovery
death_cross_lens: drawdown
cross_lookback_sessions: 252

# '#' comment lines and blank lines are skipped; bare prose raises.
# rsi_floor is an OWNER PARAMETER, not evidence: reference/RESEARCH.md carries no claim supporting
# any RSI level (Wilder's own convention is 30). State it as your parameter whenever it appears.
# On a broad risk-off day these lenses fire almost everywhere, so the readout must say how many of
# the scanned names qualify BEFORE listing them — a market-wide move is not N stock-specific signals.
