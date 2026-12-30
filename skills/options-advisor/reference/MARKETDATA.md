# Market data — live Polygon.io integration

`scripts/marketdata.py` fetches current market data and **auto-fills the
decision-tree inputs** so you no longer hand-supply or guess them. One call:

```python
from marketdata import build_market_context
ctx = build_market_context("XYZ")    # import from scripts/
```

returns:

```json
{
  "symbol": "XYZ", "as_of": "2026-06-18", "spot": 472.1,
  "price_regime": "uptrend",        // from 50/200-day SMA structure
  "iv_regime": "low",               // ATM IV vs 12-MONTH realized vol (see below)
  "chain_liquid": true,             // from OI + volume in the sell zone
  "atm_iv": 0.21, "realized_vol": 0.24,           // realized_vol = 30-day (sizing/readout; recent-quiet)
  "atm_iv_expiry": "2026-07-17", "atm_iv_strike": 470,   // the listed contract atm_iv was read off (see below)
  "atm_iv_basis": "nearest_30d_expiry_v2", "chain_clipped": false,
  "realized_vol_12m": 0.31,         // regime RV leg (FW-1.4) + ranker ordering leg (FW-7.2 v2.11), RESEARCH §4p
  "rv_regime_window_sessions": 252, "rv_regime_window_short": false,
  "iv_regime_basis": "12m_hv",
  "source": "polygon",
  "notes": "..."
}
```

Feed `price_regime`, `iv_regime`, and `chain_liquid` straight into the candidate
for `filter.evaluate_candidate` and `regime.recommend`.

## Auth

Reads `POLYGON_API_KEY` from the environment, falling back to the project's
gitignored `.env`. Never
commit `.env`; never print the key.

## How each field is derived (and its limits)

- **spot vs closes — today's forming bar.** The daily-bar pull includes today's
  running bar during the session. `spot` reads it (≈15-minute-delayed), and so
  do the three things read off `spot` — the ATM strike pick and
  `pct_vs_sma50` / `pct_vs_sma200`; **no close-based derivation does.** A bar
  dated today counts as a close only once the regular session
  has closed (from 16:00 New York; `build_market_context(..., now=)` injects the clock
  for tests). Until then it is reported as `forming_bar` (`{date, close, volume}`)
  and left out of `daily_closes`, `bars`, `realized_vol`, `realized_vol_12m`,
  `return_20d`, `rsi_14`, the SMAs, `price_regime` and `sma_cross` — and so out of
  everything the screener derives from `daily_closes`: the price-level sweep, the
  held-long momentum volume test, `rv_ex_print` and the re-gate path. Before
  2026-11-24 a 10:00 print could fire a "daily close" level and a partial day's
  volume was compared with full days.
- **price_regime** — 50-day vs 200-day SMA and price position: strong_uptrend
  (price ≥5% above a rising 50>200), uptrend, sideways, downtrend.
