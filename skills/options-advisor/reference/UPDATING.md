# Updating the System When the Research Changes

## v2.13 (2026-09-07) — FW-7.16 cap-fitted wing: an OWNER sizing variant beside the CNDR pick (B-035, follow-on to B-034)

**A sizing variant; no gate, rank, or research constant changed — and no new
research claim.** Live runs the day v2.12 shipped showed every CNDR-delta structure
on SPY/QQQ/IWM `cap_blocked` at her Level-3 `max_loss_usd` (0.05Δ wings 11–58
points from the short → max loss several times the cap on file), so the lens as
built could never show a structure she is allowed to place. `condor_structure`
now emits `cap_fitted` BESIDE the untouched `condor` / `verticals` blocks: per
side the 0.20Δ short is held EXACTLY as picked and the protective long is the
WIDEST listed, eligible contract between that short and the CNDR 0.05Δ wing whose
estimated max loss (width × 100 − BSM credit × 100, the same `_spread_economics`
path) is ≤ her `max_loss_usd`, inclusive (`_cap_fit_side`). **This is sizing to an
owner rule — the `csp_lens` `cap_usd` precedent — not a gate search:** the short,
the DTE and the evidence-backed structure never move, nothing wider than the CNDR
wing is considered, an adjacent strike over the cap reads unavailable with that
arithmetic, the cap-fitted condor exists only when both sides fit (own max loss +
fit shown), and with no rate the block is unavailable under the B-005 note (no
credit → no fit). Every cap-fitted structure carries `basis: cap_fitted_sizing`
plus `basis_note` (owner rule, NOT evidence — §4s has no cap-fitted or narrow-wing
result; less credit; the tail beyond the long is uncovered, ST-5), and reports
`wing_delta_actual`, `width`, `credit_est`, `max_loss_usd`, `cap_note`,
`prob_itm_short` (same short, same N(±d2)) and `credit_to_width_pct` — a plain
readout, no threshold. **The CNDR blocks are value-identical (golden test) before and after**
(a golden captured from the pre-change function is test-enforced). **No new
numeric constant anywhere** — the only number the variant reads is her cap; two
new label strings only (`_SPREAD_CAP_FIT_BASIS`, `_SPREAD_CAP_FIT_NOTE`).
`_spread_pick_side` additionally returns the eligible rows so the variant sizes
over exactly the contracts the CNDR pick saw; `spread_lens` and `run_scan` take
no new parameter and no memory-fact key was added. Tests: `test_spread_lens.py`
(+10, RED verified first — widest-that-fits, short held, adjacent-over-cap,
both-fit condor, one-side-unavailable, labels, no-wider-than-wing, golden
byte-identity, r=None, `run_scan` wiring); suite 838 → **848 green**. Docs:
FRAMEWORK.md header (v2.12 → v2.13) + the FW-7.16 cap-fitted paragraph,
SCREENER.md "Cap-fitted variant" subsection + read-out duty, SKILL.md Workflow 6
(two lines), this file's §3 row. RESEARCH.md untouched by design: an owner
sizing rule has no §4 claim and, per the FW-7.8 `cap_usd` precedent, no §5 row —
its provenance is RISK-LEVELS Level-3 via §3 below. Memory reconciliation (§2
step 7): nothing to surface — the variant reads the existing `spread-lens-params`
fact. Fresh-context review (LOOP.md 2c): run by the main session on the build
commit; outcome recorded on the B-035 Done line.

## v2.12 (2026-09-07) — FW-7.16 index-ETF condor / vertical spread lens (RESEARCH §4s ST-1; B-034, closes the G-027 recurrence)

**A new VIEW; no gate, size, verdict or ordering changed.** `run_scan` now returns
`spread_lens`: an iron condor plus its two vertical credit-spread halves, as
STRUCTURE + strikes + DTE, for (a) every index ETF in the user's new
`spread-lens-params` fact (`index_etfs`; `basis: index_etf`) and (b) every
`csp_lens` entry already marked `spreads_only` or `cap_blocked` (`basis:
single_name_extrapolation`) — the two places FW-7.8 already said "spreads only".
Names that are neither are absent; that filter is the lens. **Three new strategy
constants, all Cboe CNDR's (§4s ST-1, 3-0, high) and nothing else:**
`screener._CNDR_SHORT_DELTA = 0.20`, `_CNDR_WING_DELTA = 0.05`,
`_CNDR_DTE_TARGET = 30` — short strikes at the listed contracts whose |delta| is
closest to 0.20, wings closest to 0.05, the listed expiry whose calendar DTE is
closest to 30 (ties → the nearer — a deterministic engineering tie-break, not evidence), hold to expiration. A 16Δ short, a 45-DTE entry
or an IV-rank gate would be author-guessed and is absent; the 50–60%-of-credit /
short-strike-touched exit ships as a labelled house convention (ST-10). The
per-trade cap is HER `max_loss_usd` parameter (RISK-LEVELS Level-3, the cap on file), never a
code constant. **Strikes are picked by delta ONCE** — a max loss over the cap is
shown `cap_blocked` with the arithmetic, never hidden and never re-searched (the
G-036 gate-integrity rule). **The credit is a BSM ESTIMATE** at each contract's own
IV, calendar-day T (the optmath day-count convention), labelled
`bsm_at_contract_iv — NOT a quote` (this plan has no bid/ask; §4s ST-4/ST-11);
P(ITM) at the short strikes is N(±d2) (§4e); `leap_r` is reused as the rate and
when absent every rate-dependent figure reads None under a note (B-005
convention) — the structure never depends on r. ETF contexts fetched for the lens
feed the lens only: `ranked`, `excluded`, `leap_lens`, `csp_lens`,
`overwrite_lens`, `crash_speed`, `technical` and the rest are byte-identical with
and without it (test-enforced, the news-lens precedent); an ETF the FW-7.3 hard
screens exclude is shown with the reason. Single-name entries carry the
extrapolation `basis_note` and FW-7.11's dated event stamps; ETFs read
`event_status: n/a`. Plumbing: `marketdata.spread_chain` (two expiry-discovery
requests around the target, then one strike-sorted request per side for that
expiry — the 250 strikes nearest spot, no author-invented strike bound; clipping
surfaced) and an `order`/`sort` pass-through on `PolygonClient.option_chain`
(defaults unchanged); `usermemory._BODY_PARSERS` registers the new fact (F-B5);
`_LENS_BLOCKS` and the `last_scan.json` stamp gain `spread_lens` (additive key).
Tests: `test_spread_lens.py` (+47, RED verified first); `test_lens_status.py`'s two
lens-set enumerations extended by the new name (nothing weakened); suite
791 → **838 green**. Docs: FRAMEWORK.md header (v2.11 → v2.12) + §7 FW-7.16,
SCREENER.md spread-lens section + fact format + readout duty, SKILL.md Workflow 6
lens list + scripts table (in place), RESEARCH.md §5a rows + one §4s
propagation-status sentence (no other §4 text), this file's §3 rows. Out of scope
by decision (deliberation 2026-09-07): calendars (G-037, ST-9 — no evidence),
collars (G-038 → FW-5.5 proposal duty), naked delta-neutral (REJECTED, RISK-LEVELS
+ ST-5), `bookrisk` cluster fit and the weekly / open-count caps (advise path).
Memory reconciliation (§2 step 7): no personalized fact carries a condor delta or
DTE — nothing to surface. Fresh-context review (LOOP.md 2c): run by the main
session on the build commit; outcome recorded on the B-line.

## v2.11 (2026-09-04) — FW-7.2 ranker re-based: cross-sectional ordering on IV minus 12-month RV (RESEARCH §4p VRP-T1/T2 + §4g SCR-1)

