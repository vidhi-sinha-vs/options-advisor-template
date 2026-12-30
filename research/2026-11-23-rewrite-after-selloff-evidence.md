# Re-writing covered calls after a selloff or into a rebound, 2026-11-23: no timing rule is evidence-backed; the cost and the mechanism are

Run: 2026-11-23, deep tier, `wf_4f3217ed-31c` (102 agents, 0 errors; 5 angles, 18 sources fetched, 78 claims extracted, 25 adversarially verified 3-vote: 21 confirmed / 4 refuted / 0 unadjudicated; 7 dropped on budget; synthesis intact).
Refresh-by: 2027-02-23 (or when a conditional-overwriting study, a single-stock post-shock volatility-premium study, or a 2020/2022-inclusive buy-write benchmark update surfaces).
Decision served: prompted by the NVDA covered-call gate rejecting on a +31% rebound day following a ~40% twenty-session decline — whether FRAMEWORK.md can carry an evidence-backed rule for when and how to resume call-writing after a sharp selloff. One question only — the 10/30 run (`research/2026-10-30-drawdown-strategy-evidence.md`) asked seven and found nothing on this one.
Distilled into `skills/options-advisor/reference/RESEARCH.md` §4v (RW-1..RW-7).

## Summary

No verified source tests covered-call returns conditioned on trailing return, drawdown depth, days since a crash, or a rebound day, and none tests suspending or resuming writing against always-on writing. No source tests a numeric threshold of any kind. So a timing, strike-distance or coverage RULE would be a judgment call, not a finding. What the record does support: index-level magnitudes for the capped-rebound cost; the principle that a call-writer is paid only when implied volatility exceeds what is then realized (which is the test the framework already runs); a peer-reviewed mechanism for why writing loses when a move continues; and thin single-stock evidence that a news-driven extreme move in a large, institutionally held stock leans toward continuation, not reversal.

## Findings (confidence, vote)

**RW-1 · Timing — NO EVIDENCE (medium, 3-0 on four claims, 2-1 on one).** None of the sources reached (Cboe BXM / BXMD factsheets, Wilshire 2019, Israelov–Nielsen FAJ 2014 and 2015, Israelov–Klein–Tummala 2017, Israelov–Nielsen–Villalon 2017, Doshi–Jacobs–Sert, Martin–Wagner 2016) conditions overwriting on a prior decline or tests a conditional rule. One practitioner blog offers an "IV Rank > 50" rule with no sample, asset or source. This is an absence across what the run reached, not proof no study exists.

**RW-2 · The rebound cost at index level is large (high, 3-0 ×3).** Always-on S&P 500 buy-writes versus the index total return: BXM (at-the-money) 2019 15.7% vs 31.5%; 2020 −2.8% vs +18.4% (21.2 points behind in the year of the March-2020 crash and V-shaped recovery); 2021 20.5% vs 28.7%; 2023 11.8% vs 26.3%. BXMD (30-delta) 2019 23.0%; 2020 6.2% (12.2 points behind); 2023 19.8% (6.5 points behind). Mar-2009–Jan-2018: BXMD 14.9% vs 18.8% annualized. Index-provider and sponsor research, gross, back-tested before BXMD's 2015 launch; calendar-year or regime figures, not the weeks after a crash.

**RW-3 · The cushion was real but modest, and index-level drawdown recovery was not slower for 30-delta writing in 2008–09 (medium, 2-1 / 3-0).** Nov-2007–Feb-2009 regime: BXMD −34.2% vs −41.4% (probably annualized regime returns); BXMD's maximum drawdown recovered by Jan-2011 vs Mar-2012 for the S&P 500. 2022: BXM −11.4%, BXMD −16.1% vs −18.1%. 2018: BXM −4.8% vs −4.4% (no cushion).

