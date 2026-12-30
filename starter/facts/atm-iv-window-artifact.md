---
name: atm-iv-window-artifact
description: The scan samples at-the-money IV from a forward window, so an earnings print inside that window but after the sellable expiry inflates scan VRP; the error has only ever overstated sell-side attractiveness.
type: reference
kind: method-note
---

**Finding:** The scan samples at-the-money IV from the 25–50 day window (the FW-7.10 caveat in SCREENER.md). When an earnings print falls inside that window but after the expiry you would actually sell, the scan's VRP is mostly the earnings build, not premium you can harvest. Three measured instances, scan VRP versus VRP on the tradable pre-print expiry, in vol points: +8.6 versus +0.95; +12.7 versus +3.1; +8.2 versus −0.3.

In the cleanest case, with both sides priced from the live chain in the same minute, the pre-print expiry sat near −0.3, the expiry spanning the print near +6.7, and the scan at +8.2 — roughly seven of the scan's eight points were the print. The error has never gone the other way. The only expiry that pays is the one that sells the event, and single-name event-vol selling has no verified edge net of costs (RESEARCH.md §4m).

**How to apply:** Treat a high scan VRP on a name with a print roughly 16–50 days out as unpriced, not as a candidate. Whenever an event sits between the scan's sample and the expiry you would trade, price the traded expiry off the live option chain (per-strike delta and implied volatility) before acting — never the scan's ATM IV. If you measure another instance, add the row to the SCREENER.md table first; the tracked doc is the durable copy.