**Ordering basis changed; no gate, size, or verdict changed.** `screener.screen` now
sorts `ranked` on `vrp_spread_12m = atm_iv − realized_vol_12m` (descending) — the
Goyal–Saretto construction the cross-sectional signal was validated in (VRP-T1: RV
over the most recent twelve months, 3-0 high; VRP-T2: a ranking device, 3-0/2-1
high; SCR-1 is the same result at the ranker) — instead of the 30-day `vrp_spread`,
which v2.10 left unvalidated and untouched; v2.11 adopts it ordering-only, still unvalidated as a timing signal. That look (main
session, live 41-name survivor set, 2026-09-04): Spearman 0.59 between the two
orderings; 8/41 names read positive VRP on the 30-day basis vs 1/41 on the 12-month
basis (one name, whose IV carries an upcoming print); another name ranked #2 on the 30-day basis on
nothing but one quiet month (#35 on the 12-month basis); four post-print names rise 10–24
places on the 12-month basis because one earnings gap is 1/252 of that window
instead of 1/30. The 30-day spread is **kept on every entry as a labeled
recent-quiet readout** (`vrp_spread`), never the sort key; `realized_vol_12m` rides
along; the result and the `last_scan.json` stamp carry `ranking_basis: "12m_hv"`.
**No silent fallback:** a context with `atm_iv` but no `realized_vol_12m` is excluded
from `ranked` with the reason stated ("missing 12-month realized vol — cannot order
on the literature's 12-month basis (ordering only) (FW-7.2/§4p)"), extending the FW-7.3 missing-data
exclusion; test fixtures gained the field rather than the code gaining a fallback.
`csp_lens` and `overwrite_lens` inherit the order (both spread columns on every
entry; a held name with no 12-month figure sorts last with `None` — reported, never
dropped, per FW-7.10). FW-7.12's ex-print block is unchanged in math — a readout on
the 30-day column; its flag now says the rank is set by the 12-month spread.
`leap_lens` membership (`iv_regime == low`) and the overwrite lens's
`defensive_partial` posture (`iv_regime == high`) were already 12-month based since
v2.10 — unchanged. `technical`, `crash_speed`, `price_levels`, `dated_plans`,
`news_lens`, `recovery_watch`, `loss_triggers`, `iv_history`: untouched. **No new
constant:** the window is `marketdata._RV_WINDOW_REGIME` (v2.10) read through the
context's `realized_vol_12m`; `marketdata.py` changed only in a docstring sentence,
its `notes` string and a comment (which had claimed the 30-day figure fed the
ranker). Still ordering-only with no expected-edge claim (SCR-1/SCR-2 magnitudes
killed), and fine ordering within a ~25-name (research figure; the live universe runs ~46) universe is still untested — that
caveat is kept verbatim in spirit. RESEARCH §4 text untouched by design: its §4p
propagation-status line predates this change and still reads "ranker window not
shipped" — a one-line addendum there is the main session's at merge (the v2.10
precedent). Memory reconciliation (§2 step 7): no personalized fact overrides the
ranking basis — nothing to surface. Fresh-context review (LOOP.md 2c): run by the
main session on the build commit; outcome recorded on the B-line.

## v2.10 (2026-09-04) — FW-1.4 VRP demoted to sizing; iv_regime re-based on 12-month HV (RESEARCH §4p)

**RV basis changed; verdict shape unchanged.** `iv_regime` now reads current ATM IV
against the stock's **12-month** realized vol (`marketdata._RV_WINDOW_REGIME = 252`,
the Goyal–Saretto construction — VRP-T1, 3-0, high) instead of the 30-day figure,
which flips sign by calendar aging (one name: crash days aged out, the write
was admitted, the name ran +14% in 20 sessions). A **low** reading is a **size-down
/ lighter-delta** input (`filter` low branch → `overwrite: "size_down"`; `regime`
note reworded), explicitly **not a no-write timing rule** — nothing surveyed
validates a single-name timing rule either way (VRP-T2 ranking-only, VRP-T7
absence). Verdict stays `modify`. The 30-day `realized_vol` is retained unchanged
for the SCR-1 ranker (sort key untouched), CL-9 sizing and the readout, labeled a
recent-quiet measure. FW-7.7 `leap_lens` membership inherits the 12-month basis.
`run_scan` now persists `store/scan/iv_history.jsonl` (§4p rec. 3 — the series
for the ~1-year validation; reporting only). No author-invented number: the only
new constant is the literature's 12-month window — and adopting it as the
per-name regime basis is a **§4p design inference** (rec. 2 candidate (a)), not a
validated single-name timing edge; the series is the validation path. §4p's named
"SCREENER overwrite-lens posture text" item was examined and found EMPTY:
`screener._POSTURE_REASON` and the overwrite-lens flags do not read
`iv_regime == "low"`, so no posture text changed. Out of scope by decision: the
ranker's RV window, GARCH/blended forecasts, `realized_vol_ex_event`, the CSP
gate, FW-1.5. Memory reconciliation: no personalized fact overrides `iv_regime`.
Fresh-context review (LOOP.md 2c): 8 findings (1 blocking — the §5a row/prose
overstated VRP-T1 as validating the adoption) + 1 minor on re-check; 6 resolved
in the build, 1 informational (no change needed), and 2 resolved on main at
merge (the §4p propagation-status line, and this sentence).

## v2.9 (2026-07-28) — FW-5.5 ordering demoted to house convention (B-011)

**Rule strength changed; rule behaviour unchanged.** FW-5.5's "prefer overwrite /
call-financed collar over put-buying on an elevated-IV break" was carried as
*ordering-only evidence (HLD-4)*. Re-examination found every source behind it —
SET50 index options 2021–2025, BXM vs PPUT, Foltice — to be an **index benchmark**,
which FRAMEWORK's own Honesty rule (CL-5) says does not transfer to single-name
tech. HLD-4 was the category error that rule exists to prevent.

**Now:** the ordering stands as a **HOUSE CONVENTION** (same treatment as FW-5.6 /
HLD-7) and must be presented as house practice, never as a finding. Two rationales
are **barred** from supporting it: "buying puts at elevated IV is worse" (BS-6,
killed 0-3 — delta-hedged *index* puts) and "long puts bleed" (BS-1's corpus
measures a systematic always-on overlay; single-name pricing case ≈zero). The
ordering may be argued from **transaction cost and her stated income-first
preference**, both of which are true.

**Provenance map: no constant changed.** No threshold, delta, DTE or size moved;
`marketdata.held_long_momentum` is untouched (it never asserted the ordering). This
is an epistemic-label change, which is why it needs no code and no tests.

**Correction recorded:** the v2.8 note claiming FW-5.5 "rests on the killed study"
was itself wrong and is superseded in place — HLD-4 never cited BS-6. The defect was
index-to-single-name transfer, not that specific study.

## v2.8 (2026-07-28) — FRAMEWORK §8, book-level risk (B-008)

New section, no change to any existing rule or constant. §8 adds six warn-only
book-level checks backed by `scripts/bookrisk.py`: FW-8.1 roll-path feasibility at
entry, FW-8.2 assignment-cash capacity (gross, worst single expiry), FW-8.3
loss-side review protocol, FW-8.4 correlated-cluster exposure, FW-8.5 first-order
book stress, FW-8.6 bear-sleeve accounting.

**Provenance map: no new rows.** §8 introduces ZERO research-derived constants —
every cap, trigger and cluster map is a user parameter read from the
`book-risk-parameters` / `bear-sleeve-policy` memory facts, and an unset parameter
yields a report (`None` = not set, never "passed"). Nothing in §8 can change a §1
verdict; the checks warn alongside it.

**Open research debt registered:** FW-8.6 ships accounting and guardrails only. The
bear sleeve's ENTRY rules (structures, delta, DTE, name selection, regime trigger)
are deliberately unspecified — there is no evidence base for them and the framework
does not carry constants it cannot source. That is a research question, not an
authoring gap.

The whole advisor is derived from one root: the research evidence. This file is
the **plan for propagating a research change** safely through the system, plus
the **provenance map** that makes the trickle-down traceable. Read it before
changing any strategy rule, constant, or threshold.

It applies the patterns from `cowork-deep-research.md`: **plan → validate →
execute** (never mutate the engine before a checked plan exists), a **lean
always-loaded index** instead of a vector store, and the project's **test-first**
discipline (`LOOP.md`).

---

## 1. The derivation chain (what flows into what)

```
reference/RESEARCH.md        ← the single research doc (the ROOT): corpus, the
        │                       adversarial 3-vote method, every verified claim with
        │                       its votes, the constant→evidence provenance map
        │  distilled into
        ▼
reference/FRAMEWORK.md       ← the single distillation point (decision rules)
        │  implemented by
        ▼
scripts/*.py                 ← deterministic logic + the actual constants
        │  pinned by
        ▼
tests/*.py                   ← encode expected behavior (the safety net)
        │  surfaced through
        ▼
SKILL.md + reference/*.md    ← how Claude applies it; what data to ask for
        │  personalized by
        ▼
memory/*.md                  ← the USER's parameters (override defaults)
```

The root is a **single consolidated doc**, `reference/RESEARCH.md`: it holds the v1
synthesis (background), every verified claim with its adversarial 3-vote tally
(CL-1..13, G-011, the foundational gates, optmath/portfolio math), the
constant→evidence provenance map (the evidence-side companion to §3 below), and the
open research debt. (It supersedes the old `deep-research-report.md` + `*-FINDINGS.md`
+ agenda docs, now folded in.)

**Your instinct is right:** a research change boils down into `FRAMEWORK.md`
first, and from there into the scripts. `FRAMEWORK.md` is the *single source of
truth* — change it there once, then push the change outward. Never edit a script
constant without the matching `FRAMEWORK.md` change, and never change
`FRAMEWORK.md` without a research basis.

