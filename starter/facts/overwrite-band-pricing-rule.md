---
name: overwrite-band-pricing-rule
description: Every overwrite / PMCC short-call proposal prices two strikes side by side - the shield end and a strike in the regime's standard delta band (0.20-0.30) - with the regime posture naming which row is the default; you pick.
type: parameter
kind: rule-default
---

**Rule:**
- Every overwrite / PMCC short-call proposal prices TWO strikes side by side: (a) the shield end, (b) a strike inside the standard band. Two rows per name; never collapse to one row to save space.
- The band row uses the regime's own FW-2.1 / FW-2.6 band. 0.20-0.30 delta is the common interior of healthy-uptrend (0.18-0.32), sideways (0.22-0.37) and the PMCC short leg (0.20-0.30). Inside the earnings window a PMCC leg's band row is 0.15-0.25 (FW-2.6).
- Each row carries: strike, delta, days to expiry, credit, annualized rent on spot vs the 8.0% floor (`overwrite-entry-floor`), the resting GTC buy-to-close price (`overwrite-profit-take-rule`: 40% capture high-vol / 50% rest), distance to the nearest swing high / 50-day SMA (`overwrite-strike-selection`), and what assignment would mean (for a PMCC: sell the LEAP, never exercise).
- FW-1.5 posture names the DEFAULT row. Posture `standard`: the band strike is the default and the shield is the alternative. Posture `shield_only` or `defensive_partial` (strong uptrend at <= 0.15 delta per FW-2.4, slow decline, underwater-LEAP re-cap): the band strike is priced for comparison only, with the posture flag stated on the line - never proposed as if the posture allowed it. Your one-word override stays yours.
- On an UNDERWATER PMCC leg both rows obey `pmcc-underwater-recap-rule`.
- Unchanged by this rule: entry gates, the IVP read, the rent floor, the pacing caps, the resting exit placed at entry, the 1.5x loss line.

**Why:** Defaulting every ticket to the far-out-of-the-money shield end raises the win rate but shrinks the premium collected; pricing both rows makes that trade-off visible each time instead of deciding it silently. On strong-uptrend names the band row is a comparison, not new premium - the rule changes outcomes only on standard-posture names.

**Yours to set:** Nothing - confirm or change the thresholds above. (Per-name assignment rulings, e.g. a name you never want called away, are SET YOUR OWN.)
