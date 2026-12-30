---
name: overwrite-strike-selection
description: Overwrite strikes are chosen trajectory-first - check RSI trajectory, 5-day momentum, the nearest swing high and the 50-day SMA, and on rising momentum prefer a strike above both the swing high and the 50-day SMA.
type: parameter
kind: rule-default
---

**Rule:**
- Before recommending any overwrite strike, compute: RSI trajectory (the direction over recent days, not just the level), 5-day momentum, the nearest swing high, and the 50-day SMA.
- On rising momentum (for example a V-bounce off an oversold reading), prefer strike > max(nearest swing high, 50-day SMA), accepting less premium.
- The conversation does NOT default to the shield end on conviction holds: the shield strike and a 0.20-0.30 delta band strike are priced side by side and you pick (see `overwrite-band-pricing-rule`). Each row states its distance to the swing high / 50-day SMA.

**Why:** A strike set below a recent swing high while a rebound is under way is the catchable way to get run over; a 50-day SMA just under the strike is real resistance, but the swing high above it is where a bounce is likely to travel.

**Yours to set:** Which names are conviction holds you would rather not have called away - SET YOUR OWN (it shapes which row you tend to pick, not the rule).

**Unclear in source:** the swing-high lookback window is not fixed (one worked example used 15 days); the size of RSI / 5-day move that counts as "rising momentum" is not given as a threshold.
