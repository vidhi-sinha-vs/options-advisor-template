# TSM post-earnings price behavior — 2026-09-30 (descriptive readout, no harness run)

Refresh-by: 2026-10-16

Written 2026-09-30 to answer: how has TSM typically behaved after its earnings, and what percentage of the time has it gone up? Context: a LEAP profit-taking decision ahead of a print. Descriptive statistics only (B-015 frame): a base rate, never a forecast, never a gate input. Refresh after the 2026-10-15 print by appending that row.

## Method

- Earnings dates: 19 prints, 2022-01-13 through 2026-07-16, from AlphaQuery's TSM earnings-history page (all 19 also match TSMC's Thursday mid-month cadence); the nine most recent independently confirmed by a second web source. TSMC reports before the US open, so the reaction is captured by the print-day close versus the prior close.
- Prices: Polygon daily bars (marketdata.PolygonClient.daily_bars, 2021-12-01 to 2026-09-30). Moves are close-to-close: print day, +5 sessions, +20 sessions, all measured from the pre-print close. Gap = print-day open vs prior close.
- Cross-check: Market Chameleon's earnings page (2026-09-30 read) reports an average actual move of 4.0% (absolute) over the last 13 quarters and that options overestimated the move 69% of the time (implied average +/-5.1%). The 19-print mean absolute move computed here is 4.02%; the 2026-07-16 print reads -2.3% on both sources.

## Results

| Print | Prev close | Print close | Print day | Gap at open | +5 sessions | +20 sessions |
|---|---|---|---|---|---|---|
| 2022-01-13 | 132.23 | 139.19 | +5.26% | +6.44% | -5.82% | -8.49% |
| 2022-04-14 | 101.50 | 98.36 | -3.09% | +2.46% | -5.73% | -10.38% |
| 2022-07-14 | 81.29 | 83.67 | +2.93% | +2.04% | +8.00% | +10.12% |
| 2022-10-13 | 64.11 | 66.62 | +3.92% | -1.64% | -0.83% | +10.50% |
| 2023-01-12 | 81.78 | 87.00 | +6.38% | +3.89% | +11.31% | +16.62% |
| 2023-04-20 | 87.23 | 89.29 | +2.36% | +1.25% | -4.08% | +6.21% |
| 2023-07-20 | 103.06 | 97.86 | -5.05% | -4.38% | -3.60% | -11.08% |
| 2023-10-19 | 89.60 | 92.91 | +3.69% | +3.90% | -2.40% | +9.98% |
| 2024-01-18 | 102.95 | 113.03 | +9.79% | +8.01% | +13.22% | +25.33% |
| 2024-04-18 | 139.03 | 132.27 | -4.86% | -4.42% | -1.76% | +9.49% |
| 2024-07-18 | 171.20 | 171.87 | +0.39% | +2.51% | -6.38% | +1.61% |
| 2024-10-17 | 187.48 | 205.84 | +9.79% | +8.46% | +5.57% | +0.54% |
| 2025-01-16 | 206.80 | 214.79 | +3.86% | +5.85% | +7.29% | -1.40% |
| 2025-04-17 | 151.67 | 151.74 | +0.05% | +2.89% | +8.85% | +28.05% |
| 2025-07-17 | 237.56 | 245.60 | +3.38% | +3.46% | +1.70% | +1.45% |
| 2025-10-16 | 304.71 | 299.84 | -1.60% | +2.04% | -4.59% | -7.39% |
| 2026-01-15 | 327.11 | 341.64 | +4.44% | +4.80% | +2.37% | +12.00% |
| 2026-04-16 | 375.10 | 363.35 | -3.13% | -1.66% | +2.02% | +11.36% |
| 2026-07-16 | 419.48 | 409.74 | -2.32% | -3.38% | -0.93% | +2.62% |

## Summary

| Window | All 19 prints (2022-2026) | Last 9 prints (Jul-2024 on) |
|---|---|---|
| Print day up | 13 of 19 = 68% | 6 of 9 = 67% |
| Print day mean / median | +1.9% / +2.9% | +1.7% / +0.4% |
| Print day mean absolute | 4.0% | 3.2% |
| Largest down / up | -5.1% / +9.8% | -3.1% / +9.8% |
| +5 sessions up | 9 of 19 = 47% | 6 of 9 |
| +20 sessions up | 14 of 19 = 74% | 7 of 9 |

Observations (descriptive): the print-day skew is positive but the tail is two-sided; three of the last four prints closed DOWN on the day despite EPS beats every quarter (sell-the-news pattern into a rising stock); the 5-session window is a coin flip; the 20-session window is up ~3 times in 4, but that reads the 2022-2026 uptrend as much as the print. Nineteen observations is a small sample. No edge claim.

## Decision served

Whether to harvest (take profit on) a deep-ITM TSM LEAP ahead of the 2026-10-15 print. The base rate does not overturn a harvest decision made on other grounds: the typical move is about 4% either way, the print-day odds are roughly 2-in-3 up, and the recent pattern is beat-and-fade. A 2-in-3 chance of ~+4% against a 1-in-3 chance of ~-4% is a modest positive expectation that is NOT by itself a reason to keep a position already slated for profit-taking — it is the number to weigh.