---

## 2. The propagation protocol (run in order)

> Reversible by construction: steps 1–3 produce a **plan artifact** and you do
> not touch the engine until step 4. A reject/STOP at any step is a reject.

**0. Trigger.** New or revised research arrives (a new finding from a 3-vote pass,
or any evidence that changes a rule).

**1. Capture & version the research.** Add the new/updated evidence to
`reference/RESEARCH.md` (a new claim row in §4 + its provenance row in §5). Record
what changed and its confidence — keep the adversarial-verification labels (e.g.
"WEAKENED, 0/3, high"). Bump the version stamp (§4 here, and `FRAMEWORK.md`).

**2. Re-distill into `FRAMEWORK.md`.** This is the only place the strategy is
defined. Edit the affected rule(s). For each change note: old → new, the section
(§1–§6), and the one-line research justification. Keep `FRAMEWORK.md`
self-contained.

**3. Write the change-plan artifact (validate before executing).** Using the
**provenance map** (§3), list every downstream item the `FRAMEWORK.md` change
touches: which script constant/function, which test, which doc. Write it to a
scratch list (and, once executed, fold it into the §4 changelog). This is the
cowork "create plan file → validate plan" gate — confirm the list is complete
*before* editing code.

**4. Tests first (RED).** Update or add the tests that encode the **new** expected
behavior. Run them — watch them fail. Never weaken a test to make old behavior
pass. (Mirrors `LOOP.md`.)

**5. Implement (GREEN).** Change the script constants/logic to satisfy the new
tests. Run the full suite (`python -m pytest`) — all green.

**6. Reconcile the Claude-facing layer.** Update `SKILL.md` guardrails/workflows,
and any of `INGESTION.md / MARKETDATA.md / PORTFOLIO.md / completeness.py` whose
inputs or recommended fields changed (e.g. if the framework starts requiring a
new metric, add it to `completeness.py`).

**7. Reconcile user memory vs. new defaults.** A research change updates
*defaults*, not the user's chosen parameters. If a default a user personalized
changed (e.g. `preferred-delta`), **do not silently overwrite their `memory/`
fact** — surface the conflict and let them decide whether to adopt the new
default. Defaults are the floor; `memory/` overrides them (see `MEMORY.md`).

**8. Review (fresh-context check).** Per `LOOP.md`, a reviewer that sees only the
diff + the research confirms: every `FRAMEWORK.md` change has a code change and a
test, no constant moved without a framework basis, and nothing was quietly
weakened.

**9. Version-stamp, commit, push, log.** Stamp "system reflects research vX
(date)" (§4). Commit and push it yourself — a system change, which the
`Stop` hook never commits (SKILL.md Workflow 0 step 3). Add a line to the changelog (§4).

**10. Communicate the change.** A strategy-basis change affects advice. Tell
active users (e.g. The user) what shifted and why — and that recommendations made
before the change used the old basis.

---

## 3. Provenance map (FRAMEWORK rule → code → test)

Reference by symbol/constant, not line number (lines drift). When you change a
left-hand rule, the right-hand items are exactly what must change with it.

| `FRAMEWORK.md` rule | Where it lives in code | Pinned by |
|---|---|---|
| §1 gate: own the business 6–18mo (CC reject / CSP advisory, CL-14) | `filter.evaluate_candidate` (`own_business_6_18mo`, `is_csp`) | `test_filter.py` |
| §1 event window **~15 days** | `filter` (`event_within_15d`) + `completeness` user-input | `test_filter.py` |
| §1 liquidity gate | `filter` (`chain_liquid`); fed by `marketdata.build_market_context` | `test_filter`, `test_marketdata` |
| §1 decline-speed gate, regime-independent **and structure-aware** (CL-10/G-010) | `filter` speed check (`_CRASH_SPEED_20D`, any `price_regime`); crash-speed action splits on `is_covered_call` — new-capital/unknown structures reject, a covered call on already-held stock reuses `_DOWNTREND_PARTIAL_COVERAGE_MAX` / `_DOWNTREND_PARTIAL_DELTA_MAX` with positive VRP and rejects without; slow-decline partial stays in the `filter` downtrend branch; `marketdata.return_20d` | `test_filter.py` |
| §1 high-IV adjustment (v2: wider strike only) | `filter` adjustments (`strike`) | `test_filter.py` |
| §1 strong-uptrend clamp (v2) | `filter` (`coverage_max=0.5`, `delta_max=0.15`) | `test_filter.py` |
| §2 **DTE target 30 / range (21,45)** (v2) | `regime._DTE_TARGET`, `regime._DTE` | `test_regime.py` |
| §2 strong-uptrend band (v2) | `regime` delta `(0.10,0.15)`, coverage `(0.25,0.50)` | `test_regime.py` |
| §2 healthy-uptrend band (v2) | `regime` delta `(0.18,0.32)`, coverage full | `test_regime.py` |
| §2 sideways band (v2) | `regime` delta `(0.22,0.37)`, coverage full | `test_regime.py` |
| §1.4 VRP-proxy min spread (v2) | `marketdata._MIN_VRP_SPREAD` (≥3 vol-pts) | `test_marketdata.py` |
| §1.4 iv_regime RV basis = **12-month HV** (v2.10, §4p VRP-T1) | `marketdata._RV_WINDOW_REGIME=252`; `build_market_context` → `realized_vol_12m`, `rv_regime_window_sessions`, `rv_regime_window_short`, `iv_regime_basis`; 30-day `realized_vol` retained for CL-9 / readout (the SCR-1 ranking moved onto this 12-month leg in v2.11) | `test_marketdata.py` |
| §1.4 low-VRP = **size-down, not no-write** (v2.10, §4p VRP-T2/T7) | `filter` low branch (`overwrite: "size_down"`, reason names the 12-month basis) + `regime` low-IV note; `screener._append_iv_history` (§4p rec. 3 series — reporting only, no constant) | `test_filter.py`, `test_regime.py`, `test_screener.py` |
| §1.4 IVP selectivity floors (v2.1, G-011) | `filter._IVP_FLOOR_DEFAULT=50`, `_IVP_FLOOR_SEMIS=66`, `_IVP_IVR_DIVERGENCE=30` | `test_filter.py` |
| §1.4 IVP is a candidate input (browser) | `completeness` `iv_percentile` (source=browser) | `test_completeness.py` |
| §2 PMCC structure (LEAP floor 0.80) | documented in `FRAMEWORK.md` §2 (not yet a constant) | — |
| §3 per-name realized-vol sizing (CL-9/G-009) | `portfolio.check_vol_sizing` (HV30 > 1.5× median) | `test_portfolio.py` |
| §4 scorecard metrics | `scorecard` (EV, capture, drag, Sharpe, Sortino) | `test_scorecard.py` |
| §1/§2 regime vocabulary | `filter.PRICE_REGIMES/IV_REGIMES` (shared w/ `regime`) | `test_filter`, `test_regime` |
| which metrics advice needs | `completeness` required/recommended specs | `test_completeness.py` |
| §7 FW-7.2 ordering key = IV − **12-month** RV, desc, ordering-only (v2.11; §4p VRP-T1/T2 + SCR-1/2) | `screener.screen` sort key `vrp_spread_12m` (30-day `vrp_spread` carried as a recent-quiet readout; `ranking_basis` label on result + stamp; missing `realized_vol_12m` → excluded with reason, no fallback); order inherited by `csp_lens` / `overwrite_lens` | `test_screener.py` |
| §7 hard screens: liquidity / downtrend / no-guessed-data | `screener.screen` exclusion branches | `test_screener.py` |
| §5 held-longs momentum prompt (FW-5.5) | `marketdata.held_long_momentum` (`_MOMENTUM_SMA_WINDOW`, `_DISTRIBUTION_VOL_MULT` — house heuristics) | `test_marketdata.py` |
| §5 V-bounce defensive strike placement (FW-5.6) | doc-only house heuristic (no constant) | — |
| §5 held-LEAP appreciation conversation (FW-5.7) | `bookrisk.leap_harvest_check` (`threshold=0.90` default — OWNER parameter; practitioner-heuristic backing RESEARCH §4f LEAP-3/LEAP-7) | `test_bookrisk.py` |
| §7 cheap-vol LEAP lens (FW-7.7) | `screener.screen` `leap_lens` (IVP soft preference is advice-layer, no constant); B-005 vol-only extrinsic estimate: `screener.leap_extrinsic` + `_attach_b005` (`_LEAP_VOL_EXTRINSIC_MAX_PCT=12.0` — vol-only, B-007 2026-07-23, supersedes the 2026-07-15 raw 15.0; `_LEAP_DELTA_BAND=(0.75,0.85)` — owner parameters, source of truth `RISK-LEVELS.md`; `_LEAP_DELTA_EXTENSION=0.87` — conditional search fallback when no in-band strike passes the gate, RESEARCH §4o, extended results labeled + §4o leverage caveat) + `marketdata.leap_chain` | `test_screener.py`, `test_marketdata.py` |
| §7 FW-7.7 value ladder (v2.14): LEAP lines fail > 1.6 / marginal ~1.38 + SHARE-lot line fail > 2.0 / 1.6–2.0 marginal with conviction note + share-ladder straddle = MARGINAL (LEAP ladder untouched) | no constant — OWNER parameters, hand-computed; source of truth `value-ladder-params` memory fact (RESEARCH §4n: no cutoff is evidence-derived) | — (no script computes PEG) |
| §7 acquisition CSP lens (FW-7.8) | `screener.csp_lens` + `parse_csp_lens_params` + `run_scan` wiring — parameters are user data in the `csp-lens-params` memory fact, **no strategy constant in code** | `test_screener.py` |
| §7 spread lens short strike = **0.20Δ** (FW-7.16, v2.12; §4s ST-1 Cboe CNDR) | `screener._CNDR_SHORT_DELTA=0.20` — `_spread_pick_side` picks the listed contract with \|delta\| closest to it, ONCE (no widen/shift search, G-036); actual delta reported | `test_spread_lens.py` |
| §7 spread lens protective wing = **0.05Δ** (FW-7.16, v2.12; §4s ST-1) | `screener._CNDR_WING_DELTA=0.05` — same picker; a wing not beyond the short reads unavailable with the reason, never shifted | `test_spread_lens.py` |
| §7 spread lens expiry = listed expiry closest to **30 DTE**, hold to expiration (FW-7.16, v2.12; §4s ST-1) | `screener._CNDR_DTE_TARGET=30` — `condor_structure` picks by \|DTE − 30\| (ties → nearer — a deterministic engineering tie-break, not evidence); `marketdata.spread_chain(…, dte_target)` receives it from the caller so the constant lives in one place; management `backed` line = hold-to-expiry, the 50–60% exit is a labelled house convention (ST-10). Cap: HER `max_loss_usd` in the `spread-lens-params` fact, **no size constant in code** | `test_spread_lens.py` |
| §7 spread lens **cap-fitted wing** (FW-7.16 v2.13 — OWNER sizing rule: RISK-LEVELS Level-3 `max_loss_usd`, NOT §4s) | `screener._cap_fit_side` via `condor_structure` → `cap_fitted` block beside `condor` / `verticals` — short held as picked, widest listed long ≤ the cap, never wider than the CNDR wing; label strings `_SPREAD_CAP_FIT_BASIS` / `_SPREAD_CAP_FIT_NOTE`; **no numeric constant** — the only number read is her fact's `max_loss_usd` | `test_spread_lens.py` (incl. the pre-change golden for the CNDR blocks) |
| §7 FW-7.10 overwrite-lens posture = the FW-1.5 gate's reading for a held-stock covered call (downtrend rows: an OWNER ruling) + flat-price `regate_path` readout on `blocked` / `defensive_partial` | `screener.overwrite_lens` posture branch + `_POSTURE_REASON` (clamps imported from `filter`); `screener.regate_path` / `_regate_path_for` (all thresholds imported; `_REGATE_SMA_SHORT_SESSIONS` mirrors `classify_price_regime`'s SMA50 window, projection bound only) | `test_screener.py` (gate-parity grid sweep; re-gate path tests) |
| §7 scan is point-in-time; staleness nudge | `screener.scan_is_stale` (`_STALE_AFTER_DAYS`, memory-overridable arg) | `test_screener.py` |
| §7 event window never pre-cleared | `screener._EVENT_FLAG` on every entry | `test_screener.py` |
| §7 a confirmed print more than **60 days** past is not a clearance (FW-7.11; OWNER decision, phase 1) | `screener._STALE_PRINT_DAYS=60` — `attach_event_windows` reads `event_within_15d=None` with a next-print-UNCONFIRMED flag past it; 60 days or newer keeps the post-print reading | `test_screener.py` |

