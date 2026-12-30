# Bear sleeve — entry rules (VERIFIED)

> **Refresh-by: 2027-07-28** (run 2026-07-28, +365d — strategy/rule research — re-verify before it gates a new decision).
> Past this date the conclusions are a BET, not a verified finding:
> re-run or re-verify before letting them gate a decision.
> _Added 2026-07-29, audit F-A15 — 0 of 13 reports carried any expiry._

**Run:** 6 finder agents (≈90 web searches, ≈100 page/PDF retrievals) → 42 material claims →
3 adversarial verifiers, one per lens, each prompted to refute (RESEARCH.md §2 method,
3-lens variant). **27 confirmed / 15 killed / 2 unresolved.** Completed 2026-07-28.

> **Scope note.** This is *strategy/rule* research and by the letter of RESEARCH.md §1 it would
> normally land in `RESEARCH.md` §4. It is filed here instead because **it did not produce a
> constant**: the run's principal output is a set of explicit unresolveds and one killed
> intuition. Nothing here is eligible for the provenance map. If a later pass closes any of the
> open questions in §7, that pass — not this one — earns the §4 row.

---

## 1. The decision this serves

On 2026-07-28 the AI-hardware complex fell hard (COHR −15%, MU −11%, CRDO −10%). A book of the
kind this framework builds is structurally long delta twice over — cash-secured short puts plus
deep-ITM LEAPs — with no structure that profits on the way down except overwriting held longs.
The framework therefore carries a small, opt-in **bear sleeve**: a capped allocation of
deliberately short-delta, defined-risk positions. The accounting and the caps are already built
(FRAMEWORK §8, FW-8.6, `bookrisk.bear_sleeve`, `book-risk-params`): total sleeve max loss ≤ 3% of
account, single position ≤ 1%, defined risk only, uncovered short calls rejected outright. (The
cost arithmetic below uses an illustrative $6,000 sleeve / $2,000 position.) **What does not exist is
the entry rules** — which structure, what delta, what DTE, what trigger, when to take it off —
and FW-8.6 deliberately refuses to author them, because the framework does not carry a constant
it cannot source. This run went looking for the source.

---

## 2. Corpus

**Method.** Six finders, one per research question, each instructed to gather falsifiable claims
with primary sources, publication dates, evidence tier, and an explicit index-vs-single-name
scope label — and to report negative findings and unsourced folklore separately. Their output was
consolidated into 42 material claims, which were then attacked by three independent verifiers,
each told to refute, each through a different lens:

- **Lens A — evidence quality, mechanism, source fidelity.** Does the source say this? Is the
  magnitude traceable and are the units right? Is a definitional truth being dressed as a finding?
  Are two different measured objects being conflated?
- **Lens B — single-stock transfer and era sensitivity.** Is this index evidence being smuggled
  into a single-name conclusion? Does the sample era survive decimalisation, the post-2010 VRP
  decay, and the 2020–26 regime? Does the tested population match high-beta, high-turnover,
  penny-quoted mega-cap semis?
- **Lens C — after-cost, after-tax, operational magnitude at retail scale.** Does the effect
  survive real spreads, commissions, and short-term-gains tax on a 1–6 contract position with
  $2,000 of risk? Is a gross figure being used to argue a net conclusion?

Each verdict below carries its 3-vote tally. Per the house rule, a verdict is overturned when
≥2 of 3 votes disagree; one dissent is noted but does not flip it.

**Sources actually consulted** (the ones that carried weight; full attribution in the claims table):

*Peer-reviewed / academic.* Coval & Shumway (JF 2001); Bakshi, Kapadia & Madan (RFS 2003);
Bakshi & Kapadia (RFS 2003 and J. Derivatives 2003); Bollen & Whaley (JF 2004); Bondarenko
(QJF 2014); Broadie, Chernov & Johannes (RFS 2009); Carr & Wu (RFS 2009); Driessen, Maenhout &
Vilkov (JF 2009); Goyal & Saretto (JFE 2009); Cao & Han (JFE 2013); Boyer & Vorkink (JF 2014);
Byun & Kim (JFE 2016); Aretz, Lin & Poon (Rev. Finance 2023); Daniel & Moskowitz (JFE 2016);
Israel & Moskowitz (JFE 2013); Muravyev, Pearson & Pollet (JF 2025); Fang, Jacobsen & Qin
(Rev. Financial Economics 2014); Sullivan, Timmermann & White (JF 1999); Cox & Peterson (JF 1994);
Savor (JFE 2012); Boehmer, Jones & Zhang (JF 2008); Kaminski & Lo (J. Financial Markets 2014);
Lei & Li (Financial Services Review 2009); Odean (JF 1998); Bauer, Cosemans & Eichholtz (JBF 2009);
de Silva, Smith & So (Review of Finance, advance access Oct 2025); Castillo & Mira Mcwilliams
(FinTech 5(1):26, MDPI, 2026-03-20).

*Working papers / Fed.* Dew-Becker & Giglio, "The decline of the S&P 500 variance risk premium,"
Chicago Fed WP 2025-17; Bogousslavsky & Muravyev, "An Anatomy of Retail Option Trading" (Aug 2024);
Beckmeyer, Branger & Gayda, "Retail Traders Love 0DTE Options… But Should They?" (2023);
Almeida, Freire & Hizmeri, "0DTE Asset Pricing" (2024); Johannes, Kaeck, Seeger & Shah,
"Expected 1DTE Option Returns" (2024).

