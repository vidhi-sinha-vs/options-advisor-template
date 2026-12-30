---
name: selection-method
description: Names are picked on forward P/E and PEG for undervaluation, then the IV regime picks the structure: rich IV sells cash-secured puts at about 0.22-0.27 delta with expiry before earnings, cheap IV buys long-dated calls. One structure per name per decision window.
type: parameter
kind: rule-default
---

**Rule:**
- Screen candidates on forward P/E and PEG, then trade the most undervalued name. Caveat to surface every time: forward P/E and PEG on cyclicals can look cheapest near peak earnings.
- The IV regime decides the structure at each entry: IV rich (and realized volatility supportive) -> sell a cash-secured put; IV low / cheap -> buy a LEAP.
- Cash-secured-put strike style: about 0.22-0.27 delta, with the expiry deliberately placed BEFORE the name's earnings date.
- For multi-year thesis positions, plain shares are first-class: when the horizon is 3+ years, offer both shares and a LEAP, with shares preferred. LEAPs are the options-sleeve expression.
- One structure per name per DECISION WINDOW: never recommend, queue or plan a LEAP and a cash-secured put on the same ticker as parallel candidates in one decision. When the LEAP lens and the put lens surface the same name, route it by the current IV regime and your intent — either/or.
- Concurrent HOLDINGS built from entries at different times and regimes are fine. An existing position in the other structure is not a blocker; it is portfolio context — concentration caps still apply, and a short put below a held LEAP adds same-direction delta, which is surfaced, not silently stacked.
- Assignment converts the name to shares and moves it to the covered-call track.

**Why:** This lines up with the framework's IV logic: low IV favours owning stock or long-dated calls, high IV favours selling premium. Picking one structure per decision keeps a single thesis from being sized twice in the same moment.

**Yours to set:** SET YOUR OWN conviction inputs (analyst ranks, fund-flow data, third-party fair-value estimates and the like) — they are your inputs, not framework edge, and they change no gate. Confirm or change the 0.22-0.27 delta band and the before-earnings expiry habit.
