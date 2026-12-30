---
name: csp-iv-ceiling
description: No implied-volatility ceiling on plain cash-secured puts on wheelable (own-worthy) names; non-wheelable names get defined-risk spreads only at any IV. The 30-day expected move and the collateral are stated at every entry.
type: parameter
kind: rule-default
---

**Rule:**
- WHEELABLE (own-worthy) names: plain cash-secured puts are allowed at ANY IV. There is no ceiling, and the "sell IV above 60% only via spreads" line does NOT apply to them — on a wheelable name assignment is acceptable by definition, so there is no income-versus-acquisition split.
- NON-wheelable names: no plain short puts at any IV (FW-1.6); defined-risk spreads only, per Level 3.
- Unchanged gates: the event window (FW-1.2, no puts into an earnings print), decline speed (FW-1.5, no new capital into a fast fall), the collateral caps (`csp-cap-structure`) and per-name volatility sizing.
- Mandatory at entry: state the 30-day expected move (IV x sqrt(30/365)) and the collateral, so the gap being underwritten is explicit. At IV above 100, also state the one-sigma assignment price out loud.
- Engine note: `csp-lens-params` carries `iv_ceiling_pct: 999` as the "no ceiling" sentinel (the parser needs a positive number), so the `spreads_only` marker never fires on a wheelable name.

**Why:** Premium scales with IV and is priced roughly fairly, and a far wing costs a similar share of the short premium at any IV (RESEARCH.md §4q, §4r), so a fixed IV ceiling is an owner dial and not an evidence-backed line. What protects you is owning only names you want, plus the event, speed and collateral gates.

**Yours to set:** SET YOUR OWN list of wheelable (own-worthy) names. If you would rather keep a ceiling, SET YOUR OWN number in `csp-lens-params` in place of the sentinel.