*Index-benchmark / practitioner-quant.* Bondarenko, "Historical Performance of Put-Writing
Strategies" (Cboe, 2019) — full performance tables read from the primary PDF; Israelov,
"Pathetic Protection" (JAI 21(3), Winter 2019); Israelov & Nielsen, "Still Not Cheap"
(JPM 41(4), 2015); Israelov & Klein, "Risk and Return of Equity Index Collar Strategies"
(JAI 19(1), 2016); Ilmanen, Thapar, Tummala & Villalon, "Tail Risk Hedging: Contrasting Put and
Trend Strategies" (AQR 2020); AQR "Chasing Your Own Tail (Risk), Revisited" (2019); MSCI,
"Did hedging tail risk pay off?" (2020); Elm Wealth, "When Fear Spikes, Should You Buy?" (2026).

*Consulted and explicitly discounted.* tastytrade support documentation; Option Alpha; Schwab;
Fidelity; OIC; projectoption; TradingBlock; SoFi; OptionsPlay; Strike.money; SJ Options;
Option Samurai; iPresage; Volatility Box; DataDrivenOptions; spintwig (paywalled); ORATS blog.
These are the sources behind essentially every number in retail circulation on this topic, and
**not one of them produced a retrievable methodology, sample period, trade count, or significance
test.** That is itself a finding — see §5.

---

## 3. Claims table

Tally notation: `A/B/C` = lens A (evidence quality) / lens B (transfer & era) / lens C (cost & tax).
`H` = holds · `HC` = holds-with-caveats · `W` = weakened · `R` = refuted.
Verdict is CONFIRMED when ≥2 of 3 hold, KILLED when ≥2 of 3 weaken or refute.

### 3a. Structure (Q1)

| ID | Claim | Verdict | Tally | Source |
|---|---|---|---|---|
| BS-1 | The "protective puts bleed" evidence base is **entirely index**: PPUT vs S&P 500 TR, Jun 1986–Dec 2018, compound 6.64% vs 9.80%, Sharpe 0.33 vs 0.49, $1→$8.08 vs $20.85; AQR 5% OTM 1-mo SPX put roll −6.4%/yr, Sharpe −0.61, gross of costs | **CONFIRMED** | HC/H/HC (3-0) | Bondarenko 2019 (Cboe, primary PDF); AQR 2020 |
| BS-2 | Single-name VRP is materially **smaller** than index VRP, so BS-1's drag does not transfer at full magnitude. Mechanism: the index premium is a priced *correlation*-risk premium; index IV is driven by put buying pressure, single-name IV by call demand | **CONFIRMED — direction only. Magnitude KILLED 0/3.** | HC/HC/W (2-1) | Bakshi & Kapadia (JoD 2003); Carr & Wu (RFS 2009); Driessen-Maenhout-Vilkov (JF 2009); Bollen & Whaley (JF 2004) |
| BS-3 | Delta-hedged single-name option returns decrease monotonically in idiosyncratic vol — so options on post-selloff semis are the most expensive to own | **KILLED** | HC/W/W (1-2) | Cao & Han (JFE 2013). Killed on population: the idio-vol effect is a limits-to-arbitrage result strongest in small, illiquid, wide-spread names; mega-cap semis are among the deepest option books in existence. Also delta-hedged, and the sample ends 2009 |
| BS-4 | **No index-benchmark-tier and no peer-reviewed evidence exists on the relative merits of bear put spreads, bear call spreads, or ratio structures.** The Cboe family contains no bearish benchmark at all | **CONFIRMED (null)** | HC/H/H (3-0) | Cboe index roster |
| BS-5 | "Debit spreads when IV is low, credit spreads when IV is high" has **no sourced backing as an expected-return claim**. The vega/theta sign difference is definitional and true; nothing establishes it produces a positive expected-return differential | **CONFIRMED (null)** | HC/HC/H (3-0) | Schwab, Option Alpha, OIC, tastytrade — all assertion. The one retrievable counter-test (SJ Options) was given **zero weight** by two lenses: unaudited vendor, SPX, 2005–2015 |
| BS-6 | **Buying puts when IV is already high is worse than when IV is low** — delta-hedged 5% OTM index puts by VIX decile: −1.0% (lowest) to −3.8% (highest), 1996–2014 | **KILLED** | W/W/W (0-3) | Israelov & Nielsen (JPM 2015). Killed unanimously: the object is a **daily delta-hedged** position, which strips out precisely the directional payoff a bear structure exists to own; ~2/3 of the sample predates the BS-9 break; the same paper's own CIs (BS-7) are wide enough to swallow the entire gradient; and it is 10 global *indices*, zero single names |
| BS-7 | High-IV entry is a **worse-mean / fatter-right-tail** trade, not a pure mistake — the ex-post VRP band widens from ~5pp to ~19pp across VIX deciles | **CONFIRMED — as a variance property, not a discovery** | HC/HC/W (2-1) | Same paper. Two lenses note this is close to mechanical: dispersion of (IV − subsequent RV) scales with the vol level by construction. The *numbers* are index-scoped and are not quotable at single-name level |
| BS-8 | What matters is IV vs **subsequently realized** vol, not the IV level; the supported single-name version is IV vs the stock's own historical vol, not IV rank | **KILLED (second limb)** | HC/W/W (1-2) | First limb is an identity (the VRP is *defined* that way) — tautology, not a finding. The Goyal & Saretto endorsement is killed: 1996–2006, a *cross-sectional delta-neutral straddle sort*, concentrated in small illiquid names, never tested against IV rank. Dismissing IV rank is **unsupported, not refuted** |
| BS-9 | The S&P 500 variance risk premium **broke down around Aug 2012**; option alphas have been statistically indistinguishable from zero since | **CONFIRMED** (dissent noted) | W/HC/HC (2-1) | Dew-Becker & Giglio, Chicago Fed WP 2025-17. **Conflict to surface:** lens A notes this sits in unreconciled tension with BS-1's own AQR figure of ~2.0%/yr PPUT drag over Jul 2011–Jun 2019. Both cannot be right at full strength |
| BS-10 | Defined-risk **financing does not neutralize the drag** — collar decomposition: long put −1.6%/yr, short call +0.6%/yr, recovery <40% | **KILLED (as applied to a bear vertical)** | W/R/HC (1-2) | Israelov & Klein (JAI 2016). Killed on mechanism, and this is the run's most useful structural correction: a collar finances by selling an OTM **call** — the low-IV wing, capping the *opposite* tail. A bear put spread finances by selling a lower-strike **put** — the high-IV wing, in the *same* tail. The collar case is close to a worst case for financing and does not govern a vertical |
| BS-11 | A put **ratio** spread (long 1, short 2 further) is **not defined risk** and fails the sleeve's hard constraint; only the **backspread** is. No published evidence for either | **CONFIRMED** | H/H/H (3-0) | Definitional. Lens C adds two independent kills for the ratio: retail margin on the naked short leg would dwarf $2,000, and most IRA agreements prohibit it outright |
| BS-12 | A **collar is not a bear structure** — it is a hedged-long overlay, i.e. FW-5.5 management, and does not belong in the sleeve's candidate set | **CONFIRMED** | HC/H/H (3-0) | Definitional (graded as a taxonomy decision, not a finding) |
| BS-13 | Under standard equity put skew, **both** bearish verticals sell the higher-IV leg and buy the lower-IV leg, so skew works for the bearish trader either way | **KILLED** | W/R/R (0-3) | Killed three ways: (i) it conflates a *price* with an *edge* — the higher IV on the lower strike compensates a higher probability-weighted payoff, and capturing it only helps if skew is *over*priced, which BS-16 says is not established; (ii) single-name call-side demand routinely produces an upward-sloping call wing on high-growth semis, which can **reverse** the sign for a bear call spread; (iii) at 1–3 vol points the pickup is roughly the bid-ask cost of the leg used to harvest it |