---

## 4. Versioning (make drift visible)

So anyone can see which research the engine currently reflects:

- Top of `FRAMEWORK.md`: a `Research basis:` line with a version/date.
- A short **changelog** at the bottom of this file: one line per propagated
  change — `vN (date): what changed, which rules/§, confidence`.
- The git commit for a strategy change references the research version.

When `FRAMEWORK.md`'s version is ahead of what the scripts implement, the system
is mid-update — finish the protocol before relying on advice.

### Changelog

- (2026-11-24, **phase 1 of the owner-approved fix plan** — engine correctness
  after the 2026-11-24 audit and an independent code review; **no FRAMEWORK
  version bump**, no research claim; one OWNER number added, `_STALE_PRINT_DAYS`
  (relayed as already decided in the phase-1 brief), and no other threshold
  added or moved — though item 1 does change which contracts `atm_iv` and
  `chain_liquid` are read off, so it moves inputs to `iv_regime`, the hard
  liquidity screen and the ranker): ten test-first fixes on branch
  `claude/pensive-nightingale-ebeafe`, one commit each. (1) **ATM-IV sampling**:
  `build_market_context` fetched the chain for [today+25, today+50] only, which
  holds no standard monthly on ~44 weekdays a year; it now reads
  [today+14, today+50] (`marketdata._ATM_IV_WINDOW_DAYS` — upper bound unchanged,
  lower = 50 minus the 36-day widest gap between standard monthlies), samples the
  expiry nearest 30 days that has a near-the-money strike, returns
  `atm_iv_expiry` / `atm_iv_strike` / `atm_iv_basis` / `chain_clipped`, and
  `iv_history.jsonl` rows carry the stamp (a row with no `atm_iv_basis` is the
  old sampling). `chain_liquid` reads the same wider window; its OI / volume
  floors are unchanged. `_ATM_IV_TARGET_DAYS`, `_ATM_IV_WINDOW_DAYS` and
  `ATM_IV_BASIS` are sampling plumbing (RESEARCH §5c), not thresholds. (2) **Stale
  print** (OWNER decision): the §3 row above. (3) **`bookrisk.bear_sleeve`**:
  `single_cap_pct` is now enforced per position; a cap with no account value
  reads `within_caps=None` (still `False` when the sleeve holds undefined risk);
  cover is counted contract by contract under one `broker` label — both caps stay HER parameters, no constant added. (4) **Forming bar**:
  a bar dated today is a close only from 16:00 New York (`now=` injects the
  clock); until then it sets `spot` only and is reported as `forming_bar`.
  (5) **`optmath.implied_vol`** raises `ImpliedVolUnidentified` (reasons
  `at_intrinsic` / `vega_negligible` / `no_convergence`) where it used to return
  its 0.30 seed or whatever sigma the loop stopped on. (6)
  **`parse_book_risk_params`** raises on a `cluster_*` line whose value is not
  symbols (a mistyped cap). (7) **`filter.py`** matches structures on explicit
  alias sets (`_CSP_ALIASES`, `_COVERED_CALL_ALIASES`) — a put credit spread or
  long put is no longer a CSP — and the pass message names the actual regime;
  the four canonical spellings' verdicts are pinned by a 576-row digest taken
  before the change. **Left open for her:** whether a buy-write joins the
  covered-call aliases — it would hand a structure that BUYS the stock the
  FW-1.5 already-held carve-out; pinned as a reject until she rules. (8)
  **`held_to_expiry_counterfactual`** lists as unavailable a leg whose inferred
  contract count is not whole (beyond cent rounding) and a dated spot more than
  5 trading days before expiry (`portfolio._MAX_SPOT_LAG_TRADING_DAYS`, the
  plan's number; a readout bound, not a gate). (9) Seven readers take long/short
  from `datastore.option_side` instead of the raw `side` label. (10) Tests that
  kill five mutations the suite let through, and the `test_screener_integrity`
  fixture now reaches the ranker. Docs: FRAMEWORK.md (FW-7.11 stale-print
  sentence; FW-8.6 cover / cap sentences), SCREENER.md (sampling sentence,
  event-window table row, `iv_history` row shape), MARKETDATA.md (ATM-IV
  sampling, forming bar, `iv_history` stamp), this file. **Known stale wording
  left for the owner of those files:** SKILL.md Workflow 6, FRAMEWORK.md §7 and
  the two scan flag strings still say the IV is sampled "25–50d" (three tests
  pin the "25-50" substring), as does the tracked `memory/INDEX.md` line for
  that caveat. Suite 985 → **1069 green**. Fresh-context review (LOOP.md 2c): 8 wording findings, all resolved.

- (2026-11-24; **no FRAMEWORK version bump**, no research claim, **no constant
  added or moved**, `filter.py` and `marketdata.py` untouched): the FW-7.10
  overwrite lens gains a `no_gate_reading` posture for a held name whose context
  has `price_regime` None (`classify_price_regime` refuses a 50/200 label under
  200 bars). `filter.evaluate_candidate` raises on such a candidate, so the gate
  has no reading; unless the name was crash-flagged the lens fell through to
  `standard` ("sideways — best overwrite environment"), a posture nothing
  computed. Now: posture `no_gate_reading` in exactly the cases that used to
  read `standard` (any IV regime; 20-day return slow, positive or missing), no
  `regate_path`, `breadth.no_gate_reading` counts it and `actionable` excludes
  it. A crash-flagged name with no label is UNCHANGED (`blocked` /
  `defensive_partial` with its `regate_path`) — the speed check is
  regime-independent and this change covered the `standard` reading only; the gate
  still raises on such a candidate, which stays unruled. Closes the open item left by the 2026-11-23 entry below. Tests: 7 added
  (one asserts the gate's refusal, so the lens label cannot outlive a gate that
  starts ruling on such names); no existing test changed. Docs: FRAMEWORK FW-7.10
  table row + the correction paragraph's last sentence, SCREENER postures bullet.
  A context with a valid `price_regime` but `iv_regime` None is NOT covered (the
  gate raises there too; the lens still maps it by price regime) — unruled.
- (2026-11-24, **QF-066**, the index rebound-cost history
  as a readout line on post-selloff call questions; RESEARCH §4v RW-1 / RW-2 /
  RW-4 adopted as a READOUT — no gate, size, strike, coverage or timing
  rule, no constant): SKILL.md Workflow 2 step 6 gains one readout line beside
  the QF-059 drawdown lines. Index history only, never transferred to a single
  name as a number.
- (2026-11-23, **an OWNER ruling** — not an advisor inference; **no FRAMEWORK
  version bump**, no research claim, **no constant added or moved**, `filter.py`
  untouched): the FW-7.10 overwrite lens's **downtrend posture now agrees with the
  gate**. `filter.evaluate_candidate`'s downtrend branch (FW-1.5 slow-decline
  allowance) admits a covered call when the decline is slow (a 20-day return on
  hand and not below `_CRASH_SPEED_20D`) AND `iv_regime` is high, as a
  partial-only write; `screener.overwrite_lens` printed `blocked` for every
  downtrend. Of the two readings, the gate's was
  chosen. **Now:** downtrend + slow + high → `defensive_partial` (the
  existing posture word; reason string `_POSTURE_REASON["defensive_partial_downtrend"]`
  names the gate's own `_DOWNTREND_PARTIAL_COVERAGE_MAX` / `_DOWNTREND_PARTIAL_DELTA_MAX`,
  imported); every other downtrend (crash speed, missing 20-day return, IV not
  high) → `blocked`, reason unchanged. `breadth.blocked` / `actionable` follow the
  posture. Tests +6 (RED first), incl. a parity sweep of
  price_regime × iv_regime × five 20-day-return cases (one of them missing)
  asserting lens posture == the gate's decision for a held-stock covered call.
  **Scope of the agreement:** contexts with a valid `price_regime` and
  `iv_regime`. A context with `price_regime` None (< 200 bars) has no gate
  reading (`evaluate_candidate` raises) and the lens's pre-existing
  fall-through to `standard` there was untouched by that change — closed
  2026-11-24 (entry above). One existing test
  **re-scoped, not weakened**: `test_overwrite_lens_postures_map_to_fw_1_5`'s
  `DOWN` fixture inherited the fixture default `iv_regime="high"` with a slow
  return — exactly the case the ruling reverses — so it now states
  `iv_regime="normal"` (where `blocked` still holds) and gains a `DOWNHI`
  assertion for the reversed case. Docs: FRAMEWORK.md FW-7.10 posture table +
  correction paragraph, SCREENER.md overwrite-lens postures bullet, this file's
  §3 row. Fresh-context review (LOOP.md 2c), run in the build on commit
  7568342, covering this entry and the next: 8 findings (1 blocking — the
  agreement claim overstated for a context with no `price_regime`; 7 minor) —
  7 resolved in the build, 1 (no `B-nnn` ledger line yet) is the main session's
  step 6.
