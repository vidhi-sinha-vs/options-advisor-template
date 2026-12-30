# Screener — the Discover workflow (Workflow 6)

Research basis: `RESEARCH.md` §4g (SCR-1..9, 2026-07-06) + §4p (the ranking window,
2026-09-04) + §4s (the spread lens's CNDR constants, 2026-09-07); rules: `FRAMEWORK.md` §7
(FW-7.1..7.16). Built as **B-001** (closes G-017 — the income screen was hand-rolled
twice over a 24-name universe before this existed). Self-contained: this is the whole
operating procedure.

## What it is — and is not

A **funnel in front of Workflow 2**, never a parallel advice path. It orders a watch
universe by the cross-sectional IV minus **12-month** realized-vol spread (FW-7.2,
FRAMEWORK v2.11) and reports why the rest were excluded.
It produces *candidates to evaluate*; the FW-§1 gates still decide everything. It is
the **daily screener**: a stale scan refreshes automatically at the start of an
advise/discover interaction — foreground, announced in one line, never scheduled and
never background (G-022 closed on daily-usage evidence; U22's
foreground-and-announced posture kept). On-demand runs are unchanged.

One scan, **three labeled lenses** — always report all three, with their intent
labels, so no reading of the same data has to be hand-assembled:

| Lens | Intent label | Question it answers |
|---|---|---|
| `ranked` | **sell-side income** | whose premium screens richest to sell (FW-7.2) |
| `leap_lens` | **buy-side LEAP entry** | whose vol is cheap enough to buy long-dated (FW-7.7) |
| `csp_lens` | **acquisition CSP** | which own-worthy names could pay you to buy them (FW-7.8) |

**Ranking basis (FW-7.2, FRAMEWORK v2.11, 2026-09-04):** `ranked` — and therefore
`csp_lens` and `overwrite_lens`, which inherit its order — sorts on
`vrp_spread_12m = atm_iv − realized_vol_12m`, the Goyal–Saretto construction the
cross-sectional signal was validated in (RESEARCH §4p VRP-T1: RV over the most
recent twelve months; VRP-T2: a ranking device, never a per-name timer). Every
entry carries **two labeled columns**: `vrp_spread_12m` (the ordering key) and
`vrp_spread` (IV − 30-day RV — a **recent-quiet readout**: report it, never rank on
it). The result and `last_scan.json` carry `ranking_basis: "12m_hv"`. A survivor
whose context has no `realized_vol_12m` is **excluded** with the reason "missing
12-month realized vol — cannot order on the literature's 12-month basis (ordering only) (FW-7.2/§4p)" — there
is no silent fallback to the 30-day figure. Ordering only, no expected-edge claim,
fine ordering within a small universe untested — the caveats are unchanged.

Since FRAMEWORK v2.10 (2026-09-04) the result also carries an `iv_history` status
block: `run_scan` persists one `{as_of, symbol, spot, atm_iv, realized_vol,
realized_vol_12m, iv_regime}` row (plus the `atm_iv_basis` / `atm_iv_expiry` /
`atm_iv_strike` sampling stamp since 2026-11-24) per fetched name to `store/scan/iv_history.jsonl`
(RESEARCH §4p rec. 3 — the series for validating any VRP definition; reporting only,
feeds no gate/size/rank; details in `MARKETDATA.md`).

Plus, since **B-016 (2026-07-29)**, a `technical` block carrying **three more
descriptive lenses** — her parameters, from the `technical-lens-params` fact:

| Lens | Intent label | Question it answers |
|---|---|---|
| `rsi_lens` | **oversold readout** | which names sit under her RSI floor (38) |
| `recovery_lens` | **recovery** | which names printed a 50/200 **golden** cross |
| `drawdown_lens` | **drawdown** | which names printed a 50/200 **death** cross |

**Never ANDed — the split is deliberate.** ANDing RSI with the cross flagged
**49% of her universe** read as a state, or fired **twice a year** read as an event.
**Unlike the three lenses above, these run over ALL fetched contexts including
hard-filter exclusions** — a downtrending or illiquid name is exactly what a
drawdown lens exists to surface.

**Per-name `technical_readout` (QF-049).** The lenses above
persist a name only when it trips one of her params, and `ranked` only carries
hard-filter survivors — so a name dropped at the liquidity screen had no
RSI / SMA numbers anywhere in the scan and was pulled by hand.
`technical_readout.entries` now carries the B-015 fields (`spot`, `price_regime`,
`return_20d`, `rsi_14`, `sma_50/200`, `pct_vs_sma50/200`, `sma50_vs_sma200`,
`sma_cross`) for EVERY fetched context, ranked or excluded, stamped into
`last_scan.json`. Numbers only — no threshold, no filter, no verdict, no edge
claim; a missing field reads `None`, never 0. It is the first stop for any
share-path checklist run (RISK-LEVELS.md) on a name the options lenses exclude.

And since **B-017 (2026-07-30)**, a `crash_speed` block — the decline-speed
readout that makes the existing FW-1.5/CL-10 gate reachable from a scan:

| Block | Intent label | Question it answers |
|---|---|---|
| `crash_speed` | **decline speed** | which names are falling faster than −10% over 20 sessions, whatever the trend label says |

**Why it exists:** `screen` hard-filtered on `price_regime == "downtrend"` and
never read `return_20d`, so a name collapsing while still labelled `sideways`
ranked normally. `classify_price_regime` only says "downtrend" once spot < SMA50
**and** SMA50 < SMA200 — precisely what a fast first break has not yet met.
Measured on a live 40-name universe: **9 of 28 ranked names sat
below the line and every one was labelled `sideways`** (20-session returns from
−10.8% to −33.9%). The gap cost 20 out-of-band fetches in one session.

- **Every ranked entry now carries `return_20d` and a `crash_speed` boolean**, and
  crashing entries carry a flag in `flags`.
- **Crash-speed names stay in `ranked`, flagged, never hidden** — an owner
  choice. FW-1.5's *action* is structure-aware: new capital (CSP, LEAP)
  is a hard reject, but a covered call on stock **already held** is clamped to a
  defensive partial-only write when VRP is positive. Dropping the name would hide
  the overwrite candidates that are her paying structure in a drawdown.
- **Runs over ALL fetched contexts**, including hard-filter exclusions — same
  posture as the technical lenses.
- **No new constant.** `screener` imports `filter._CRASH_SPEED_20D`; a second copy
  could drift from the gate it mirrors.
- **Missing `return_20d` → `None`, never `False`.** Absent data is not a crash
  (FW-1.5); those names are listed under `unevaluated` with the reason.
- The stamp records the crashing symbols, so a later session reading "fresh" sees
  them instead of re-deriving them by hand.
- **Readout only** — not a rank input, no expected-edge claim.

And since **B-018 (2026-07-30)**, an `overwrite_lens` — the scan read against the
book she **already holds**:

| Block | Intent label | Question it answers |
|---|---|---|
| `overwrite_lens` | **held-long income** | which shares/LEAPs she already owns could be written against today |

**Why it exists:** `ranked`, `leap_lens` and `csp_lens` all answer questions about
**new** capital or a **new** position. Nothing read the scan against the existing
book, so a scan was once reported as *"zero clean candidates"* while a
fully gateable overwrite on a held name sat inside it — and the trade actually
placed that day was found **by hand, off the read-out**. Her
`overwrite-check-on-held-longs` rule had already named the hand-assembly as the
remaining gap.

- **Capacity is net of what's already written.** Round-lot shares + long calls (PMCC
  capacity) − short calls already open. A fully covered name is not a candidate; it
  is counted in `breadth.fully_covered`.
- **Postures map straight from FW-1.5** — no new rule, no new constant:
  `standard` (sideways, the best environment) · `shield_only` (strong uptrend —
  partial, ≤0.15 delta) · `defensive_partial` (crash speed **with** positive VRP —
  the structure-aware carve-out for stock already held — **or a SLOW downtrend
  with positive VRP**, FW-1.5's slow-decline allowance: ≤40% coverage, ≤0.20
  delta, fix the long thesis first) · `blocked` (crash speed without positive
  VRP, or any other downtrend: crash speed, no 20-day return, or no positive VRP —
  reduce/hedge the long first). **The slow-downtrend reading follows the
  gate:** the lens used to print `blocked` for every downtrend
  while `filter.evaluate_candidate` admitted that one case as a partial-only
  write; the gate's reading was chosen, and a parity test now holds the lens to
  the gate across the whole regime × IV × speed grid of valid labels (a context
  with no `price_regime` — under 200 bars — has no gate reading). **Such a name,
  when it is not crash-flagged, reads `no_gate_reading`:**
  the lens no longer falls through to `standard` there (a crash-flagged one
  keeps its crash-speed reading — the speed check is regime-independent); it is neither standard nor blocked, carries no
  `regate_path`, is counted under `breadth.no_gate_reading` and left out of
  `actionable` — say "no gate reading, under 200 bars" and gate it by hand. **"Positive
  VRP" here is the `iv_regime == high` label (ATM IV well above 12-month HV, the
  same proxy `filter.py` uses), not the sign of the `vrp_spread` columns — a
  positive spread under a `normal` regime still reads `blocked` (QF-058, 2026-10-30).**
- **Every entry carries the ATM-IV window caveat, and that may be the lens's most
  valuable output.** `build_market_context` samples ATM IV from the listed expiry
  **nearest 30 days** inside a **14–50 day** window (25–50 until 2026-11-24;
  `atm_iv_expiry` on the context names the expiry sampled — MARKETDATA.md), which
  can *contain* an earnings print while the expiry actually sold sits
  outside it. **Price the traded expiry, never the scan's ATM IV, when an event
  sits between them.** Measured three times, and the error has **never once gone
  the other way** — the scan always *overstates* sell-side attractiveness on a name
  with a print inside the sampling window:

  | case | name | scan VRP | clean/traded expiry | the difference is |
  |---|---|---|---|---|
  | 1 | name A | +8.6 | +0.95 (pre-print expiry) | the print |
  | 2 | name A | +12.7 | +3.1 (pre-print put) | the print |
  | 3 | name B | +8.2 | **−0.3** (pre-print expiry) | the print |

  The name B case is the sharpest and the one to reason from: both sides
  were priced off the live chain in the same minute (RV30 43.0). The
  clean pre-print expiry ran IV 42.4–43.2% across the 0.20–0.30 delta strikes
  → VRP **−0.3**, while the next monthly, which *spans* the print, ran 49.2–50.0% → +6.7. So
  ~7 of the scan's 8.2 vol points **were the print**. The only expiry that paid was
  the one selling the event, and that is shut per `RESEARCH.md` §4m
  (`event_vol_sale`, no verified edge net of costs, sizing unresearched). A high
  scan VRP on a name printing in 16–50 days is **UNPRICED, not a candidate**.
  Cheap way to check: `PolygonClient.option_chain(sym, exp_gte=D, exp_lte=D,
  contract_type='call')` returns per-strike delta + `implied_volatility`.