### 3b. Strike / delta (Q2)

| ID | Claim | Verdict | Tally | Source |
|---|---|---|---|---|
| BS-14 | **There is no published evidence for any delta band for buying puts** or for strike selection on a bearish structure. Circulating conventions contradict each other (~0.60Δ ITM from one vendor citing unpublished "our research"; 0.20Δ traced to a theta snapshot for *selling* SPX credit spreads with no backtest at all) | **CONFIRMED (null)** | HC/H/H (3-0) | Lens A's refinement: the exact statement is "no evidence for a delta **band**" — BS-15 does supply weak directional guidance |
| BS-15 | Theory and evidence point **away from far-OTM** for a buyer: expected put returns increase in strike (Coval & Shumway theorem); realized SPX put returns −56.8%/mo at K/S=0.94 vs −19.0%/mo at K/S=1.02; single-name lottery-skewness sort says far-OTM is the worst thing to own | **CONFIRMED — direction only; every magnitude stripped** | HC/HC/HC (3-0) | Coval & Shumway (JF 2001); BCJ (RFS 2009); Boyer & Vorkink (JF 2014). Each lens removed a different prop: Coval-Shumway is a theorem about the *market* pricing kernel (clean for index, weak for idiosyncratic single names); BCJ is SPX 1987–2005 and era-dead; Boyer-Vorkink is ~92–93% explained by moneyness, so it restates the effect rather than independently confirming it. BCJ's −56.8%/mo is a *naked* put held to expiry and cannot be read as a vertical's expected return |
| BS-16 | **"OTM index puts are overpriced" is not statistically established even at index level** — the 6% OTM average put return has p = 8.1% vs Black-Scholes and 24.1% vs Heston; the 5–95% simulated band is −65% to +28%; and the sign flips across subperiods (−85.5%/mo 1995–2000 vs +67.2%/mo 2000–2003 on the same strike) | **CONFIRMED** | H/HC/H (3-0) | BCJ (RFS 2009). The best-sourced claim in Q2, and it materially undercuts BS-15 |
| BS-17a | Costs push against deep-OTM strikes independently of expected returns | **CONFIRMED** | H/W/H (2-1) | BCJ: ATM index option spreads 3–5% of option price, ~10% deep OTM |
| BS-17b | "Single-name semiconductor option spreads are wider than index" | **KILLED** | W/W/H (1-2) | Unsourced, and contestable-to-false for NVDA/AMD-class chains, which are penny-quoted and among the deepest option books that exist. Also: quoted spreads badly overstate realized execution cost |

### 3c. DTE / tenor (Q3)

| ID | Claim | Verdict | Tally | Source |
|---|---|---|---|---|
| BS-18 | **"Theta accelerates in the last 30 days" is an ATM-only Black-Scholes identity** (θ ∝ 1/√T). It does not hold for OTM options, and no study identifies 30, 21, or 45 days as a breakpoint for a *long* position | **CONFIRMED** | H/H/H (3-0) | Mathematics + a credible null |
| BS-19 | The best-sourced statement on tenor is **conditional, not a number**: the payoff requires getting both entry timing *and* expiry-to-drawdown-length alignment right, and getting either wrong severely weakens the option | **CONFIRMED — licenses no number** | HC/HC/HC (3-0) | Israelov (JAI 2019). Lens B's caveat matters: it assumes a drawdown you are *protecting against*, not one you are betting on |
| BS-20 | Very short-dated is worse: 0DTE annualized VRP up to 4× the one-month horizon; 0DTE put returns negative especially OTM | **KILLED (for transfer)** | W/R/HC (1-2) | Almeida-Freire-Hizmeri 2024. SPX 0DTE post-May-2022 is a dealer-gamma/intraday-flow phenomenon with **no single-name analogue** — single names have no daily expiries. Lens A also flags that annualizing a sub-daily premium by ~252 is exactly the unit inflation that makes such comparisons unreliable |
| BS-21 | **No evidence of any tier exists for a DTE choice for a single-name directional bearish structure.** Every published (delta × DTE) sweep is SPX/SPY | **CONFIRMED (null)** | H/H/H (3-0) | — |