**RW-4 · Strike distance and coverage — one coarse comparison, nothing on partial coverage (medium, 3-0 ×4).** The 30-delta index gave up less than the at-the-money index in rebound years (2020: 12.2 vs 21.2 points behind; 2023: 6.5 vs 14.5; 2019: 8.5 vs 15.8) and cushioned less in 2022 (2.0 vs 6.7 points). That comparison is this run's arithmetic on verified calendar-year figures, not a test either source reports. Nothing tests 2% / 5% OTM or 10-delta writing in recoveries, and NO evidence was found on partial overwriting (25–50% of a position) in any regime. Related structural point (Israelov–Nielsen): a covered call with no volatility premium is economically the same as holding less stock.

**RW-5 · Mechanism — a covered call carries an uncompensated short-term reversal bet (medium, 3-0 ×3, 2-1 ×1).** Israelov–Nielsen decompose the S&P 500 at-the-money covered call into 3.2% equity premium, 1.9% volatility premium and 0.6% equity timing a year, with risk shares of about 65% / 7% / 28%; across eleven global indexes the timing component's return was statistically insignificant in every one while carrying a large share of the risk. It gains when moves reverse and loses when they continue — the closest documented reason writing into a continuing rebound hurts. Unconditional attribution; never tested in post-crash states. Peer-reviewed (FAJ 2015, Journal of Risk 2017); authors are AQR staff with a commercial interest in risk-managed covered calls; verifiers read abstracts and restatements for part of it.

**RW-6 · The condition that pays is implied over subsequently realized volatility (high on the principle, 3-0 ×2, 2-1 ×1).** With implied equal to realized the covered call earns only the equity premium scaled by its delta; in the stylized example (18% implied, 16% realized, one-month at-the-money) about 11% of the premium is volatility-premium compensation. The S&P 500 volatility premium was positive 88% of the time and averaged 3.4% a year over 1986–2014 and "suffered" in fall 2008 and October 1987. Consistent in principle with the framework's implied-versus-realized test; NOT tested in post-selloff states; no source gives a normalisation horizon, IV-crush speed, or premium richness after a rebound day.

**RW-7 · Single stocks — thin and off-target (medium, 3-0 ×5, 2-1 ×1).** (a) US single-stock one-month calls, Jan-1996–Jul-2013: long calls in the highest trailing-30-day-realized-volatility quintile earned 0.9% a month vs 14.7% in the lowest (Hu, working paper; gross, mid-quotes) — buyers earned much less on high-realized-volatility names; that writers kept more is an inference, and the result ignores the stock leg. (b) After one-day declines of 10% or more, optionable stocks showed no meaningful two-day reversal (−0.24% NYSE/AMEX, +0.06% NASDAQ, 1996–2004; Choi–Jayaraman). (c) Over 1986–2015, extreme one-day moves without news tend to reverse while moves on public firm-specific news tend to continue, and reversals are larger in smaller, less institutionally held firms (Dyl–Yuksel–Zaynutdinova, JBR 2019; abstract read). By extrapolation a news-driven rebound in a large, institutionally held stock leans toward continuation — but no source studies extreme one-day GAINS after a crash, and nothing shows whether the single-stock volatility premium turns negative after a stock-specific decline or how long it takes to normalise.

## Killed claims (do not cite)

- "The authors say their results are index-only and may not carry to individual stocks" — 0-3.
- "Systematic variance risk has a negative price while idiosyncratic variance shocks carry a large positive premium" — 1-2 (abstract only, no figure or sample).
- "The S&P 500 regained its peak by 2020-08-07 while BXM was still about 13% below; the 21.2-point 2020 gap is the largest in index history" — 0-3 (second-hand; the 21.2-point full-year gap itself is verified in RW-2 from the factsheet).
- "QYLD returned 15.12% vs 32.59% for QQQ in the April-8–June-30 2025 rebound" — 1-2.

## What this means for the framework (advisor read, not a vote)

