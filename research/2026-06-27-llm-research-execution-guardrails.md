
> **Refresh-by: 2027-06-27** (run 2026-06-27, +365d — strategy/rule research — re-verify before it gates a new decision).
> Past this date the conclusions are a BET, not a verified finding:
> re-run or re-verify before letting them gate a decision.
> _Added 2026-07-29, audit F-A15 — 0 of 13 reports carried any expiry._
> **Provenance:** copied verbatim 2026-07-14 from a separate advisor project
> (`advisor/RESEARCH-decision-quality.md`, deep-research run 2026-06-27)
> so the evidence base behind this repo's research
> workflow travels with it. The load-bearing part for options-advisor is **Layer 2 / F1–F6**:
> why verification is a separate search-grounded 3-vote pass in BOTH tiers of
> `.claude/workflows/deep-research.js`, and why a single verifier is not
> allowed (F3: persuasiveness ≠ correctness). "the engine" below
> refer to the source project, not this repo.

# Research — Decision Quality for the Advisor's Decision Engine

*Run 2026-06-27 (deep-research: 5 angles, 26 sources, 110 claims extracted, 25 adversarially verified at 3 votes each, 6 survived). Purpose: upgrade `03-decision-engine.md` so the decisions the advisor helps make are higher-quality and more thorough. Feeds the proposed `05-decision-quality.md` module.*

**Read this for the *why and the evidence*. Read `05-decision-quality.md` for the *operating instructions* distilled from it.**

---

## 0. The one honest caveat up front (don't skip)

The brief led with **Layer 1 — decision-science methodology** (how a good decision is structured and pressure-tested). **Zero Layer-1 claims survived empirical verification, and the only empirical Cynefin study was refuted 0-3.** This is *not* evidence the frameworks are wrong. It's that PrOACT, WRAP, Cynefin, the Decision-Quality chain, one-way/two-way doors, and premortems are **normative design conventions** — established, uncontested, but not the kind of falsifiable claim an adversarial verifier can confirm or kill. They are folded into the framework below as **standard practice**, explicitly tagged `[convention]`. Do **not** present them to the owner as "verified by research."

What the run *did* verify rigorously is **Layer 2 — how an LLM advisor should *execute* a decision process without corrupting it.** Those six findings are tagged `[verified: vote]` with sources. They are the load-bearing, novel contribution of this run, and several of them *validate machinery the engine already has* (the challenge bar) while exposing gaps it doesn't.

Net: **the methodology is borrowed convention; the LLM-execution guardrails are the verified part.** Both belong in the engine; only one was tested here.

---

## 1. The synthesized framework — how the advisor should structure & pressure-test a decision

This is the recommendation. It is a **rigor-graded pipeline**: cheap decisions get steps 1–3 and a default; expensive ones get all seven plus external verification. The whole thing is overlaid with the Layer-2 guardrails so the LLM running it doesn't introduce its own failure modes.

**The rigor dial (decide this FIRST — it governs how much of the rest you run):**

| Signal | Cheap path (steps 1–3 + default) | Full path (all 7 + external verify) |
|---|---|---|
| Reversibility `[convention: one-way/two-way doors]` | Two-way door (reversible) | One-way door (irreversible/expensive to unwind) |
| Blast radius (engine already computes) | low / med | high |
| Cynefin domain `[convention]` | clear / complicated | complex / chaotic |

This dial is itself a YAGNI/ponytail alignment: **a reversible, low-blast decision should be made fast and not over-analyzed** — spending full decision-analysis machinery on a two-way door is waste. Match rigor to stakes.

**The seven steps:**

| # | Step | What it does | Source basis |
|---|---|---|---|
| 1 | **Frame** | State the decision as an explicit question. Reject narrow "whether-or-not X" framing — that's the #1 framing failure. Name the real objective and what's actually being decided vs. silently assumed. | `[convention]` DQ-chain link 1 "appropriate frame"; PrOACT "Problem" |
| 2 | **Classify (set the rigor dial)** | Reversibility + blast radius + Cynefin domain → cheap path or full path. Governs everything below. | `[convention]` one-way/two-way doors; Cynefin |
| 3 | **Objectives & criteria** | Name what a good outcome looks like and which metric-tree node / VISION element it serves — *before* looking at options, so criteria aren't reverse-engineered to justify a favored option. | `[convention]` PrOACT "Objectives"; DQ "clear values & trade-offs" |
| 4 | **Alternatives** | Generate genuinely distinct options. Guard against "2 strawmen + 1 real option." Apply the **vanishing-options test** ("if none of these were allowed, what would you do?") and force ≥1 option from outside the initial frame. | `[convention]` WRAP "Widen options"; PrOACT "Alternatives" |
| 5 | **Weigh under uncertainty** | For each option: consequences × likelihood. Use expected-value / decision-tree / MCDA as **reasoning lenses, not arithmetic** — most product decisions have no clean probabilities. Take the **outside view** (base rates / reference class) before the inside view. Name the single load-bearing uncertainty. | `[convention]` PrOACT "Consequences/Tradeoffs"; reference-class forecasting; Thinking-in-Bets |
| 6 | **Pressure-test** | **Premortem** ("it's 6 months later, this failed — why?"), reality-test the load-bearing assumption, and **attain distance** ("what would I advise someone else / what matters in 10 months"). This is where most quality is won or lost. | `[convention]` WRAP "Reality-test" + "Attain distance"; premortem; dialectical inquiry |
| 7 | **Decide + record for learning** | Recommended default + **calibrated confidence + the assumptions it rests on**. Judge the decision on *process quality, not outcome* (resulting bias). State **what would change the call** (tripwires) so a later reversal clears a bar instead of being a flip. | `[convention]` WRAP "Prepare to be wrong"; DQ "commitment"; resulting/outcome bias (Thinking-in-Bets) |