- (2026-11-23, readout only — **no FRAMEWORK version bump**, no research claim,
  no gate / size / rank / verdict change; a deliberation
  BUILD): **`regate_path`** on `blocked` and `defensive_partial` overwrite-lens
  entries (FW-7.10). `screener.regate_path(closes, atm_iv, realized_vol_12m)`
  projects, on a FLAT-PRICE assumption, when the existing rules' inputs change:
  sessions to the decline-speed flag clearing (with re-fire offsets and the
  durable clear), sessions to a `classify_price_regime` label change, and vol
  points to the `classify_iv_regime` "high" level. Everything is imported
  (`filter._CRASH_SPEED_20D`; `marketdata.return_20d`, `classify_price_regime`,
  `_IV_HIGH_RATIO`, `_MIN_VRP_SPREAD`); the only window literal is
  `_REGATE_SMA_SHORT_SESSIONS = 50`, a mirror of the classifier's own SMA50
  window used solely to bound the projection and test-pinned to that source
  line — not a strategy constant. Bars come from the context's existing
  `daily_closes` (no new fetch); missing or short data reads `None`. Other
  postures' entries are unchanged (no key); the `last_scan.json` stamp carries
  the key because it already persists the lens block. (`vol_points_to_high` is
  rounded to 0.01 vol points — display precision, not a threshold.) Evidence, as
  cited in the 2026-11-23 deliberation: usage-log friction on re-gate timing
  quoted from memory on 2026-07-30, 08-03, 08-04, 09-02 and 11-23.
  Tests +29 (RED first; 3 added on review); with the entry above, suite 943 →
  **978 green**. Docs:
  FRAMEWORK.md FW-7.10 (one sentence), SCREENER.md overwrite-lens bullet,
  SKILL.md Workflow 6 (one clause, zero net lines).
- v2.14 (2026-10-14): FW-7.7 **tenor-aware share-lot value line** — staged share
  lots fail above PEG 2.0, 1.6–2.0 marginal with her conviction note, share-ladder
  straddle (pinned vs FY+2 construction) reads MARGINAL; LEAP ladder untouched;
  OWNER parameter (B-038), no constant, no script; RISK-LEVELS Share-Path
  leg 1 + §3 row. Confidence: owner preference, not evidence (§4n).
- v2.13 (2026-09-07): FW-7.16 **cap-fitted wing** — an OWNER sizing variant
  (RISK-LEVELS Level-3 `max_loss_usd`; follow-on to
  B-034) emitted BESIDE the CNDR pick: short held as picked, the protective long
  sized inward from the CNDR wing to the widest listed strike whose estimated max
  loss fits her cap; labelled `cap_fitted_sizing`, NOT evidence (§4s has no such
  result). No gate, rank, or research constant changed; no new numeric constant;
  CNDR blocks value-identical (golden test). Tests +10 (RED first); suite 838 →
  **848 green**. Docs: FRAMEWORK.md header + FW-7.16 paragraph, SCREENER.md
  subsection, SKILL.md Workflow 6, this file's §3 row; RESEARCH.md untouched.
- v2.12 (2026-09-07): FW-7.16 **index-ETF condor / vertical spread lens** (RESEARCH
  §4s ST-1, 3-0 high; deliberation PARK overall / BUILD-eligible for this family only;
  B-034 closes the G-027 recurrence). Three constants, all Cboe CNDR's:
  `_CNDR_SHORT_DELTA=0.20`, `_CNDR_WING_DELTA=0.05`, `_CNDR_DTE_TARGET=30`; the
  per-trade cap is her `spread-lens-params` `max_loss_usd`. Structure + strikes +
  DTE, credit a labelled BSM ESTIMATE (no bid/ask on this plan, ST-4/ST-11), cap
  misses shown with arithmetic and never re-searched (G-036), single names
  labelled extrapolation, ETF contexts feed the lens only (byte-identity
  test-enforced). No gate, size, verdict or ordering changed. Tests +47 (RED
  first), two lens-set enumerations extended; suite 791 → **838 green**. Docs:
  FRAMEWORK.md header + §7 FW-7.16, SCREENER.md, SKILL.md Workflow 6 + scripts
  table, RESEARCH.md §5a rows + §4s propagation sentence, this file's §3 rows.
