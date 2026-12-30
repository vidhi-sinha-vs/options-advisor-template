> **HISTORICAL — read with care (audit 2026-07-29, F-A16).** This documents
> building in **Cowork**, an earlier setup this system no longer runs on, and has not been revisited
> since 2026-06-23. It is still cited as design authority by `SKILL.md`,
> `reference/MEMORY.md`, `reference/USAGE-TRACKING.md`, `reference/UPDATING.md`
> and `scripts/usermemory.py`, so it is kept rather than deleted — but at least
> one of its architectural claims is now **measurably false**: the memory
> two-tier design it justifies calls `INDEX.md` a "cheap always-loaded index",
> and that file reached ~29 KB (larger than SKILL.md) while nothing loads it
> automatically. Treat its cost claims as unverified.

# Building Complex Systems in Anthropic's Cowork — Deep Research Report

*Compiled 2026-06-17. Method: 6-angle web fan-out → 29 sources → 140 extracted claims → 25 adversarially verified (3 skeptic votes each, ≥2 refutes kills a claim) → 15 confirmed. Confidence labels and vote tallies are from that verification pass.*

---

## 0. TL;DR / Bottom line

**Cowork exists and is correctly named.** As of mid-2026 it is a distinct *product mode* inside the **Claude desktop app**, sitting alongside **Chat** and **Code** ("Find Cowork in your desktop app, alongside Chat and Code"). It launched January 2026 and went **GA April 9, 2026**. It is **not** a standalone application and **not** a rebrand of another Anthropic product. *(Confidence: high, 3-0)*

**But the deep technical claims about Cowork's own internals do not survive scrutiny.** Anthropic's Cowork-specific public material is marketing-grade. Under adversarial verification, nearly every substantive Cowork-internals claim was **refuted**:

- "identical functionality to Claude Code, just a UX layer" → **refuted 0-3**
- "fully autonomous single-goal deliverable executor" → **refuted 0-3**
- "human-in-the-loop approval gate" → **refuted 0-3**
- "user-defined recurring schedules" → **refuted 1-2**
- "persistent cross-session/mobile memory" → **refuted 1-2**

**So the answer to "how do I build complex systems in Cowork" is built from Cowork's documented sibling/underlying primitives**, which *are* rigorously documented:

| Your angle | The real primitive that answers it | Source quality |
|---|---|---|
| (1) Dynamic, reusable projects | **Agent Skills** (filesystem dirs, progressive disclosure) | primary |
| (2) Loops / scheduling / orchestration | **`/loop` + CronCreate** (session-scoped tasks) and **dynamic Workflows** (JS, ≤1000 agents) | primary |
| (3) Persistent self-updating memory | **Managed Agents "dreaming"** (scheduled memory curation) | primary |
| (4) File indexing / large corpora | **Progressive disclosure + workflow context isolation** (RAG-adjacent, not vector index) | primary |
| (5) System prompt / instruction craft | **Skills authoring guidance** (lean SKILL.md, name/description as trigger, plan-validate-execute) | primary |
| Composing multi-agent systems | **Lead-agent-delegates-to-specialists** on a shared filesystem | primary |

**One caveat to carry through the whole report:** whether each of these primitives is *actually exposed inside the Cowork mode* (versus only in Claude Code / the Developer Platform) is an **inference, not a verified fact**. No source confirms the Cowork→primitive mapping. Treat the patterns below as "how the Claude agent platform builds complex systems," which Cowork is a UI surface onto.

---

## 1. What Cowork actually is (product verification)

**Finding (high, 3-0):** Cowork is a product *mode* within the Claude desktop app, alongside Chat and Code — not a standalone app and not a rebrand.

- Primary: <https://claude.com/product/cowork>, <https://www.anthropic.com/product/claude-cowork> — "Find Cowork in your desktop app, alongside Chat and Code."
- Timeline: launched **January 2026**, **GA April 9, 2026**.
- Corroboration: CNBC, VentureBeat, The New Stack, Aragon Research, TechCrunch ("Anthropic brings agentic plugins to Cowork", 2026-01-30) independently describe a three-tab Chat / Cowork / Code structure.

