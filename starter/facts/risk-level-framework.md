---
name: risk-level-framework
description: You trade under the house 1-5 risk-level ladder in RISK-LEVELS.md. One standing level holds every week until you say otherwise, and every recommendation is cut to that level's own caps and gates. The advisor never chooses the level.
type: parameter
kind: rule-default
---

**Rule:** The ladder itself (Level 1 Preserve to Level 5 Aggressive, with each level's strategies, sizing, concentration line and the market-condition gates) is in `skills/options-advisor/reference/RISK-LEVELS.md` and is not restated here.
- Standing level: 3. It stands every week without a declaration; you say so only when you want 4 or 2. The level is a ceiling, not a target. The advisor never chooses it.
- Every recommendation is cut to the standing level's caps and gates. Flag when a gate pushes a proposed trade above that level (earnings inside expiry counts the trade one level higher).
- The level's OWN lines govern. "Everything in Level 2" inside Level 3 means the strategy MENU carries up, not Level 2's concentration or sizing lines.
- The Level 3 concentration line ("at most 1 new trade in a sector where you already have an open position") counts NEW EXPOSURE only: cash-secured puts, defined-risk spreads, LEAP entries, share lots. Covered calls over held shares and short calls over held LEAPs do not count; they are governed by the overwrite caps (`overwrite-entry-floor`). One operative rule per risk.
- The index-ETF spread lens (FW-7.16) sizes its wing to its own max-loss parameter in `spread-lens-params`; the level's per-trade line is unchanged for every other spread, and the weekly new-risk cap and open-trade count are unchanged.
- Moving: adjust daily only downward. Moving up mid-week needs one written sentence on what changed. Two consecutive max-loss trades = drop 2 levels for 2 weeks. A higher default needs a full net-positive quarter at the current level.

**Why:** A declared level turns "how much risk this week" into one decision made in advance, so individual trades are sized against a ceiling instead of argued one at a time. The concentration caps are your chosen rules.

**Yours to set:** SET YOUR OWN standing level. No dollar cap is shipped: the per-trade and weekly caps at Levels 3-5, and the spread lens's max-loss parameter, are sized from your own account value by `starter/derive_caps.py` and recorded in the `risk-caps` fact. Confirm or change the shares they are sized from (RISK-LEVELS.md, "Your dollar caps").

**Unclear in source:** a how-to-apply line says to present the Level 2 baseline first and higher-level alternatives only on request; it dates from when the standing level was 2 and was not restated after the level moved to 3.