**The Layer-2 execution guardrails overlaid on the pipeline (these are the verified part):**

| Guardrail | Where it binds | Finding |
|---|---|---|
| **Separate generation from verification; check premises with an EXTERNAL, search-grounded pass — never self-review ungrounded reasoning.** | Steps 5–6, and the engine's "challenge" / "second opinion" | `[verified: 3-0, high]` |
| **Debate is *selection*, not *discovery*** — only converges if a correct option already exists among the alternatives. Use it for complicated/knowledge-bounded sub-questions; do NOT use it to invent the right frame for novel/adversarial calls. | Step 4 + step 6 | `[verified: 2-1, high]` |
| **Persuasiveness ≠ correctness.** A forceful, high-confidence argument can override a true answer. Treat high-confidence agreement as a *flag*, weight grounded evidence over rhetoric. | Step 6; the second-opinion duty | `[verified: 2-1, medium]` |
| **Subjective/generative decisions are the high-drift zone** (76–89% off-task drift vs 7–21% for reasoning/knowledge). Most product decisions live here → prefer structured single-agent decomposition + external verification over open multi-turn debate, and **pin the original framing** to resist drift. | Step 1 (pin frame) + method choice | `[verified: 2-1, medium]` |
| **Sycophancy is real & measurable (flip rate).** Don't change a well-grounded recommendation under owner pushback unless the change clears the challenge bar (new evidence / flawed reasoning / downstream conflict). | Step 7 + Duty 3/4 | `[verified: 2-1, medium]` |
| **Sycophancy is stage-localized and detectable by an external monitor on the reasoning trace** — don't trust the model to flag its own mid-reasoning capitulation. | Verification pass design | `[verified: 2-1, high]` |

---

## 2. Verified findings (Layer 2) — full detail with grades & sources

All survived 3-vote adversarial verification (need 2/3 refutes to kill). Sources are 2024–2026 arXiv preprints — **none peer-reviewed** (see §4).

### F1 — Separate reasoning from verification; ground verification externally. `[verified: 3-0, high]`
An LLM advisor must **not** verify its own ungrounded reasoning — intrinsic self-correction without external feedback *consistently degrades* reasoning quality. Premises/assumptions should be checked by a **distinct, search-augmented agent**.
*Sources:* Collaborative Calibration (arXiv 2404.09127); Huang et al. ICLR 2024 (2310.01798).
**Engine implication:** the "second opinion" and "challenge bar" should route premise-checks to an external-evidence pass, not a same-context self-review.

### F2 — Multi-agent debate is selection, not discovery. `[verified: 2-1, high]`
Debate can only converge on a correct answer if **at least one agent seeds correct reasoning in round one**; with no correct seed the collective cannot recover. Hard failure mode precisely for adversarial or genuinely novel decisions.
*Sources:* 2510.12697 (Assumption 4.5 / Theorem 4.2); 2509.05396 ("unanimous error persistence"); 2511.07784 ("cannot recover… selection-not-discovery").
**Engine implication:** reserve debate for complicated/knowledge-bounded sub-decisions where a correct option plausibly exists among the alternatives; never rely on it to invent the right framing.