**What was refuted (do not repeat these as fact):**

| Refuted claim | Vote |
|---|---|
| Cowork = "identical functionality" to Claude Code, just a streamlined UX layer | 0-3 |
| Cowork is a fully autonomous single-goal deliverable executor | 0-3 |
| Cowork has a plan-and-pause human-in-the-loop approval gate | 0-3 |
| Cowork supports user-defined recurring schedules | 1-2 |
| Cowork has persistent cross-session/mobile memory | 1-2 |
| Cowork directly accesses local files/folders/apps (cloud-vs-local unresolved) | 1-2 |

**Trade-off / implication:** if you are literally trying to ship something to end-users *inside the Cowork tab*, the public surface area is small and you should validate capabilities empirically in the app. If you are trying to *build complex agentic systems on the Claude platform* (which is what "writing loops, self-updating memory, file indexing, system prompts" really describes), the rest of this report is the substantive answer.

---

## 2. Angle 1 — Architecting dynamic, reusable projects (Agent Skills)

**Finding (high, 3-0):** The unit of composition and reuse is the **Agent Skill** — a filesystem-based directory containing a `SKILL.md` plus optional markdown, scripts, and resources, "organized like an onboarding guide you'd create for a new team member."

- Sources: <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview>, <https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills>
- "Skills are reusable, filesystem-based resources" that "exist as directories on a virtual machine."
- Every Skill **requires** a `SKILL.md` with YAML frontmatter. Required fields: `name` (≤64 chars, lowercase/hyphens) and `description` (≤1024 chars).

**Canonical structure (verified example):**

```
pdf-skill/
├── SKILL.md          # entry point: frontmatter + lean instructions
├── FORMS.md          # loaded only when working with forms
├── REFERENCE.md      # loaded only when deep reference needed
└── scripts/
    └── fill_form.py  # executed; code never enters context, only output does
```

**Why this gives you "dynamic" projects:** the directory *is* the project. You compose complex behavior by (a) adding more skills, and (b) having skills reference deeper files/scripts that load on demand. The "dynamic" property comes from the trigger mechanism — a skill activates when the model judges the `name`+`description` relevant to the task, so the active project configuration assembles itself per-task rather than being hardcoded.

> ⚠️ **Refuted (0-3):** the marketing-flavored claim that skills "replace fragmented custom agents" and are portable "across Claude.ai, Claude Code, Agent SDK, and the Developer Platform" did **not** survive verification. Skills are real and powerful; treat cross-surface portability as unconfirmed, not guaranteed.

---

## 3. Angle 4 — File indexing / large corpora / context management

