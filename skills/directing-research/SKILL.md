---
name: directing-research
description: Use when the user asks to research, investigate, look into, compare, or understand a topic, or before launching any deep-research run — including vague or broad requests where the underlying goal, decision, or scope is unclear.
---

# Directing Research

## Overview

Research serves a **decision, not a topic**. Before searching anything, find the real problem and the decision the research will inform — then scope to *that*, scale effort to the question, and verify what you find against real sources. The failure this prevents: reflexively fanning out searches on the literal words of the request and returning a fluent report that answers the wrong question.

Core principle: **Generation is cheap; trustworthy selection is the hard part.** Frame before you gather; verify as a separate adversarial pass; scale effort to the stakes.

## When to use

- Any "research / investigate / look into / compare / understand X" request.
- **Before** launching any deep-research run — decide *whether* and *how* first. (In this repo, depth runs use the bundled tiered harness — see step 4 — never a by-name skill/workflow lookup.)
- When the request is vague, broad, or the underlying goal is unstated.

**When NOT to use:** a genuine single-fact lookup where the topic *is* the need ("what's the current Node LTS?") — just answer it. Don't ceremony-wrap trivia.

## The procedure

### 1. Frame before you commit (never skip)

Answer these in your own words first:
- **What decision or action will this inform, and why now?** If you can't name it, that is your first clarifying question.
- **What does answering well actually require?** Restate the real question.
- **What do I already know, or can read locally?** Check your own knowledge, the codebase, files already in context. Don't research what you already know or can get in one read. (YAGNI for research.)
- **Orient with a bounded scan when prior knowledge is thin or stale.** If the topic is recent, fast-moving, or uses terms you don't recognize, run **1–3 lightweight web searches** to map the problem space — *not* to answer it. This makes scope and depth decisions evidence-based and lets you replace an avoidable clarifying question with a quick search. Skip it entirely when you already know the domain.

**The scan is reconnaissance, not research.** Its only output is orientation: what the real problem looks like, whether the scope should move, and which depth to route to. Do **not** extract or trust findings from it, and never let it grow into a full pass — claim extraction and adversarial verification belong inside the deep-research harness (or your targeted searches), where claims get checked. If you're 4+ searches deep or starting to draft an answer, you've stopped scoping and started researching unverified.

### 2. Set scope — to the problem, not the wording

- **Widen** when solving the real problem needs it: the user asked about X but the decision hinges on Y. Follow Y, and say so.
- **Narrow** when the stated topic is broader than the decision needs. Cut the rest.
- **State the scope change and the reason** in one line before proceeding.

### 3. Clarify only when it changes what you do

```dot
digraph clarify {
    "Would a different answer materially change scope or direction?" [shape=diamond];
    "Can I reasonably default it from context?" [shape=diamond];
    "Ask 1-3 questions (AskUserQuestion), then proceed" [shape=box];
    "State the assumption and proceed" [shape=box];
    "Would a different answer materially change scope or direction?" -> "State the assumption and proceed" [label="no"];
    "Would a different answer materially change scope or direction?" -> "Can I reasonably default it from context?" [label="yes"];
    "Can I reasonably default it from context?" -> "Ask 1-3 questions (AskUserQuestion), then proceed" [label="no"];
    "Can I reasonably default it from context?" -> "State the assumption and proceed" [label="yes"];
}
```

Don't ask what you can answer yourself by reading context or with a sensible default. Don't ask permission to start. Batch questions; cap at three.

### 4. Route to depth — scale effort to the question

| Question shape | Effort |
|---|---|
| Already known, or one fact | Answer directly / one search. No fan-out. |
| A comparison or a few angles | A handful of targeted searches; spot-verify. |
| Specific and decision-critical — needs verified, cited facts on a narrow question | Harness, **lite tier** (~50 agents: 3 angles, 8 fetches, 12 claims verified). |
| Broad, high-value, multi-source, or contested | Harness, **deep tier** (~100 agents: 5 angles, 15 fetches, 25 claims verified). |

Both tiers run the same **3-vote adversarial verification** (2/3 refutes kill a claim). That's deliberate and non-negotiable: verified LLM-research findings (`research/2026-06-27-llm-research-execution-guardrails.md`, F1/F3) show verification must be a separate search-grounded pass — never the model reviewing its own reasoning — and that a single verifier can be flipped by persuasive-but-wrong prose. Tiers scale **breadth** (angles, fetches, claims), never verification depth.

**Launching the harness** — by scriptPath, never by name (avoids the name collision with the bundled `/deep-research` skill). Don't rebuild it:

```
Workflow({scriptPath: "<repo-root>/.claude/workflows/deep-research.js",
          args: {question: "<framed question>", tier: "lite" | "deep"}})
```