### 3d. Entry trigger (Q4)

| ID | Claim | Verdict | Tally | Source |
|---|---|---|---|---|
| BS-22 | Momentum's **short leg has its worst expected returns in exactly the "panic state"** — after market declines with high vol — and crashes are contemporaneous with rebounds. This describes the state in which a discretionary bear entry is made | **KILLED (as applied)** | W/HC/W (1-2) | Daniel & Moskowitz (JFE 2016). The paper is excellent; the *mapping* is the overreach, and this is the run's most counter-intuitive result. (i) The panic state is defined at **market** level — one semi down 15% in an otherwise healthy tape is not a Daniel-Moskowitz panic state. (ii) A mega-cap semi that has fallen 15% off a parabolic run is typically still a **12-month momentum winner**, not a loser-leg constituent. (iii) The crash mechanism is the *unbounded convex* loss of a short in a rebound — which a defined-risk vertical caps by construction |
| BS-23 | Moving-average bearish triggers have no surviving support; the BLL rules failed out of sample and the **sell** signals specifically produced positive returns 1987–2011 | **CONFIRMED** | HC/HC/H (3-0) | Fang, Jacobsen & Qin (2014). **Already in the corpus as HLD-1 — cited as consistent, not re-imported as a new finding.** Index-only; 2011–2026 untested |
| BS-24 | Volatility-regime triggers are **contrarian or null, not bearish**: VIX term-structure backwardation predicts positive subsequent S&P returns; Sharpe differences across VIX-conditioned rules are 0.03–0.09 against a standard error of ≥0.17 | **KILLED as affirmative evidence; the NULL survives** | W/W/H (1-2) | One MDPI-tier journal plus an asset-manager blog — neither should move a decision, and a peer-reviewed literature runs the other way (Moreira & Muir JF 2017, contested by Cederburg et al. JFE 2020). **What survives: no VIX-based bear trigger is supported in either direction.** Also, VIX is not a single name's own IV regime |
| BS-25 | After a large one-day decline the short-horizon base rate is a **bounce**, and it is mostly bid-ask bounce/illiquidity rather than overreaction | **KILLED (era-dead)** | W/R/H (1-2) | Cox & Peterson (JF 1994), sample Jan 1963–Jun 1991. The bid-ask-bounce mechanism the authors identify is an artifact of eighth-tick specialist quoting that decimalisation eliminated; the authors themselves report no reversals on average after Oct 1987 and localise the effect to small illiquid firms. **The modern base rate is unknown, not "a bounce."** |
| BS-26 | The reversal result does not apply to high-turnover large caps — the top turnover decile shows short-term *momentum* | **UNRESOLVED** | W/HC/HC (2-1 hold) | Marked unresolved despite a 2-1 hold: the citation could not be verified (no author, title, or sample period recovered), and lens A names a canonical peer-reviewed result pointing the **opposite** way (Avramov, Chordia & Goyal, JF 2006, attributes short-horizon reversal precisely to *high*-turnover stocks). Not usable until the citation is resolved |
| BS-27 | After a major single-stock shock, information-driven shocks are followed by **drift**, no-information shocks by **reversal** | **KILLED (as operational)** | HC/W/W (1-2) | Savor (JFE 2012). The finding is real; it cannot be operationalised. No shock threshold, event window, sample period, or drift magnitude was retrievable — and the conditioning variable is the sign of *analyst recommendation revisions*, which arrive **after** the shock, so it cannot classify a shock at the moment of entry |
| BS-28 | **There is no evidence-backed entry-timing trigger for initiating short delta on a single name.** The only single-name bearish signals with peer-reviewed support (short interest / days-to-cover, negative PEAD) are cross-sectional *selection* signals, not timing signals, and both are eroded by costs — 162 anomalies average 0.15%/mo gross falling to 0.02%/mo after borrow fees | **CONFIRMED** | HC/H/H (3-0) | Muravyev, Pearson & Pollet (JF 2025); Boehmer, Jones & Zhang (JF 2008). Two lenses correct the cost channel: a put buyer pays no borrow directly, but an expensive borrow is embedded in the put price via put-call parity, so the erosion reaches the buyer through premium rather than around it. 0.02%/mo ≈ **$14/yr** on an illustrative $6,000 of sleeve risk |
| BS-29a | **Reducing exposure beats buying protection**: 36.5% SPX + 63.5% cash matched PPUT's 2.5% compound annualized excess return with materially better drawdowns (worst-1% 250-day −20.9% vs −32.1%), better 97–100% of the time | **CONFIRMED** | W/HC/HC (2-1) | Israelov (JAI 2019); MSCI 2020. Index. Lens C's tax correction: the index studies model a *tax-free* reallocation; the cheap equivalent in a taxable options book is not selling LEAPs (which realises gains) but **declining to roll short puts**, which is genuinely near-zero-cost |
| BS-29b | Hedges initiated *reactively* underperform *systematic* hedges | **KILLED** | — | Lens A: Israelov tested a **systematic always-on** roll against static exposure reduction. He did not test reactive initiation. The finder for Q6 independently flagged the same gap: **no study designs a reactive-vs-systematic hedging comparison.** The claim has no source |

### 3e. Exit discipline (Q5)