*(Covered before loops because it's the same mechanism as project architecture.)*

**Finding (high, 3-0):** Context/corpus management is **three-level progressive disclosure**, not a vector index:

| Level | What | Size | When loaded |
|---|---|---|---|
| 1 — Metadata | `name` + `description` of every skill | ~100 tokens each | **Always**, at startup |
| 2 — Instructions | full `SKILL.md` body | under ~5k tokens | only when the skill **triggers** |
| 3+ — Resources | bundled files + scripts | **effectively unlimited** | **on demand** via bash/read |

- Sources: agent-skills/overview, agent-skills/best-practices, and the engineering blog: "the amount of context that can be bundled into a skill is effectively unbounded when agents have filesystem and code execution tools."
- **Key nuance (verified):** *script code never loads into context* — only script **output** consumes tokens. Markdown resources consume tokens only when actually read.

**This is the file-indexing answer.** Instead of "embed everything into a vector DB and retrieve," the platform's idiom is **retrieval-on-demand from the filesystem**: keep a lean always-loaded index (the descriptions), and pull full content only when needed. For genuinely large corpora, the second mechanism is **workflow context isolation** (see §4): intermediate results stay in script variables in an isolated runtime and never pollute the conversation window.

**Trade-offs vs. classic RAG:**
- ✅ No stale embeddings, no chunking artifacts, exact file content, zero cost until accessed.
- ✅ Scales to "unbounded" bundled content.
- ❌ No semantic similarity search across a huge unindexed corpus — the model must *know where to look* (good directory structure + good descriptions are doing the indexing work).
- ⚠️ **Open question:** no named file-indexing / vector-retrieval subsystem for Cowork was verifiable. Anthropic does publish a separate **Contextual Retrieval** technique (<https://www.anthropic.com/engineering/contextual-retrieval>) and **RAG for Projects** (<https://support.claude.com/en/articles/11473015>) if you genuinely need vector search — but those are not documented as Cowork internals.

---

## 4. Angle 2 — Writing loops: scheduling & orchestration

Three mechanisms, in increasing power. **Note:** a tidy "three mechanisms with exact minimum intervals" enumeration was **refuted 0-3** — do not cite specific Cloud-Routines-vs-Desktop minimum-interval numbers. The verified facts are:

### 4a. Session-scoped scheduled tasks (`/loop`, CronCreate) — *high, 2-1*
- Source: <https://code.claude.com/docs/en/scheduled-tasks>
- "Tasks only fire while Claude Code is running and idle. Closing the terminal or letting the session exit stops them firing."
- "Recurring tasks automatically expire **7 days** after creation. The task fires one final time, then deletes itself."
- Restorable via `--resume`/`--continue` if not yet expired.
- **Trade-off:** simple and immediate, but *not durable* — dies with the session. Good for "poll this every 5 min while I work," bad for "run nightly forever."

### 4b. Self-paced / dynamic loops — *high, 3-0*
- When you **omit the interval**, Claude picks its own delay each iteration, **between 1 minute and 1 hour**, based on observed activity: "short waits while a build is finishing or a PR is active, longer waits when nothing is pending."
- "In self-paced mode, Claude can also **end the loop on its own** by not scheduling the next wakeup once the task is provably complete."
- **This is the most interesting loop primitive for you** — it's a feedback-driven control loop, not a dumb cron. Use it for "watch CI and react," "babysit PRs," "keep refining until done."

### 4c. Dynamic Workflows (orchestration at scale) — *high, 3-0*
- Source: <https://code.claude.com/docs/en/workflows> (research preview 2026-05-28, documented 2026-06-02)
- "A dynamic workflow is a JavaScript script that orchestrates subagents at scale."
- Limits: **up to 16 concurrent agents, 1,000 agents total per run.**
- "The workflow runtime executes the script in an isolated environment, separate from your conversation. **Intermediate results stay in script variables instead of landing in Claude's context.**"

**Workflow constraints to design around (high, 3-0):**
- **No mid-run user input** — only agent permission prompts can pause a run.
- **The script itself has no filesystem/shell access** — only the *agents it spawns* do. The script coordinates; agents act.
- **Resume is same-session only** — exit Claude Code mid-run and the next session restarts the workflow from scratch (unless you use the run-ID resume, which replays cached completed agents).

### 4d. `ultracode` — hands-off auto-orchestration — *high, 3-0*
- "With ultracode on, Claude decides when a task warrants a workflow. A single request can turn into several workflows in a row: one to understand the code, one to make the change, and one to verify it."
- Combines `xhigh` reasoning effort with automatic workflow orchestration. Shipped 2026-05-28 (v2.1.154).

**Loop selection cheat-sheet:**

| Need | Use |
|---|---|
| React to changing state while I'm here | `/loop` self-paced (4b) |
| Fixed-cadence polling during a session | `/loop 5m …` (4a) |
| Fan out N independent tasks, collect results | dynamic Workflow (4c) |
| Let Claude decide when to orchestrate | `ultracode` (4d) |
| Durable, survives session exit | ⚠️ unverified for these mechanisms — validate empirically |

---

## 5. Angle 3 — Persistent, self-updating memory

**Finding (high, 3-0):** The closest documented self-updating-memory mechanism is **"dreaming"** in **Claude Managed Agents**:

- Sources: <https://claude.com/blog/new-in-claude-managed-agents> (2026-05-06), <https://platform.claude.com/docs/en/managed-agents/multi-agent>
- "Dreaming is a **scheduled process that reviews your agent sessions and memory stores, extracts patterns, and curates memories** so your agents improve over time."
- Corroborated by VentureBeat, The New Stack, 9to5Mac, Techzine.

**What "dreaming" gives you conceptually** — the four hard problems of self-updating memory, and how this addresses them:
1. **What to store** → patterns extracted from sessions (not raw transcripts).
2. **Recall/relevance** → curation keeps the store high-signal as it grows.
3. **Decay** → curation between sessions is the pruning mechanism.
4. **Self-update** → it's a *scheduled background* job, decoupled from active sessions, so it doesn't bloat live context.

> ⚠️ **Refuted (0-3):** the claim that agents "evaluate their own outputs against criteria via an *outcomes* mechanism and re-attempt" did **not** survive. Do **not** attribute a formal self-grading/outcomes loop to this product.

> ⚠️ **Open question:** "dreaming" is documented for **Managed Agents**, not for **Cowork**. Whether Cowork has *any* persistent memory — and with what schema/decay model — is **unresolved** (the cross-session/mobile memory claim was refuted 1-2).

**For hands-on memory you control today**, the verified-source primitives are:
- The **Memory tool** (<https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool>) — file-based memory Claude reads/writes.
- **Managed Agents memory** docs (<https://platform.claude.com/docs/en/managed-agents/memory>, <https://claude.com/blog/claude-managed-agents-memory>).
- This is essentially the pattern your own global `CLAUDE.md` memory already uses: **one fact per file + a loaded index + frontmatter for relevance.** That's a perfectly good DIY "self-updating memory" you can run inside any of these surfaces.

---

## 6. Angle 5 — System prompt & instruction best practices

**Finding (high, 3-0):** the `name` and `description` fields *are* the trigger — they decide whether a skill fires.

- Source: best-practices docs + engineering blog: "Pay special attention to the name and description of your skill. Claude will use these when deciding whether to trigger the skill."
- "Keep SKILL.md body **under 500 lines** for optimal performance. Split content into separate files when approaching this limit."
- "**Avoid deeply nested references.** Claude may partially read files when they're referenced from other referenced files" (i.e. it previews with `head -100` and gets incomplete info). **Keep references one level deep.**

> ⚠️ **Refuted (1-2):** the stronger claim that the description "**must** be third person" and that Claude selects from 100+ skills "**solely**" on this field did not fully survive. Treat third-person phrasing and "sole signal" as *guidance, not hard rules.*

**Finding (high, 3-0) — the reliability pattern:** the **plan-validate-execute loop**.
- Source: best-practices docs, heading "Create verifiable intermediate outputs."
- "Add an intermediate `changes.json` file that gets validated before applying changes. The workflow becomes: **analyze → create plan file → validate plan → execute → verify**."
- "**Reversible planning:** Claude can iterate on the plan without touching originals."

This is the single most copy-pasteable pattern in the whole report: **never let the agent mutate the target until a machine-checkable plan artifact has been validated.**

Supporting primary sources for prompt/agent design:
- <https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents>
- <https://www.anthropic.com/research/building-effective-agents>
- <https://www.anthropic.com/engineering/multi-agent-research-system>

---

## 7. Composing complex multi-agent systems

**Finding (high, 2-1):** the canonical pattern is **lead-agent-delegates-to-specialists on a shared filesystem**.

- Sources: Managed Agents blog + multi-agent API docs.
- "Multiagent orchestration lets a lead agent break the job into pieces and delegate each one to a specialist with its own model, prompt, and tools" — "these specialists work in parallel on a **shared filesystem**."
- "All agents share the same sandbox, filesystem, and vault credentials" while "each agent uses its own configuration (model, system prompt, tools, MCP servers, and skills)."
- **Nuance behind the 2-1 vote (not a contradiction):** the *filesystem* is shared, but each agent's *conversation context/history is isolated*. Shared state = files; private state = context.

**How the pieces stack into a complex system:**

```
ultracode / lead agent              ← decides to orchestrate
   └─ dynamic Workflow (JS)         ← deterministic control flow, ≤1000 agents
        ├─ specialist agent A       ← own model+prompt+tools+skills
        ├─ specialist agent B       ← runs in parallel (≤16 concurrent)
        └─ ...                      ← intermediate results stay in script vars
   shared filesystem                ← the only shared state (plans, artifacts)
   Skills (progressive disclosure)  ← per-agent capability loadout
   dreaming (scheduled)             ← curates memory between runs
```

---

## 8. Caveats & open questions (read before acting)

**Primary caveat:** The deep findings come from **sibling/underlying primitives**, not Cowork docs. Whether each is exposed inside the Cowork mode is **inference**.

**Time-sensitive figures** (current June 2026, will drift): 1000-agent / 16-concurrent workflow limits; 7-day task expiry; 500-line SKILL.md; ~100-token metadata; ~5k-token SKILL.md.

**Refuted — do not cite:** three-scheduling-mechanisms-with-exact-intervals (0-3); skills-portable-everywhere (0-3); outcomes/self-grading loop (0-3); description-must-be-third-person-and-sole-signal (1-2).

**Unresolved open questions:**
1. Which primitives are actually surfaced *inside* the Cowork desktop mode vs. only Claude Code / Developer Platform?
2. Does Cowork have *any* persistent memory, with what schema/decay?
3. Is there a real vector-RAG subsystem behind Cowork, or only progressive disclosure + on-demand reads?
4. What scheduling is genuinely available to non-developer Cowork end-users?

---

# PART II — Practical Playbook (opinionated, copy-pasteable)

> Built on the **verified** primitives. Where a capability is unverified for Cowork specifically, I've marked it ⚠️ — validate in the app.

## P1. Project skeleton (the reusable unit)

```
my-project-skill/
├── SKILL.md                 # < 500 lines. Frontmatter + lean instructions.
├── REFERENCE.md             # deep detail, loaded on demand
├── PLAYBOOK.md              # step-by-step procedures
└── scripts/
    ├── validate_plan.py     # machine-checks the plan artifact
    └── apply_changes.py     # only runs after validation passes
```

`SKILL.md` template:

```markdown
---
name: my-project-skill
description: Use when <specific trigger conditions>. Does <what>. (This text IS the trigger — make it precise and concrete.)
---

# My Project Skill

## When to use
<1-3 bullet trigger conditions>

## Procedure (plan → validate → execute → verify)
1. Analyze the request and write a plan to `changes.json`.
2. Run `scripts/validate_plan.py changes.json` — STOP if it fails.
3. Only after validation passes, run `scripts/apply_changes.py`.
4. Verify the result; report what you checked.

## Deep reference
For edge cases, read REFERENCE.md (one level deep — do not nest further).
```

**Rules that come straight from verified docs:**
- Body < 500 lines; split overflow into sibling files.
- References **one level deep** — never reference-from-a-reference (Claude previews with `head` and gets partial info).
- `name`/`description` are the trigger — write them for *retrieval*, concrete and specific.
- Script code is free (never enters context); only output costs tokens — push heavy logic into scripts.

## P2. The reliability pattern (use this everywhere)

**analyze → create plan file → validate plan → execute → verify.** Never mutate originals before a machine-checkable plan artifact validates. Reversible by construction.

## P3. Loops — pick by need

```bash
# React to changing state while I'm working; Claude self-paces 1min–1hr and stops when done:
/loop <your task>            # omit interval = dynamic/self-paced

# Fixed cadence during this session (dies on session exit; auto-expires in 7 days):
/loop 5m <your task>

# Fan out many independent subtasks, keep their output out of my context:
#   → write a dynamic Workflow (JS): ≤16 concurrent, ≤1000 total agents
#   → script coordinates; only spawned AGENTS touch fs/shell; no mid-run user input

# Let Claude decide when to orchestrate multi-step work:
#   → turn on ultracode (xhigh effort + auto-workflows)
```

⚠️ For *durable, survives-session-exit* scheduling, validate empirically — the clean three-tier interval story was refuted.

## P4. DIY self-updating memory (works in any surface today)

Mirror the "dreaming" idea by hand — this is exactly the one-fact-per-file pattern:

```
memory/
├── INDEX.md          # one line per fact: "[slug](file.md) — hook"  (always loaded)
├── fact-1.md         # frontmatter: name, description(=recall signal), type
└── fact-2.md
```

- **Store:** patterns/decisions, not raw transcripts. One fact per file.
- **Recall:** the `description` line is your relevance signal; the INDEX is your always-loaded cheap index.
- **Decay:** periodically (a `/loop` job ⚠️ or a scheduled run) review files, merge dupes, delete wrong ones.
- **Self-update:** make that review a scheduled task so it runs between work sessions, not during them.

## P5. Large-corpus / file "indexing" without a vector DB

- Structure the filesystem so the model can *navigate* it; good directory names + descriptions do the indexing.
- Keep an always-loaded lean index (descriptions / INDEX.md); pull full files only on demand.
- For genuinely huge corpora, push the search into a **Workflow**: spawn agents to grep/read in an isolated runtime so 100 files' worth of reading never hits your main context.
- Only reach for real vector RAG (Contextual Retrieval / RAG-for-Projects) when semantic similarity across an unindexed corpus is genuinely required.

## P6. Multi-agent composition

- **Lead agent** decomposes → delegates to **specialists** (each own model/prompt/tools/skills).
- **Shared state = filesystem only.** Private state = each agent's context.
- Orchestrate deterministically with a **Workflow** (loops/conditionals/fan-out in JS), not by hoping one mega-prompt coordinates itself.
- Default to a **pipeline** (each item flows through all stages independently); use a barrier only when a stage genuinely needs *all* prior results at once.

## P7. Anti-patterns (verified failure modes)

- ❌ Nested file references → partial reads. Keep one level deep.
- ❌ Vague `description` → skill never triggers. Be concrete.
- ❌ SKILL.md > 500 lines → degraded performance. Split it.
- ❌ Expecting a `/loop` task to survive a closed session → it won't (and expires in 7 days).
- ❌ Expecting mid-run user input in a Workflow → not supported; design gates as permission prompts.
- ❌ Trusting marketing claims about Cowork autonomy/memory/approval-gates → those were refuted; verify in the app.

---

## Appendix — Source list (by quality)

**Primary (Anthropic docs/blog):**
- claude.com/product/cowork · anthropic.com/product/claude-cowork
- platform.claude.com/docs/en/agents-and-tools/agent-skills/{overview,best-practices}
- anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills
- code.claude.com/docs/en/{scheduled-tasks,workflows,agent-teams}
- claude.com/blog/new-in-claude-managed-agents · claude.com/blog/claude-managed-agents-memory
- platform.claude.com/docs/en/managed-agents/{multi-agent,memory}
- platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool
- anthropic.com/engineering/{contextual-retrieval,effective-context-engineering-for-ai-agents,multi-agent-research-system}
- anthropic.com/research/building-effective-agents
- support.claude.com/en/articles/11473015 (RAG for Projects)
- arxiv.org/abs/2601.18642 (agent memory)

**Secondary (press):** TechCrunch, Aragon Research, CNBC, VentureBeat, The New Stack.

**Blog/practitioner (lower weight):** mager.co (LangGraph vs Agent SDK), mem0.ai (agent memory 2026), mindstudio.ai, vadim.blog (no-indexing), generativeprogrammer.com (skill authoring patterns).