- **A held name with no context is reported with its reason**, never dropped.
  **And it is an ASK, not furniture (QF-017):** each scan
  readout must put every `held_no_context` name not covered by the
  `scan-reconciliation-rulings` memory fact to the user as a question — add to the
  universe, or record a ruling — until the list reconciles to empty. Diff against
  `parse_universe` to say whether the name is off-universe or its fetch failed.
  (A held name once carried active dated plans through a week of scans in this
  list unraised; enforcement-in-code is parked as G-031.)
- Ordered by the FW-7.2 spread — IV minus 12-month RV (`vrp_spread_12m`, v2.11), the
  30-day `vrp_spread` carried as a recent-quiet readout — ordering only, **no
  expected-edge claim**. Finder only: a pursued name runs the full FW-§1 path and
  the earnings gate is never pre-cleared.
- **Re-gate path (`regate_path`) — on `blocked` and
  `defensive_partial` entries only.** A projection, on a **flat price** (every
  future close = the latest close), of when the existing rules' inputs change,
  computed from the bars the scan already fetched: `sessions_to_flag_clear` (0 if
  the decline-speed flag is not up today), `refire_sessions` (later offsets at
  which the 20-session return is below the line as an older, higher close
  rolls into the reference slot — with `sessions_to_flag_clear` 0 these are
  first fires: the flag would go up on a flat price) and
  `sessions_to_durable_clear`;
  `sessions_to_regime_change` + `projected_price_regime` (first change of the
  trend label within 48 sessions, the span over which a known close other than
  the latest is still in the SMA50 window; `None` means no change INSIDE that
  horizon, not that the label never changes);
  `iv_rv_ratio`, `iv_high_ratio_line` and `vol_points_to_high` (vol points ATM
  IV sits below (+) or above (−) the level where `iv_regime` reads high, both of
  its conditions counted, 12-month RV held at today's figure); and `basis`.
  Missing or short bars, or a missing IV/RV, read `None` — never a guess.
  **Read-out convention:** say "on a flat price" out loud; never convert a
  session count to a calendar date without counting sessions; a `refire_sessions`
  entry means do not quote the first clear as the re-gate — quote
  `sessions_to_durable_clear`. Readout only: no gate, size or rank effect, and a
  flag that clears by aging is not a recovery (FW-7.13) — re-gate on merits.

### Per-account approval: the `account-approvals` fact (FW-7.10 amendment, 2026-08-11)

**Why it exists:** "writable" was always a HOUSEHOLD count. Three earlier
misses: a name read as fully writable when only part of that capacity was
executable in the account holding it; a delegated gate run returned
BLOCKED-ON-ASK because no options-approval ruling existed for one account; and
a covered call was proposed on shares held at a venue that does not allow
options. The store already stamps `broker` on every position record;
`_held_capacity` was discarding it.

The rulings live in ONE memory fact named `account-approvals` (Workflow 3 /
`usermemory.write_fact` — parser-gated at write time, F-B5). Body — pure
`key: value` lines, `#` comments and blanks skipped, parsed by
`screener.parse_account_approvals`:

```
# EXAMPLE ONLY — hypothetical rulings to show the format. Her actual
# rulings live in the memory fact and NOWHERE else (this doc is tracked
# and pushed); copy her words into the fact, never this example.
robinhood: yes
fidelity-hsa: unknown
```

- `broker-label: yes|no|unknown` — labels are validated against the store's
  account whitelist (`datastore._SNAPSHOT_BROKERS`, the F-B4 widening); an
  unknown label raises naming it. **Only her statements populate the fact** —
  never an inference. `unknown` is a legal ruling so "she has not said" is
  recordable, and it still reads as ask downstream.
- **Malformed line → ValueError naming the exact line**; a duplicated broker is
  a conflict to resolve, never a silent overwrite.
- When the fact parses, every overwrite candidate KEEPS `writable_contracts`
  (household — existing stamp readers depend on it) and GAINS
  `executable_contracts` plus `non_executable: [{broker, contracts, reason}]`;
  `breadth` gains `executable_contracts` / `non_executable_contracts` /
  `executable_names`. Capacity at a `no` venue carries her ruling as the
  reason; an `unknown` or unrecorded venue reads **"no approval ruling
  recorded — ask"** — NEVER a guessed yes; a round lot split across accounts
  is reported as not executable at any one venue. Non-executable capacity is
  always **reported, never hidden** (the held_no_context pattern).
- Missing or malformed fact → the lens output is **byte-identical to the
  household-only lens** (test-enforced, the B-020/G-026 convention); a
  top-level `account_approvals` note names the fact and the problem.

### Proposal duty (QF-023)

**The overwrite readout PROPOSES; it never stops at a posture word.** The CSP
and LEAP lenses emit candidates; this lens emits postures — and postures
summarize as "nothing to do," which is how a wanted write goes unproposed
until she prompts it. Third recurrence closed by this rule: a gateable
overwrite invisible in the readout (B-018's founding miss), an overwrite
reported third while CSP rejects led, and a share lot that sat unwritten
through two readouts WITH a dormant swap plan on file that re-arms on a future
release-high covered call write.

The duty: for every held name with **unwritten or newly-freed coverage
capacity** where EITHER posture is `standard` OR **any standing memory plan
references a future write** (release-high treatment, tranche arm, swap
re-arm, shield policy), the readout carries a one-line **proposed structure
in BOTH frames** — income EV and release/objective economics, brake-class
labeled per the rule on file — or a one-line named reason why no proposal
stands (event gate, cap full, negative VRP *with income-only intent on
file*). "Thin premium" alone never suppresses a proposal on a name whose
stated objective is release or shielding — premium-secondary objectives are
exactly what the income filter hides. Escalation, pre-named: if a
capacity+trigger name ships without a proposal line again, mechanize
capacity-change detection (day-over-day `writable_contracts` diff in the
lens) — that recurrence is the build evidence (G-031 pattern).

**Collar variant (QF-038 — closes G-038 as a proposal-duty line, NOT a lens):**
when the held name's posture is `shield_only` / `defensive_partial` / `blocked`, OR FW-5.5 has
raised a momentum-break prompt on it, the proposal line carries a **call-financed collar** as the
discuss-first alternative beside the plain shield write — the short call at the shield strike,
the put it finances named with its strike and the NET debit/credit stated (BSM ESTIMATE on this
plan, her platform quote is the number). Frame it from cost and her income-first preference, never
from "puts are expensive at high IV" (FW-5.5 house convention). Evidence caveat out loud every
time: index collars cut risk, not risk-adjusted return (RESEARCH §4s ST-7/ST-8 — CLL Sharpe 0.30
vs 0.47, the call recovers <40% of the put cost, regime-dependent) — a hedge overlay for a held
long she wants to keep through a drawdown, never direction-neutral income. `standard` posture
names get no collar line (nothing to hedge by her own rule); the L3 cap, the FW-1.2 event gate
and the roll budget bind on the short-call leg exactly as for a plain overwrite.

**Read `breadth` before the names, always.** On a broad risk-off day these fire
across most of the universe and carry no name-level information (measured
once: the 20d-SMA flag hit 23 of 27 names). **No expected-edge claim
attaches to any of it** — RESEARCH.md HLD-1 is directly negative on
moving-average rules, and no research claim supports any RSI level; 38 is her
owner parameter, never a backtested number.

The verification result that shapes its voice: **structure survived, magnitudes
died.** Cross-sectional IV−RV ordering has real single-name evidence (Goyal–Saretto
design — RV over the most recent twelve months, §4p VRP-T1; not an earnings
artifact) — but every profitability figure was adversarially killed, and fine
ordering inside a compressed ~25-name (research figure; the live universe runs ~46) universe is untested. So the
scan says "BBB screens richest of the 12 scanned" and never "BBB is a good trade."

## The held-long momentum sweep (FW-5.5, G-042)

**What it closes.** `marketdata.held_long_momentum` already existed, but
nothing in `run_scan` called it: the FW-5.5 sweep was hand-assembled every
morning, and one readout said "zero flags" while a held name sat
9.5% under its 20-day SMA with `prompt=True`. Same
duty-without-sweep family QF-027 closed for LEAP invalidation lines, closed the
same way: `screener.held_long_momentum_sweep(positions, contexts, today)` runs
inside `run_scan` right after the overwrite lens, on the SAME book and the SAME
contexts, and the result lands in `result["held_long_momentum"]` (persisted in
`last_scan.json`, covered by `lens_status`). No new constant, no new fetch —
`build_market_context` now carries `volume` on every `daily_closes` row (None
when the bar has none, never guessed).

**Roster rule — `checked` makes "zero flags" falsifiable.** Every symbol whose
B-018 capacity slot (`_held_capacity`) has shares > 0 OR long calls > 0 is a
held long delta and is listed in `checked`; short-only and zero-quantity
records never count. A held long with no context in this scan, or fewer than
21 closes, is an `unavailable` row WITH the reason — reported, never dropped
(the overwrite lens's `held_no_context` posture). Per-name isolation: one
malformed name becomes its own `unavailable` row, never the block's death;
the block itself degrades to `{"available": False, "reason": ...}` like every
other lens. A readout that says "no momentum flags" names the roster it checked
and the names it could not check — a bare "zero flags" is not a result.

**Fields.** `entries` (one per evaluated held long, lead line first): `symbol`,
`prompt`, `severity` (`basic` | `elevated`; `None` when quiet), `below_20d_sma`,
`distribution_day` (None when the volume half did not run), `days_live`
(consecutive sessions ending today on which the same function prompts,
walking the whole series the scan fetched — no cap constant; 0 when quiet),
`prompt_since` (the date of the first session in that run), `covered_contracts`,
`writable_contracts`, `uncovered` (`covered_contracts == 0`),
`uncovered_with_prompt` (uncovered AND prompt), `volume_leg` (`ok`, or
`unavailable: <reason>` — volumes are handed over only when EVERY row carries
one and there are ≥ 51 rows; otherwise the volume half reports `None`, the way
SKILL.md always said to say so), `note` (the function's own house-heuristic
label). Lists: `prompted`, `uncovered_with_prompt`, `checked`,
`unavailable` (`[{symbol, reason}]`). `note`: one string labeling the block.

**Evidence label — house heuristic, readout only.** Both thresholds are RESEARCH
§4h house heuristics with no calibrated backing (HLD-1; down-breaks show no
≥10% follow-through 26–49% of the time, HLD-2; volume weights severity, never
gates, HLD-3). Cheap false positives are the design. The block is a conversation
trigger per FW-5.5 and NEVER a gate, size, or rank input — the overwrite lens,
the CSP lens and `ranked` are byte-identical with and without it.

**Uncovered-with-prompt line (readout only, house convention):** a held long delta whose FW-5.5 prompt is
live AND that carries no written short call is stated at the head of the
overwrite-lens readout as `<name>: uncovered, FW-5.5 prompt live since <date>
(<leg>, severity <basic|elevated>)` — including on the day a short call closes
against it on her resting GTC (that fill is correct by her profit-take rule; the
line reports the new state, it does not second-guess the exit). The QF-038
collar / shield-write proposal follows on the same line, gated as usual (rent
floor, FW-1.2 event gate, pacing, her fade-branch rulings all bind; a gated
no-write is a valid answer). "Distribution day" is used only when
`distribution_day` is True by the 50-day test — a below-SMA20 fire alone is
not a distribution day. `<leg>` names which half fired
(`below SMA20`, `distribution day`, or both); `<date>` is `prompt_since`.

## Procedure

1. **Universe** — memory fact `watch-universe` (`usermemory.get_fact` +
   `screener.parse_universe`). Missing → ask the user which names to watch (their
   stored positions / past-scan tickers are a natural seed) and write the fact
   (Workflow 3). The universe is user data: never hardcoded, never guessed.
2. **Scan** — `screener.run_scan(symbols, store_dir="store", memory_dir="memory")`.
   Per name it builds the live market context (one bad feed excludes that name,
   never kills the scan), hard-filters, ranks survivors by `atm_iv − realized_vol_12m`
   (`vrp_spread_12m`, FW-7.2 v2.11; the 30-day `vrp_spread` is reported beside it as a
   recent-quiet readout) descending, and stamps `store/scan/last_scan.json` (gitignored with the rest of
   `store/`). **Report all three labeled lenses** (sell-side income / buy-side LEAP
   entry / acquisition CSP) — earlier scans were read only as
   sell-side, and CSP tables were hand-assembled because the third
   lens didn't exist.
   - Hard filters (FW-7.3): `chain_liquid` must be `True` (unknown fails too);
     `price_regime == downtrend` excluded (FW-2.1 default no-write — the slow-decline
     exception stays reachable via a full advise); missing IV/RV excluded with the
     reason stated, and since v2.11 a missing `realized_vol_12m` likewise ("cannot
     order on the literature's 12-month basis (ordering only)") — never a silent fallback to the 30-day figure.
     **Report exclusions with their reasons** — a name dropped for
     missing data is an ask, not a silent drop.
3. **Enrich the top 3–5 only** — IVP per Workflow 2's G-011 scrape, one ticker at a
   time. **Never bulk-scrape the universe** (SKILL.md rule). Surface directional-
   richness warnings qualitatively (FW-7.4): steep put skew, puts bid over calls, or
   a sharp put-IV run-up are documented markers of informed negative-news flow —
   red flags, never attractiveness. No veto thresholds exist yet (open research
   debt, `RESEARCH.md` §6) — describe, don't score.
4. **Flags** — every entry starts from `event window: UNCONFIRMED`, and since
   **B-020 (FW-7.11)** the `earnings-calendar` fact replaces it with a **dated,
   provenance-carrying window** wherever the calendar knows the name (see the
   dedicated section below). Only a CONFIRMED date ever clears the 15-day window;
   pursuit still re-confirms per name. A scan taken
   right after an earnings print is suspect — the feed returns stale closes and
   glitched ATM IV post-event (observed in live use); re-scan later rather than trust it.
5. **Handoff** — a picked candidate gets the full Workflow 2 path: completeness →
   gates → regime → sizing → scorecard. Rank earns nothing downstream.
6. **Better-trade interjection (advisory)** — with a fresh scan in hand, if another
   name ranks materially higher for the same objective than the one under
   discussion, say so in one line *after* delivering the current name's verdict,
   and offer to gate it. Compare on the scorecard's EV basis (CSPs via
   `optmath.csp_ev`), not on rank alone. Never replace a verdict; a reject stays
   a reject.

## The LEAP lens (FW-7.7)

The same scan, read through the opposite vol lens: survivors of the hard screens
whose `iv_regime` is **low** are returned under `leap_lens` — thin premium for
selling, but potential **core-LEAP entry candidates** (RESEARCH.md §4j; the dual
screen that nearly missed a long-dated LEAP entry). Since FRAMEWORK v2.10, `iv_regime
low` reads against the stock's **12-month** realized vol, not the 30-day figure
(RESEARCH §4p) — so lens membership no longer flips when a few extreme days age
out of a short window. The lens only *finds* names: any
pursued one runs `RISK-LEVELS.md`'s core-LEAP checklist (value screen, support,
written invalidation, staged-entry choice) with the IVP soft preference <~40–45
— author-synthesized convention, not evidence; say so. No re-ranking, no
expected-edge claim, and being net long options pays a negative volatility
premium (LEAP-3) — surface that too.

### B-005 extrinsic estimate on lens survivors (added 2026-07-17)

`run_scan` automatically attaches a `b005_extrinsic` sub-dict to each
`leap_lens` entry (mirrored onto its `ranked` twin — they are the same dict),
replacing the per-session hand-assembled extrinsic sweeps. Lazy by
construction: chains are fetched for lens **survivors only**, never for
ranked-only or excluded names, and not at all when the estimate cannot be
computed.

- **What's computed** (`screener.leap_extrinsic` over
  `marketdata.leap_chain`'s real chain): among calls whose Polygon-reported
  delta sits in the 0.75–0.85 band (`_LEAP_DELTA_BAND`), each is priced with
  `optmath.price` at the contract's **own** implied vol, and its raw extrinsic
  is decomposed into the **rate carry** `K(1−e^(−rT))` (implicit financing
  cost of deferring the strike, offset in practice by interest earned on the
  unspent capital) and the **vol premium**: `vol_extrinsic = est − (S−K) −
  carry = est − S + K·e^(−rT)`. The **best** contract (lowest **vol-only**
  extrinsic share of premium — the gated quantity, never the raw share) is
  reported with strike, expiry, delta, estimated price, BOTH decompositions
  (raw `extrinsic_usd/pct` for transparency; `carry_usd/pct`,
  `vol_extrinsic_usd/pct`), pass/fail vs the ≤12% vol-only owner parameter
  (`_LEAP_VOL_EXTRINSIC_MAX_PCT`; boundary — exactly 12.0% passes), open
  interest, and last-trade age (or "never traded"), plus `in_band_count` and a
  `skipped_no_greeks` count — contracts missing greeks/IV are skipped and
  counted, never guessed. The 12% value's source of truth is
  `RISK-LEVELS.md` (owner parameter — supersedes an earlier
  raw ≤15%, a zero-rate-era convention that passed zero candidates at 2026
  rates); change path = her word + doc sync. **Conditional 0.90Δ search
  extension** (the bound was raised from an earlier 0.87, RESEARCH §4o;
  `_LEAP_DELTA_EXTENSION=0.90`): only when NO 0.75–0.85Δ strike passes the
  gate (the 12 is an internal calibration kept for want of a verified
  alternative — §4o) are PASSING strikes in 0.85–0.90Δ consulted — `best` then ships
  labeled `extended_band: true` with the failing in-band best preserved
  under `in_band_best` and an `extension_note` carrying the §4o leverage
  caveat (deeper delta trades leverage for lower extrinsic; vs staged shares
  is §4o open question 2). An in-band pass never consults the extension;
  nothing passing anywhere leaves the output unchanged.
- **Estimate basis** (the `basis` label on every enrichment): BSM at the
  contract's own IV — this Polygon plan has **no live option quotes**; the
  decomposition and the vol-only gate are stated, with the carry-offset
  caveat (freed capital must earn near `r` for the offset to be full — e.g.
  cash earning ~3.35% vs r≈4.26% is an ~80% offset); `r` as supplied at scan time
  (`leap_r`, a market observable with **no authored default** — since B-007
  `r` also sets the carry term the gate subtracts, so a guessed `r`
  mis-splits carry vs vol, the exact quantity being gated; standard source
  since QF-003: `marketdata.risk_free_rate()`, the latest 2y Treasury yield
  via Polygon `fed/v1/treasury-yields`, walked back past unpopulated rows,
  raising — never defaulting — when none is populated); q=0 conservative
  (overstates est_price while carry is unaffected → overstates the vol share
  → biases toward FAIL, never a false pass). **Finding only** — QF-001
  fundamentals-first gates entry; the B-005 gate itself fires at decision
  time on live platform quotes; no expected-edge claim.
- **Unavailable / degraded states**: `leap_r` missing → every enrichment is
  `{"available": false, "reason": ...}` naming the missing input (and no
  chain is fetched); a failed chain fetch degrades **that one entry** with
  the reason, never kills the scan, never drops the name from the lens
  (same per-name isolation as the context fetch); missing spot blocks with
  the reason stated.
- **Clipping**: `marketdata.leap_chain` requests contiguous expiry windows
  spanning today+18mo … today+36mo with strikes ≤ spot (the band is 0.75+Δ,
  so qualifying strikes are below spot). Any window returning exactly the
  250-contract page limit sets `clipped: true` and a `clip_note` on the
  enrichment — surfaced, never silent (live check: one name's
  unfiltered windows clipped; the strike filter is the fix).
- **Entry is still gated elsewhere**: a pursued name runs the full core-LEAP
  checklist above — the estimate finds the contract to look at, it clears
  nothing.

## The acquisition CSP lens (FW-7.8)

The same scan, read with buy-side intent: **which own-worthy names could pay you
to buy them?** `run_scan` returns it under `csp_lens`, computed from the hard-screen
survivors (no new research claim — a composition of FW-7.2 ordering with the user's
recorded parameters; built after CSP tables were hand-assembled on
three separate days).

Per own-worthy survivor, in the scan's FW-7.2 order (IV minus 12-month RV since
v2.11; both spread columns on every entry; ordering only):

- **Cap fit** — ATM collateral (`spot × 100`) vs the per-name CSP cap. A miss is
  **shown** with `cap_blocked: true` and the arithmetic in `cap_note` (e.g.
  "collateral $30,000 (spot $300.00 × 100) > cap $25,000") — never silently
  hidden; an earlier hand sweep buried capped names exactly by hiding them. A
  missing spot also blocks, with the reason stated (never guessed).
- **IV ceiling** — a name whose ATM IV exceeds the acquisition IV ceiling is
  **shown** tagged `spreads_only: true` (defined-risk structures only at that
  vol, via a full advise), never dropped.
- **Expected move** — every entry states the 30-day expected move
  (`atm_iv × √(30/365)`, as `expected_move_30d_pct`/`_usd`) so the gap a CSP
  underwrites is explicit.
- **Event flag** — `event window: UNCONFIRMED` rides along; the lens never
  pre-clears FW-1.2.

The lens **finds** candidates only. A pursued name runs the full Workflow 2 gate
path; for CSPs the operative willingness test is FW-1.6 assignment-acceptable
(CL-14). No expected-edge claim attaches to anything here.

### Parameters: the `csp-lens-params` memory fact

All three parameters are the user's recorded decisions — never hardcoded, never
guessed. They live in ONE memory fact named `csp-lens-params` (written via
Workflow 3 / `usermemory.write_fact`; the values trace to her existing facts:
own-worthy list, indexed CSP cap, acquisition IV ceiling). Body format — simple
`key: value` lines, parsed by `screener.parse_csp_lens_params` (the tickers
and cap below are placeholders):

```
own_worthy: XYZ, ABC, DEF
cap_usd: 25000
iv_ceiling_pct: 120
```

- `own_worthy` — the wheelable own-worthy tickers (commas and/or whitespace).
  Membership is the lens's whole point: non-listed names simply don't appear.
  (Price-conditional judgments — e.g. a name judged "not wheelable" at its
  current price — stay human calls in the advise workflow; that name is simply
  absent from the list.)
- `cap_usd` — per-name CSP collateral cap in dollars (`$`/`,` tolerated).
- `iv_ceiling_pct` — acquisition IV ceiling in vol points (120 = 120% ATM IV).

**Unavailable when missing or malformed.** No fact, a prose body (the
`parse_universe` failure mode), a missing/unknown key, or a non-numeric value →
`csp_lens` comes back `{"available": false, "reason": ...}` with the reason naming
`csp-lens-params` and exactly what is wrong. The lens never shows a partial or
guessed view — fix the fact, re-scan.

## The spread lens (FW-7.16, B-034 — closes the G-027 recurrence)

The same scan, read for the **Level-3 defined-risk sleeve**: an iron condor and its
two vertical credit-spread halves, as STRUCTURE + strikes + DTE, under
`result["spread_lens"]`. Built 2026-09-07 on RESEARCH §4s (deep tier, 19 confirmed /
6 killed): the only multi-leg income family with large-sample backing is the
**index-ETF iron condor on Cboe CNDR's constants** — everything else surveyed is a
half-structure (vertical), a hedge overlay (collar → G-038), refuted short premium
wearing a floor (straddle/strangle wraps), or evidence-free (calendars → G-037).
82 of 806 usage events mention a spread (BACKLOG G-027 recurrence note), and every one of the earlier 52/356 set had been hand-assembled off the
read-out, and the L3 sleeve sat empty for weeks.

**Membership — two sources, each entry tagged `basis`:**

- `index_etf` — every ticker in the fact's `index_etfs` (SPY/QQQ/IWM-class; the parser checks ticker FORMAT only — it cannot verify that a listed ticker is an index ETF, so the index-evidence label follows her list). An ETF
  not in the scan universe is fetched lazily **for the lens only** (listed under
  `extra_fetched`); it never enters `ranked` or any other block — test-enforced
  byte-identity, the news-lens precedent. It runs the FW-7.3 hard screens; an
  excluded ETF is **shown** with the reason, never dropped. `event_status` reads
  `n/a (ETF — no earnings; index-level macro events not checked)`.
- `single_name_extrapolation` — every `csp_lens` entry already marked `spreads_only`
  or `cap_blocked` (the two places FW-7.8 says "spreads only"), with `csp_markers`
  and a `basis_note`: every surviving §4s figure is SPX/QQQ-level, so single-name use
  is extrapolation. Own-worthy names that fit under the ceiling are **absent** —
  the CSP itself is their answer; that filter is the lens. A `csp_lens` outage
  degrades this half only (`single_name.available: false`, reason carried); the
  ETF half still runs.

**Structure — the CNDR constants and nothing else (§4s ST-1, 3-0 high):**

- `expiry` / `dte` — the listed expiry whose calendar DTE is closest to **30** (ties
  → the nearer; `expiries_seen` lists what was considered). No DTE window is invented.
- `condor.put_short` / `call_short` — the listed put / call whose |delta| is closest
  to **0.20**; `put_long` / `call_long` — closest to **0.05**. Each leg reports its
  ACTUAL `delta`, `iv`, `oi`, `strike`, and `last_trade_ref` (raw last trade when
  present — a stale-able reference, not a quote). A contract with no delta, zero OI
  or no IV is ineligible (counted under `skipped`, never guessed). **Picked by delta
  once** — a side whose wing pick is not beyond its short reads `available: false`
  with the reason; nothing is shifted or widened to make a structure appear (the
  G-036 gate-integrity rule). The condor is unavailable when either side is; the
  other vertical still ships.
- `verticals.put_credit_spread` / `call_credit_spread` — each half, tagged
  `directional: true` with the note that §4s has no direct evidence for a lone
  vertical.
- `credit_est` — **an ESTIMATE, never a quote**: BSM (`optmath.price`) at each
  contract's OWN IV, T = DTE/365 (calendar day-count — quoted IVs reconcile on
  /365, `optmath-daycount-convention`), q = 0, short minus long; every structure
  carries `estimate_basis: "bsm_at_contract_iv — NOT a quote; this plan has no
  bid/ask (§4s ST-4/ST-11); final check at her platform quote"`.