- **iv_regime** — the **implied-vs-realized-vol ratio** (current ATM IV ÷ the
  stock's **12-month** realized vol, `realized_vol_12m`): <1.0 → low, 1.0–1.3 →
  normal, >1.3 → high, each also requiring a ≥3 vol-pt spread (CL-13). **This is a
  variance-risk-premium proxy, not a historical IV rank.** Polygon has no
  historical-IV time series on this plan (the snapshot is current IV only).
  It is, however, the
  exact "implied minus realized" signal the research calls the metric that matters
  most. **RV basis (FRAMEWORK v2.10, RESEARCH §4p):** the regime label reads
  against the 12-month window because that is the window the validated
  (cross-sectional, ranking-only) IV−RV result used (Goyal–Saretto, VRP-T1 3-0 on
  the window) and a fixed 30-day window flips sign by calendar aging.
  Adopting it for the per-name label is a §4p **design
  inference**, not validated single-name timing edge — the `iv_history.jsonl`
  series below is the validation path. A **low** reading is a **size-down /
  lighter-delta** input, never a no-write timing rule (VRP-T2/T7). Fields:
  `realized_vol_12m` (annualized, over `_RV_WINDOW_REGIME = 252` sessions or every
  session on hand), `rv_regime_window_sessions` (sessions actually used),
  `rv_regime_window_short` (True when fewer than 252 were available — descriptive,
  no threshold), `iv_regime_basis: "12m_hv"`.
- **atm_iv** — the IV of the strike nearest spot on **the listed expiry nearest
  30 calendar days that has a near-the-money strike** (`sample_atm_iv`; a tie
  goes to the nearer expiry). Calls are fetched for expiries in
  **[today+14, today+50]** (`_ATM_IV_WINDOW_DAYS`): the upper bound is the old
  one, and the lower is 50 minus the widest gap between two standard monthlies
  (36 days), so the window always holds a standard monthly. Until 2026-11-24 the
  window was [today+25, today+50], which holds **no** standard monthly on ~44
  weekdays a year (2026-11-24 itself: Dec-18 is 24 days out, Jan-15 is 52), so
  ATM IV and `chain_liquid` came off thin weeklies or were None. "Near the
  money" is judged on the expiry's own grid, with no authored moneyness number:
  the valid-IV strike nearest spot must sit within one listed strike step of
  spot (the gap between the two listed strikes nearest spot); an expiry that
  fails is skipped for the next-nearest, and when none passes `atm_iv` is None —
  never a far strike's IV. `atm_iv_expiry` / `atm_iv_strike` name the contract
  sampled; `atm_iv_basis` (`ATM_IV_BASIS = "nearest_30d_expiry_v2"`) names the
  sampling. The window is read as two pages bracketing the 30-day target (the
  before-target half descending) so the expiry nearest the target leads each
  250-row page instead of being pushed off the end of it. A full page can still
  cut inside an expiry (pages sort by expiry only), which is one thing the
  near-the-money test is there to catch; `chain_clipped` is True when a page came
  back full. None of these constants is a threshold a trade is compared with —
  but the window does decide which contracts `atm_iv` and `chain_liquid` are read
  off, so changing it moves inputs to `iv_regime`, the hard liquidity screen and
  the ranker.
- **realized_vol** — the **30-day** trailing realized vol, unchanged in math: the
  CL-9 sizing figure (HV30) and a readout (the screener reports it as `vrp_spread`,
  a labeled recent-quiet column). It is a **recent-quiet measure with no timing
  evidence behind it**; since FRAMEWORK v2.11 it drives neither `iv_regime` nor the
  ranker's ordering — both read `realized_vol_12m` (FW-1.4 / FW-7.2, RESEARCH §4p).
- **chain_liquid** — open interest ≥ 100 **and** daily volume ≥ 10 on a
  sell-zone (0.10–0.37 delta, `_SELL_ZONE_DELTA`) contract, over every contract fetched in the
  ATM-IV window above ([today+14, today+50] since 2026-11-24, a date range that
  always contains a standard monthly — though a clipped page can still miss it;
  the thresholds are unchanged). This plan's
  snapshot has **no bid/ask quotes** (`last_quote` is null), so this is an
  OI+volume proxy for "can enter/exit near mid," not a true spread measure.

## IV/RV series: `store/scan/iv_history.jsonl` (RESEARCH §4p, rec. 3)

There is no IV history on this plan, so `screener.run_scan` persists one JSON line
per successfully fetched name on every scan day — `{as_of, symbol, spot, atm_iv,
realized_vol, realized_vol_12m, iv_regime, atm_iv_basis, atm_iv_expiry,
atm_iv_strike}` — the series needed for the ~1-year
validation of any VRP definition against unconditional overwrite entry (§4p open
question 1). **The last three are the sampling stamp**: a row with no
`atm_iv_basis` predates 2026-11-24 and was sampled the old way (nearest strike
on the 25–50-day page), so the series is two definitions, not one — split on the
stamp before comparing across it. Idempotent per `(as_of, symbol)`: a same-day re-run replaces that
day's rows for the names it fetched; other days/names are kept. A write failure
never kills the scan — it lands in `result["iv_history"]["error"]`. Reporting
machinery only: feeds no gate, size, or rank. Private data (`store/`, gitignored).

## Held-longs momentum flags (FW-5.5)

`held_long_momentum(closes, volumes=None)` — pure derivation over the same
`daily_bars` data, **warn-only**: flags a close below the 20-day SMA and/or a
distribution day (down day on ≥1.5× the 50-day average volume; severity weight,
never a gate). Both thresholds are labeled house heuristics (RESEARCH.md §4h) —
the output is a prompt to raise the overwrite/hedge conversation, never an
order trigger.

## What it does NOT fetch

- **`event_within_15d` (earnings/peer events)** is **not** auto-filled — confirm
  the earnings window separately (the user, or a later earnings-calendar call).
  The decision tree still requires it, so never assume "no event."
- It does not place trades, and it does not write to the store. It only reads
  market data and returns context. (Persisting context snapshots could be a future
  scheduled-refresh step.)

## Endpoints used (Polygon REST)

- `/v2/aggs/ticker/{T}/prev` — spot (previous close)
- `/v2/aggs/ticker/{T}/range/1/day/{from}/{to}` — daily bars for SMA + realized vol
- `/v3/snapshot/options/{T}` — options chain snapshot (greeks, IV, OI, day volume)