1. **No constant, threshold or gate changes.** No rule for when to resume writing can be authored from this record; METRICS guardrail 1 forbids inventing one. BACKLOG G-052 stays parked with its missing evidence now named precisely (the four open questions below).
2. **The existing gate is pointed the right way.** RW-6 is the principle behind testing implied against realized volatility before a held-stock write in a crash-speed name; RW-5 and RW-7(c) are the reason a news-driven rebound is the wrong moment to assume the move fades. Neither sets a number.
3. **Readout material, if the user wants it stated:** the index-level cost of writing through a rebound (RW-2) and that the 30-delta index gave up roughly half as much as at-the-money in those years (RW-4, coarse) — said as index history, never transferred to a single name as a number.
4. **Nothing here speaks to PMCC short calls, partial coverage, or single large-cap tech at retail size.**

## Open questions (now §6 debt)

1. Does the single-stock volatility premium turn negative during and just after a sharp stock-specific decline, and over what horizon does it normalise?
2. Is call premium sold on or just after a 10–30% news-driven rebound day rich or poor against subsequently realized volatility, and how fast does implied volatility fall afterward?
3. Has any study tested conditional overwriting (suspend after a selloff; write only when a trend, momentum or implied-versus-realized signal is on) against always-on writing, net of costs?
4. Does partial coverage or farther-OTM writing preserve materially more of a post-crash rebound per unit of income given up?

## Caveats

Absence findings are bounded by what the run reached; the named literatures (Goyal–Saretto, Driessen–Maenhout–Vilkov, Carr–Wu, Bollerslev–Tauchen–Zhou, Goldman Sachs, Neuberger Berman, Parametric, Gateway) produced no surviving claim. Almost everything quantitative is S&P 500 index-level; do not transfer a magnitude to a single name. Cboe / Wilshire figures are theoretical, pre-tax, gross of costs. The single-stock evidence is dated and concerns declines or volatility sorts, not crash-then-rebound sequences. The findings on file from 10/30 (Bondarenko 2019; Johnson JFQA 2017) were not re-verified.

## Sources

- Cboe BXM factsheet: cdn.cboe.com/resources/indices/factsheet/CboeGlobalIndices_BXM-Index.pdf
- Cboe BXMD factsheet: cdn.cboe.com/resources/indices/factsheet/CboeGlobalIndices_BXMD-Index.pdf
- Wilshire Analytics, options-based benchmark indexes (March 2019): cdn.cboe.com/resources/spx/wilshire-options-based-benchmark-indexes-2019.pdf
- Israelov & Nielsen, "Covered Call Strategies: One Fact and Eight Myths", FAJ 2014: aqr.com/-/media/AQR/Documents/Insights/Journal-Article/FAJ-Covered-Call-Strategies-One-Fact-and-Eight-Myths.pdf
- Israelov & Nielsen, "Covered Calls Uncovered", FAJ 2015: rpc.cfainstitute.org/research/financial-analysts-journal/2015/covered-calls-uncovered
- Israelov, Klein & Tummala, "Covering the World", Journal of Risk 2017: risk.net/journal-of-risk/5943741/covering-the-world-global-evidence-on-covered-calls
- Israelov, Nielsen & Villalon, "Embracing Downside Risk", JoAI 2017: aqr.com/-/media/AQR/Documents/Journal-Articles/JoAI-Embracing-Downside-Risk.pdf
- Hu, "Volatility and Expected Option Returns" (working paper, 2016): rmi.nus.edu.sg/wp-content/uploads/2020/11/30.-Guanglian-Hu.pdf
- Choi & Jayaraman, overreaction in optionable stocks (2008 draft): scheller.gatech.edu/directory/research/finance/jayaraman/pdf/jfm_overreaction_feb_27_2008.pdf
- Dyl, Yuksel & Zaynutdinova, Journal of Business Research 95 (2019): ideas.repec.org/a/eee/jbrese/v95y2019icp1-12.html
- Fetched, nothing usable for the question: Doshi–Jacobs–Sert (bauer.uh.edu/hdoshi/docs/DJS_OptionReturns_July21.pdf), Martin–Wagner 2016 (fmg.ac.uk/sites/default/files/publications/DP760.pdf), thetix.ai blog
