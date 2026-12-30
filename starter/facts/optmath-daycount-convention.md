---
name: optmath-daycount-convention
description: Quoted implied vols from a broker or Polygon reconcile with their marks on a calendar day-count; feeding a quoted IV into optmath with trading-day time overstates fair value on short-dated contracts and manufactures phantom negative EV.
type: parameter
kind: method-note
---

**Finding:** Implied vols quoted by a broker or by Polygon solve Black-Scholes against their own marks only when time is measured in calendar days (T = days/365). Passing trading-day time (days/252) into `optmath` with a quoted IV overstates fair value by roughly 15–20% on short-dated contracts. Example: an 18-day put marked at 2.64 with a quoted IV of 46.5% priced at 4.47 with T = 18/252 and at 2.59 with T = 18/365 — a fair-value quote, not a negative-EV trade. Trading-day time is correct only when the sigma was itself annualized on trading days, as `marketdata.realized_vol` is.

**How to apply:** When sigma comes from a quote, pass T as calendar days/365 to every `optmath` function (`price`, `csp_ev`, `prob_itm`, `delta`). The house VRP spread (quoted IV minus realized vol annualized on 252 days) mixes the two conventions, but consistently — keep using it as the ordering and threshold metric; just never feed its IV into `optmath` with days/252. If an EV comes out sharply negative on a short-dated contract, check the day-count before believing it.