- v2.11 (2026-09-04): FW-7.2 ranker **re-based on IV minus 12-month RV** (RESEARCH
  §4p VRP-T1/T2 + §4g SCR-1; main-session live re-rank 2026-09-04).
  `screener.screen` sorts `ranked` on `vrp_spread_12m`; the 30-day
  `vrp_spread` kept as a labeled recent-quiet readout; `ranking_basis: "12m_hv"` on
  the result and the stamp; missing `realized_vol_12m` → excluded with reason (no
  fallback); `csp_lens` / `overwrite_lens` inherit the order and carry both
  columns; FW-7.12 flag reworded, math untouched. No new constant (reuses
  `marketdata._RV_WINDOW_REGIME` via the context). Tests +7 (RED verified first)
  and `test_ranked_ordering_still_uses_the_raw_vrp_spread` **re-specified** to the
  12-month raw spread (a new spec that now also discriminates the 30-day basis —
  nothing weakened or deleted); the `test_screener.py` / `test_news_lens.py` `ctx`
  fixtures gained `realized_vol_12m`; suite 730 → **737 green**. Docs: FRAMEWORK.md
  header (v2.10 → v2.11) + §7 FW-7.2/7.8/7.10/7.12, SCREENER.md, MARKETDATA.md,
  SKILL.md Workflow 6 + scripts table (in-place, zero net lines), RESEARCH.md §5a
  rows (§4 text untouched), this file's §3 rows. Memory reconciliation (§2 step 7):
  no personalized fact overrides the ranking basis.
- v2.10 (2026-09-04): FW-1.4 per-name VRP **demoted from timing gate to sizing
  input** and its RV leg **re-based on 12-month HV** (RESEARCH §4p, deep-research
  lite wf_2b4d50a9-e19). VRP-T1 (3-0, high):
  Goyal–Saretto's validated construction uses a twelve-month RV window →
  `marketdata._RV_WINDOW_REGIME=252`, `iv_regime = classify_iv_regime(atm_iv,
  realized_vol_12m)`; new context fields `realized_vol_12m`,
  `rv_regime_window_sessions`, `rv_regime_window_short` (descriptive flag, no
  threshold), `iv_regime_basis="12m_hv"`; `classify_iv_regime` math untouched.
  VRP-T2 (3-0/2-1, high — ranking-only validation) + VRP-T7 (absence, low): a low
  reading is **size down / lighter delta**, never no-write → `filter` low branch
  `overwrite: "size_down"` (was `"light or none"`), reason and `regime` note name
  the 12-month basis and cite §4p; verdict stays `modify`. Retained unchanged: the
  30-day `realized_vol` on the context, the SCR-1 ranker sort key
  (`test_ranked_ordering_still_uses_the_raw_vrp_spread` green), CL-9 HV30 sizing,
  `realized_vol_ex_event`, the CSP gate, FW-1.5. §4p rec. 3: `run_scan` persists
  `store/scan/iv_history.jsonl` (one row per fetched name per scan day,
  idempotent per (as_of, symbol), write failure isolated into
  `result["iv_history"]`). GARCH/blended RV NOT adopted (VRP-T5 is a property,
  not validated edge). No author-invented number. Tests +9 (RED verified first:
  4 marketdata, 1 filter, 1 regime, 3 screener; nothing weakened or deleted),
  suite 721 → **730 green**. Docs: FRAMEWORK.md §1.4 + header (v2.7 → v2.10; the
  header had not been re-stamped for v2.8/v2.9, which this stamp supersedes),
  MARKETDATA.md, SCREENER.md FW-7.7, SKILL.md Workflow 2 (in-place, zero net
  lines), RESEARCH.md §5a rows, this file's §3 rows. Memory reconciliation
  (§2 step 7): no personalized fact overrides `iv_regime` — nothing to surface.
- (2026-08-11, owner-parameter conditional extension — **no FRAMEWORK version
  bump**, primary band and gate value unchanged): the B-005 LEAP strike SEARCH
  gains a **conditional 0.87Δ fallback**. When NO strike in the primary
  0.75–0.85Δ band passes the ≤12% vol-only gate, passing strikes in
  0.85–0.87Δ are consulted; any pick ships **labeled** (`extended_band:
  true`, failing in-band best preserved under `in_band_best`, `extension_note`
  with the §4o leverage caveat — reduced leverage at 0.87+ vs staged shares is
  §4o open question 2, her call + modeling). An in-band pass never consults
  the extension; nothing passing anywhere leaves block/degrade behavior
  unchanged; 0.88Δ is never returned. Provenance:
  RESEARCH §4o (deep-research lite wf_7442203f-280 — practitioner delta
  conventions span 0.70–1.00, endpoint conventions 3-0 each; §4o's
  measured case (one name) ran 14–36%
  vol-only across the band at IV ~51–55 with ≤12% reachable at 0.86–0.87Δ).
  Code: `_LEAP_DELTA_EXTENSION=0.87` + `_LEAP_EXTENSION_NOTE` added,
  `leap_extrinsic` routes (0.85, 0.87] rows to a fallback consulted only on
  band failure; `_attach_b005` unchanged (enrichment flows through).
  `test_screener` +8 (RED verified first; nothing weakened or deleted), suite
  green at 693. Docs: FRAMEWORK.md FW-7.7 extension paragraph + FW-5.7
  roll-target parenthetical (mechanical inheritance of the shared strike
  search, labeled as such — not a separately recorded approval; RISK-LEVELS
  stays source of truth),
  RISK-LEVELS.md core-LEAP checklist band line, SCREENER.md b005 subsection,
  this file's provenance map. RESEARCH.md untouched (§4o already records the
  evidence; §5 has no `_LEAP_DELTA_BAND` row to extend).
- (2026-07-29, owner scoping decision — **no FRAMEWORK version bump**, no new research
  claim, **no constant added or moved**, no new provenance row): FW-1.5's crash-speed
  outcome is now **structure-aware**. The immediately preceding build made the reject
  regime-independent but deliberately treated every structure alike; its own report
  flagged the gap. **Reasoning:** for a cash-secured put the reject is doing
  exactly what it says — it stops NEW capital being committed into a falling knife. For
  a **covered call on stock already held** the downside exposure exists whether or not
  the call is written; writing it adds no risk, slightly reduces it, and monetises the
  elevated post-crash IV. The genuine objection there is **capping the rebound** — a
  different concern needing a different answer — so the blanket reject bound harder than
  the risk logic required and, in a drawdown, closed off the one structure that pays.
  **Now:** crash speed + covered call + positive VRP (`iv_regime == "high"`) → `modify`
  with the framework's EXISTING defensive clamps (`_DOWNTREND_PARTIAL_COVERAGE_MAX` 0.4,
  `_DOWNTREND_PARTIAL_DELTA_MAX` 0.20 — reused verbatim, which is directly the answer to
  rebound-capping); crash speed + covered call **without** positive VRP → reject (thin
  premium plus a capped rebound is the worst of both, mirroring the slow-decline path's
  treatment of a non-high-IV downtrend); crash speed + CSP, or a **missing/unrecognised
  `structure`** → reject exactly as before (absent data is not an exemption; the
  covered-call match is an explicit alias list — `covered_call` / `cc` — so a PMCC, whose
  short call is written against a LEAP rather than held stock, is not swept in). The
  `downtrend` branch is untouched (blanket reject on missing `return_20d`, crash-speed
  reject, slow-decline + high IV → partial-only). Where the strong-uptrend clamp also
  fires, the **tighter** of the two ceilings wins (min, no new number). **Scope is
  documentation, not code:** the carve-out is for a call against stock ALREADY HELD;
  *buying* collapsing stock in order to write against it is a new capital commitment and
  stays outside it. The engine has no "already held" flag and does not invent one — the
  advisor holds that line, and every reason string says so. `test_filter` +19
  (244 → **263 green**); RED verified first (8 failures, all `reject` where `modify` is
  now correct). One existing test was **re-scoped, not weakened**:
  `test_crash_speed_rejects_outside_downtrend_at_any_iv` ran on the default
  `covered_call` candidate and asserted the exact behaviour this decision reverses; it
  now parametrizes over `cash_secured_put` and a missing structure (where its claim still
  holds) and the covered-call case is pinned by four new tests. Confidence unchanged —
  CL-10 stays WEAKENED (1/3, med); routing an adjacent case to an already-authored
  treatment is not a strengthening. Docs: FRAMEWORK.md FW-1.5, RESEARCH.md §5a
  provenance row (mechanism text only — claim, votes and grade untouched), this file's
  provenance map.
