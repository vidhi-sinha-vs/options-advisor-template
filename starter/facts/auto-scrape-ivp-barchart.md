---
name: auto-scrape-ivp-barchart
description: Where IV percentile can be read at decision time: Barchart is blocked for the Chrome browser tool, while Market Chameleon's IV overview page is readable without a login; whether lookups run without asking is your choice.
type: parameter
kind: method-note
---

**Finding:** For the IV-percentile step of a trade check, Barchart cannot be read through the Chrome browser tool — its safety restrictions block the site. Market Chameleon works without a login: `marketchameleon.com/Overview/<TICKER>/IV/` shows the last price, 30-day IV, "IV30 % Rank" (the one-year percentile), 20-day and 252-day historical vol, and an estimated earnings date.

**How to apply:** Read the percentile from Market Chameleon at decision time and fold it into the advice (SKILL.md Workflow 2). Compute IV rank from the 52-week IV high and low as a cross-check; a wide gap between rank and percentile is worth stating. Voice the IV-percentile floor as a low-confidence advisory, not a hard gate. No standing permission comes with this template: the advisor asks before each browser lookup unless you tell it lookups may run without asking — that is your decision to make.