- `max_loss_usd` = wider wing × 100 − condor credit × 100 (per vertical: width × 100
  − credit × 100); `cap_blocked` = max loss > the entry's `cap_applied_usd`, **always
  shown with the arithmetic in `cap_note`** (the csp_lens convention) and never
  re-searched.
- `prob_itm_short_put` / `prob_itm_short_call` — `optmath.prob_itm`, N(∓d2), never
  |delta| (§4e).
- `management.backed` — hold to expiration, no adjustment (CNDR, ST-1);
  `management.house_convention` — RISK-LEVELS' 50–60%-of-credit exit / cut when the
  short strike is touched, owner rule, NOT evidence-backed (ST-10).
- Rate: `leap_r` is reused. With no rate every rate-dependent figure
  (`credit_est`, `max_loss_usd`, `cap_blocked`, `prob_itm_*`) reads `None` under
  `credit_note` — no authored default (B-005 convention); strikes, deltas and widths
  are still emitted because the structure never depends on r.
- `clipped` / `clip_note` — `marketdata.spread_chain` fetches the chosen expiry's
  OTM puts and calls sorted by strike from spot outward, so a 250-row page holds
  the strikes nearest spot; a full page is flagged, never silent.

**Read-out duty:** report `spread_lens` **with the other lenses, labelled**
("defined-risk / L3 view"). Say the basis out loud — "index-ETF (the evidence's home)"
or "single-name, extrapolation" — say the credit is an **estimate** (the number she
can fill is her platform quote), and read `cap_blocked` entries as shown, not
skipped. The lens FINDS candidates only: the Level-3 caps (per trade,
new risk per week, open count — RISK-LEVELS) cut in the advise path, and every pursued
structure runs the full Workflow 2 gates (event window, liquidity at the actual
strikes, book-level cluster fit). Advice only — never an order.