- (2026-07-29, defect fix — **no FRAMEWORK version bump**, no new research claim,
  no constant moved): FW-1.5's decline-speed reject is now **regime-independent**.
  It was nested inside `filter`'s `price_regime == "downtrend"` branch, and
  `marketdata.classify_price_regime` only says "downtrend" once spot < SMA50 **and**
  SMA50 < SMA200 — so during the first hard break of an uptrend (SMA50 still far
  above SMA200) a collapsing name is labelled `sideways` and the check never ran.
  Measured 2026-07-29: one name at spot 164.87 / sma50 238.97 / sma200 134.09 →
  `sideways`, 20-day return −44.6%, and `evaluate_candidate` returned **trade**;
  across the 40-name watch universe 22 names were below −10%/20d and only 3 were
  labelled `downtrend`, so 19 crash-speed names were invisible to the gate. All 5
  pre-existing crash-speed tests passed `price_regime="downtrend"`, which is why the
  suite encoded the same blind spot. **Now:** `return_20d` is evaluated whenever it
  is present; < `_CRASH_SPEED_20D` (−0.10, unchanged) → reject on any regime, with
  its own reason wording that names the actual 20-day return and the −10% line
  instead of asserting a downtrend. Unchanged: the slow-decline partial-only
  allowance stays downtrend-scoped (≤40% coverage, ≤0.20Δ, positive VRP required);
  a downtrend with no `return_20d` still blanket-rejects; a non-downtrend with no
  `return_20d` does **not** reject (missing data is not a crash). `test_filter` +12
  (parametrized across sideways/uptrend/strong_uptrend, the measured-case regression, boundary
  and absent-data guards; nothing weakened or deleted), suite green at 244.
  Confidence unchanged — CL-10 stays WEAKENED (1/3, med); this makes an approved
  rule reachable, it does not strengthen it. Docs: FRAMEWORK.md FW-1.5,
  RESEARCH.md §5a provenance row, this file's provenance map.
- (2026-07-23, B-007 — owner-parameter re-base, **no FRAMEWORK version bump**,
  no new research claim): B-005 LEAP entry vol gate re-based from **raw
  extrinsic ≤15%** to **VOL-ONLY extrinsic ≤12%** of premium. Raw extrinsic is
  decomposed into rate carry `K(1−e^(−rT))` (implicit financing cost of
  deferring the strike, offset in practice by interest on the unspent capital
  — e.g. cash earning ~3.35% vs r 4.26%, an ~80% offset) and vol premium
  (`vol_extrinsic = est − (S−K) − carry = est − S + K·e^(−rT)`); the gate now
  reads only the vol share (boundary: exactly 12.0% passes, mirroring the old
  semantics) and is rate-self-adjusting. Evidence (measured 2026-07-23,
  r=4.26%): the raw-15% gate passed ZERO candidates since its 2026-07-15
  creation — the carry floor alone ran 15–26% of premium; decomposed across six names: raw
  26.2% → vol-only 10.1% PASS, 24.7% → 10.1% PASS, 26.4% → 10.9%
  PASS, 32.1% → 17.0% FAIL, 40.3% → 32.5% FAIL, 41.5% → 34.3%
  FAIL — the intended quality-vs-expensive-vol discrimination. Provenance:
  owner decision, supersedes the 2026-07-15
  raw-15% (a zero-rate-era practitioner convention, author-convention per
  RESEARCH §4j). Code: `_LEAP_EXTRINSIC_MAX_PCT=15.0` removed,
  `_LEAP_VOL_EXTRINSIC_MAX_PCT=12.0` added; every enrichment reports BOTH
  decompositions (`carry_usd/pct`, `vol_extrinsic_usd/pct`; raw
  `extrinsic_usd/pct` kept for transparency); best-contract selection now
  minimizes the vol share; basis label states the decomposition + carry
  offset + q=0-overstates-vol-share caveat. Delta band, 18–36mo windows, q=0
  basis, per-name isolation, and clip reporting unchanged. `test_screener` +2
  (rewritten boundary/selection coverage, no coverage deleted), suite green
  at 193. Docs: FRAMEWORK.md FW-7.7 re-base paragraph, RISK-LEVELS.md
  core-LEAP checklist + market-condition row, SCREENER.md b005 subsection,
  RESEARCH.md §6 debt-Q1 superseded pointer, this file's provenance map.
- (2026-07-17, wiring only — **no FRAMEWORK version bump**, no new research
  claim): the screener's `leap_lens` now auto-applies the B-005 extrinsic
  measure to lens survivors, replacing per-session hand-assembly (the
  2026-07-16 sweep was assembled by hand). FW-7.7 one-sentence extension;
  `screener.leap_extrinsic` (best 0.75–0.85Δ call by extrinsic share, ≤15%
  passes at the boundary, missing-greeks contracts skipped and counted) +
  `run_scan(leap_chain_fn=, leap_r=)` wiring (lazy — survivors only; per-name
  degradable; `leap_r` has no authored default: a low default would understate
  extrinsic, the dangerous direction for a buy gate) +
  `marketdata.leap_chain` (windowed 18–36mo expiries, strikes ≤ spot,
  250-result clipping surfaced never silent). Constants
  `_LEAP_EXTRINSIC_MAX_PCT=15.0` / `_LEAP_DELTA_BAND=(0.75,0.85)` cite
  `RISK-LEVELS.md` as source of truth (owner parameter; deliberately
  NOT a memory fact — the value lives in tracked docs, no private data).
  Estimate-basis labeled on every enrichment (BSM at the contract's own IV, no
  live option quotes on this plan; q=0 conservative → biases toward FAIL,
  never a false pass; finding only — QF-001 gates entry, the B-005 gate fires
  at decision time on live platform quotes). `test_screener` +11,
  `test_marketdata` +3, suite green at 188. Docs: SCREENER.md LEAP-lens
  section, FRAMEWORK.md FW-7.7. RISK-LEVELS.md untouched (stays the source of
  truth the constants cite).
- (2026-07-15, risk-ladder only — **no FRAMEWORK version bump**, no code): LEAP
  buy-side vol gate re-measured. The never-buy-at-panic-IV market-condition gate
  (RISK-LEVELS.md + her local profile) now gates deep-ITM LEAP entries (0.75+Δ,
  18–36mo) on the **target contract's extrinsic ≤ 15% of premium** instead of the
  30-day ATM IV headline (§4j had already demoted 30-day IVP-based measures as
  unvalidated proxies at LEAP tenor); headline gate unchanged for all other option buying. Owner
  parameter (author-convention), set via costed 10/15/20% choice — deliberation
  BUILD + the 15% selection. Closes §4j debt-Q1's operational half
  (provenance note added in RESEARCH §6). Evidence: three buy-side blocks logged
  2026-07-14/15 (three names) with zero verdict changed by the fix at current
  vol. PMCC-package exemption explicitly deferred to its own deliberation.
- v2.7 (2026-07-14): acquisition-intent CSP lens (§7 FW-7.8) — **no new research
  claim**: a composition of FW-7.2's verified IV−RV ordering with the user's own
  recorded parameters (own-worthy list, indexed CSP cap, acquisition IV ceiling),
  read at scan time from the `csp-lens-params` memory fact (missing/malformed →
  lens unavailable, naming the fact — never a partial view). `screener.csp_lens`
  (pure view: membership, cap arithmetic shown when blocked, over-ceiling shown
  `spreads_only`, 30-day expected move, event-flag pass-through) +
  `parse_csp_lens_params` + `run_scan(memory_dir=...)` wiring; `test_screener`
  +15, suite green at 168. Docs: SCREENER.md three-labeled-lenses table + fact
  format, SKILL.md Workflow 6. Evidence: CSP tables hand-assembled 2026-07-10 /
  -13 / -14; deliberation BUILD. No numeric strategy
  constant added to code — all three parameters are her decisions in memory.
- v2.6 (2026-07-06): three deep-research passes (§4h/§4i/§4j, ~316 agents total,
  each 3-vote adversarial) landed the Cowork-era problem set with evidence labels.
  FW-5.5 held-longs momentum-break **conversation trigger** (`marketdata.
  held_long_momentum`: `_MOMENTUM_SMA_WINDOW=20`, `_DISTRIBUTION_VOL_MULT=1.5` —
  both house heuristics, labeled; `test_marketdata` +6); FW-5.6 V-bounce strike
  placement (doc-only house heuristic, uncited per HLD-7); FW-7.7 cheap-vol LEAP
  lens (`screener.screen` `leap_lens`; IVP<40–45 demoted to soft preference per
  LEAP-1/2/4; `test_screener` +3). Asia early-warning **retired as a signal**
  (§4i honest negative: lead-lag refuted/unverified, priced in by the open;
  sigma-scaled manual context check at most — no code, KRX data not in the feed).
  Suite green at 153. Strategy-surface items pending the user's sign-off at next
  session: the soft IVP preference, the overwrite-default response, and one open
  question the fresh-context review surfaced — `leap_lens` inherits the downtrend
  hard screen (sell-side rationale), so buy-side "near support" entries in
  downtrends can't surface; her call whether that stays. Engineering surface
  owner-approved (the builder, this session).
