# CPU-renaissance thesis — is CPU becoming co-equal with GPU, and who captures it? (2026-08-25)

**Run:** wf_c536dffb-315 (lite tier, 57 agents, 0 errors, 3-vote adversarial verification; ~10 claims confirmed / 2 refuted / 0 unadjudicated).
**Decision served:** whether the thesis — "CPU will be as important as GPU in the AI age; AMD is the frontrunner among AMD/INTC/ARM" — justifies (a) routing INTC/ARM into fundamentals gates for stock/CSP structures and (b) directing new AI-semis capital into AMD rather than concentrating further in NVDA.
**Refresh-by: 2026-11-15** (next round of Mercury Research quarterly share data + INTC/AMD Q3 prints; the open questions below are the refresh agenda).

## Verdict

**Directionally REAL, but the headline numbers are vendor-sourced.** The thesis is corroborated by revealed-preference market events, not just narrative — but every *quantified* attach-ratio claim traces to an interested party (Intel executives, Arm itself), and no independent Mercury/IDC/TrendForce measurement of the CPU:GPU ratio shift survived verification. "CPU demand is rising fast in AI infrastructure" is supported; "CPU will be *as important as* GPU" is not yet independently proven — treat it as a live, plausible thesis running somewhat ahead of independently verified spend.

**On the frontrunner question: the AMD-as-frontrunner call is the best-evidenced of the three.** AMD is the only name with independent, third-party-measured *revenue capture* of the CPU wave. Intel's case rests on its own statements; ARM's capture story had its key quantitative leg refuted outright.

## Verified findings

1. **Attach-ratio evidence is real but interested-party-sourced (3-0 / 2-1 / 3-0 / 3-0, merged; HIGH confidence on attribution).** Intel CEO Lip-Bu Tan and CFO David Zinsner stated on the Q1 2026 earnings call (reiterated Q2) that CPU-to-GPU mix tightened from ~1:8 to ~1:4 (training ~7-8 GPUs/CPU, inference ~3-4, agentic potentially at/past parity), tied explicitly to agentic orchestration. The 30M→120M CPU-cores-per-GW projection is **Arm's own estimate** relayed by TrendForce, not TrendForce's measurement. Counterevidence surfaced by a verifier: CPU utilization in agent workloads near 10% (Pebblous) — orchestration *latency* share may not translate proportionally into CPU *spend*. Sources: TrendForce 2026-04-24; Intel Q1 2026 earnings-call PDF (download.intel.com).

2. **Independently corroborated H1-2026 market events support genuine tightening (2-1, HIGH).** (a) Intel and AMD raised server-CPU prices up to 15-20% since March (TrendForce); (b) Nvidia began selling its Vera CPU standalone — "the CPU for Agents" (Nvidia IR press release; full hyperscale ramp through 2H26); (c) Arm launched its first in-house chip — the Arm AGI CPU, March 2026, Meta as first customer — ending its ~35-year pure-licensing model (CNBC 2026-03-24). Price power + new product entries = revealed preference, not analyst hype.

3. **AMD is the clearest shareholder-value capturer (2-1 / 3-0 / 2-1 merged, HIGH).** Mercury Research Q1 2026: EPYC at a record **46.2% x86 server *revenue* share** (up 6.7pp YoY from 39.5%) on only **33.2% *unit* share** (up from 27.2%) — premium high-core-count ASP mix converting CPU demand into revenue; trend continued into Q2 2026 (34.5% units). Triangulated across HotHardware, The Register (2026-06-04), TweakTown, Tom's Hardware, WCCFTech. **Unresolved by this run:** how much of AMD's market value rides on the MI/GPU story vs EPYC — i.e., buying AMD partly re-concentrates into the AI-GPU trade rather than diversifying from it.

4. **Intel: volume dominance, value erosion; turnaround self-attested (2-1 / 3-0 merged, HIGH).** 66.8% server x86 unit share Q1 2026 but only ~53.8% revenue share — a ~13-point gap indicating Xeon ASP pressure and concentration in the low-value segment; erosion continued to ~65.5% units in Q2 2026. The turnaround case (agentic-ratio claims, 18A yields "reportedly" pulled in 6 months) rests on Intel's own statements — **no quarter yet shows revenue-share stabilization**.

5. **ARM Holdings: weakest-evidenced capture story (refuted leg 1-2; AGI CPU 2-1; MEDIUM).** The claim that Arm-architecture server unit share rose to 17.7% (from 11.5%) was **REFUTED 1-2** — no surviving quantification of Arm-architecture footprint remains in this evidence set. Even where the footprint is real, it is dominated by hyperscaler custom silicon (Graviton, Grace, Axion, Cobalt) paying Arm **royalty rates only**. The AGI CPU direct-product pivot (Meta first customer) is verified and real, but its unit economics are unproven and it drew an **FTC probe**.

## Refuted claims (killed in verification)

- TrendForce as *source* of the 1:4→1:1-1:2 agentic ratio projection (1-2) — the ratio numbers are vendor-attributed, not tracker-measured.
- Arm-architecture server unit share 17.7% vs 11.5% a year ago (1-2) — the fast-rising-architecture-share leg of the ARM story has no surviving quantified support.

## What would falsify / open questions (refresh agenda)

1. Independent (Mercury/IDC/hyperscaler-disclosed) attach-ratio or standalone-CPU-rack measurement confirming or contradicting Intel's 1:8→1:4 — and whether AMD/Intel server-CPU revenue *acceleration* actually matches the claimed shift.
2. ARM's actual data-center royalty capture in dollars and per-chip rate; AGI CPU pipeline beyond Meta; FTC probe outcome.
3. AMD market-cap attribution: EPYC franchise vs MI-series story — does buying AMD buy CPU exposure or mostly more AI-GPU beta?
4. Any quarter where Intel's server *revenue* share stabilizes; 18A yield/margin evidence beyond "reportedly."

## Advisor routing note (not the run)

Per-name fundamentals gates are the next step, not this file: AMD's pass exists (research/2026-08-12-amd-fundamentals.md, refresh-by 11/04); INTC and ARM runs launched 2026-08-25 from this verdict. This thesis file supports *attention allocation*, never a gate: no entry may cite it as an edge claim.