**Vocabulary (QF-037):** a **defined-risk short strangle IS this condor** — short OTM put + short OTM call with a bought wing on each side is the same structure, and the lens already emits it at the only shorts with evidence (CNDR 0.20Δ / 0.05Δ wings, ~30 DTE). When she says "short strangle", read out the condor entry; a naked strangle has no rung below Level 5 on her ladder and no approval tier on record (G-041), so it is never proposed.

### Cap-fitted variant (v2.13, 2026-09-07 — her sizing, not evidence)

Live runs the day the lens shipped showed every CNDR-delta structure on SPY/QQQ/IWM
`cap_blocked` at her recorded cap (`cap_applied_usd`: the Level-3 per-trade cap for single names, the separate index-ETF cap) (0.05Δ wings 11–58 points from the
short). Each entry therefore also carries **`cap_fitted`**, beside the untouched
`condor` / `verticals` blocks and in the same shape (`put_credit_spread`,
`call_credit_spread`, `condor`, `management`):

- **Short held, width sized.** Per side the CNDR 0.20Δ short is EXACTLY the
  `condor` pick; the long is the WIDEST listed, eligible contract between that
  short and the CNDR 0.05Δ wing whose estimated max loss (width × 100 − credit
  est × 100, the same BSM path) is ≤ the entry's `cap_applied_usd`, inclusive. Nothing
  wider than the CNDR wing is considered; nothing is shifted. This sizes to HER
  recorded per-basis cap — `cap_applied_usd`: the Level-3 per-trade cap for single names, the separate index-ETF cap (the `csp_lens` `cap_usd` precedent) — it is not a
  widen-until-it-passes gate search, because the short, the DTE and the
  evidence-backed structure never move (G-036 still holds on the CNDR blocks).
- **Unavailable honestly.** If even the adjacent strike exceeds the cap the side
  reads `available: false` naming that strike, its width and its max loss against
  the cap; the cap-fitted `condor` exists only when both sides fit (its max loss,
  `cap_blocked` and `cap_note` are shown, not assumed); with no rate the whole
  block is unavailable under the B-005 note — no credit estimate, so no fit.