- v2.5 (2026-07-06, was stamped v2.4 on the build branch — renumbered at merge:
  the Cowork-side v2.4 DTE clarification landed on main first): candidate
  discovery (§7, FW-7.1..7.6) from the §4g screener
  research pass (103-agent deep-research, 13/25 claims confirmed 3-vote; all
  profitability magnitudes killed → ranker ships ordering-only, no edge claim).
  New `scripts/screener.py` (pure `screen` + `run_scan` + `scan_is_stale` nudge;
  `test_screener` +12, suite green at 144) and SKILL.md Workflow 6 (Discover),
  `reference/SCREENER.md`. No numeric strategy constant added — the ranker reuses
  `atm_iv − realized_vol` and existing filters; the 1-calendar-day staleness default is
  operational (§5c). Directional-richness vetoes doc-only pending thresholds
  (RESEARCH.md §6 screener debt Q3). §1.2 rationale upgraded: event gate = risk control that forgoes
  +EV (SCR-9, 3-0). Confidence: high on structure, LOW (disclosed) on
  within-universe fine ordering. Closes G-017 (B-001).
- v1 (2026-06-17): initial framework distilled from `deep-research-report.md`
  (covered-call / LEAP / PMCC, OTM ~30-delta regime-aware overwriting).
- v2 (2026-06-23): claims-audit recalibration (`CLAIMS-AUDIT-FINDINGS.md`, 13
  claims, 3-vote adversarial). Propagated the in-schema WEAKENED verdicts:
  CL-6 DTE → target 30 / range 21–45 (§2, `regime._DTE`+`_DTE_TARGET`,
  `test_regime`); CL-2 widened delta bands healthy (0.18,0.32) / sideways
  (0.22,0.37) (§2, `regime._BASE`, `test_regime`+`test_e2e`); CL-1 strong-uptrend
  ceiling 0.20→0.15 + no-write default (§2, `regime`+`filter` `delta_max`,
  `test_regime`+`test_filter`); CL-7 high-IV → wider strike only, removed
  `partial_only`/`size` clamp (§1.4, `filter`+`regime`, `test_filter`+`test_regime`);
  CL-13 VRP proxy requires ≥3 vol-pt absolute spread (§1.4,
  `marketdata.classify_iv_regime`+`_MIN_VRP_SPREAD`, `test_marketdata`). Doc-only:
  CL-5 (REFUTED) category-error honesty caveat, CL-8 management 21–35 DTE +
  earnings-print override, CL-9 sizing → per-name HV intent, CL-11 reversal label,
  CL-12 PMCC LEAP floor 0.80 / DTE 365–450. Confidence: high (3-vote). Deferred to
  `BACKLOG.md`: CL-4 IV-rank gate (no IV history), CL-9 code wiring, CL-10
  decline-speed gate, research-agenda Topics 1 & 6. (Plan artifact folded into this
  changelog; the original `CHANGES.md` is in git history.)
- v2.4 (2026-06-28): §5 management clarification (CL-8). Made **DTE-as-gamma/
  assignment-risk-modulator** explicit and distinguished it from the rejected
  profit-timing exit: primary triggers stay *event* + *moneyness*; DTE has **no**
  mechanical 21-DTE profit-take (magnitude didn't replicate), but it sharpens their
  urgency through gamma for **ITM/ATM** shorts into expiry. Doc-only: no §3 code pin
  exists for §5 management (no constant/test to change — suite unaffected).
  Confidence: the surviving rationale is the gamma-risk arg already noted under CL-6
  (0/3 high); the rejected profit-timing magnitude is untouched. Source: user
  request, converged before edit. Touched `RESEARCH.md` (CL-8
  row), `FRAMEWORK.md` §5 (new FW-5.4) + version stamp. (Made on the Cowork side;
  ported to main 2026-07-06 during the cowork-snapshot reconciliation.)
- v2.3 (2026-06-24): propagated the remaining open conflicts-to-surface (RED-test-first).
  CL-14 — `filter` own-business gate is now a hard reject for **covered calls only**; for
  CSPs it is advisory (the operative test is `assignment_acceptable`) (`test_filter` +3).
  CL-10/G-010 — `filter` downtrend decline-speed gate: reject crash-speed (20-day return
  < −10%); slow decline + positive VRP (high IV) → partial-only (≤40% coverage, ≤0.20Δ);
  no return input → blanket reject. Added `marketdata.return_20d` (`test_filter` +4).
  CL-9/G-009 — `portfolio.check_vol_sizing` flags HV30 > 1.5× portfolio-median, warn-only
  (`test_portfolio` +2). Audit also confirmed CL-1/CL-2/CL-6/CL-7/CL-13 were already
  propagated in v2 (the carried-over conflicts table was stale). Still blocked on a data
  feed: CL-4 hard IV-rank gate and CL-13 spike-suppression (no historical-IV series on
  Polygon). Suite green at 113.
- v2.2 (2026-06-24): research-layer consolidation + foundational-gate verification.
  Merged the 5 fragmented research docs (`deep-research-report.md`, `CLAIMS-AUDIT.md`
  +`-FINDINGS`, `RESEARCH-AGENDA.md`+`-FINDINGS`, `IV-RANK-GATE-FINDINGS.md`) into the
  single `RESEARCH.md` (`cowork-deep-research.md` kept separate). Ran the 3-vote method
  on the two gates that were `HOLDS / confidence "—"`: GATE-1 own-business → HOLDS-WC
  (0/3, conf low; kept hard-reject for CC; CSP scope-split deferred to CL-14), GATE-2
  liquidity → HOLDS-WC (0/3, conf high; OI/vol reclassified as non-binding plumbing).
  Re-verified the 2 salvageable research-agenda topics' corrected values (optmath,
  portfolio math) → both HOLDS-WC (0/3, conf high), unblocking G-012/G-013. Code change
  (RED-test-first): `marketdata._SELL_ZONE_DELTA (0.15,0.45)→(0.10,0.37)` (GATE-2;
  `test_marketdata` +2). 5 HARD-STOP topics + CL-14 recorded as research debt
  (`RESEARCH.md` §6 / BACKLOG). Suite green at 104.
- v2.1 (2026-06-23): G-011 — free IV-percentile selectivity signal (unblocks CL-4
  via on-demand Barchart scraping now that Cowork has Chrome MCP). Metric resolved by
  a multi-agent adversarial workflow: **IV Percentile** primary (spike-robust), IV
  Rank as a >30-pt divergence alarm only; advisory + memory-tunable floors 50/66 (all
  recs index-only → LOW confidence → advisory, never reject). Code: `filter`
  (`_IVP_FLOOR_*`, `_IVP_IVR_DIVERGENCE`, advisory branch + CSP/CC split),
  `completeness` (`iv_percentile`, browser source). Tests: `test_filter` (+6),
  `test_completeness` (+1). Docs: §1.4, `SKILL.md` Workflow 2, `G-011-SPEC.md`. Scrape
  itself is an agent action (untested, like `event_within_15d`). Confidence: high on
  build correctness, LOW on the threshold's predictive value (disclosed in advice).

---

## 5. Do we need an always-loaded "file index"? (per cowork-deep-research)

**Short answer: not a *new* generic index — that would duplicate what already
exists — but we DO need the provenance map above, which is the part that was
missing.**

The cowork research describes three-level progressive disclosure: a lean,
always-loaded index (skill `name`+`description`), the `SKILL.md` body on trigger,
and resources on demand — "good directory structure + good descriptions do the
indexing work," and references should stay **one level deep**. Mapping that here:

- **Always-loaded index** = this skill's `name`/`description` (frontmatter) — Claude
  sees it for every task and decides to load the skill. Already exists.
- **"What's where" map** = the `SKILL.md` scripts table + references list. That IS
  the operational file index; a separate one would be the "deeply nested /
  duplicated reference" the research warns against.
- **"What derives from what" map** = §1 + §3 of *this* file. That is the genuinely
  new index the system needed — not for navigation, but for safe change
  propagation. It is reachable one level deep from `SKILL.md`.

So: keep `SKILL.md` as the lean entry index; use this file as the derivation
index. If the project grows much larger, the next step (not needed yet) is to
give each `FRAMEWORK.md` rule a stable ID (e.g. `FW-1.2`) and tag the
corresponding script constant with that ID in a comment — turning §3 from a
hand-maintained table into a greppable link. Tracked as a future enhancement in
`BACKLOG.md`.