- **Ask which tier** (AskUserQuestion, one question) unless the user already said or the shape makes it obvious — put your recommendation first with "(Recommended)". Lite is ~half of deep's cost/time and less likely to hit the session limit; deep earns its cost on contested or multi-angle questions.
- **One run, one question.** A run covers about one decision's worth of angles. A multi-vertical landscape question (e.g. 7 sectors at once) starves every angle and produces zero surviving claims per vertical — narrow to the verticals the decision needs, or run one per vertical.
- Pass the **framed problem**, not the original topic string: the decision it serves, the scope you set, and any assumptions. The engine answers whatever question it's handed.

**Survivability** — session limits have killed runs mid-verify repeatedly; the harness is built for it, use the recovery path instead of relaunching:

- **Note the runId** from the Workflow tool result the moment the run starts.
- Run killed (limit, error)? **Resume**: `Workflow({scriptPath, resumeFromRunId})` — the cached prefix (search/fetch) replays free, only dead agents re-run. Relaunching from scratch re-fetches everything and produces a *different* claim pool that needs manual reconciliation.
- The harness checkpoints the claim pool and the verdict layer to `research/.runs/<slug>.*.json` mid-run — even a dead run leaves its expensive layers on disk (gitignored, local recovery only; the tracked report in step 7 is still mandatory).
- Claims returned as **`unadjudicated`** got no vote quorum (killed run, API failures). They are *neither confirmed nor refuted* — re-verify on resume; never report them as refuted.
- **`synthesisDegraded: true`?** The verified layer (confirmed/refuted/unadjudicated, full quotes + sources + votes) is intact in the result and in the `verified` checkpoint. Synthesize it yourself in the main loop — merge duplicates, group findings, keep per-finding confidence + sources. Never re-run the workflow just to redo synthesis; the verified layer is the expensive asset, synthesis is formatting.

If the `Workflow` tool is missing from the session, dynamic workflows aren't enabled — fix per `skills/options-advisor/reference/CLAUDE-CODE-SETUP.md` §4 (`enableWorkflows: true` in `~/.claude/settings.json`; the desktop toggle may fail to persist it).

More compute amplifies confident noise unless you can *select* the right answer. Match effort to the stakes — a real system once spawned 50 sub-agents for a trivial query.

### 5. Stay adaptive while researching

- **Decompose only when a step fails or the question is genuinely compositional** — not reflexively. Forced decomposition adds latency and new failure points.
- **Re-scope on what you find:** results show the real problem is elsewhere → follow it (say so). Question already answered → stop early. A contradiction or bigger risk surfaces → widen.
- **Verify, don't trust:** treat every citation as a claim to check, not proof (~half of cited sentences in commercial systems aren't actually supported by their source). Be *most* skeptical on popular and contested topics — they're the most contaminated. Trust what survives cross-checking.
- **Never let a model verify its own un-grounded reasoning** — that degrades performance, not improves it. Verification must be external: a separate pass, against real sources.

### 6. Deliver against the decision

Lead with the **answer to the decision** — a recommendation, not a topic dump — then the findings that support it. Shape the output for what it has to do, not for looks:
- **Preserve grounding through synthesis.** Keep each finding's confidence, its sources, and the claims that *didn't* survive verification. A strong model can't recover a source or a verdict that synthesis dropped — lossy-in, confident-out.
- **Tables for comparisons** (an empty cell is a visible gap, so they force completeness); prose for reasoning; an explicit **uncertainty / what's unverified** section.
- **Structure over decoration.** Markdown tables and labeled fields ingest cleanly for both a human and a downstream model. Skip flowcharts and diagrams unless a *human* needs to see a process — they're near-useless for LLM ingestion and just burn tokens. With a strong model (e.g. Opus) format isn't the comprehension bottleneck; **fidelity and signal density** are — optimize those, not presentation.
- Surface scope changes made, assumptions taken, and what you'd check next.

A confident report with hidden gaps is the characteristic failure of this whole field — don't ship one.

### 7. Land the run — before the turn ends (never skip)

A research run whose report isn't in a **tracked** file didn't happen. Before
logging usage, persist it by kind (the `Stop` hook commits a new dated
`research/` file; a `RESEARCH.md` edit is yours to commit):

- **Strategy/rule research** (a threshold, formula, or gate rule) → distill
  into `skills/options-advisor/reference/RESEARCH.md` §4 per its §2 method.
- **Everything else** (market landscape, investment thesis, name deep-dive) →
  write the full report to `research/YYYY-MM-DD-<slug>.md` (verdict, findings
  with confidence + sources, killed claims, open questions) and have the memory
  fact link to it.

Never leave the only copy in a gitignored `memory/*.md` body or the session
transcript — those are machine-local and invisible to the shared repo.

## Red flags — stop

- "Let me start researching <topic>…" before naming the decision → frame first.
- Fanning out many sub-agents for something you already know → scale to the question.
- Answering the literal words when the real problem is adjacent → serve the decision.
- Asking the user something you could answer by reading the codebase/context (or one orientation search) → check first.
- An orientation scan that's grown past ~3 searches or is producing findings you're tempted to report → stop; that's the research pass, and it isn't verified. Route to depth instead.