- **Labelled on every structure:** `basis: cap_fitted_sizing` + `basis_note`
  (owner rule, NOT evidence — §4s has no cap-fitted or narrow-wing result; a
  narrower wing collects less credit and leaves everything beyond the long
  uncovered by construction, ST-5). Readouts: `wing_delta_actual` (the fitted
  long's real delta — necessarily nearer the short than the 0.05Δ wing, so |delta| > 0.05), `width`, `credit_est`,
  `max_loss_usd`, `cap_note` (arithmetic + how many rungs were considered),
  `prob_itm_short` (unchanged — same short), `credit_to_width_pct` (credit ÷
  width × 100 — for the condor the divisor is the wider wing's width — a plain readout, **no threshold**). `estimate_basis` and both
  `management` lines apply as they do to the CNDR pick.

**Read-out duty for the variant:** report the CNDR pick AND the cap-fitted pick,
and say out loud which is which — "the CNDR structure is the evidence (§4s ST-1)
and reads cap_blocked at $X; the cap-fitted one is your recorded per-basis cap (`cap_applied_usd`) of it —
same short, wing pulled in to K for a max loss of $Y — and carries no research
claim of its own". Never present the cap-fitted structure alone, and never call
its narrower wing "the CNDR condor".

### Jade Lizard read-out (composition, NOT a lens — G-039 convention, QF-035)

A jade lizard is a cash-secured put plus a same-expiry bear call vertical. The
system has no lizard lane and no lizard evidence (RESEARCH §4s covers the
vertical only; the put leg's edge is FW-7.8's). When she asks for one, read it
out as a COMPOSITION of two structures the system already gates:

- **Pair** the `csp_lens` entry (or the short put she already holds) with the
  `spread_lens` call vertical on the SAME expiry — the call side sized to the
  single-name `max_loss_usd_single_name` cap, wing pulled in per the cap-fitted
  variant, never re-searched (G-036).
- **State both credits as ESTIMATES** (BSM at contract IV — this plan has no
  bid/ask), the call-spread **width**, and the arithmetic of `put credit + call
  credit` against that width. If the estimated total is under the width, say
  so; if it is over, say it is an estimate that her platform quote must confirm.
- **Gate each leg on its own:** the put through FW-1.2 / FW-1.5 / FW-1.6 and the
  CSP collateral caps; the vertical through the L3 per-trade, weekly and
  open-count caps (RISK-LEVELS) and the FW-1.5 posture for a new short call on
  the name (an uptrend reads shield-only). Caps STACK, never merge.
- **Never call it riskless.** "A rally cannot lose" is a construction choice
  paid for with (width − call credit) of put-leg upside; the defined-risk floor
  does not remove the tail (§4s ST-5).

Zero code: nothing in `run_scan` changes; the composition is an advise-time
read-out. Promotion to a lens stays PARKED (G-039) pending one recorded miss and
non-practitioner evidence that put-write plus a short-call side beats put-write
alone net of costs.

### Parameters: the `spread-lens-params` memory fact

Two required parameters and one optional, all the user's recorded decisions — never hardcoded, never guessed.
They live in ONE memory fact named `spread-lens-params` (written via Workflow 3 /
`usermemory.write_fact`, whose F-B5 gate parses the body at write time). Body
format — simple `key: value` lines, `#` comments and blanks skipped, parsed by
`screener.parse_spread_lens_params`:

```
# EXAMPLE ONLY — illustrative caps; yours come from your L3 sizing rule (RISK-LEVELS)
index_etfs: SPY, QQQ, IWM
max_loss_usd: 500
max_loss_usd_single_name: 300
```

- `index_etfs` — the index ETFs to build the condor view on (commas and/or
  whitespace; validated as tickers, prose is rejected). Membership is the lens's
  index half.
- `max_loss_usd` — her per-trade cap in dollars for the index-ETF members (`$`/`,` tolerated).
- `max_loss_usd_single_name` — OPTIONAL (QF-032 — a raised index-ETF cap is index-ETF-scoped): the cap applied to `single_name_extrapolation` members (her RISK-LEVELS Level-3 per-trade line). Absent → single names fall back to `max_loss_usd` and each such entry says so in `cap_basis`; every entry that reaches a chain fetch carries `cap_basis` / `cap_applied_usd` —
  the only sizing numbers the lens reads.

The CNDR deltas and DTE are research constants (RESEARCH §4s ST-1, §5a), not fact
parameters — a `short_delta:` line is an unknown key and the lens reports itself
unavailable naming it.

**Unavailable when missing or malformed.** No fact, a missing/unknown key, a prose
`index_etfs`, or a non-numeric / non-positive `max_loss_usd` or `max_loss_usd_single_name` → `spread_lens` comes
back `{"available": false, "reason": ...}` naming `spread-lens-params` and exactly
what is wrong, and **no chain is fetched**. `lens_status` lists it like every other
lens (F-B6): a scan with it down is "N/M lenses up", never "clean".

## Dated event windows: the `earnings-calendar` fact (FW-7.11, B-020)

**Why it exists:** the blanket `UNCONFIRMED` flag was correct but undated, so
event-blocked names kept reaching the read-out as candidates. In one scan
three names screened rich with confirmed prints days away — in every case the
rich scan IV WAS the earnings build (SCR-9) — and four days later another name
was presented as the top CSP candidate on VRP alone with its print, two days
out, flagged merely "unconfirmed": the identical miss.

### Fact format and parser contract

The calendar lives in ONE memory fact named `earnings-calendar` (written via
Workflow 3 / `usermemory.write_fact`). Body — pure `key: value` lines, `#`
comments and blanks skipped (the `parse_technical_lens_params` conventions),
parsed by `screener.parse_earnings_calendar`:

```
# EXAMPLE ONLY — placeholder tickers and dates
XYZ: 2027-02-24, confirmed, the user 2027-02-01
ABC: 2027-02-04, confirmed
DEF: 2027-03-04, estimated, MC scrape 2027-01-27
```

- `TICKER: YYYY-MM-DD, confirmed|estimated[, <free-text source>]` — the source
  segment is optional and is where provenance ("the user <date>", "MC scrape") goes.
- **Malformed line → ValueError naming the ticker/line** (the proven
  raise-naming-what-is-wrong contract): non-ISO date, unknown status word, a
  prose line, or a **duplicated ticker** — two dates for one name is a conflict
  to resolve, never a case of the later line silently winning (two
  conflicting dates once sat on file for one name).
- Missing or malformed fact → the scan **still runs**; a top-level
  `earnings_calendar` note names the fact and the problem (the csp_lens
  unavailable convention) and every entry keeps the blanket UNCONFIRMED flag.

### What run_scan stamps

Every entry in `ranked` (and therefore `leap_lens` — same dicts), in
`csp_lens.entries`, and in `overwrite_lens.candidates` gets `event_date`,
`event_status`, `days_to_event` (from the scan's `today`; negative = already
printed) and `event_within_15d`. Flag vocabulary — the blanket flag is
REPLACED only where the calendar has the name:

| Calendar says | `event_within_15d` | Flag |
|---|---|---|
| confirmed, 0–15d out | `True` | `EVENT-BLOCKED: earnings <date> (confirmed, <n>d) — FW-1.2` |
| confirmed, >15d out | `False` | `event <date> (confirmed) outside the 15d window` |
| confirmed, printed ≤60d ago | `False` | `printed <date> (<n>d ago) — post-print re-gate candidate` |
| confirmed, printed >60d ago | `None` | `printed <date> (<n>d ago, over 60d) — next print UNCONFIRMED; this line no longer clears FW-1.2, confirm the next earnings date before entry` |
| estimated, any timing | `None` | `event ~<date> (ESTIMATED — never clears FW-1.2; confirm before entry)` |
| name absent | `None` (all fields `None`) | existing `event window: UNCONFIRMED` stays |

**Only a CONFIRMED date may ever set `event_within_15d=False`** — an estimate
is not a clearance (SKILL.md Workflow 2 doctrine), and neither is a confirmed
print older than `screener._STALE_PRINT_DAYS = 60` days (owner
decision): the next print is about a quarter behind it and may already be
inside the window, so a stale line reads `None`. The 15-day window is
`filter._EVENT_WINDOW_DAYS`, the FW-1.2 constant — imported, never re-declared
— and the FW-1.2 gate math in `filter.py` is untouched: this wiring carries
the gate's inputs onto the read-out, it decides nothing.

### Refresh procedure (agent procedure, not code)

- **Once per scan day** (or on her weekly re-confirm rule), **ONE Market
  Chameleon earnings-calendar page read** via the browser refreshes the fact.
  A single page-load covering the week is not per-ticker fan-out — it is the
  explicitly authorized exception to the Workflow 6/G-011 bulk-scrape
  prohibition; the per-ticker IVP prohibition stands untouched.
- A scraped date lands as **`estimated` unless the source explicitly marks it
  confirmed** (her word, or the source's own confirmed marker, upgrades it).
- **Provenance rides with `confirmed` (QF-055, 2026-10-21).** A date relayed
  from a broker surface (her read off a broker's screen) may be stamped
  `confirmed` for the scan, but its source segment says so (`relay`), and a
  relay-sourced confirmation is NOT a clearance for a write: before any short
  option is written on the name, and at every readout while a leg is open, the
  agent runs ONE issuer check (the company's IR / press-release notice or an
  8-K) and the fact carries `issuer` in the source once it matches. A mismatch
  re-stamps the date, surfaces the conflict, and re-runs FW-1.2 on the legs.
  Once a line carries `issuer`, the re-check drops to the weekly re-confirm
  cadence (the readout cost stays bounded). Lines dated before 2026-10-21
  with a "the user <date>" source are relay-sourced unless the source names
  IR / PR / 8-K. Origin: one name's date was stamped "confirmed" from a broker relay;
  the company's notice then set a date weeks earlier, after both legs were
  written, and no readout re-checked the issuer before the
  print — the readout clause is the one the anecdote evidences.
- A fetched date that **CONFLICTS with a stored one is SURFACED as a
  conflict, never silently overwritten** — the same two-dates-on-file lesson; the
  parser's duplicate-ticker rejection enforces the same posture inside the
  fact body.
- **No browser → the fact ages visibly**: its `updated` stamp is carried into
  the scan's `earnings_calendar` note, and the scan still runs on the stored
  calendar.

## Jump-adjusted RV readout (FW-7.12, G-028)

**Why it exists:** `realized_vol`'s trailing 30-session window keeps an
earnings jump in the reading for ~30 sessions after the print, so the scan's
30-day `vrp_spread` column is polluted exactly when a post-print name becomes
writable again (since v2.11 that column is a readout, not the ordering input —
the 12-month `vrp_spread_12m` orders, and one print day is a far smaller share
of that window). Measured on the scan's own code path (live bars + live
25–50d ATM IV): **4.7–18.9 vol points** of distortion vs the 3-pt materiality
floor — three large-cap names read −9.5 → −2.7, −5.6 → −0.9 and −16.9 → **+2.0**, a sign
flip. It is the other half of the B-018 window problem: FW-7.10's caveat is
the print sitting *inside* the sold IV window; this is the print sitting
*behind* the trailing RV window.

**What run_scan attaches:** on `ranked` (and therefore `leap_lens` — same
dicts) and `overwrite_lens.candidates` entries whose FW-7.11 stamp is a
**CONFIRMED** print falling inside the trailing RV window:

- `rv_ex_print` — `marketdata.realized_vol_ex_event` over the same dated bars
  the context already fetched (zero extra API calls);
- `vrp_spread_ex_print` — `atm_iv − rv_ex_print`;
- `excluded_print_date` — which print was dropped;
- a labeled flag showing **both** numbers: jump-adjusted vs raw, marked
  `readout only, FW-7.12`.

**Readout only, on the 30-day column.** The adjustment never touches the
ordering, which FW-7.2 sets on the RAW 12-month spread (`vrp_spread_12m`,
v2.11); the flag says so. No gate, threshold, or `filter.py` logic changes. An `estimated` date NEVER triggers
the adjustment; no confirmed print inside the window → no adjusted number at
all, never a guess. Blind max-|move| exclusion was explicitly rejected in the
G-028 deliberation: the jump is variance the market truly realized, and
exclusion is only defensible when the dropped day is a KNOWN scheduled print
— dropping every big move would lower RV on unscheduled informed-flow days
too, exactly what FW-7.4 calls a red flag, never attractiveness.

**House convention — the session-timing pair drop.** The calendar records
print *dates* but not reliably BMO/AMC, so the returns landing on **both** the
print date D and the following session D+1 are dropped (a BMO print's reaction
return lands on D, an AMC print's on D+1; the rule spans weekends — a Friday
AMC print's Monday reaction is caught). Dropping the pair is the only variant
that never misses the jump regardless of session timing, at the cost of one
clean day out of ~30. A **mechanical fail-safe, not a tuned constant** (B-015
labeling discipline). Drop, never replace. The formula-level alternatives —
single-day drop conditioned on known session timing; replacing the dropped
day instead of dropping it — were **flagged, not researched** (BACKLOG G-028
line: "one formula-level call flagged not guessed"); the pair drop was
pre-agreed at build approval as the fail-safe variant, and revisiting it is a
research question, not a code tweak.

## The recovery watch (FW-7.13, G-030)

**Why it exists:** the CSP blackout and the LEAP blackout are mechanically
simultaneous — one fast decline spikes trailing RV (kills sell-side VRP),
trips the FW-1.5 crash gate (kills new-capital structures), breaks support
(kills the core-LEAP checklist) and spikes IV past her buy ladder (memory fact
`crash-blackout-reconciliation`; measured once:
6 of 13 leap-lens names crash-flagged, both B-005 passes non-crashed, crash
breadth 18/41; one value-PASS name and one marginal name both crash-blocked).
Fundamentals-passed names waiting out those blockers were hand-carried in
prose facts — the exact hand-assembly failure mode B-018 closed for
overwrites. `run_scan` now returns a `recovery_watch` block: the
`recovery-watch` fact joined daily to signals the scan **already computes**.

| Block | Intent label | Question it answers |
|---|---|---|
| `recovery_watch` | **re-gate prompts** | which fundamentals-passed names' price/vol blockers have moved, and which way |

**The three hard conditions** (from the repo's own killed claims; all
test-enforced):

1. **A registry of PASSES only.** `verdict` is `pass` or `marginal` — a FAIL
   or INCOMPLETE name may not be listed; the parser rejects any other verdict
   word naming the ticker (RESEARCH §4l: an unscored gate is not a passing
   gate).
2. **A fired trigger yields a RE-GATE ON MERITS, never an entry.** The crash
   flag clearing reads "RE-GATE ON MERITS at today's prices (aging can clear
   the flag at a FLAT price; clearance is not recovery). Full §1 gate path
   applies." — a banned-words test keeps entry language (buy now / enter /
   green light / go) out of every output string.
3. **Triggers are mechanical only.** Crash-flag aging (the workhorse), ATM IV
   vs her `iv_ceiling_pct` ladder header, and the 50/200 golden cross as
   **corroboration only** (G-024 measured crosses firing ~2x/yr universe-wide;
   HLD-1 records no out-of-sample predictivity). Chart patterns are excluded
   per G-025's kill.

### Fact format and parser contract

The roster lives in ONE memory fact named `recovery-watch` (Workflow 3 /
`usermemory.write_fact`), parsed by `screener.parse_recovery_watch`. `#`
comments and blanks skipped; an OPTIONAL header carries her ladder ceiling:

```
# EXAMPLE ONLY — placeholder tickers and dates
iv_ceiling_pct: 80
XYZ: verdict=pass, pass_date=2027-01-28, refresh_by=2027-02-12, source=xyz-fundamentals-2027-01, state=active, plan=trigger-eval-2027-02-02
ABC: verdict=marginal, pass_date=2027-01-25, refresh_by=2027-03-01, source=abc-fundamentals-2027-01, state=active
DEF: verdict=pass, pass_date=2027-01-20, refresh_by=2027-04-01, source=def-fundamentals-2027-01, state=dormant
```

- `iv_ceiling_pct` — HER never-buy-options-above-IV-80 ladder number. Absent
  header → the IV trigger reports **unavailable**, never a default.
- `source` — the fact/report slug holding the verdict; `plan` (optional) — the
  pre-written trigger/entry-plan fact ([[persist-standing-plans]] discipline).
- `state` — `active` (blockers being watched) or `dormant` (verdict on file,
  no live blocker story; silent until the crash flag APPEARS).
- **Malformed → ValueError naming the ticker/line** (the proven parse_*
  contract): prose line, bad date, unknown key/state, a rejected verdict word,
  or a **duplicated ticker/header** (conflict, never later-line-wins).
- Missing fact → the block reports unavailable naming `recovery-watch` — **the
  build ships with no roster; the roster is HER call**, written by the main
  session from her stated picks. Malformed fact → the scan still runs; the
  block carries the parse error.

### Flag vocabulary (what run_scan reports per watched name)

| State | Signal | Flag |
|---|---|---|
| active | crash flag still present | `crash flag still present (20d return <n>% vs the −10% line) — blockers stand; re-look triggers stay armed` |
| active | crash flag ABSENT | `<TICKER>: crash flag no longer present — RE-GATE ON MERITS at today's prices (aging can clear the flag at a FLAT price; clearance is not recovery). Full §1 gate path applies.` |
| active | no `return_20d` | crash trigger not evaluable — missing data neither fires nor clears it (FW-1.5) |
| active | `refresh_by` passed | `verdict stale — refresh before acting on it (…)` |
| active | B-020 event fields present | the re-gate prompt names the print date (e.g. landing 2d before a confirmed print) |
| dormant | crash flag APPEARS | `dormant watch name <TICKER> crash-flagged — now active; re-look triggers armed. …` |
| dormant | anything else | **nothing** — silence is the design |
| any | not in the scan | reported under `no_context` with the reason, never dropped (B-016) |

Each active entry also carries `iv_below_ceiling` (+ `iv_note`) against her
ladder header and a `golden_cross` sub-dict labeled **corroboration only** —
its lookback is her `technical-lens-params` number, read off the scan's own
`technical` block; unavailable there → the cross trigger reports unavailable,
never an invented lookback. Read `breadth` first, as everywhere. No
expected-edge claim attaches to anything here.

## The news lens (FW-7.14, G-029)

**Intent:** an unusual-news readout over the book ALREADY HELD, attached to
the daily scan (`run_scan` → `news_lens`). The scan reads prices, vols and
her registries; nothing read the tape's *stories* on the names she actually
owns. This lens does exactly that and nothing more — its framing is
RESEARCH §4i, verbatim: **risk posture and context, never directional
timing**. It is a readout that never feeds gates, sizing, or ranking:
`ranked`, `csp_lens` and `overwrite_lens` are byte-identical with and
without news hits (test-enforced).

| Block | Intent label | Question it answers |
|---|---|---|
| `news_lens` | **risk-posture context** | did anything *unusual* hit a held name since the last scan |

**Scope — held names only.** Every OPEN position's underlier, equity and
option alike (`datastore.is_open`; the store records option positions under
the underlier's symbol). One news call per held name, window starting at the
**last scan stamp's date** (fallback: two days back — a §5c operational
window), articles deduplicated by id across tickers.

**The unusual vocabulary** (a labeled operational convention, RESEARCH §5c
class — module constant `_UNUSUAL_NEWS_CLASSES`, never a verified strategy
claim; fail-safe: a filter miss degrades to the status quo — no readout —
never wrong advice): M&A / stake-building (acquisition, merger, takeover,
tender offer, activist, 13D), forced liquidation / margin calls / unwinds /
fire sales, bankruptcy / default, regulatory-legal (DOJ, FTC, antitrust,
investigation, probe, lawsuit, settlement), guidance cuts / withdrawals /
preannouncements / profit warnings, CEO/CFO departures, short-seller
reports, and (QF-061, 2026-11-11) commercial partnership / supply deals (a
verb of commitment + deal/agreement/contract, partner with, selects/taps X to
supply/build/power — bare "deal" stays out; a supply
deal touching two held names was the miss), and (QF-063, 2026-11-11) strategic
investment / private placement (a dollar amount beside invest / stake /
placement, or "private placement" — a large placement by a held name surfaced
under the wrong class) plus product launch (general availability / now shipping /
launches-unveils-debuts-introduces a processor, chip, platform, product, GPU,
CPU, accelerator, system, service or model) — the product class counts ONLY on
an issuer-wire publisher (GlobeNewswire, Business Wire, PR Newswire, Accesswire,
Newsfile; `_ISSUER_WIRE_ONLY_CLASSES`), the same verbs on a Fool/Zacks piece are
filler. A second pass-through surfaces articles whose per-ticker sentiment
insight for the held name is **negative** AND whose keywords name a
**discrete event** (recall, halt, breach, outage, fraud, sanction, …). No
sentiment score ever reaches the output — the insight is a boolean filter
input, nothing more. **Routine coverage stays out** (test-enforced):
price-move recaps, analyst price-target changes, listicles.

**Labels and caps:** every surfaced entry carries ticker(s), published date,
publisher name, `article_url`, a one-line description and its matched class;
a single-source story (no second surfaced article on the same name + class in
this scan) is labeled **`unconfirmed: true` — verify it before treating it as
fact**. Entries are capped at 10 per scan (§5c operational cap), newest
first; the oldest are dropped and the drop count reported, never silent.

**Silence on nothing:** zero hits → `{"available": true, "entries": []}` and
the read-out says NOTHING about news (the FW-7.13 "silence is the design"
posture). Missing API key or feed failure → the block reports itself
unavailable WITH the reason; one bad ticker fetch degrades that one name
(`fetch_failures`), never the lens or the scan. Headlines are the
publisher's words, never the system's: a surfaced story is a prompt to read
the source, never a verdict on the name.

## The price-level sweep (FW-7.15, B-025)

**Why it exists:** two misses in ONE failure family within 72h. A short call's
1.5x loss trigger fired intraday, was recorded in a note, and went
unraised until the next day (QF-016 closed that one rule). A written
invalidation (a daily-close level) on a held name fired on FIVE closes
and was unnoticed for days after — zero cost only because the name whipsawed back up.
Written price levels lived in prose facts nothing machine-reads. `run_scan`
now returns a `price_levels` block: the `price-levels` fact swept over the
daily closes the scan already fetched (no new API calls in v1).

| Block | Intent label | Question it answers |
|---|---|---|
| `price_levels` | **reassessment prompts** | did any written level fire on ANY daily close since it was set |

**The two hard conditions (test-enforced):**

1. **Every close since `set` is evaluated — never the latest close only.** XYZ
   at 120 today is above its 100 line; a latest-close check reads NOT FIRED and
   reproduces the exact miss. A recovered price never unfires a fired level.
2. **A fired level is a REASSESSMENT PROMPT, never an auto-action** (the
   advice-only guardrail): the message says re-read the written thesis at
   today's prices — no entry/exit language anywhere.

### Fact format and parser contract

ONE memory fact named `price-levels` (Workflow 3 / `usermemory.write_fact`),
parsed by `screener.parse_price_levels`. PURE key:value lines, one per level,
semicolon-separated fields; `#` comments and blanks skipped; multiple lines
per symbol allowed:

```
# EXAMPLE ONLY — placeholder tickers, levels and dates
XYZ: level=100; dir=below; kind=close; set=2027-01-15; note=core-LEAP written invalidation
ABC: level=250; dir=below; kind=close; set=2027-01-27; note=ABC LEAP invalidation
DEF: level=delta 0.25/0.30; kind=manual; note=trim band
```

- `dir` ∈ {below, above}; `kind` ∈ {close, manual}. `kind=close` needs a
  positive numeric `level`, a `dir`, and an ISO `set` date (the sweep starts
  there — closes before `set` never fire). `kind=manual` takes a free-string
  level (delta/TV/RSI expressions): **listed with "unswept — check by hand",
  never evaluated**.
- **Malformed → ValueError naming the symbol/line** (the proven parse_*
  contract; never a silent partial parse). Missing fact → block unavailable
  naming `price-levels`; malformed → unavailable carrying the error; the
  scan still runs either way.
- A listed symbol with no fetched daily closes (not in the universe, or a
  bar-less feed) → `unevaluable` with the reason, never silence.

### Read-out rule

**Fired levels are a MANDATORY read-out line, like `loss_triggers` and
freshness warnings** — report them with the lenses every scan session, each
with its `first_fired` / `fired_count` / `last_close` and note, framed as a
reassessment prompt. `watch` (with `distance_pct`) and `manual` are on-demand
detail; `unevaluable` entries are an ask-line ("level on file for X but no
closes — add it to the universe?") **joined into the Workflow 2 step-2 batch
when an advise ask is being composed in the same interaction (F-B14), never a
separate ask**. The block is stamped into `last_scan.json` (additive key,
QF-015 precedent).

**An unavailable lens is a MANDATORY read-out line too (audit 2026-08-07,
F-B6).** `result["lens_status"]["unavailable"]` lists every down lens with its
reason; a non-empty list means the readout says "N/M lenses up — <lens>:
<reason>" and NEVER the word "clean". An earlier scan read out "41/41 clean"
while the csp lens was silently down; availability is now persisted in the
stamp (`lens_status`, plus the `technical` and `news_lens` blocks and typed
`fetch_failures`), so a later session and the next audit can see an outage
instead of inferring health from a bare date.

## The share-path block (QF-050 runner, B-039)

**Why it exists:** the Share-Path Checklist (RISK-LEVELS.md, QF-050) was
written and then run BY HAND five more times within two weeks — G-045's
own un-park condition ("one more hand-assembled share decision after both QFs
ship") fired five times over. Every input the checklist's machine-readable legs
need already sat in the scan (`technical_readout` / `crash_speed`,
`price_levels`, the `earnings-calendar` stamp); nothing joined them per campaign
name. `run_scan` now returns a `share_path` block: HER `share-campaigns` roster
joined to those blocks, one entry per name, **in roster order**.

| Block | Intent label | Question it answers |
|---|---|---|
| `share_path` | **checklist readout** | which legs of the share path are PASS / FAIL / UNADDRESSED for each campaign name today |

**It is a READOUT, not a lens (G-045 / G-048, both PARKED for the ranking
half).** Shares have no premium to order on and RESEARCH §4 names no equity
entry ordering key (§4t's only evidence runs the other way), so the block has
**no ordering, no score, and no verdict word that reads as an order**: an
entry's `summary` is `WAIT` (leg 1 or 2 FAIL/UNADDRESSED, or leg 8 FAIL) or
`LEGS OPEN` (legs 1, 2 and 8 did not close the path — a leg-3 FAIL rides in
the entry and is stated, and the hand-stated legs still decide). A banned-words
test keeps entry/ordering language out of every output string. Every
machine-read leg restates the checklist rule or its written-level half; no new
constant, and no FRAMEWORK row (the FW-7.17 slot G-045 pencilled in is unused —
a readout with no constant has nothing for FRAMEWORK to carry).

### Fact format and parser contract

ONE memory fact named `share-campaigns` (Workflow 3 / `usermemory.write_fact`,
F-B5 write-time parser gate registered), parsed by
`screener.parse_share_campaigns`. Semicolon-separated key:value lines, one per
name, every key in `_SC_REQUIRED` required (the four margin keys below are optional), `#` comments and blanks skipped; **file order is the
readout order**:

```
# roster stated YYYY-MM-DD (her words, Workflow 3)
SYMBOL: venue=rollover; verdict=pass; pass_date=YYYY-MM-DD; refresh_by=YYYY-MM-DD; source=<name>-fundamentals-YYYY-MM; held=<n>; target=<round lot>
```

Optional margin keys (QF-056, 2026-10-22; e.g. GAAP + trailing twelve
months): `; gross_margin=<pct>; net_margin=<pct>; margin_basis=<label>; margin_asof=YYYY-MM-DD`
— **all four or none**, so a number never travels without its definition and
date. They are ECHOED inside the leg-1 `fundamentals` entry as `margins`, numbers only (B-015: no threshold, no
verdict word, never a status input — RESEARCH §4n finding 4 found no backing for
quality tiering and §4u no ordering key). Values are hand-typed at
roster-write time from a named source; they carry no staleness check of
their own — `margin_asof` is echoed as typed; the leg-1 `refresh_by` clock is
the only one that fires, so refresh margins whenever the gate is re-run.
An automatic fetch is G-049 (parked).

- `venue` ∈ {rollover, hsa, tradestation, robinhood, blink, roth} — the six
  venue words fixed in the build's deliberation scope (`_SC_VENUES`; a new
  venue is a one-line enum change, never a free string). `verdict` ∈
  {pass, marginal, fail, incomplete} — **unlike `recovery-watch`, fail and
  incomplete ARE listed**: a campaign she is still deciding on belongs on the
  roster, and leg 1 reads it "no lot". `source` is the `<name>-fundamentals-YYYY-MM`
  fact slug holding the verdict; `held` / `target` are whole share counts.
  `target` RESTATES the round lot her `share-lot-rules` fact names (RISK-LEVELS
  leg 6) — when the two disagree the `share-lot-rules` body binds and the
  roster line is corrected; the block never arbitrates. `campaign_open = held < target`.
- A prose campaign fact is NOT parsed — it is at most a seed for the roster
  lines, her word owed on each before the fact is written.
- **Malformed → ValueError naming the symbol, line and field** (prose line,
  unknown venue/verdict, non-ISO date, non-integer count, missing key,
  duplicated ticker — a conflict, never later-line-wins). Missing fact → the
  block reports unavailable naming `share-campaigns`; malformed → unavailable
  carrying the error; the scan still runs either way. **The roster is HER call;
  the build ships with none.**

### What each entry carries (legs numbered as in RISK-LEVELS.md)

| Leg | Key | Status rule | Source |
|---|---|---|---|
| 1 fundamentals | `fundamentals` | PASS for pass/marginal inside `refresh_by` (marginal carries "conviction line stated at the tranche"); FAIL for fail; UNADDRESSED for incomplete or `verdict_stale` (today > refresh_by) | the roster line |
| 2 decline speed | `decline_speed` | `return_20d` < −10% → FAIL "hard reject for new capital (FW-1.5/CL-10)"; missing / not in scan → UNADDRESSED; `crash_flag` echoes the `crash_speed` block | the name's context |
| 3 support | `support` | DESCRIPTIVE: `spot`, `sma_50`, `sma_200`, `pct_vs_sma50`, `pct_vs_sma200`, `rsi_14` always carried (B-015, no threshold); status reads ONLY the checklist's written-level half — a `dir=below` line fired = FAIL "under its written line", unfired watch = PASS with `distance_pct`, none = UNADDRESSED "no level on file". The checklist's "extended above both prior fills = chase / FAIL" half is NOT machine-read and stays hand-stated | context + `price_levels` |
| 4 event | `event` | always INFO, never PASS/FAIL (shares are not FW-1.2-gated): `event_date` / `event_status` / `days_to_event` / `inside_15d`; ESTIMATED said out loud; inside the window the note names the risk as HERS to accept | `earnings-calendar` via the B-020 event stamper (`attach_event_windows`) |
| 5 concentration | `concentration` | UNADDRESSED — "cluster line stated by hand" | not computed |
| 6 venue + cash | `venue_cash` | UNADDRESSED — "no cash store record"; `venue` echoed | not computed |
| 7 sizing | `sizing` | UNADDRESSED — "per-name RV vs portfolio median not computed here" | not computed |
| 8 invalidation | `invalidation` | a `dir=below` line on file = PASS on EXISTENCE with `level` and `fired`; a fired line still reads PASS here — the QF-047 consequence (one re-anchor, then the exit conversation) is owed and stated by hand; none = FAIL "seed before any fill" | `price_levels` |
| 9 next tranche | `next_tranche` | a `dir=above` line = PASS with `level` / `distance_pct` / `fired`; none = UNADDRESSED "no `price-levels` trigger on file" (a `dated-plans` condition is NOT read here) | `price_levels` |

When the `price_levels` block is itself unavailable, legs 3 / 8 / 9 read
UNADDRESSED naming it. Legs 5–7 are UNADDRESSED **by design** — leg 5 until her
level→concentration line is stated (G-045: hers, not research), legs 6–7 until
a cash store record exists (G-048) — the readout says so and they are stated by
hand every run, per the checklist. `held` / `target` / `campaign_open` and
`in_scan` are echoed per entry; `updated` carries the fact's stamp so roster
age stays visible.

### Read-out rule

Report the block whenever a share campaign is discussed or a roster name is in
the day's readout: each entry as its nine legs in checklist order, the three
hand legs stated out loud in the same breath, never a shortlist, never a
"which first", and never a pass count (§4l — nine statuses per name invite a
tally; do not give one). An unavailable block is a MANDATORY readout line like
any other block in `lens_status`; a missing roster says so and asks for the
fact — it never guesses one. Stamped into `last_scan.json` (additive key, QF-015 precedent).
Byte-identity of every other block with and without the fact is test-enforced.

## The dated-plans sweep (2026-08-11)

**Why it exists:** five recorded misses in four weeks of the duty-without-sweep
pattern — a tranche date passed unnoticed, an assignment sat unrecorded 11
days, a written invalidation fired on five closes silently (the half that
became B-025), a held name with active dated plans sat unsurfaced for a week
of scans (G-031), and a fired trigger went unraised for two days — plus
a stated dated plan that went silent the next day.
Every plan family given a machine sweep (B-020 earnings, G-030 recovery
watch, B-025 price levels, QF-016 loss triggers) stopped missing. `run_scan`
now returns a `dated_plans` block: the `dated-plans` fact swept against the
scan's own `today` (no hidden clock; reporting machinery only — it feeds no
gate, size, or rank).

| Block | Intent label | Question it answers |
|---|---|---|
| `dated_plans` | **plan reminders** | which of her written dated plan items are overdue, due today, or due within N days |

### Fact format and parser contract

ONE memory fact named `dated-plans` (Workflow 3 / `usermemory.write_fact`,
F-B5 write-gated), parsed by `screener.parse_dated_plans`. PURE key:value
lines, one per plan item, comma-separated fields; `#` comments and blanks
skipped; slugs lowercase-normalized; a duplicate slug raises:

```
# EXAMPLE ONLY — hypothetical items to show the format. Her actual plans
# live in the memory fact and NOWHERE else (this doc is tracked and
# pushed); copy her words into the fact, never this example.
widgetco-tranche-2: due=2026-08-05, action=review tranche-2 entry per written plan, source=widgetco-entry-plan
sleeve-review: due=2026-08-11, action=re-read sleeve sizing note, source=sleeve-sizing-note
hedge-revisit: manual, action=revisit hedge note if the vol regime flips, source=hedge-plan
```

- `due=YYYY-MM-DD` dates an item; the bare `manual` marker (in place of
  `due=`) marks a trigger-based item — **listed with "unswept — check by
  hand", never evaluated**. Exactly one of the two per line. **A trigger that is a
  daily-close PRICE LEVEL is never a manual line (QF-048):
  seed it in the `price-levels` fact (machine-swept, FW-7.15) and let the
  registry line point at it — `parse_dated_plans` refuses a `manual` line whose
  action reads like `close above/below <number>` unless it names
  `price-levels`. Origin: a "close back above <level>" tranche trigger
  fired once and then on 13 sessions after it while "listed unswept", and
  the prompt never came.** `action` (short
  imperative) and `source` (the plan fact slug or path the line points back
  to) are both required.
- **Malformed → ValueError naming the slug/line** (the proven parse_*
  contract; never a silent partial parse), and **nothing is ever
  auto-extracted from prose** — a plan the sweep should see must be a line
  here. Missing fact → block unavailable naming `dated-plans`; malformed →
  unavailable carrying the error; the scan still runs either way.
- `dated_plan_sweep(plans, today, upcoming_days=3)` is pure — `today` is
  passed in (run_scan hands it the scan's date). Buckets: `overdue`
  (`days_overdue`, most-overdue first), `due_today`, `upcoming` (within
  `upcoming_days`, `days_until`), `manual`; `counts` also carries
  `beyond_window` and `total`, so far-out items are counted, never invisible.
- **An overdue entry persists in `overdue` on EVERY sweep until she edits or
  removes its fact line — resolution is HER edit, never an auto-clear.**

### Identify-by convention (QF-022)

Two duty classes ride this registry with no new machinery (the founding
investor-day miss: "nature unidentified — do not assume benign" sat 11 days on
a held name, then the event moved the stock by double digits):

- **Unidentified dated event** on a held or universe name landing in
  `earnings-calendar-live` → the agent proposes an
  `identify-<name>-<date>-event: due=<event date minus 7 days, floored at
  today>, action=identify event nature - one search, source=earnings-calendar-live`
  line in the same turn. The 7-day lead is an owner parameter
  (house-suggested — edit per line freely).
- **Crash-flag onset on a held or thesis name with NO fundamentals verdict on
  file** → propose a `commission-<name>-fundamentals` line per the
  fundamentals-during-blackout doctrine (G-034 carries the parked code form;
  recurrence despite this convention is that build's unlock evidence).

Both are proposals into HER write-gated fact — she ratifies or edits; the
event itself stays prose in `earnings-calendar-live` (dates bind in the
registry, content stays in the source fact — the B-028 split, no second copy).

### Read-out rule

**The `dated_plans` block LEADS the first advise/discover read-out of the day
— a mandatory block BEFORE the lenses: `overdue` first (most-overdue first,
each with `days_overdue`, `action`, `source`), then `due_today`, then
`upcoming`.** Every line is a report/reassessment line, never an auto-action
(advice only). `manual` items are listed unswept — **and the agent WALKS
every manual line against the day's prices / quotes in the read-out, one
line each, fired or not fired (QF-048; "listed" is not "checked")**; a
missing or malformed fact
makes `dated_plans` an unavailable lens, which is itself a MANDATORY read-out
line (F-B6, above). The block is stamped into `last_scan.json` (additive key,
QF-015 precedent).

## Daily freshness (FW-7.6)

`screener.scan_is_stale("store")` → `True` when never scanned or when the last
scan is not from **today** (default flipped 2026-07-15 from 1 calendar day to
same-day; operational constant `_STALE_AFTER_DAYS`, `RESEARCH.md` §5c — not a
strategy claim — overridable via the `stale_after_days` arg from a memory
fact). When `True` at the start of an advise/discover interaction, **run the
refresh** in the foreground. (Until 2026-11-24 this read "never a scheduled
task": G-022, closed on daily-usage evidence. `scripts/premarket.py` (B-049) now exists and runs the same scan
before she sits down IF she has switched it on; the scan it stamps is the day's
scan, and nothing else in the repo schedules anything.) The post-earnings warning stands: the
feed is unreliable immediately after a print (stale closes, glitched ATM IV —
observed in live use), so distrust and re-run a refresh that lands in that
window rather than trust it. A wholly failed scan writes no stamp, so
staleness survives it.

## What it deliberately does NOT do

- **No IV-level / premium-yield / IVOL ranking** (FW-7.5): no single-name evidence;
  without the event gate those top-rank imminent-earnings names (SCR-9); the IVOL
  premium is compensation for the exact risk an unhedged seller keeps (SCR-5).
- **No expected-edge claims** — every magnitude died in verification (§4g).
- **No SCHEDULED or background scans** — every run is foreground and announced.
  The in-interaction auto-refresh when stale IS the designed behavior
  (owner-deferred G-022, closed on daily-usage evidence): it serves her first relevant request of the day, never
  a session-open side effect.
- **No event-gate pre-clearing** — `UNCONFIRMED` until the calendar dates it
  (FW-7.11), only a CONFIRMED date reads outside-window, and pursuit still
  re-confirms per name.
- **No fillable credit** — the spread lens's `credit_est` is a BSM estimate at the
  contract's own IV (FW-7.16); this plan has no bid/ask, and no structure is ever
  widened or shifted until a cap passes (G-036).
- **No advice** — candidates in, gates decide.

## Follow-ons (parked, evidence-gated — see BACKLOG)

- G-016 earnings-calendar auto-fetch: the scan-side wiring shipped as **B-020
  (FW-7.11)** — the `earnings-calendar` fact is machine-read and stamped onto
  every entry, refreshed by the one-calendar-page-per-scan-day procedure above.
  Still open: fetching the calendar without a browser session.
- Directional-richness veto wiring: needs a skew/put-IV data extraction (Polygon
  chain snapshot has per-contract IV; no IV history for run-ups) **and** a verified
  thresholds pass (RESEARCH.md §6 screener debt, Q3) before it can be more than a qualitative warning.
- ~~Session-start auto-scan~~ — resolved: the usage evidence arrived
  and G-022 closed as the *interaction-start* auto-refresh above (deliberately
  not session-start — it serves a request, not the session opening).
