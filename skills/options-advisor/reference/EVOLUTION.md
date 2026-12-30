# System Evolution — live, single-workspace (v2, 2026-07-04 — E-005)

How this system changes now that the user uses it **in Claude Code, in the same
workspace where it is built**. v1's queues — Candidates grooming, converge-
across-sessions, a standing dev workspace, "the next owner session builds it" —
existed to ship ideas across the Cowork boundary. That boundary is gone, so the
queues are retired. What survives is what protected against bloat, not what
served the boundary.

Unchanged principles: building is gated even when it is fast; bias to subtract;
Done is frozen; every build is test-first; strategy changes propagate only via
`UPDATING.md` (framework-first, any size).

## Who decides what, and where (v3, 2026-11-24 — this section governs)

Audit 2026-11-24 (F-C1, F-C4, F-C6): v2 made every limitation a same-session
proposal to the user. In five months that produced 57 quick fixes and 48 builds,
a skill that grew from 13 KB to 57 KB, about one of her turns in ten spent
approving things — many of them engineering she could not evaluate, in market
hours — and a deliberation step whose default verdict parked the builder's own
request to make the system search for passing trades. The split below replaces
"every idea ends the same session in a verdict told to her face".

- **In her session: log, do not build.** A limitation becomes one `G-nnn` line
  in BACKLOG Parked and the usage event's `friction`. No proposal, no
  deliberation subagent, no build, no request for her approval of engineering.
  Tell her in a clause that it is noted, only if she raised it.
- **Strategy rules are hers.** A threshold, a gate, a cap, a new structure, a
  change to how a number is derived: say what would change and why; act only on
  her explicit yes; then it goes framework-first per `UPDATING.md`, at any
  size. A strategy rule is never a quick fix (as the text below already says).
- **Prompt, readout and code are the builder's**, decided and built in a
  separate session with the three sizes, the bloat gate and `LOOP.md` below.
- **One incident is a ledger entry, not a rule.** A new rule or readout line
  needs either two recurrences on record (usage `friction`, the proposal
  ledger, Parked lines) or a measure named in advance that it is expected to
  move. It carries a `review-by` date and what would retire it.
- **Subtraction is not gated.** The default-PARK deliberation applies to
  additions. Removing a rule, a readout line or a file needs the tests green
  and the dropped item recorded, nothing more.
- **Budgets are tests.** `SKILL.md` has a line cap and every fact and function
  it names must exist (`tests/test_skill_budget.py`). A change that needs more
  room moves something into code, a fact or BACKLOG.

Everything below is the builder's process, kept as written in v2. Where it
says a verdict is told to the user in the same session, that she approves a build,
or that a build runs beside her advice workflow, this section overrides it: her
yes is asked for a strategy rule only, and builds run in the builder's session.

## The trigger: mid-workflow, out loud (builder sessions and her strategy-rule changes)

The user notices a limitation, or wishes for a capability, while using the system.
That moment — not a backlog she will never open — is when evolution happens.
The agent never says "logged it" and moves on: **every idea ends the same
session in one of three explicit verdicts, told to her face — BUILD, PARK, or
REJECT — with reasons in plain language.**

## Three sizes

**1. Quick fix (inline — unchanged from v1).** Eligible only when ALL hold: it
fixes friction observed this session or already in the usage log; **no new
surface** (no new files, scripts, workflows, dependencies, or strategy
constants) and ≤ ~30 changed lines; the user said yes to a one-line proposal that
included the subtract-first alternative. Do it now → `pytest` if code was
touched → commit + push the change yourself (a system change — SKILL.md Workflow 0 step 3) → log the usage event → one `QF-nnn` line in
BACKLOG Done. **Three-strikes backstop:** the third quick fix touching the same
area is a feature trying to happen through the side door — stop and run
deliberation instead. Strategy rules/constants are never quick fixes.
**Strategy-surface backstop (audit 2026-08-07, F-B3):** a QF that edits
FRAMEWORK.md, SKILL.md, SCREENER.md, RESEARCH.md, RISK-LEVELS.md or
UPDATING.md does not ship on the QF lane's zero-check path — it gets the
LOOP.md fresh-context reviewer (step 2c) OR the user's explicit yes on the
actual diff, and the Done line records which. QF-017 changed the live advice
surface through this lane with no check of any kind; this closes that hole.

**2. Feature-shaped → the deliberation agent.** The main session stays on her
advice workflow and spawns a subagent, so deliberation never derails advising.
The subagent is **skeptical by default — its default verdict is PARK**. Prompt
contract (adapt the bracketed parts):

> You are a skeptical reviewer for the options-advisor system. The user asked
> for: [idea, in her words]. Session context: [what prompted it]. Your default
> verdict is PARK. Read `BACKLOG.md` (Parked + Done) and grep
> `usage/events.jsonl` for prior evidence of this need (recurrence, related
> friction). Run the bloat gate from
> `skills/options-advisor/reference/EVOLUTION.md`. If an open domain question
> blocks a verdict, say so explicitly — never guess; the research hook handles
> it. Return: verdict BUILD / PARK / REJECT; plain-language reasons the user can
> read; the evidence found; and (BUILD only) the leanest scope plus which
> surface it touches (strategy / engineering).