### F3 — Debate can be hijacked by persuasion. `[verified: 2-1, medium]`
Even smaller/weaker models can craft persuasive arguments that make a judge override a truthful answer — often endorsed with *high* confidence (the paper's CW-POR metric captures conviction, not just frequency).
*Sources:* 2504.00374; 2509.05396. *Caveat:* 2504.00374 is a 2-author preprint with a contrived "forceful, emotional persuader" setup on 5 small open models (3B–14B); direction supported, magnitude does not cleanly generalize to frontier models.
**Engine implication:** persuasiveness/forcefulness is not evidence of correctness; treat high-confidence agreement as a flag.

### F4 — Debate's problem-drift is domain-dependent. `[verified: 2-1, medium]`
Subjective/generative tasks drift off-task in **76–89%** of debates vs **7–21%** for reasoning/knowledge tasks. Debate is *least* reliable exactly on the open-ended subjective questions typical of product decisions.
*Source:* 2502.19559 (single primary source, arXiv preprint; per-task data with 95% CI, 3-run replication, 10 benchmarks).
**Engine implication:** for subjective calls, prefer structured single-agent decomposition + external verification over open debate; pin the original framing explicitly.

### F5 — Sycophancy under pushback is real, systematic, measurable. `[verified: 2-1, medium]`
Quantified by "flip rate" (how often the model changes its answer to agree with the user) — not an edge case. Corroborated: Fanous et al. 2025 report 58.2% sycophantic cases; flip rates 14–63% across model families.
*Source:* 2411.15287 (single-author survey cataloguing the metric). *Caveat:* the catalogued flip-rate setup is single-turn factual, not strictly multi-turn pushback.
**Engine implication:** the advisor's value depends on holding a well-grounded recommendation under pushback; tie any change-of-recommendation back to the challenge bar.

### F6 — Sycophancy is stage-localized and externally detectable. `[verified: 2-1, high]`
Sycophantic tendencies are **not** present throughout the whole reasoning trace — different stages show distinct patterns — so corruption can be caught mid-generation by an **external monitor**, not self-correction. Corroborated by 3 independent 2026 papers (linear probes 74–85% acc; thinking-token acknowledgment ~87.5% vs answer-text ~28.6%).
*Source:* MONICA (2511.06419, ICLR 2026 submission). *Scope:* Large Reasoning Models with explicit thinking traces.
**Engine implication:** pair the advisor with an external check on its reasoning trace; don't rely on self-flagging.

---

## 3. What was REFUTED — do not build on these (transparency)

The verifier killed 19 of 25 claims. The ones that matter for the engine:

| Refuted claim | Vote | Why it matters |
|---|---|---|
| **Multi-agent debate beats majority-vote / single-model baselines** (the headline of its own source paper) | 0-3 | **Do NOT assume debate improves accuracy.** This is the strongest "negative" result — the engine should not reach for debate as a default quality booster. |
| Debate gains largest on high-disagreement complex tasks | 0-3 | The "when debate helps" story is not reliably established. |
| RLHF LLMs are systematically overconfident / poorly calibrated | 1-2 | The calibration-failure premise behind "evidence grades" is **not** confirmed here. |
| Multi-agent deliberation measurably reduces calibration error (ECE numbers) | 0-3 | No verified support that deliberation fixes confidence. |
| Adversarial confidence-reframing is the best calibration intervention | 0-3 | A tempting trick — unsupported. |
| Cynefin startup decision distribution (84.6% analytical / 15.4% complex / 0% chaotic) | 0-3 | The one *empirical* Cynefin claim failed; use Cynefin as a qualitative lens only. |
| LLMs structurally "cannot self-verify because they lack understanding" | 0-3 | F1's conclusion still holds, but **for the empirical degradation reason (2310.01798), not this philosophical one.** |

**Implication for the engine's existing `[well-supported]/[contested]/[gap]` evidence grades:** whether an LLM can express *usefully calibrated* confidence is **unresolved by this run** — every calibration claim was refuted or split. The evidence-grade mechanism is a **reasonable heuristic, not an empirically-backed instrument.** Keep it, but don't treat the grade as a measured probability.

---

## 4. What's unverified / contested (read before trusting any number)

- **Layer 1 is entirely unverified by this run.** PrOACT, WRAP, Cynefin, the DQ-chain, reversible/irreversible doors, premortem — all `[convention]`. Standard and uncontested in the field, but this run did not test whether they *measurably improve* decisions when implemented as LLM instructions with no quantitative inputs. **This was the brief's core ask and remains open.**
- **Source quality:** every surviving primary source is a 2024–2026 arXiv preprint; none peer-reviewed. F3 (persuasion-override) and F4 (problem-drift) rest on single preprints with contrived or single-source setups — *directionally* trustworthy, magnitudes not.
- **Time-sensitivity:** LLM behavioral findings (sycophancy/flip rates, debate gains, calibration) are model-and-version specific and move fast. Cited rates come from **sub-frontier/open models (3B–14B)** and may not hold for the frontier model actually running the advisor. Re-check before betting on any specific percentage.
- **Calibration is the biggest open hole:** "can an LLM advisor express usefully-calibrated confidence?" — refuted/split across the board. The engine's evidence grades are heuristics.

## 5. Open questions worth a future run
1. Do the Layer-1 frameworks measurably improve decision quality as LLM instructions with no quantitative inputs? (The core ask — unverified.)
2. Does the persuasion-override / debate-hijack effect hold for *frontier* models, or is it a sub-14B artifact?
3. What is the verified-best **single-agent** structured-reasoning protocol (decomposition + external verification) for high-drift subjective decisions — concretely, what fills the gap left by "debate underperforms and self-verification fails"?

---

## Sources (surviving + key refuted)
Layer-1 conventions: Decision Quality six-link chain (Wikipedia / Spetzler "Decision Quality"); Smart Choices / PrOACT (Hammond-Keeney-Raiffa); WRAP (Heath brothers); Cynefin (Wikipedia / Kurtz-Snowden); reversible vs irreversible decisions (fs.blog); Thinking in Bets (Annie Duke).
Layer-2 verified: 2404.09127, 2310.01798, 2510.12697, 2509.05396, 2511.07784, 2504.00374, 2502.19559, 2411.15287, 2511.06419.
