# G-011 Design Spec — Free IV-Percentile Selectivity Signal (Chrome MCP)

**Status: BUILT (U23, 2026-06-23).** **Operational update (2026-07-03): the scrape
source is Market Chameleon** (`marketchameleon.com/Overview/<TICKER>`) — Barchart,
specced below, turned out to be blocked by the Chrome tool's safety restrictions in
actual use; MC provides the same IVP + IVR.
Barchart is the alternate if MC is down; AlphaQuery (raw IV/HV, no percentile →
skip the signal) is last resort. Defaults 50/66 advisory were signed off;
propagated framework → test → code per `UPDATING.md` (FRAMEWORK v2.1). Code in
`filter.py` (`_IVP_FLOOR_*`, `_IVP_IVR_DIVERGENCE`, advisory branch) + `completeness.py`
(`iv_percentile`, browser source); tests `test_filter.py` (+6) / `test_completeness.py`
(+1); full suite green (102 at build; the suite has since grown). The remaining build artifact is operational: the
advise-time Barchart scrape itself is an agent action (documented in `SKILL.md`
Workflow 2), not unit-tested. Grounds the deferred CL-4 IV-rank gate on a free,
on-demand data source now that Cowork has Chrome MCP + computer use.

## 1. Why (evidence basis)

- **CL-4 (WEAKENED)** wanted an IV-rank selectivity gate but it was deferred —
  Polygon/Massive has no historical-IV series. Cowork's Chrome MCP unblocks it for
  **$0** via on-demand scraping (verified live 2026-06-23: Barchart renders
  IV, HV, **IV Percentile, IV Rank** over a trailing 1-year, no login — but the
  Chrome tool refused to load it the same day; Market Chameleon carries the same
  fields and is the source that actually works).
- A focused **multi-agent adversarial research pass** (workflow
  `iv-rank-gate-metric-research`, 4 finders × 3-lens verify, 2026-06-23) resolved the
  metric question. All four finders converged; all four were `refuted_majority` under
  the **single-stock-transfer / after-cost** lenses — i.e. the *content* is sound but
  the evidence is **index-only, not single-stock-semis-backtested**. That low
  confidence is precisely why this ships **advisory, not as a hard gate.**

## 2. Decisions (the spec)

| Question | Decision | Rationale |
|---|---|---|
| **Metric** | **IV Percentile (primary)**; IV Rank as a *divergence alarm* only | IVP's 252-day distribution is spike-robust; IVR is range-based off two extremes and stays distorted ~12 months after a single earnings IV spike — fatal for semis. If `|IVP − IVR| > 30pts`, flag "spike present, reading unreliable." |
| **Threshold (default)** | general **IVP ≥ 50** (≥66 stronger edge); semis **IVP ≥ 66** | Index-backtested at ≥50/≥66 (SPY/SPX); single-stock semis have *no* validation (Carr & Wu: single-name VRP ~zero) so be *more* selective, not less. **Memory-tunable** (see §4). |
| **Application** | **advisory + position-sizing**, never a hard reject | Per the house rule (debatable ⇒ advisory+tunable) and the audit ("selective, not mechanical"). The thin edge + skip-month opportunity cost make a binary reject likely *worse* for long-term profit. |
| **CSP vs CC asymmetry** | CSP → **be selective** (wait for high IVP); CC → **keep writing, let IVP size it** | CSP holds cash anyway, so waiting is ~free; for CC, undeployed-premium opportunity cost + transaction overhead favor continuous writing with IVP nudging delta/coverage **down** when IVP is low (already the v2 CL-1/CL-7 direction). |
| **Confidence** | **LOW** — index-only synthesis | Surface this in advice text; never present the threshold as backtested truth. |

## 3. Architecture — agent-mediated (NOT a Python HTTP fetch)

Unlike Polygon (`marketdata.build_market_context`, scriptable + unit-tested), the
value here is the **real browser session** (Cloudflare/JS render), which only
Claude-via-Chrome-MCP has. So:

- **Scrape happens in Workflow 2 (advise)**: Claude opens
  `marketchameleon.com/Overview/<TICKER>`, reads `IV Percentile`, `IV Rank`,
  `Implied Volatility`, `Historical Volatility`, and supplies them as candidate
  fields — like the existing never-auto-assumed `user` inputs.
- **Fallbacks:** Barchart (`barchart.com/stocks/quotes/<TICKER>/overview`) if MC is
  down *and* the Chrome tool will load it (it refused in practice — 2026-06-23);
  **AlphaQuery** (`/stock/<TICKER>/volatility-option-statistics/30-day/iv-mean`)
  for raw IV+HV last (no ready-made percentile there — degrade to the VRP proxy).
- **Etiquette:** one ticker, on-demand at decision time only. No bulk backfill, no
  cron hammering. Respect rate limits.
- The **gate logic** is pure Python and fully unit-tested with injected values; the
  **scrape itself** stays a documented agent action (untested), exactly like
  `event_within_15d` today.

## 4. Code touchpoints (as built)

- **`completeness.py`** — add `iv_percentile` (REQUIRED-ish, advisory) + `iv_rank`
  to `_CANDIDATE_SPEC` with a new **`browser`** source type (alongside `auto`/`user`);
  `missing_data_prompt` → "scrape from Market Chameleon."
- **`filter.py`** — advisory branch: if `iv_percentile` present and below the
  (tunable) threshold, emit a `modify` adjustment `{"iv_selectivity": "thin premium —
  size down / prefer no-write", "iv_percentile": <v>}` — **never** a reject. Add the
  IVP/IVR divergence alarm. CSP vs CC branch per §2.
- **`regime.py`** — optional: let low IVP nudge toward the lower-delta / partial end
  (reuses the existing v2 high/low-IV note machinery; no new constants).
- **`memory` / `MEMORY.md`** — new tunable fact `iv-percentile-floor` (default
  50 general / 66 semis), overrides the default like `max-single-name-size` does.
- **`SKILL.md`** — Workflow 2 step: scrape Barchart IVP/IVR before
  `evaluate_candidate`; cite confidence=LOW.
- **`FRAMEWORK.md` §1.4** — add the IVP selectivity signal; mark it advisory/low-conf.
- **Tests** — `test_filter.py`: low-IVP → advisory modify (not reject); divergence
  alarm fires; CSP vs CC differ. `test_completeness.py`: `iv_percentile` source=browser.

## 5. Sign-off (resolved)

The **default thresholds** (50 general / 66 semis) and **advisory +
memory-tunable** (not hard gate) were confirmed at sign-off; G-011 was promoted to build unit
U23 and the propagation executed.

## 6. Caveats (carry into the advice layer)

- Thresholds are **index-derived practitioner heuristics**, not single-stock-semis
  backtests — the workflow's own verifiers refuted every recommendation on exactly
  this point. Treat as a *nudge*, validate against your own fills over time.
- The scraped IVP (Market Chameleon / Barchart) is **EOD/delayed** and its
  methodology is a black box; the divergence
  alarm guards against the worst spike-distortion failure mode but not all of them.
- IV-spike *suppression* and earnings-window exclusion (the other half of CL-13)
  still want a trailing-IV series we don't scrape — remain open (see G-011 note).