The main session relays the verdict and reasons to the user directly:

- **PARK** → one `G-nnn` line in BACKLOG's Parked section naming what is
  missing ("no observed evidence yet — if this bites again, that is the
  evidence"). Recurrence still counts: the *next* deliberation on the same idea
  finds the parked line and the new event, and that is evidence.
- **REJECT** → said with the reasons ("subtract-first covers this: delete X
  instead"; "cannot name a metric it moves").
- **Either way:** anything the probing revealed about her preferences goes into
  memory as facts (Workflow 3 / `MEMORY.md`) — a dead wish still teaches.
- **BUILD** → proceed **only on her explicit yes**, then hand to `LOOP.md`.

**3. Approved build → the build agent (`LOOP.md`).** Isolated worktree,
test-first, **merged to `main` and pushed before the interaction ends**.
`LOOP.md` is the binding lifecycle — including the merge, verify, and record
steps that make it impossible for work to strand in a worktree. When in doubt
about the size, it is feature-shaped: deliberate.

## Sign-off (collapses E-004's split)

The user is in the room, so her yes on a BUILD verdict **is** strategy-surface
sign-off — there is no queue to her anymore. Engineering-surface changes need
only the in-session yes; the builder audits after the fact via BACKLOG
Done + git history. A build that touches the advice surface follows
`UPDATING.md` order *inside* the build (FRAMEWORK.md first → constants → tests
→ docs). When in doubt about which surface, it is strategy.

## The bloat gate (three questions — unchanged)

- [ ] **Real evidence?** — an observed gap (friction / telemetry / this
      conversation), not hypothetical.
- [ ] **Simplest form?** — leanest version that solves it, and subtract-first
      considered (would removing/simplifying something existing do it?).
- [ ] **Which metric?** — names the `METRICS.md` metric it moves. Can't name
      it → doesn't clear.

Run by the deliberation agent — out loud with the user when her answers *are* the
evidence. BUILD must clear all three; the default is PARK.

## Research hook (mandatory when detected — never optional)

If deliberation or a build hits an open domain question — a threshold, formula,
or rule that would otherwise be author-guessed; contested claims; "what is the
right way to do X in this domain" — research triggers automatically:

1. **Frame first — invoke the `directing-research` skill** (bundled with this
   plugin, auto-discovered). It names the decision the research serves, sets
   scope, and routes depth. Never skip straight to searches.
2. **When routed to depth, run the bundled tiered harness:**
   `Workflow({scriptPath: "<repo-root>/.claude/workflows/deep-research.js", args: "<the framed question>"})`.
   **Always by scriptPath, never by name** — name-resolution has served stale
   copies. Tiering is hardcoded in the script (sonnet on the search / fetch /
   verify fan-out; Scope and Synthesize inherit the session model). Do not
   override the tiers.
3. **Findings land in `RESEARCH.md`** per its §2 method (claims + vote
   tallies); any strategy change then propagates per `UPDATING.md`. Research
   output that never lands in `RESEARCH.md` didn't happen.

## The ledger: `BACKLOG.md`, reframed

Nobody grooms it; **agents grep it**. Two live sections:

- **Parked** — one-liners, `G-nnn` numbering (continues v1's scheme):
  `- [ ] G-nnn · <idea> · <date> · ev:<source> · missing:<what would clear the gate>`.
  Deliberation agents read this for recurrence evidence. Reword, merge, or
  prune freely.
- **Done** — frozen, append-only, never reworded; git history is the audit
  trail. `QF-nnn` = quick fixes, `E-nnn` = protocol/evolution changes,
  `B-nnn` = builds (the v1 `U`-queue retired at U25). A `B` line records: what
  shipped, the verdict evidence, tests added, suite count.

## Retention replaces recurrence (the reaper)

v1 filtered ideas by recurrence *before* building; live builds delete that
delay, so the filter moves after the build: during hygiene, grep
`usage/events.jsonl` for features built ≥ 10 sessions ago with **zero usage
events touching them**, and propose deletion to the user (`type:remove`). Built
fast must also die fast when unused — same bias-to-subtract teeth, zero added
latency.

## The worktree invariant (never lose work)

At any session start: **exactly one worktree** (`git worktree list`) and **zero
unmerged local branches** (`git branch --no-merged main`). `check-remote.sh`
checks both at SessionStart and prints recovery instructions on violation.
The user never needs to know what a worktree is — the moment the 🧹 warning
appears, recovery is the agent's first job (`LOOP.md` "FAILURE PATHS"), before
any other work.

## Hygiene

Periodically (any owner session, or when Parked exceeds ~15 lines): prune
Parked, run the reaper, confirm the worktree invariant. Never prune Done.

## Responsibilities

- **Agent:** deliver a verdict with reasons every time — never silent logging;
  build only on the user's yes (strategy surface); guarantee the merge per
  `LOOP.md`; run the research hook whenever detected; harvest preferences into
  memory; never edit Done.
- **the user:** say what's missing the moment she notices it; yes/no on verdicts.
- **The builder:** audit Done + git history; hygiene passes; owns changes to
  this protocol.
