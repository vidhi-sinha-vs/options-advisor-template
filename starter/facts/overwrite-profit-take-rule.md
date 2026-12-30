---
name: overwrite-profit-take-rule
description: Every overwrite / PMCC short-call leg gets a resting GTC buy-to-close placed at entry - capture target 40% of credit on high-vol names, 50% on the rest; the 1.5x loss trigger is unchanged; a remaining-rent readout sits beside it as a prompt, never an order.
type: parameter
kind: rule-default
---

**Rule:**
1. Every overwrite and PMCC short-call leg gets a resting GTC buy-to-close placed AT ENTRY (exit rules written before entry).
2. Target = capture **40% of credit** (order rests at 0.60x credit) when the name is in the high-vol sizing bucket - 30-day realized vol > 1.5x the portfolio median - else capture **50% of credit** (order rests at 0.50x credit). No new threshold: the bucket already exists for sizing.
3. Re-write after a fill only when the entry gates re-pass at the regime's delta, with the FW-1.4 size-down input if the volatility risk premium is still low. A fast exit is not a licence to chase.
4. The FW-8.3 loss trigger stays at **1.5x** credit. Together: roughly +40% / -50% of credit bounds per cycle on volatile names.
5. Side-by-side readout (prompt only): every open short leg in the daily scan shows capture %, days left, and remaining rent annualized (time value only; on spot for calls, on strike for puts; x365 / days left) flagged against the rent floor in `overwrite-entry-floor`. Under the floor means "look closer at exiting" - never an order. The resting orders are not changed by it.

Every overwrite / PMCC proposal states strike, days to expiry, credit AND the resting-order price, with the bucket it fell in.

**Why:** The loss side had a mechanical rule and the win side had none, so open gains could round-trip into a fired loss line. This is a house convention for risk reduction, not evidence - no verified study supports any fixed-percentage exit (RESEARCH.md §4s, ST-10). Accepted cost: more round trips and bid/ask per dollar of income, and on calm names some premium that would have expired worthless is given up. Judge it on drawdown per cycle, not income per trade.

**Yours to set:** Nothing - confirm or change the thresholds above (the 40% / 50% capture targets and the 1.5x loss multiple are conventions; SET YOUR OWN if you prefer different ones).
