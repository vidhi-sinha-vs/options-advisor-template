# Usage Tracking Protocol

**Purpose.** Learn how the advisor is actually used — what people ask, which
workflows run, and *where the system falls short* — so it can be improved and
tailored to each user (e.g. The user). This is a feedback loop, not surveillance.

**Mechanism.** `scripts/usagelog.py` writes an append-only, one-event-per-line
log to a single `usage/events.jsonl`. Identity is the `user` *field* on each
record, never the filename — the same human appears under several session
identities (git `user.name`, an email slug, a `cowork` fallback), and putting any
of those in the path would fragment the log into parallel files. One file makes
that impossible; per-user views come from filtering the field (`read_events(...,
user=…)`, `summarize`'s `by_user`). The field is case-folded and the owner's known
session aliases (`cowork`, the email slug) fold to one canonical slug
(`CANONICAL_USER` / `_OWNER_ALIASES` in `usagelog.py`) so a mid-session identity
change doesn't split the by-user counts — add a new raw identity there if one
appears. The log reaches the repo owner via the `Stop` hook, which
commits and pushes it after every interaction (SKILL.md Workflow 0 step 3) —
the agent no longer runs commit or push for it.

## Who writes an event (2026-11-24)

Two writers share the one file.

**The engine writes what ran.** The audit of 2026-11-24 found the model
appending a usage event on 84% of turns, in front of the answer. Which workflow
ran is a fact the code already has, so each engine entry point writes its own
line through `usagelog.engine_entry` (a decorator) or `usagelog.engine_event`:

| Entry point | `workflow` / `intent` | `outcome` |
|---|---|---|
| `screener.run_scan` | `discover` / `scan` | `ok`, `degraded`, `error` |
| `premarket.run` (the unattended job) | — | writes nothing, and silences the scan it runs: the job leaves no tracked file changed |
| `advise.find_trades` | `advise` / `find-trades` (with the tickers asked about) | `ok`, `error` |
| `advise.record`, `advise.record_ruling` | `advise` / `record`, `advise` / `ruling` | `ok`, `error` |
| `readout.render_scan`, `readout.render_after_ingest` | `discover` / `readout`, `ingest` / `readout` | `ok`, `error` |
| `ingest.plan_ingest` | `ingest` / `plan` | `ok`, `invalid` |
| `ingest.apply_ingest` | `ingest` / `apply` | `ok`, `error` |
| `scoreboard.py` run from the command line | `other` / `scoreboard` | `ok` |

A code-written line has the same fields as any other, plus `"source": "code"`.
What makes it safe to write with nobody reviewing it:

- **Fixed vocabulary.** `intent` and `outcome` must be a short slug (`scan`,
  `find-trades`, `degraded`); a sentence, an exception message or a rendered
  line is refused and the event is dropped. `friction`, `notes` and `handled`
  are always empty. `symbols` holds only the tickers an ask named (never the
  book, never a scan universe) and is empty for every entry point above except
  `advise.find_trades`.
- **It cannot fail the caller.** Anything that goes wrong drops the event.
- **One event per call.** An entry point reached from inside another writes
  nothing (a scan followed by its readout inside one call is one event),
  and a repeat of the same call in one process is dropped.
- **Where it writes.** The `usage/` folder beside the store the call worked on
  — the repo root's in normal use. It is **off under pytest and inside an eval
  workspace** unless a path is given (`usage_dir=`, or the environment variable
  `OPTIONS_ADVISOR_USAGE_DIR`, which `evalrun.py` sets to each workspace's own
  folder; the value `off` disables engine events), and it never creates a
  usage folder that is not already there.

**The model writes what went wrong.** Until the skill's "Log usage" section is
replaced, the model still appends one event per interaction as described
below, and `summarize` counts the pair once. Once it is replaced, the model's
only remaining job here is a `friction` event (with `handled="partial"` or
`"manual"` on an advise ask) when something failed, was missing or had to be
done by hand — see *What counts as friction*.

**`turn`.** Both writers stamp the commit the event was written on top of.
The Stop hook commits this file after every interaction, so one interaction's
events share a stamp and the next interaction's differ; `summarize` uses it to
tell apart two interactions a few minutes apart. It is absent outside a git
repo and on every line written before 2026-11-24.

## Privacy — read before logging

Log **patterns**, never raw financials. The whole value is in trends and
friction, not in anyone's account.

- ✅ DO log: workflow used, intent category, tickers, which scripts/gates ran,
  the outcome, and **friction** (what they wanted that the system couldn't do).
- ❌ NEVER log: position sizes, share counts, dollar amounts, account values,
  P&L, or screenshot contents. Those stay in the gitignored `store/`.
- **Consent:** the user being logged should know usage is recorded. Tell the user
  this log exists and what it captures; it's her data feeding back to the owner.

If you can't write an event without including a private number, omit the number
or omit the event. A reject is a reject — same discipline as the framework.

## What to log, per interaction

This section is the model's event (see *Who writes an event* for the engine's).
At the **end** of each workflow (ingest / advise / learn), append one event:

| Field | What | Example |
|---|---|---|
| `user` | who (defaults to local `git user.name`) | `your-git-name` |
| `workflow` | `ingest` \| `advise` \| `learn` \| `other` | `advise` |
| `intent` | short category of the ask | `covered-call`, `roll`, `assignment`, `LEAP-entry`, `ingest-screenshot`, `portfolio-check` |
| `symbols` | tickers involved (not sizes) | `["XYZ","ABC"]` |
| `scripts_used` | engine modules that ran | `["filter","regime","scorecard"]` |
| `outcome` | what happened | `recommended`, `rejected`, `stored:3`, `answered` |
| `friction` | **most important** — gaps, missing inputs, errors, things asked-for-but-unsupported (see *What counts as friction* below) | `"asked for tax-lot-aware roll; not supported"` |
| `handled` | `full` \| `partial` \| `manual` — how cleanly the deterministic path served the ask: gated path end-to-end / path ran but needed manual supplement / no path, reasoned by hand. Feeds the **clean-decision rate**, the project North Star (`METRICS.md`) | `partial` |
| `notes` | anything else useful | `"prefers concise verdicts"` |

```python
import usagelog
usagelog.log_event(
    "usage", user="your-git-name", workflow="advise", intent="roll",
    symbols=["XYZ"], scripts_used=["filter","regime","scorecard"],
    outcome="recommended",
    friction="wanted to compare rolling vs. letting it assign; no side-by-side",
    handled="partial",
)
```

### What counts as friction (and what to skip)

There is no auto-detector — `friction` is filled in by **agent judgment** at the
end of the interaction. The test for a good entry: **could a future reader turn it
into a fix?** That means naming the *missing capability*, not the symptom, and
(at least implicitly) pointing at where in the system it would land. The recurring
kinds, and the improvement surface each one feeds:

| Kind of friction | What it signals | Lands in |
|---|---|---|
| **Missing analysis path** — a real situation/strategy the engine has no gate or scorecard for | a whole capability is absent | a new `scripts/` module or gate |
| **Wrong scope / assumption** — a script ran, but its built-in assumption didn't fit the case | existing logic is too narrow | generalize an existing script |
| **Missing or unreliable data** — needed an input we don't fetch, or the value was distorted/empty | a data-source gap | `marketdata.py` / a new feed |
| **Had to ask / defaulted** — the system asked for, or fell back to a default on, something it should know about the user | personalization gap | a `memory/` fact (Workflow 3) |
| **Error / breakage** — timed out, crashed, mis-parsed, or returned empty when it shouldn't | reliability gap | a fix + a regression test |
| **Process / guardrail** — the *way of working* nearly went wrong (almost duplicated an existing system, built before converging) | the framework itself leaked | a `SKILL.md` / `LOOP.md` / guardrail tweak |
| **User-wish** — the user proactively wants a capability ("I wish it could X"), independent of anything going wrong | real demand, unproven need | one Parked line in `BACKLOG.md` and a `friction` note — never a proposal or a build in her session; the builder decides outside it (`EVOLUTION.md`, "Who decides what, and where") |

Real entries from this log, by kind:
- *Missing path* — "no gate exists for managing an EXISTING long LEAP into earnings; had to reason from principles + manual BS"
- *Wrong scope* — "concentration caps in `portfolio.py` assume a single-account view; no household/cross-account aggregation"
- *Unreliable data* — "Polygon plan has no bid/ask quotes → had to estimate premium; `iv_regime` None because realized vol was distorted by the earnings gap"
- *Had to ask* — "no stored user params, so caps used the default 25%"
- *Process* — "nearly built a parallel ledger before noticing existing `BACKLOG.md`/`LOOP.md`"

**Anatomy of a good entry**
- **Name the gap, not the feeling.** "no CSP scorecard path" ✅ — not "the put analysis was weak" ❌.
- **Include the workaround.** Recording that you had to *estimate premium by hand* or *reason from principles* captures the cost and is the tell that a deterministic path is missing.
- **Reference recurrence.** If it's the same root cause as a prior entry or a backlog ID, say so ("same as G-007") — recurring friction is what earns a build unit.
- **Tie it to the ask.** "asked for X; not supported" beats "X is missing" — it shows real demand.

**Not worth logging** (noise, not signal)
- Vague dissatisfaction ("felt slow", "a bit clunky") with no named gap.
- One-off flukes that aren't a system property (a typo, a transient network blip).
- Anything already captured as a backlog item — reference the ID instead of re-logging.
- Anything you can't state without a private number — omit the number or the event (privacy is non-negotiable, above).

## Reviewing it (the improvement loop)

Periodically (a quick manual pass, or a scheduled review) run:

```python
import usagelog, json
print(json.dumps(usagelog.summarize("usage"), indent=2))
```

`summarize()` returns counts by user / workflow / intent, top symbols, and the
full **friction list**.

**It counts interactions, not lines.** `total`, `by_user`, `by_workflow`,
`by_intent` and `top_symbols` count each interaction once, whether the engine,
the model or both wrote about it (`usagelog.interactions`):

- Events of one user that follow each other within `INTERACTION_GAP_MIN`
  (15 minutes, measured — see the constant) are one interaction, unless both
  carry a `turn` stamp and the stamps differ.
- An interaction holds at most one model event. One that has a model event is
  filed the way the model named it. One the engine alone wrote is filed under
  the workflow nearest the ask (advise, then ingest, learn, discover, other)
  and once under each engine intent it ran.
- With model events only — every line before 2026-11-24 — each event is its own
  interaction, so older counts are unchanged.
- `events` and `by_source` are the raw line counts; `code_only_interactions`,
  `engine_calls` and `engine_not_ok` (engine outcomes other than `ok`) describe
  the engine's side. `read_events(..., source="code" | "model")` filters by writer.
- Friction, `by_handled` and every clean-decision figure read model events
  only. Once the model logs only on friction, the clean-decision rate stops
  describing ordinary interactions; the proposal ledger (`scoreboard.py`) is
  the measure of how advice did.
- The pre-market job writes no event, so a morning it ran does not show here;
  `store/dashboard/morning.md` carries its own timestamp.

The grouping is a heuristic and can miscount at the edges: two engine-only
interactions inside 15 minutes merge when no checkpoint ran between them (sync
off, off `main`, a blocked checkpoint); one interaction splits when its engine
calls are more than 15 minutes apart, or when a commit is made in the middle
of it. For an exact count of turns use `scripts/sessionstats.py`.

Read it for:

1. **Top intents** → what the user actually uses → make those paths smoother /
   shorter; promote them in `SKILL.md`.
2. **Friction list** → the backlog of improvements. Recurring friction → a new
   `BACKLOG.md` unit or a tweak to the framework/scripts.
3. **Symbols** → which names she watches → pre-warm market-data, tune sizing
   caveats (semis/hardware smaller) for her actual book.
4. **Per-user tailoring** → turn durable preferences observed here into proper
   `memory/` facts via Workflow 3 (Learn). Usage log = raw signal; `memory/` =
   curated parameters. Promote, don't duplicate.

This is the "dreaming"/curation idea from `cowork-deep-research.md` applied to
usage: collect signal continuously, curate it into the system periodically.
