# Risk Tolerance Profile

**Standing level: the one in your `weekly-risk-level` fact.** · Dollar caps: your `risk-caps` fact · Sleeve basis: the **live value of your options account**, re-marked at each portfolio refresh (percentage caps scale with the account — the live value stays in the gitignored store/, never in this tracked doc)
Your declared level stands every week without a new declaration; say so only when you want to move. The level is a ceiling, not a target — you can always trade below it.

---

## Your dollar caps (sized from your own account)

A dollar cap only means something next to one account, so **no dollar figure is shipped**. The
ladder ships SHARES of the account instead, and `starter/derive_caps.py` turns them into dollars for
the live value of the account you trade options in:

    .venv/bin/python starter/derive_caps.py --account-value <your figure> --write

That records every cap in the `risk-caps` fact and pins the two the code reads (`cap_usd` in
`csp-lens-params`, `max_loss_usd` in `spread-lens-params`). `/setup` runs it for you. Until it has
run, a cap is "not set": the put and spread lenses block, and the advisor asks. Re-run it when the
account value has moved.

**The risk unit** is the share of the account that one Level-3 defined-risk trade may lose:
**1% of the account** as shipped. Every loss cap below is a multiple of it, so one number moves the
whole ladder (`--unit-pct`).

| Cap (`risk-caps` key) | Share | Used at |
|---|---|---|
| `per_name_collateral` | 20% of the account | Level 2 puts, per name |
| `total_collateral` | 40% of the account | Level 2 puts, all names |
| `full_size_threshold` | 7.5% of the account | Level 2 name count |
| `small_sleeve_position` | 5% of the account | Level 2 small sleeve |
| `small_sleeve_total` | 7.5% of the account | Level 2 small sleeve |
| `learning_position` | 0.5 × the risk unit | Level 2 |
| `l3_per_trade` | 1 × the risk unit | Level 3, and the spread lens |
| `l3_weekly` | 2 × the risk unit | Level 3 |
| `l3_correlated` | 2 × the risk unit | Level 3 |
| `l4_per_trade` | 1.5 × the risk unit | Level 4 |
| `l4_weekly` | 3 × the risk unit | Level 4 |
| `l34_combined` | 5 × the risk unit | Levels 4 and 5 |
| `l5_per_trade` | 2.5 × the risk unit | Level 5, and the ceiling for any short or spread trade |
| `l5_weekly` | 4 × the risk unit | Level 5 |

These shares are starter defaults: house convention, not evidence-backed. The 20% and 40% lines are
the put caps the rules below already state; the rest keep the proportions of the original ladder,
rounded, on a risk unit that matches the bearish sleeve's own single-position line. They are yours
to change, and a figure you set by hand in `risk-caps` wins over the arithmetic. The loss caps are
meant to cap tuition, not exposure, so resize them on purpose and not with every market move.

The ladder also names **semiconductors** as the concentrated sector, because the first user's book
was. Read "semis" as whichever sector your own book is most concentrated in.

---

## The Five Levels

### Level 1 — Preserve
*"Protect the book. No new risk."*

- **Strategies:** Manage existing positions only (roll, close, take assignment). No new trades.
- **Sizing:** $0 new risk.
- **Concentration:** Reduce-only on semis.
- **When to be here:** Broad risk-off (SPY down >1.5% with VIX spiking), you're distracted/traveling, or existing positions are already at max planned exposure and underwater.

### Level 2 — Income
*"Get paid to buy stocks I want anyway."*

- **Strategies:** Cash-secured puts on names you'd hold long-term; covered calls on assigned shares (the wheel).
- **Sizing (COLLATERAL-PRIMARY — supersedes a bare max-3-names rule):**
  1. **Total short-put collateral ≤ 40% of live account value** across all open CSPs — this is the primary cap, and it is what keeps the slots from becoming an all-assign-together stock portfolio.
  2. **Per name ≤ 20% of live account value** (indexed to the account, replaces the earlier fixed-dollar cap).
  3. **Name count is two-tier:** max **3 FULL-SIZE** names (collateral above `full_size_threshold` each) **plus** a **SMALL SLEEVE** of positions at or under `small_sleeve_position`, capped at `small_sleeve_total`, which **do not consume full slots**. Multiple contracts in one small name count as **one** small-sleeve position, so small names cannot proliferate into unbounded monitoring load.
  - Still **preferably in different sectors** — a one-sector rout shouldn't assign them together. Cash is the physical ceiling: CSPs are cash-secured, so the caps never exceed free cash. New defined-risk trades: none, or one "learning" position within `learning_position`.
  - Canonical source: the `csp-cap-structure` memory fact.