| ID | Claim | Verdict | Tally | Source |
|---|---|---|---|---|
| BS-30 | The income side's own **50–60% capture band rests on undocumented proprietary backtests** — no published methodology, sample, trade count, or significance test — and independent practitioner replication finds hold-to-expiry had the best Sharpe | **CONFIRMED (as a debunk)** | HC/H/H (3-0) | Lens A's caveat: the "replication" is itself an unaudited blog, so this establishes the band is *unsupported*, not that hold-to-expiry is better. Consistent with §4f, where the 50%-profit short roll is already carried as an **unverified keeper** |
| BS-31 | **There is no analogous evidence base for a long-premium / debit-spread profit target.** ORATS treats it as an open parameter grid (+25/+50/+75/+100/+150/+300%) and publishes no recommendation; every "take 50–75% on a debit spread" figure in circulation is uncited | **CONFIRMED (null)** | HC/H/H (3-0) | — |
| BS-32 | **No evidence supports adding a stop to a defined-risk position** — the structure already bought the variance reduction at entry | **CONFIRMED — but for structural reasons only; the cited empirical props are killed** | W/HC/H (2-1) | Kaminski & Lo (2014) and Lei & Li (2009) should both be **dropped as support**: lens B, wrong era and wrong exchange universe (NYSE+AMEX excludes most of the framework's Nasdaq-listed universe); lens A, more seriously, Kaminski-Lo's theorem depends on the underlying having **positive drift**, and a long-premium position has negative drift — under which the same logic implies a stop could *help*. **That inversion is an open question, recorded in §7** |
| BS-33 | The one exit rule with genuine single-name, modern, cost-inclusive support is a **time/event stop, not a percentage**: single-name option positions continue to underperform by ~9% over the two weeks *following* a high-expected-volatility announcement (t = 8.26), attributed partly to failing to close resolved positions | **CONFIRMED — as a documented decay pattern, explicitly NOT a validated rule** | W/HC/HC (2-1) | de Silva, Smith & So (Rev. Finance 2025). Lens A's dissent is load-bearing and is carried into the recommendation: **no exit rule was tested.** The paper documents a return pattern in held positions; it does not backtest a catalyst-resolution stop against alternatives |
| BS-34 | "Any mechanical exit adds value" is unsupported and may invert — the winners retail sold subsequently outperformed the losers they kept | **KILLED** | W/R/W (0-3) | Odean (JF 1998), 1987–1993, one broker, **stocks**. Killed on instrument: a stock has unbounded upside and no expiry; a debit spread has a hard profit cap and a decaying carry, so the early-close calculus is structurally different. It also asserts the opposite retail bias to BS-33 without reconciliation |

### 3f. The null result (Q6)

| ID | Claim | Verdict | Tally | Source |
|---|---|---|---|---|
| BS-35 | **Retail loses 5–9% on average on single-name equity option trades around earnings, 10–14% for high-expected-volatility announcements**, via three channels: overpaying vs realized vol, bid-ask spreads, and sluggish exit | **CONFIRMED — and narrowed** | HC/H/H (3-0) | de Silva, Smith & So (Rev. Finance 2025). Single-name, modern, clientele-tagged, costs modelled — the strongest source in the whole run. **Two lenses narrow the population:** it measures retail trades *around earnings*, in aggregate, dominated by single-leg lottery-style longs. Neither is what this sleeve is |
| BS-36 | Retail option losses trace to "poor market timing that results from **overreaction to past stock market returns**," with gambling and entertainment dominating hedging as motives | **CONFIRMED (2-1); the "exact behavioural signature" mapping KILLED** | HC/W/H (2-1) | Bauer, Cosemans & Eichholtz (JBF 2009). One Dutch discount broker, 2000–2006, dominated by the dot-com bust; wrong country, era, and cost regime. The paper's timing result concerns reaction to *aggregate market* returns, not single-name selloffs |
| BS-37 | Retail positions requiring an upfront payment generate significantly negative returns; performance is worst in high-IV contracts and high-IV times; 60% of daily retail 0DTE losses come from put purchases | **KILLED (for transfer)** | W/R/HC (1-2) | Beckmeyer et al. 2023. SPX **0DTE**, Jan 2021–Sep 2023. Index *and* one-day tenor — two transfer failures. "Poor in high-IV contracts" was doing real work in the anti-timing argument and must be removed from it |
| BS-38 | Counterweight: defined-risk **multi-leg beats single-leg** for retail — median margin-adjusted return +3% for put spreads vs negative for the median single-leg | **KILLED** | W/R/R (0-3) | Same paper, same scope defect — **symmetry requires the same treatment as BS-37: you cannot discard the negative on scope and keep the counterweight.** Also a denominator artifact: "margin-adjusted" divides by margin requirement, not capital at risk, which structurally flatters multi-leg. At the illustrative $2,000 cap, +3% is ~$60/trade against ~$165 of friction |
| BS-39 | Counterweight: retail option losses may be small — $15bn of trader-level data shows "relatively small losses despite wide bid-ask spreads" | **KILLED (as a counterweight of equal standing)** | W/HC/W (1-2) | Bogousslavsky & Muravyev (2024). 5,182 self-selected users of a **trade-journalling product** — people who pay to track their own performance are close to the least representative retail population available, and the sample conditions on exactly the discipline BS-35/36 say retail lacks. Bounds the worst case; does not rebut BS-35 |
| BS-40a | Single-name IV **measurably mean-reverts but is not exploitable**: >65% of the 100 most-traded US equity chains show significant mean reversion (list includes AAPL, AMD, MSFT, MU, QCOM), yet backtests of six delta-neutral strategies built on it "did not yield consistent profitability or statistically significant outperformance" — the authors conclude elevated option prices are "consistent with equilibrium compensation for volatility risk rather than evidence of market inefficiency" | **CONFIRMED — the NULL is the usable part** | W/HC/H (2-1) | Castillo & Mira Mcwilliams, FinTech 5(1):26 (2026-03-20). Lens A discounts the venue (MDPI, minimal review) and notes the mean-reversion half is near-definitional. All three agree the tested strategies were **delta-neutral**, so nothing transfers directly to a directional structure |
| BS-40b | Single-name IV spike half-life ≈ **21 days** | **UNRESOLVED** | W/HC/H (attacked by 2 of 3) | Lens B: Feb 2018–Mar 2023 is likely COVID-dominated. Lens A: overlapping-observation and small-sample bias on an AR(1) half-life. Lens C: operationally useful if true. **Do not carry as a constant** |
| BS-41 | **The behavioural argument — "having a hedge helps me stay disciplined" — has no quantified support at any tier.** Every source asserting it is brokerage or product-marketing content with no data | **CONFIRMED (null)** | HC/HC/H (3-0) | Lens A's correction: drop the Bauer prop — that hedging was a minor *motive* among Dutch retail in 2000–2006 says nothing about whether a hedge *functions* as a commitment device for this investor. The absence stands on its own |
| BS-42 | Synthesis: the case against the sleeve splits into a **pricing leg** (index-contaminated, overstated) and an **execution leg** (single-name, modern, cost-inclusive, binding) | **CONFIRMED — with three amendments** | W/HC/HC (2-1) | Amendments adopted: (1) "BS-2 halves it" is **not licensed** — no lens would let that magnitude travel from a 1991–95, 25-stock, delta-hedged sample; two lenses say treat the single-name pricing edge as **≈ zero in both directions**, which is stronger and cleaner. (2) "Largely unrebutted" overstates: strip BS-36, BS-37, BS-38 and BS-34 and the execution leg reduces to essentially **one research programme**. (3) Lens A's double-standard critique is adopted in full — see §6 |

---

## 4. What survives at single-name scope without an index caveat

Only these may be stated to the user as findings about a single-name book, unqualified:

- No benchmark-tier or peer-reviewed evidence exists on any bearish structure (BS-4).
- A put ratio spread is not defined risk and fails the sleeve constraint; a backspread is; neither is studied (BS-11).
- A collar is not a bear structure (BS-12).
- No evidence exists for any delta band on a bought put or a bearish strike (BS-14).
- Theta acceleration is an ATM-only identity; no DTE breakpoint exists for a long position (BS-18).
- No DTE evidence exists for single-name bearish structures (BS-21).
- No evidence-backed single-name bearish *timing* trigger exists; the selection signals that do exist are cost-eroded to ~$14/yr at the illustrative caps (BS-28).
- No evidence base exists for any long-premium profit target (BS-31).
- Retail loses 5–9% per single-name option trade around earnings, 10–14% on high-vol announcements (BS-35) — with the population caveat.
- Far-OTM is directionally the worst thing to buy (BS-15, direction only).
- The 50–60% capture band on the income side is itself undocumented (BS-30).

Every other confirmed claim carries a mandatory index or era caveat.

---

## 5. Recommended entry rules — proposals for the user, not settled constants

**Nothing in §3 licenses a strategy constant.** What follows is therefore split into three tiers,
and the tier is part of the recommendation. Nothing here should enter `FRAMEWORK.md` as a
threshold, and nothing here has been signed off.

### Tier 1 — evidence-backed (may be stated as findings)

**R-1. Exclude the put ratio spread and the collar from the candidate set.** The ratio fails the
defined-risk constraint outright (BS-11, 3-0) — and independently fails on retail margin and on
most IRA agreements. The collar is FW-5.5 management on a held long, not a directional position
(BS-12, 3-0). `bear_sleeve` already excludes overwrites; this confirms the design.

**R-2. Do not buy far out-of-the-money.** The only surviving directional guidance on strike is
that expected returns for a *buyer* deteriorate as you go further OTM (BS-15, 3-0 on direction),
and costs are worst there too (BS-17a). **No band follows from this** — it is an ordering, not a
number, and BS-16 (3-0) says even the index version is not statistically established.

**R-3. Do not use "IV is high" as a reason either to prefer a credit structure or to stay out.**
BS-5 (3-0) kills the folklore as an expected-return claim; BS-6 (0-3) kills the one quantitative
study behind "buying into rich vol is worse" — it is a delta-hedged index result that strips out
the directional payoff. BS-8 (1-2) additionally shows that the supported version of "vol is rich"
is a *relative* signal that was never tested against IV rank. **The framework's existing IVP
floors (`_IVP_FLOOR_DEFAULT=50` / `_IVP_FLOOR_SEMIS=66`, §4c) are a SELLING gate and must not be
inverted into a buying gate.** Nothing supports that inversion.

**R-4. Do not attach a stop-loss to a defined-risk bear position.** The variance reduction a stop
buys is already bought at entry by the structure (BS-32, 2-1) — and stopping out means crossing
the bid-ask on a low-priced option, which is the worst possible moment to trade. Note the live
dissent in §7.

**R-5. Do not import the income side's 50–60% capture band.** No analogue exists for long premium
(BS-31, 3-0), and the income-side band is itself undocumented (BS-30, 3-0; already carried in
RESEARCH §4f as an unverified keeper). Importing it because it rhymes is exactly the
author-guessed constant FW-8.6 exists to prevent.

### Tier 2 — proposals derived from cost arithmetic, NOT from evidence

These are analysis, not findings. They are offered because the evidence base is silent and
*something* has to be decided — but they must be labelled as house reasoning wherever they appear.

**R-6. Minimise round trips.** Round-trip friction is the one term in this sleeve's P&L that is
large, certain, and entirely under the user's control. It follows that fewer, longer-dated positions
dominate more, shorter-dated ones — which cuts *against* the 30–45 DTE income convention, not with
it. This is a cost argument. There is no tenor evidence (BS-21, 3-0).

**R-7. Restrict the sleeve to the most liquid chains in the universe.** The NVDA/AMD/MU tier —
not the CRDO/COHR tier. Note that BS-17b (the claim that single-name semi spreads are wider than index)
was **killed 1-2** for mega-caps, so this is about the *tail* of the universe, not the head.

**R-8. Run the sleeve in a taxable account, never a retirement account.** In a taxable account a
loss is a short-term capital loss offsetting the income book's short-term gains, so ordinary-rate
offset absorbs roughly a third of the bleed. In an IRA there is no offset at all: a dollar lost is
a dollar of permanently destroyed retirement capital. Same trade, materially different after-tax
cost. This is the cleanest actionable output of the entire run.

**R-9. Set a turnover budget before setting anything else.** See §6 — turnover, not structure or
strike, is the decisive variable.

### Tier 3 — explicitly UNRESOLVED (state as unresolved; do not fill in)

| Question | Status |
|---|---|
| **Which structure** (long put vs bear put spread vs bear call spread) | **No evidence exists** (BS-4, 3-0). The two arguments usually offered — "financing helps" and "skew helps" — were both killed (BS-10 1-2, BS-13 0-3). A long put is cheaper to *trade* (2 crossings vs 4) but costs more premium per unit of exposure. Genuinely open |
| **What delta** | **No evidence exists for a band** (BS-14, 3-0). Only R-2's direction survives |
| **What DTE** | **No evidence exists** (BS-21, 3-0). The "theta accelerates" rationale is ATM-only (BS-18, 3-0) |
| **What entry trigger** | **No evidence exists** (BS-28, 3-0). And critically — see §6 — nothing that survived says post-selloff entry is systematically *bad* either |
| **When to take it off** | Only BS-33's catalyst-resolution *pattern*, and it is a documented decay, not a tested rule |

---

## 6. Bottom line on Q6 — is a small retail bear sleeve worth having?

**Blunt version: the case against it is much weaker than the folklore, and the case for it is
empty. On the evidence this is a discretionary position with zero demonstrated edge and a
certain, quantifiable cost — which makes it a paid option on the user's own judgment, not a strategy.**

Six things, in order of how much they should move the decision.

**(1) The standard argument against it did not survive.** "Long puts bleed, so a bear sleeve is a
drag" rests on PPUT, CLL, and the AQR put roll — all index (BS-1, 3-0), all measuring a
*systematic always-on overlay on a long book*, not a discretionary directional position. Three
separate lenses refused the transfer. The mechanism that makes index puts expensive is a priced
correlation-risk premium that single names largely do not carry (BS-2, direction confirmed) — and
at index level the premium has itself been statistically indistinguishable from zero since ~2012
(BS-9, 2-1). Even the foundational "OTM puts are overpriced" result is not statistically
established (BS-16, 3-0). **The pricing case against the sleeve should be treated as approximately
zero, not merely halved.** That is a real correction to the prior this project was carrying.

**(2) "Hedging after the drop is systematically bad" specifically did not survive.** This was the
crux the run was commissioned to settle, and the answer is not what the intuition predicts:
- BS-6, the only quantitative study behind it, was **killed 0-3** — delta-hedged index puts strip
  out the directional payoff a bear structure exists to own.
- BS-22, the momentum-crash argument, was **killed 1-2** — the panic state is defined at *market*
  level, a semi down 15% off a parabolic run is usually still a 12-month momentum *winner* rather
  than a loser-leg name, and the unbounded-rebound tail that destroys momentum shorts is precisely
  what a defined-risk vertical caps.
- BS-25, "you're fighting a bounce," is **era-dead** — the mechanism was bid-ask bounce under
  eighth-tick quoting, eliminated by decimalisation, and the authors report no reversals on average
  even after 1987.
- BS-29b, "reactive hedging underperforms systematic hedging," has **no source at all** — the AQR
  paper usually cited tested a systematic roll, not reactive initiation, and the Q6 finder
  independently confirmed no study designs that comparison.

So: entering after a selloff has begun is **untested, not condemned.** That is a weaker claim than
"it's fine," and a much weaker claim than "it's bad." It is the honest one.

**(3) But there is no positive case either.** Every entry-rule question came back unresolved
(§5 Tier 3). No structure is supported, no delta band exists, no DTE is supported, no trigger
exists, no profit target exists. And the closest thing to a direct test — single-name IV
mean-reversion strategies on the 100 most-traded US chains, 2018–2023, a list that includes MU,
AMD and QCOM — produced **no consistent profitability** (BS-40a). The paper's own conclusion is
that elevated option prices reflect equilibrium compensation, not exploitable inefficiency.

**(4) With gross edge indistinguishable from zero in both directions, the sleeve's expected return
IS its transaction cost.** This is the load-bearing arithmetic and it should be stated plainly.
Lens C's bottom-up estimate at the illustrative caps: a two-leg round trip on a $2,000-max-loss position runs
roughly **$115–215, or about 8% of the capital at risk**. Bracketed independently by BS-35's
top-down 5–9% per trade — the two numbers agree because they are measuring the same thing.

> **These are estimates, not measurements, and must not become constants.** Lens C did not pull
> live chains; the per-contract slippage on ARM/CRDO/COHR could be off by 2× either way; the
> annual figure scales almost linearly with an *assumed* turnover; and the tax rate is assumed.
> The *ratio* — roughly 8% of capital at risk per round trip — is the durable part.

**(5) Which makes turnover, not structure, the decisive variable.** At 3 slots cycling every 45
days (~24 trades/yr) the friction is on the order of 2% of the whole account annually. At 6
trades/yr it is closer to 0.5%. **Same caps, same structures, a 4× difference in what the sleeve
costs.** No entry rule in this report matters remotely as much as that choice, and it is the one
parameter the user can set today without any evidence at all.

To be neutral, the sleeve would need to earn its friction back on the illustrative $6,000 of risk capital — on the
order of a 50% annual return on risk in the base turnover case. Nothing in this corpus supports
anything within an order of magnitude of that.

**(6) The honest caveats on the case against — stated because they are real.**
- The execution case (BS-35) is **one research programme**, and its population is retail trades
  *around earnings*, in aggregate, dominated by single-leg lottery longs. A rules-based,
  defined-risk, capped, non-earnings-anchored vertical is arguably not that population. Lens A
  named this the run's most dangerous single point of failure, and it is right: applying a
  standing "index doesn't transfer to single names" rule while silently accepting
  "retail-aggregate-around-earnings transfers to a capped rules-based sleeve" is a **double
  standard**. It is flagged here rather than resolved.
- The behavioural argument — that a bear sleeve lets a trader act sensibly in a falling
  market — has **no quantified support at any tier** (BS-41, 3-0). Every source asserting it is
  product marketing. That does not make it false. It makes it an untested hypothesis being asked
  to justify a measurable cash cost.

**What this adds up to.** A bear sleeve is defensible as a **deliberate, capped, low-turnover
behavioural expense** — a known price paid for the ability to act in a drawdown rather than sit
through it. It is not defensible as an expected-value-positive sleeve, and the framework should
not describe it as one. The caps already set are doing the real work; they bound a cost that
the evidence says is the sleeve's whole story. If the user wants the strongest single change this run
supports: **set the turnover budget, and put the sleeve in a taxable account.**

---

## 7. Open questions / research debt

What a follow-up pass would need to close, in priority order.

1. **The double standard (blocking).** Is a rules-based, capped, defined-risk, non-earnings
   position actually the population de Silva/Smith/So measured? Their data is clientele-tagged by
   trader, not by strategy. Without an answer, the single strongest claim against the sleeve
   (BS-35) cannot be sized. **Everything in §6 point (6) hinges on this.**
2. **The reactive-vs-systematic hedging comparison does not exist.** No study designs it. This is
   the exact question FW-8.6 needs answered and the literature is silent — an in-house test
   against the user's own fills may be the only route.
3. **Structure choice is completely open.** Both standard arguments died (BS-10, BS-13). A direct
   comparison of a long put vs a bear put spread vs a bear call spread on single-name semis, net
   of realistic spreads, exists nowhere. Note the specific sub-question BS-13 raised: does the
   call-side smile on high-growth semis actually invert the skew sign for a bear call spread? That
   is checkable from the Polygon chain snapshot (per-contract IV is available).
4. **BS-26 must be resolved before any use.** The turnover/reversal interaction is cited to an
   unverifiable 2024 paper and a canonical JF result (Avramov, Chordia & Goyal 2006) points the
   other way. Until settled, the "do post-selloff semis bounce or continue?" question is genuinely
   unknown, not answered either way.
5. **The stop-loss inversion (BS-32 dissent).** Kaminski & Lo's "stops always cost you" theorem
   assumes positive drift. A long-premium position has negative drift. Does the same logic imply a
   time-based stop *helps* a long-premium position? Nobody appears to have asked.
6. **BS-9 vs BS-1 conflict.** The Chicago Fed paper says index option alphas have been zero since
   ~2012; AQR reports a ~2.0%/yr PPUT drag over 2011–2019. Both are cited here; they cannot both
   be right at full strength. Unreconciled.
7. **The single-name IV spike half-life (BS-40b).** ~21 days is the only number in this corpus
   that would be operationally useful for tenor choice, and it was attacked by two of three lenses
   (COVID-dominated sample; overlapping-observation bias). It needs a clean estimate, ideally on
   *unscheduled* selloffs — noted separately below.
8. **The IV path after an unscheduled single-name crash is unstudied.** Every IV-crush study found
   is built on *scheduled* events (earnings, FOMC). This sleeve's entries come after unscheduled sector
   selloffs. The finder could locate zero measured evidence on this case — a complete gap, and it
   is the exact case FW-8.6 must handle.
9. **Nobody has decomposed a long put's post-decline P&L into delta vs vega**, or measured how
   much of it reverses on a bounce. Conceptual pedagogy only. Directly relevant to structure choice.
10. **Live cost measurement.** Lens C's friction estimate is bottom-up and did not use live chains.
    A single measured round trip on each candidate name would replace the largest assumption in
    §6 with a number.

---

## 8. Caveats

Three of six finders reported repeated 402/403 or unparseable-PDF failures on SSRN, Wiley,
ScienceDirect, NBER and JFE, so a minority of claims rest on publisher abstract pages or clearly
attributed secondary summaries rather than full text; those are flagged in §3 where load-bearing.
The session's web-search budget was exhausted during the finder pass, so the verifier panel
reasoned primarily from the assembled evidence plus targeted fetches rather than fresh searches.
The PPUT/Cboe performance tables, the Castillo & Mira abstract and discussion, the Bogousslavsky &
Muravyev abstract, and the AQR "Pathetic Protection" framing were read from primary documents by
the synthesis agent directly. **No constant in this report has been approved; nothing here has
been propagated to `FRAMEWORK.md`, `bookrisk.py`, or memory. Research synthesis only — no trade
recommendation, timing, or price target.**