- **Concentration:** No new semis positions while an existing semis CSP is at-the-money or in-the-money.
- **When to be here:** Normal weeks. Nothing special happening.

### Level 3 — Defined-Risk Income
*"Same premium-selling thesis, less capital, real max-loss."*

- **Strategies:** Everything in L2, plus put/call credit spreads and iron condors on quality names. Sell rich IV (>60%) only via spreads on non-wheelable names; on wheelable names plain CSPs are allowed at any IV. Never naked exposure beyond CSPs.
- **Sizing:** Max loss per trade ≤ your L3 per-trade cap (`l3_per_trade`). Max new risk per week ≤ `l3_weekly`. Max 3 defined-risk trades open.
- **Concentration:** At most 1 new trade in a sector where you already have an open position — counts NEW EXPOSURE only (CSPs, defined-risk spreads, LEAP entries, share lots). Covered calls over held shares and PMCC short legs are governed by the overwrite caps instead (open tickets per cluster, `overwrite-entry-floor`). Total correlated max-loss (all semis defined-risk trades) ≤ `l3_correlated`.
- **When to be here:** IV is elevated in names you know, market is orderly, you have time to monitor daily.

### Level 4 — Directional
*"Paying for convexity. Expect most of these to lose."*

- **Strategies:** Everything in L3, plus SHORT-DATED long calls/puts and debit spreads (buy cheap IV <45% only), spreads held through earnings. Conviction LEAPs (18mo+) do NOT live here — see Core LEAP Sleeve below.
- **Sizing:** Max loss per trade ≤ `l4_per_trade`. Max new risk per week ≤ `l4_weekly`. Long-option premium counts 100% as risk.
- **Concentration:** Max 2 open directional trades; no more than 1 in semis. Combined L3+L4 open max-loss ≤ `l34_combined`.
- **When to be here:** You have a specific thesis with a defined invalidation level (e.g., a bounce off the 200-day), written down before entry.

### Level 5 — Aggressive
*"Full menu. Written exit rules mandatory."*

- **Strategies:** Everything in L4, plus earnings plays (spreads or long options through the print), ratio/broken-wing structures, rolling for size.
- **Sizing:** Max loss per trade ≤ `l5_per_trade`. Max new risk per week ≤ `l5_weekly`. Never more than 2 trades at max size simultaneously.
- **Concentration:** Same `l34_combined` cap as L4 — level 5 raises per-trade size, not correlation tolerance.
- **When to be here:** Rare, deliberate, and only when L3/L4 trades this quarter are net positive. Never enter L5 to "make back" a loss.

---


## Core LEAP Sleeve (parallel to the levels)

Conviction LEAPs are a separate track with their own budget, not a rung on the weekly ladder. Short-premium rules are unchanged: max defined loss per short/spread trade stays at `l5_per_trade` (the ceiling).

**Entry criteria (all required; filter order is fundamentals-first):**
- **Fundamentals are the PRIMARY gate:** the name must pass
  the value screen (cheap forward P/E / PEG, quality fundamentals) *with her stated
  conviction in the business*, not just on the numbers. Asymmetric override: a
  modestly elevated IVP is acceptable when fundamentals are exceptional (paying up
  for quality is allowed); the inverse is prohibited — **cheap vol never rescues
  weak or unconvincing fundamentals.**
- 18–36 month expiry, ~0.75–0.85 delta, liquid chain. **Conditional extension
  (RESEARCH §4o):** when NO strike in the primary
  0.75–0.85 band passes the ≤12% vol-only extrinsic gate below (the 12 is an
  INTERNAL calibration kept for want of a verified alternative — §4o; say so
  when citing it), the strike
  SEARCH may extend to **0.90 delta** (owner parameter; lower depths in the
  extension remain preferred
  whenever they pass, since the search returns the LOWEST vol-extrinsic
  passer) — a sanctioned fallback, never the
  default; the primary band itself is unchanged. Backing: §4o (deep-research
  lite) — credible practitioner delta conventions
  span 0.70–1.00 (endpoint conventions verified 3-0 each); §4o's measured
  case ran 14–36% vol-only extrinsic
  across 0.75–0.85 at IV ~51–55 while ≤12% was reachable at 0.86–0.87 delta.
  Any extended-band pick is labeled as such and carries the §4o leverage
  caveat: deeper delta trades leverage for lower extrinsic, and whether
  reduced leverage at extended depths (0.85–0.90) still beats staged shares is
  §4o open question 2 (the user's call + modeling, not settled evidence).
  ADJACENCY: the
  `leap_harvest_check` conversation threshold (FW-5.7 owner parameter) sits at
  **0.92**, keeping separation from this 0.90 entry-search ceiling —
  an entry filled even exactly at the ceiling starts below the harvest line
  and must genuinely appreciate before the conversation fires. A duration
  guard ("no prompt sooner than N months") was considered and declined: it
  would mute the fast-winner roll-up case.
- IV percentile < ~40–45 — a SOFT preference / tiebreaker only
  (per RESEARCH §4j: 30-day IVP is an unvalidated proxy at LEAP tenor; explicitly
  subordinated to fundamentals)
- **Volatility HARD gate at entry (replaces the 30-day-IV headline for deep-ITM
  (0.75+Δ) LEAP buys
  only):** the target contract's **VOL-ONLY extrinsic ≤ 12% of premium** at 0.75+
  delta, where `vol_extrinsic = premium − intrinsic − K(1−e^(−rT))` — the rate
  carry `K(1−e^(−rT))` is the implicit financing cost of deferring the strike,
  offset in practice by interest earned on the unspent capital (caveat: the
  offset is only partial when your cash earns less than r). State BOTH
  decompositions ($ and %)
  at entry; boundary — exactly 12.0% passes. Owner parameter
  (rate-self-adjusting — an earlier raw 15% line was a zero-rate-era
  convention whose carry floor alone ran 15–26% of premium at 2026 rates and
  passed zero candidates; evidence: a six-name
  decomposition in which three names passed at ~10–11% vol-only and three
  failed — see
  `UPDATING.md` B-007 changelog entry). The headline never-buy-at-panic-IV gate
  stays verbatim for every other option purchase.
- Price at/near defined support (200-day, major base); written invalidation level before entry.
  **Every checklist run STATES this leg as PASS / FAIL / UNADDRESSED, with the
  level named.** It is the checklist's only
  price-timing leg, and before this convention it went unaddressed on entries
  made at or near a 90-day high. A numeric pullback / distance-from-high rule stays
  PARKED: no threshold on file is evidence-backed.
- Prefer staged entry (halves) over all-in

**Sizing (percentage-based, recalc at entry):**
- Single LEAP: ≤ **25% of options sleeve**
- Total LEAP sleeve (all LEAPs at cost): ≤ **60% of options sleeve** (headroom re-derived from the live sleeve at each check)
- Exceeding either cap requires a written exceptional-conviction note AND a second look (a trusted second person or a cooling-off day)

*Research basis (`RESEARCH.md` §4j): every entry criterion above is
practitioner convention or author-synthesized — none is evidence-backed at LEAP
tenor. The IVP<40–45 line is a **soft preference**, not a hard gate (a 30-day IVP
is an unvalidated proxy for 18–36mo cheapness, error direction unknown); staged
entry trades expected value for dispersion control (equity evidence only); long
options structurally pay a negative volatility premium. The dual screen is live:
Workflow-6 scans surface low-IV names under `leap_lens` (FW-7.7).*

**Management:**
- Overwrite (PMCC) per the overwrite rules when momentum breaks with elevated IV (now FW-5.5/5.6)
- Invalidation level hit = reassess in writing within a week, don't drift.
  **The reassessment ENDS in a recorded ruling — a resolving comment or
  successor line in the `dated-plans` registry (a re-anchor also rewrites the
  `price-levels` line) — never in "pending"; and a written invalidation may be
  re-anchored ONCE — after that the exit conversation is the only branch.**
  This is NOT a hard exit: in the first user's record fired lines reversed
  about as often as they confirmed, and RESEARCH §4h killed
  stop-loss-beats-hold 0–3 — the rule constrains the advisor's branches, it
  never places an order (advice only).
- LEAP-watch list maintained by the dual-lens screen (low-IVP + value names)

## Share-Path Checklist (staged share lots)

A written path for a vehicle that is otherwise run by hand: a **staged share
lot** bought with cash in the chosen account when the LEAP vehicle fails —
the vol gate, chain liquidity, or
capital shape (a single contract on a high-priced stock can be six figures of
notional) — or when she simply
chooses shares. RESEARCH §4o names staged shares the sanctioned fallback.
**This is a checklist RUNNER, not a lens: shares have no premium to rank on
and §4 names no ordering key (§4t found
equity evidence AGAINST a pullback / distance-from-high leg). Every leg is
STATED out loud, PASS / FAIL / UNADDRESSED; the output is a read-out, never
an order.**

1. **Fundamentals-first (PRIMARY gate — the core LEAP's legs, with the SHARE value line):** the
   name's `<name>-fundamentals-YYYY-MM` fact reads PASS with her stated
   conviction, inside its Refresh-by. NOT PASSED / FAIL / INCOMPLETE → no lot
   (an open quality leg means WAIT regardless of price). Cheap price never
   rescues an open gate.
   **Value line for SHARES (owner parameter; FW-7.7;
   live values in `value-ladder-params`): PEG FAIL above 2.0; 1.6–2.0 = MARGINAL
   with her one-line conviction note stated at the tranche; a straddle (pinned
   next-FY construction vs the FY+2-forward construction on opposite sides of a
   line) reads MARGINAL. A TENOR tier — shares can wait out a de-rating, the
   option cannot (RESEARCH §4n finding 3) — not the rejected quality tier. The
   core-LEAP ladder (fail > 1.6, marginal ~1.38) is unchanged. Her conviction
   override survives above 2.0, as on the LEAP ladder.**
2. **Decline speed (FW-1.5 / CL-10):** `return_20d` under −10% over 20
   sessions = HARD REJECT for new capital. Read it from
   the scan's `technical_readout` / `crash_speed`, never re-derive.
3. **Support leg — STATED with the level named:** price
   at/near a defined level (rising SMA50 / SMA200 / a tested shelf) = PASS;
   extended above them = FAIL; not looked at = UNADDRESSED. Descriptive, no
   numeric threshold (§4t). An entry above both prior fills on a FAIL
   leg is a chase — say so.
4. **Event window:** state the next print date and its status (CONFIRMED /
   ESTIMATED, `earnings-calendar`). Shares are not FW-1.2-gated, but a lot
   inside the window names the event risk as HERS to accept out loud; a later
   tranche that "waits for the print" is a
   dated-plans line.
5. **Concentration — the DECLARED level's own line, never a lower level's:**
   L3 = at most 1 new trade in a sector where she
   already has an open position; plus the `book-risk-params` cluster caps
   (`bookrisk.cluster_exposure` / `check_cluster_caps`) and the household
   concentration reminder (`account-roles`) — one line, never a reason to
   withhold.
6. **Venue + cash:** name the account and its options approval
   (`account-approvals`), the account's cash line at its last mark, and
   her CASH FLOOR and ROUND-LOT TARGET from the `share-lot-rules` fact (own a
   full round lot of any name she starts buying; the
   cash reserve never drops under her floor — both figures in the fact body).
   The target is a DESTINATION: a researched
   name with a first tranche bought is a live CAMPAIGN until it reaches the
   round lot, funded over time from present cash or future sources she
   chooses; the floor is PER ACCOUNT. State shares held vs the target and
   cash-after-tranche vs that account's floor on every run, and write the
   next tranche's price as a `price-levels` line so the sweep prompts her.
7. **Sizing:** staged halves preferred for dispersion control, with the §4j
   LEAP-6 caveat stated (equity evidence favors lump-sum on EV); per-name
   realized vol per CL-9 (RV ≫ portfolio median → smaller lot).
8. **Written invalidation BEFORE the fill**, seeded in `price-levels`
   (machine-swept); one re-anchor max, then the exit conversation.
9. **Later-tranche triggers:** a numeric daily-close trigger goes in
   `price-levels`, NEVER in a `manual` registry line (a numeric trigger left
   in a manual line once fired for 13 sessions unprompted); a dated condition goes in
   `dated-plans`; the fill is ingested the turn she reports it.

Research debt this path carries (open, never guessed): an evidence-backed
tranche cadence / size beyond LEAP-6; a defensible machine definition of
"support" (§4t left exits as §6 debt). Owner parameters still hers: a
share-lot cap per account, the cash source per venue.

**Machine-read:** `run_scan`'s `share_path` block
reports legs 1–3, 8–9 PASS / FAIL / UNADDRESSED and leg 4 as INFO (print date
and status, not gated) per name on her `share-campaigns` roster, in roster
order (fact format and leg table in SCREENER.md); legs 5–7 stay hand-stated and
read UNADDRESSED with the reason. Leg 3 is machine-read only on its written-line
half (under the `price-levels` invalidation = FAIL); the "extended above /
chase" half stays hand-stated. It is a readout of this checklist, not a lens —
no ordering, no score; `LEGS OPEN`
means only that legs 1, 2 and 8 did not close the path.

## Market-Condition Gates (apply at every level)

| Condition | Rule |
|---|---|
| Panic day in your sector (>5% sector drop, IV spiking) | Don't **buy back** short premium that day. Selling premium OK at L3+ — panic IV is the product |
| IV > 60% on a name | Wheelable (own-worthy) names: plain CSPs allowed at any IV, no ceiling. State the 30-day expected move and collateral at entry; above 100% also state the one-sigma assignment price. Non-wheelable names: spreads only. Never buy options at panic IV **except deep-ITM LEAP entries (0.75+Δ, 18–36mo), which gate on the target contract instead: VOL-ONLY extrinsic ≤ 12% of premium** (rate carry K(1−e^(−rT)) decomposed out), both decompositions stated in $ and % at entry (owner parameter; see the core-LEAP checklist above). Everything else — short-dated, ATM, OTM, and sub-0.75Δ long-dated — stays blocked |
| IV < 45% on a name | Buying options is reasonable (L4+); selling premium pays poorly |
| Earnings within expiry | Counts as +1 level: an earnings-spanning trade at L3 sizing requires you to be at L4 |
| First 30 min of a gap day | No new orders. Spreads fill terribly at the open |
| Broad risk-off (SPY −1.5%+, correlation ~1) | Drop to L1 for the day regardless of declared level |

## Moving Between Levels

- **Your declared level is the standing level.** It changes only when she says so; how long a move up or down lasts is hers to state when she makes it. Adjust daily only *downward*. Bumping yourself **up** mid-week requires writing one sentence: what changed and why it's opportunity, not FOMO.
- **Auto-demotion:** two consecutive max-loss trades → drop 2 levels for 2 weeks.
- **Promotion:** a full quarter of net-positive results at your current level before making a higher level your new default.

## Execution Rules (all levels)

1. Work limit orders near the mid; never cross wide high-IV spreads at the natural.
2. Exit rules written before entry: profit target (50–60% of credit for spreads) and cut point (short strike touched). **Overwrites and PMCC short-call legs:** a resting GTC buy-to-close is placed at entry — 40% of credit when the name sits in the high-vol sizing bucket (30-day realized vol above 1.5x the portfolio median, the CL-9 bucket), 50% otherwise; re-write only when the entry gates re-pass; the 1.5x loss trigger is unchanged. House convention, not evidence-backed.
2a. **Underwater-LEAP re-cap:** a short call goes back over a long LEAP whose live mark is below its effective basis (LEAP cost less the NET realized P&L of every short call already closed over it) only at a strike **at or above the package breakeven** (LEAP strike + effective basis), or on her explicit one-word acceptance of the cap at that proposal — never carried forward. Every PMCC re-cap proposal states the breakeven, which side of it the strike sits on, and *sell the LEAP, never exercise* on assignment. Honest cost: such strikes usually pay under the rent floor, so the rule means stay uncovered and keep the recovery. House convention, not evidence-backed (`pmcc-underwater-recap-rule` fact).
3. Log every trade: level declared, thesis, max loss, outcome. The log is what tells you whether to change your default.

---

*Reference doc, not financial advice. The account-relative caps are indexed (CSP: 20% of live account per name, 40% total; LEAP sleeve: 25%/60% percentage-based) and re-mark with each portfolio refresh. The dollar caps at L3–L5 (per-trade max loss, weekly risk) are deliberate absolutes — they cap tuition, not exposure — and are sized from your own account; see "Your dollar caps" above.*
