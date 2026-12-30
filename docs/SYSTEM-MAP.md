# SYSTEM MAP — options-advisor

Reconstructed 2026-07-24; reconciled 2026-07-29 and 2026-08-07; **reconciled
against the code on `main` (commit `0d0071f`) on 2026-11-24**. One section per
flow. Each section has the same cells — Trigger, Writes, Verification,
Boundary (act / ask / never) — then notes, a diagram and a stamp. Drift
between this map and the repo is itself a finding. `none` and `unknown` are
honest entries; do not soften them.

**Every number here is a dated snapshot that nothing refreshes.** Read a
figure as "as of the stamp", never as current. Two earlier audits found stale
figures in this map reading better than reality, and the 2026-11-24 audit
left the map unreconciled.

**What this pass could and could not see.** It ran in a git worktree, which
holds tracked files only: no `store/`, no memory fact bodies, no `.env`. Cells
that depend on those are marked `unknown`, or cite a dated tracked record (a
`BACKLOG.md` Done line or `AUDIT.md`) by name. A few local state files
were checked for existence only (never opened) on 2026-11-24;
those cells say so.

## What loads, and how big it is

Measured 2026-11-24 from tracked files.

- Every session: `CLAUDE.md` 3,283 B, the user auto-memory index outside the
  repo (3,342 B), and whatever the `SessionStart` hook prints.
- On demand: `skills/options-advisor/SKILL.md` 58,751 B / 609 lines (`LOOP.md`
  says under 500 lines; nothing enforces it) · `memory/INDEX.md` 113,198 B /
  343 fact lines · `reference/RESEARCH.md` 189,824 B · `reference/SCREENER.md`
  86,155 B · `reference/FRAMEWORK.md` 70,748 B · `reference/UPDATING.md`
  65,838 B · `reference/RISK-LEVELS.md` 21,140 B · `BACKLOG.md` 234,626 B.
- An advise turn reads `CLAUDE.md`, `SKILL.md` and `INDEX.md` before any
  position: 175,232 B. The first advise of a day adds `SCREENER.md`:
  261,387 B.
- `store/scan/last_scan.json`: size `unknown` (gitignored).
- Median context per turn was 407k tokens over 2026-10-07 → 2026-11-24
  (`AUDIT.md`, run 2026-11-24). Not re-measured since.
- The only size limit that code enforces is the 300-character cap on a memory
  fact description (section MH).

## What runs without the model

Verified 2026-11-24 against `.claude/settings.json` and the scripts.

- **`SessionStart`** (matcher `startup|resume|clear`) → `check-remote.sh`.
  Reports only; always exits 0. It prints: a stale `index.lock`; sync switched
  off; the note the last `Stop` hook left in `store/.checkpoint-status`; extra
  worktrees or unmerged branches, with instructions to check for a live
  session and make a rescue commit before removing anything; a failed fetch;
  local commits not pushed; origin ahead. It also refreshes the dashboard page
  (section DB) — its one write apart from the fetch itself.
- **`Stop`** → `check-checkpoint.sh`. Never blocks a turn; always exits 0. In
  order: the session-end line (`sweep.py`), the dashboard refresh, the backup
  reminder (`backup.sh --nag 7`), then the checkpoint (`checkpoint.sh`,
  section W0). Its output reaches the user after the model has stopped, not the
  model.
- **`pre-commit` and `commit-msg`** → `privacy-scan.sh`. Both hook files are
  present in this clone (checked 2026-11-24). `.git/hooks` is not tracked, so
  each clone installs them once; `checkpoint.sh` refuses to commit when
  `pre-commit` is missing. Any other clone: `unknown`.
- **Checks at the write path.** `usermemory.write_fact`: source must be one of
  four values; description at most 300 characters and free of private
  figures; the body of each of twelve machine-read facts must pass its own
  parser; a write to an archived name is refused. `usagelog.log_event`:
  private figures refused in four text fields; `handled` required on an advise
  event. `ingest.apply_ingest`: every record validated before any is written.
  `ledger.append`: strict field checks, a hash chain, no backdating.
- **Session-end line** (`sweep.py`, report only): memory consistency issues,
  facts awaiting her confirmation, the advisor's own dated notes, facts stale
  past 30 days; research reports past their refresh date and runs never
  adjudicated; ledger rows on record, rows scored, record problems. The
  clean-decision rate is still computed inside `run_sweep` but is no longer
  printed. Nothing drains any of these counts.
- **CI** (`.github/workflows/tests.yml`): pytest and the research-harness
  smoke test, on push to `main` and on pull requests. No script, hook or
  contract step reads the result.
- **Schedules: one.** The pre-market job (section PM) was switched on late on
  2026-11-24 as the desktop-app scheduled task `options-premarket-readout`,
  weekdays at 6:00 AM local time. No LaunchAgent or crontab entry exists.
- **`hooks/hooks.json`** is a second copy of the hook wiring for a plugin
  install (it uses `CLAUDE_PLUGIN_ROOT`). The plugin was not in the installed
  list on 2026-11-24, so only `.claude/settings.json` is live. If both were
  wired, `checkpoint.sh` takes a lock and the second run exits quietly.
- **Local permission rules** (`.claude/settings.local.json`, gitignored, last
  changed 2026-08-07): allow `git fetch`, `git rev-list`, `git add`,
  `git commit`, `git push origin main`; deny `git commit --no-verify` / `-n`
  and `git push --force` / `-f`. All are matched by prefix, so a reordered
  flag is not caught. Whether these rules are consulted for commands a hook
  runs: `unknown` (not tested).

## Shared targets and concurrency

- Single-file writes are atomic (temp file, then rename) in the record
  store, the memory store, the scan stamp, the dashboard and the pre-market
  files. Ledger writes are one appended line with a flush.
- `checkpoint.sh` takes a lock directory inside the git directory; a lock
  older than two minutes is treated as left by a killed run.
- `usage/events.jsonl` has a union merge driver. `memory/INDEX.md`,
  `BACKLOG.md` and `RESEARCH.md` have none; the skill's rule is that a
  conflict in them is shown to the user, never resolved by the model alone.
- No rule says which flow may write a shared target. The shared ones: `main`
  (W0 and W5), `BACKLOG.md` (W0's hook and W5), `memory/INDEX.md` (W3 and MH
  regenerate it; W0 commits it), `store/scan/last_scan.json` (W6 and PM),
  `store/ledger/outcomes.jsonl` (PM only today), `store/dashboard/` (DB and
  PM, different files).
- Of 1,433 commits since 2026-08-07, 1,432 have one author and 1,231 are
  checkpoint commits. Two machines committing at once is still untested, not
  disproven.

## Outside dependencies

- **Polygon**: no options bid or ask on this plan and no historical IV
  series. Requests per scan: `unknown` — it was about 183 for 46 names on
  2026-08-07 and the scan fetched 63 names on 2026-11-24 (B-044). No request
  budget and no backoff; a rate-limit response is reported, not retried. No
  holiday calendar anywhere: weekdays stand in for sessions.
- **Market Chameleon** page read for IV percentile, one ticker at a time.
  `completeness.py:84,297` and `filter.py:29,55` still name Barchart, which
  has been blocked since 2026-06-23.
- **Broker data**: screenshots and exports, plus a Chrome read of her own
  logged-in broker pages.
- **GitHub remote** (`origin`; visibility not
  re-checked). Push uses whatever credential git already has on the machine.
- **macOS**: Keychain and `openssl` for backups (BK); `osascript` for the
  pre-market notification (PM).
- **`claude` CLI**, signed in and new enough to run the advisor's model, for
  evals (EV). On 2026-11-24 it was neither (B-042; `evals/README.md`).

---

## W0 — Checkpoint sync

Trigger: `SessionStart` hook (reports) and `Stop` hook after every
interaction (commits and pushes). The model runs git itself only to pull or
merge when origin is ahead, and to commit and push its own system changes.
· Writes: commits on `main` titled `chore(checkpoint): auto — …` holding
added or modified `usage/events.jsonl`, `memory/INDEX.md`, `BACKLOG.md`,
tracked `research/*.md` and new `research/YYYY-MM-DD-*.md`; a push of the
hook's own commits, plus a plain sync merge of origin (two parents, the second
already on origin); `store/.checkpoint-status` when something went wrong
(removed on a clean run); a lock directory in the git directory. Shares `main`
and `BACKLOG.md` with W5.
· Verification: `test_checkpoint_hook.py`; three fresh-context review passes
recorded on B-045. At run time a refused commit or a push that did not land is
detected from git's exit status, written to the status file, and printed by
`check-remote.sh` at the next session start. Behaviour over real sessions:
**not yet measured** — one `chore(checkpoint): auto` commit existed when this
was stamped, and the target in `AUDIT.md` (the model commits, pushes or logs
in under 0.05 of turns, from 0.84) has not been re-measured. No usage-log
bucket covers sync.
· Boundary: **act** — routine files, by code, with no ask. The model acts on
system changes only after pytest passes, and verifies its own push by exit
status. **Never** (enforced in `checkpoint.sh`): a system file; a deletion or
rename; any other untracked file; anything while a merge, rebase, cherry-pick
or revert is open or the index holds conflict entries; a file with conflict
markers; any commit when the privacy hook is not installed; a force, rebase or
pull.

Notes:
- Off `main` the hook commits nothing. With `store/.no-sync` present (the
  model creates it when the user says "don't sync") it commits and pushes
  nothing.
- While a commit the hook did not make sits unpushed on `main`, the hook
  pushes nothing; its own commits go out with the model's push.
- Mid-session the model never sees the hook's output. A problem reaches it
  only at the next session start.
- Accepted limits recorded on B-045: a system edit swept into a sync-merge
  commit would be pushed with it; the status note can go stale on another
  branch; after a killed run the lock silences the hook for two minutes.

```mermaid
flowchart LR
  SS["SessionStart: check-remote.sh"] -->|"prints drift, stranded work, checkpoint note"| MODEL["model"]
  MODEL -->|"pull or merge; commit and push system changes"| MAIN["main and origin"]
  STOP["Stop: check-checkpoint.sh"] --> CP["checkpoint.sh"]
  CP -->|"commit routine files; push own commits"| MAIN
  CP -->|"on a problem"| NOTE["store/.checkpoint-status"]
  NOTE --> SS
```

Last reconciled: 2026-11-24

## W1 — Ingest

Trigger: the user drops broker data, or the model re-marks from a live browser
read.
· Writes: `store/` position, trade and snapshot records through
`ingest.plan_ingest` → `ingest.apply_ingest` (which call `datastore.save_*`).
Gitignored, no history, and no backup today (BK).
· Verification: `apply_ingest` validates every record first and writes
nothing if one is invalid. `datastore` normalises long/short, refuses a
restated quantity that carries the old cost basis unchanged, and guards
snapshots per broker. Snapshot ingests get `crosscheck_snapshot`. `plan_ingest`
returns a `completeness` list for positions and trades — a gap is asked for,
never filled, and never blocks the store. Whether every write goes through
`apply_ingest`: `unknown` (11 of 22 ingest events called `save_*` directly on
2026-08-07; not re-measured). The screenshot read itself: **none** — nothing
reads a stored number back against the image.
· Boundary: **act** once records validate. **Ask** for a required field that
is missing and for any number that cannot be read cleanly. **Never** invent a
greek or a mark.

Notes:
- After a re-mark `SKILL.md` Workflow 1 tells the model to run the loss-line
  sweep (`screener._loss_triggers_from_store`) and, on a close or assignment,
  to re-read the `dated-plans` fact. Both are prose duties.
- `readout.render_after_ingest` does the same by code — it always runs the
  loss-line sweep and lists plan lines naming the stored instrument — but
  `SKILL.md` does not call it. It runs only if the model chooses to.

```mermaid
flowchart LR
  DROP["broker file or browser read"] --> MODEL["model normalises records"]
  MODEL --> PLAN["ingest.plan_ingest"]
  PLAN -->|"errors or gaps"| ASK["ask the user"]
  PLAN -->|"all valid"| APPLY["ingest.apply_ingest"]
  APPLY --> STORE["store/ positions, trades, snapshots"]
  STORE -.->|"prose duty"| SWEEP["loss-line sweep; dated-plans re-read"]
```

Last reconciled: 2026-11-24

## W2 — Advise

**Due for re-reconciliation.** The trade search was rebuilt on top of the
readout's own eligibility and merged late on 2026-11-24 (`readout.eligibility`,
`income_for`, `put_for`, `decision_items`; `advise.record_ruling`, `resolve`,
`long_call_premium_split`), after this section was written. A rewritten skill
that calls the code below is parked at `refs/candidates/slim-skill` and is not
adopted; until it is, the live path is the prose of `SKILL.md`.

Trigger: any question about a trade or the book.
· Reads: `memory/INDEX.md` and the facts it points to, `store/`, the day's
scan, Polygon, Market Chameleon.
· Writes: on the path `SKILL.md` prescribes, nothing durable beyond W3 and W4
side effects and store writes from a re-mark. The code path can also write
`store/ledger/proposals.jsonl` (through `advise.record`), only when called.
· Verification: **none for the live path.** Nothing checks that the steps of
Workflow 2 ran or in what order. The only trace is the self-reported
`scripts_used` field of the usage event. The measure built to replace that —
the ledger — has no rows: `store/ledger/` did not exist on
2026-11-24.
· Boundary: **never** place, route or simulate a trade — stated in `CLAUDE.md`
and `SKILL.md`, and no module in `scripts/` places an order; but nothing
deterministic stands between the model and a logged-in broker page in the
browser. **Ask** once, in one batch, for what the repo does not know (the
event date first). **Act** on everything else.

What is on `main` is two layers that are not joined:

1. **The skill** (`SKILL.md` Workflow 2, seven steps of prose). The model
   loads context, assembles the candidate by hand, and calls
   `completeness.check_candidate`, `filter.evaluate_candidate`,
   `regime.recommend`, `portfolio.check_caps`, `scorecard` and `bookrisk`
   itself. Step 7 gates any hold / exit / roll ruling: quote the rule from the
   file, run the numbers through the scripts, a skeptic subagent before
   delivery, and a label on hand-reasoned lines. The skill does not name
   `readout.py`, `advise.py` or the ledger.
2. **The code** (built 2026-11-24: B-048, B-051, B-052, B-053).
   - `readout.py` — `render_scan` renders the readout in a fixed order: what
     needs a decision today, what is available today (at most three
     candidates per objective), what is blocked and why, idle cash, one health
     line. The default is the short readout; `detail=True` returns
     everything. `render_after_ingest` is in W1. `advise_preflight` runs the
     checks an advise turn opens with and names what ran and what failed.
     All three only read.
   - `advise.py` — `build_candidate` fills the gate inputs from the scan, the
     earnings calendar and her standing answers, and lists what it assumed,
     what is missing and what must be asked. `gate` runs completeness →
     filter → regime → her call-writing rules → size caps → book checks; a
     check with no input reads "not run", never "passed", and `presentable`
     is the field to read before showing a result as passing. `find_trades`
     is the bounded search: the regime's own delta and days bands on the two
     nearest expiries, at most four candidates per symbol plus, for calls,
     her second row at the low-delta end of the band; every candidate is
     returned with a status, rejects beside passes, never widened. A structure
     outside covered calls, PMCC short calls and cash-secured puts is
     `unsupported`. `record` is the only writer.
   - Callers on `main`: `premarket.py` calls `render_scan`. Nothing in
     `scripts/` or `SKILL.md` calls `advise.build_candidate`, `gate`,
     `find_trades` or `record`; only the tests do.

The ledger (`ledger.py`): three files under `store/ledger/`, append-only,
each line chained to the previous one by hash, backdated entries refused.
- `proposals.jsonl` — written by `advise.record`: a `proposal` per symbol with
  passing rows and a `gate_reject` per rejected symbol whose mechanical
  control could be priced. The ledger also accepts `ruling` and
  `search_candidate` rows; no script writes either, so hold / exit rulings
  are not recorded by code.
- `resolutions.jsonl` (what she did) — `ledger.record_resolution` exists and
  has no caller.
- `outcomes.jsonl` — written by `scorer.score`, which only `premarket.py`
  calls. Scoring is at expiry value against the stated credit, from completed
  daily closes; a row recorded on or after its outcome date is marked invalid.
- `scoreboard.py` reads all three and reports calibration, the two error
  rates, pick versus mechanical default, written call versus unwritten
  shares, and ruling hit rate, each with its n and whether it is decidable
  yet. It is a monthly report by design; nothing runs it — trigger: none.

Standing answers, as code reads them:
- **Risk level.** Her declared level is the standing level and is not
  asked weekly (`RISK-LEVELS.md`, "Moving Between Levels"). `advise._risk_level`
  treats the `weekly-risk-level` fact as standing only when its description's
  `STANDING DEFAULT … Level n` names the same level as `CURRENT`; a temporary
  level written beside the default reads as that week's declaration and
  lapses. `SKILL.md` still describes a weekly ladder and points at the
  `risk-level-framework` fact; both facts exist once `/setup` has run.
  How long a move up or down lasts is unruled.
- **Assignment.** `advise.build_candidate` reads the machine-read
  `assignment-rulings` fact. `SKILL.md` step 2 still tells the model to check
  the per-name prose rulings instead.
- **Ownership.** True when the name is held in the store or is on the
  own-worthy list of `csp-lens-params`.

Known drift on this path, verified against the tracked index: `SKILL.md`
names the facts `iv-percentile-floor` and `preferred-delta`, and neither
exists.

Usage-log reading on 2026-11-24, for what it is worth: share of advise events
tagged `handled=full` is 0.51 over the life of the log and 0.0 over the last
ten. Nothing prints it any more (W4).

```mermaid
flowchart TD
  ASK["trade or book question"] --> SKILL["SKILL.md Workflow 2: model assembles inputs by hand"]
  SKILL --> GATES["filter, regime, portfolio, scorecard, bookrisk"]
  GATES --> ANSWER["recommendation in chat"]
  ASK -.->|"not called by the skill"| CODE["advise.build_candidate, gate, find_trades"]
  CODE -.-> REC["advise.record"]
  REC -.-> LEDGER["store/ledger/proposals.jsonl"]
  LEDGER -.-> SCORER["scorer.score, run by premarket.py only"]
  SCORER -.-> BOARD["scoreboard.py, run by hand"]
```

Last reconciled: 2026-11-24

## W3 — Learn

Trigger: the user states a preference or limit, or the model observes a pattern.
The model decides when; nothing prompts it.
· Writes: `memory/<fact>.md` (gitignored) and a full regeneration of the
tracked `memory/INDEX.md`, which W0's hook then commits and pushes.
· Verification: at write, `usermemory.write_fact` refuses an unknown source,
a description over 300 characters, a description carrying private figures,
a machine-read body its parser rejects, and a write to an archived name.
`ratify_fact` records her sign-off without changing content or the `updated`
date. `source="stated"` is still the model's own report: **none** checks it
against what she said. At read time the session-end line counts consistency
issues, facts awaiting her confirmation and stale facts; nothing acts on
them.
· Boundary: **act** — writes need no ask. **Never** a private figure in a
description (enforced), an inferred value written as stated (prose only), or
a correction appended below the text it corrects (prose only).

Notes:
- Twelve facts are parser inputs checked at write: `csp-lens-params`,
  `technical-lens-params`, `earnings-calendar`, `recovery-watch`,
  `price-levels`, `watch-universe`, `book-risk-params`, `account-approvals`,
  `dated-plans`, `spread-lens-params`, `share-campaigns`, `assignment-rulings`.
- `assignment-rulings` is parsed by `advise.parse_assignment_rulings`: one
  `<broker> <TICKER>: yes|no` line per ruling; a malformed line raises naming
  the line, and a second line for the same account and name is a conflict,
  not an overwrite. Its only reader is `advise.build_candidate` (see W2).
- `overwrite-entry-floor` carries a pinned `rent_floor_pct` line that
  `screener._rent_floor_from_memory` reads first; a pinned floor wins over the
  derived one, and a malformed pin makes the floor unreadable rather than
  falling back. This fact is **not** in the write-time parser list, so a bad
  pin is stored and shows up only when the floor is next read.
- Queue sizes on 2026-11-24, from tracked records (bodies are not in a
  worktree): 21 standing facts awaiting her confirmation and 153 dated notes
  (B-050); 237 facts stale past 30 days (`AUDIT.md`). In the tracked index,
  120 of 343 lines are tagged inferred and 68 research.

```mermaid
flowchart LR
  SAID["she states it, or the model infers it"] --> WF["usermemory.write_fact"]
  WF -->|"cap, privacy, parser, source checks"| BODY["memory/fact.md"]
  WF --> INDEX["memory/INDEX.md, tracked"]
  INDEX --> HOOK["W0 Stop hook commits and pushes"]
  BODY --> READERS["scan lenses, advise.build_candidate, rent floor"]
```

Last reconciled: 2026-11-24

## W4 — Usage log

Trigger: the close of every interaction — a prose duty in `SKILL.md`
Workflow 4. The model still writes the event itself. Nothing detects a
forgotten one.
· Writes: one line appended to `usage/events.jsonl` (tracked, union-merged,
never rotated: 1,391,735 B and 1,816 events, the largest tracked file). W0's
hook commits and pushes it.
· Verification: `usagelog.log_event` raises on a private figure in `intent`,
`outcome`, `friction` or `notes`, and on an advise event with no `handled`
value. An unknown workflow name is filed as `other`. `intent` is free text
and cannot be aggregated (1,663 distinct strings in 1,814 events, `AUDIT.md`).
Whether an interaction was logged at all: **none**.
· Boundary: **act**. **Never** sizes, dollar amounts or account values
(enforced at write and again at commit).

Notes:
- Buckets are `ingest`, `advise`, `learn`, `discover`, `other`. Sync, evolve,
  research, the pre-market job and backups have none.
- The clean-decision rate that `handled` feeds is no longer printed at
  session end. `reference/METRICS.md` still names it the north star. Its
  replacement, the ledger and scoreboard, has no rows (W2). So on 2026-11-24
  no outcome measure is being reported to anyone.
- Moving the log write from the model to code is planned and not done
  (`AUDIT.md`, status 2026-11-24).

```mermaid
flowchart LR
  END["interaction ends"] -->|"prose duty"| MODEL["model calls usagelog.log_event"]
  MODEL -->|"privacy and handled checks"| LOG["usage/events.jsonl"]
  LOG --> HOOK["W0 Stop hook commits and pushes"]
```

Last reconciled: 2026-11-24

## W5 — Evolve

Trigger: the user hits a limitation or asks for a capability, mid-session.
· Writes: `main` (shared with W0); `BACKLOG.md` — Parked `G-` lines and frozen
Done `QF-` / `E-` / `B-` lines (W0's hook also commits `BACKLOG.md`); any
system file, including strategy constants; build worktrees under
`.claude/worktrees/` (gitignored).
· Verification: pytest in the worktree and again on `main` after the merge
(2,182 passed in this pass, exit 0). A fresh-context reviewer is mandatory
when a build touches a strategy surface, and its outcome goes on the Done
line: of the 2026-11-24 builds, B-040, B-041, B-044, B-045 and B-053 record
reviews, several with blocking findings that were reproduced; B-042 and B-043
record that no strategy surface was touched. CI runs after the push and
nothing reads it. `LOOP.md`'s limit of 500 lines for `SKILL.md` is not
enforced (609 today).
· Boundary: **ask** — her yes gates the idea, and gates the diff only for a
quick fix that edits a strategy surface. **Act** on merge and push once the
suite is green on `main`. **Never** edit a Done line, weaken a test to get
green, or force-push `main` (a late no is a revert).

Governance as it stands on `main` (`reference/EVOLUTION.md` v2 of 2026-07-04,
and `LOOP.md`):
- Three sizes. A quick fix is done inline on her yes. A feature idea goes to
  a deliberation subagent whose default verdict is PARK and comes back the
  same session as BUILD, PARK or REJECT. An approved build goes to a build
  subagent in its own worktree, test-first, and the main session merges and
  pushes it before the interaction ends.
- Her in-session yes is the sign-off for both strategy and engineering
  changes; the owner audits afterwards from Done lines and git history.
- The split agreed in `AUDIT.md`'s 2026-11-24 dispositions — strategy rules on
  her yes, prompt and engineering changes by the builder outside her trading
  session — is **not** written into `EVOLUTION.md` or `LOOP.md`.

Notes:
- `LOOP.md` names `.claude/worktrees/evolve-<slug>` for the manual fallback.
  Build agents get `agent-<id>` worktrees on `worktree-agent-<id>` branches;
  four such branches existed in this clone when this was stamped, one of them
  this reconcile. While any exists, `SessionStart` prints the stranded-work
  warning.
- Every deliberation agent is told to read `BACKLOG.md` (234,626 B; 31 open
  parked lines against a prune threshold of about 15).
- Whether a hygiene pass or the unused-feature sweep in `EVOLUTION.md` has
  ever run: `unknown`.

```mermaid
flowchart TD
  WISH["she names a gap"] --> SIZE{"size"}
  SIZE -->|"quick fix"| QF["inline on her yes"]
  SIZE -->|"feature"| DELIB["deliberation subagent, default PARK"]
  DELIB -->|"PARK or REJECT"| PARKED["BACKLOG.md Parked"]
  DELIB -->|"BUILD and her yes"| BUILD["build subagent in a worktree, test-first"]
  BUILD -->|"strategy surface"| REVIEW["fresh-context reviewer"]
  BUILD --> MERGE["main session merges, runs pytest, pushes"]
  REVIEW --> MERGE
  QF --> MERGE
  MERGE --> DONE["BACKLOG.md Done line"]
```

Last reconciled: 2026-11-24

## W6 — Discover

Trigger: `screener.scan_is_stale("store")` is true on the first advise or
discover ask of the day; the model then runs `run_scan` in the foreground.
The pre-market job runs the same scan when it runs (PM).
· Reads: the `watch-universe` fact and the other machine-read facts (W3),
store positions, Polygon.
· Writes: `store/scan/last_scan.json` — one slot, replaced atomically, no
history. A scan that fetched under half its universe is not stamped. PM
writes the same file.
· Verification: the stamp persists which lenses were up (`lens_status`),
`degraded` with its reason, and typed `fetch_failures`. `SKILL.md` makes a
down lens and an incomplete fetch mandatory readout lines — prose.
`readout.render_scan` enforces the same by code (a warning at the top, the
word "clean" banned, tests in `test_readout.py`), but in a live session the
model still composes the readout itself; only the pre-market file is
rendered by code. Whether a given day's scan ran: **none** — a skipped day
leaves no trace.
· Boundary: **act**, with no ask — third-party requests with no budget. The
scan finds candidates only; it **never** clears the earnings window or
replaces the Workflow 2 gates.

Notes:
- Changed since August (B-044): implied volatility and liquidity are sampled
  at the expiry nearest 30 days inside a 14–50 day fetch, and the sampled
  expiry is recorded; a confirmed earnings date more than 60 days old no
  longer clears the event window.
- `SKILL.md` Workflow 6 still says the scan is never a scheduled task. PM
  reverses that once it is switched on, and the skill does not tell the model
  to start from the morning file.
- Not re-verified in this pass (they live in memory bodies): how many
  earnings-calendar entries are past dates, how many universe names have no
  calendar entry, whether the own-worthy list matches the universe.

```mermaid
flowchart LR
  FIRST["first ask of the day"] --> STALE{"scan_is_stale"}
  STALE -->|"yes"| SCAN["screener.run_scan"]
  PM["premarket.py, when run"] --> SCAN
  FACTS["machine-read memory facts"] --> SCAN
  POLY["Polygon"] --> SCAN
  SCAN --> STAMP["store/scan/last_scan.json"]
  STAMP --> READ["readout: by the model in session; by render_scan in PM"]
```

Last reconciled: 2026-11-24

## R — Research

Trigger: an open domain or strategy question — mandatory from W5 when a
threshold or rule would otherwise be guessed; also thesis and market
questions raised in a session.
· Writes: `reference/RESEARCH.md` §4 for a strategy rule (a system file: the
model commits it) or `research/YYYY-MM-DD-<slug>.md` with a `Refresh-by:`
date for a market or thesis report (W0's hook commits it), plus a memory fact
linking to the report; working state in gitignored `research/.runs/`.
· Verification: the harness `.claude/workflows/deep-research.js` has not
changed since 2026-07-29. Two tiers, deep and lite; both take three votes per
claim and drop a claim on two refutations; a claim without a quorum is
reported as unadjudicated, not refuted. The two places that pick a claim's
"best" verdict use different rules (line 341 takes the first non-refuted
vote, line 383 the most confident). The CI smoke test stubs every agent and
asserts nothing about adjudication. `research_index.check` runs at every
session end: 64 of 102 dated reports were past their refresh date or undated
on 2026-11-24. Orphaned and unadjudicated runs: `unknown` from a worktree.
`RESEARCH.md` §4 is not swept at all (the file carries 11 `Refresh-by`
lines).
· Boundary: **act** — research starts without an ask when the hook detects
the question, and one run spawns tens of agents. **Never** author a strategy
number that no source states.

Notes:
- The harness is always started by script path, never by name, after the
  `directing-research` skill frames the question.
- `research/` holds 3-vote reports and unverified readouts side by side with
  no field that says which is which.

```mermaid
flowchart LR
  Q["open question"] --> FRAME["directing-research skill"]
  FRAME --> HARNESS["deep-research.js: search, fetch, 3-vote verify"]
  HARNESS -->|"strategy rule"| RES["RESEARCH.md section 4, committed by the model"]
  HARNESS -->|"market or thesis"| REP["research/dated report, committed by the Stop hook"]
  REP --> FACT["linking memory fact"]
  REP --> SWEEP["research_index.check at session end"]
```

Last reconciled: 2026-11-24

## PM — Pre-market job

Trigger: the desktop-app scheduled task `options-premarket-readout`, weekdays
at 6:00 AM local time, switched on late on 2026-11-24. Its only instruction is
to run the one command. It runs only while the desktop app is open; a weekend
run skips itself. Nothing in the repo installs the schedule — it lives in the
app, per machine.
· Writes: `store/dashboard/morning.md` (short readout), `morning-full.md`,
`.alerts-seen.json`; `store/scan/last_scan.json` through `run_scan` (shared
with W6); `store/ledger/outcomes.jsonl` through `scorer.score`; one macOS
notification, only for items new since its last run (a loss line fired, a
written level that first fired within two sessions, a plan due today, a
failed or incomplete scan).
· Verification: `test_premarket.py`. A failed scan replaces the morning file
with the failure, so yesterday's readout is never left looking current; an
incomplete scan is labelled at the top; a scoring failure is one line and
does not fail the job. Whether the job ran on a given morning: **none** — no
heartbeat, and a missed morning is silent (the laptop must be awake). No
morning file existed before the first hand run late on 2026-11-24.
· Boundary: **act**, with no ask. **Never** advises or decides, and nothing
leaves `store/`.

Notes:
- The script is plain code and calls no model. The scheduled-task route
  starts a Claude session whose single job is to run the command, so a model
  is in the launch path even though it is not in the job.
- It is the only caller of the scorer, so ledger outcomes are filled only on
  mornings it runs.
- `SKILL.md` does not mention the morning file.

```mermaid
flowchart LR
  SCHED["desktop-app scheduled task, weekdays 6:00 AM"] --> JOB["premarket.py"]
  HAND["run by hand"] --> JOB
  JOB --> SCAN["screener.run_scan"]
  SCAN --> STAMP["store/scan/last_scan.json"]
  JOB --> RENDER["readout.render_scan"]
  RENDER --> FILES["store/dashboard/morning.md and morning-full.md"]
  JOB --> SCORE["scorer.score"]
  SCORE --> OUT["store/ledger/outcomes.jsonl"]
  JOB -->|"only when something is new"| NOTIFY["desktop notification"]
```

Last reconciled: 2026-11-24

## BK — Backups

Trigger: **none automatic.** `backup.sh` runs when the user or the model runs
it. The `Stop` hook runs `backup.sh --nag 7`, which prints one line when no
backup has ever run or the last is older than seven days.
· Writes: one encrypted archive of `store/` and `memory/`
(`options-advisor-<timestamp>.tar.gz.enc`) in a destination folder that must
already exist and must sit outside the repo; `store/.last-backup`.
· Verification: `backup.sh --verify <archive>` decrypts it and compares it
with the live folders; it is run by hand, and the script prints the command
after each backup. `test_backup.py` covers the script. Nothing verifies a
backup automatically, and the reminder reaches the user only.
· Boundary: **ask** — the destination and the passphrase are hers to set, and
the script exits without writing when either is missing. The model **never**
sees or types the passphrase and never writes an archive inside the repo.

State on 2026-11-24: **there is no backup.** No destination is set
(`store/.backup-dest` absent) and `store/.last-backup` does not exist, so the
script has never completed. `store/` and the memory bodies exist on one disk
only. Whether the Keychain passphrase item exists: `unknown` (not checked).

```mermaid
flowchart LR
  STOP["Stop hook"] --> NAG["backup.sh --nag 7"]
  NAG -->|"one line when a backup is owed"| HER["the user"]
  HER -.->|"sets destination and passphrase, not yet done"| RUN["backup.sh"]
  RUN --> ARCHIVE["encrypted archive outside the repo"]
  RUN --> STAMP["store/.last-backup"]
  ARCHIVE -.->|"by hand"| VERIFY["backup.sh --verify"]
```

Last reconciled: 2026-11-24

## EV — Eval harness

Trigger: **none automatic.** `evalrun.py run --ref <ref>` and
`evalrun.py compare <old> <new>` are run by hand when a change to `SKILL.md`
is up for adoption.
· Writes: `evals/results/<run>/` (gitignored), and a throwaway workspace per
run: the tracked files of the named ref, with `memory/INDEX.md` and
`usage/events.jsonl` replaced, a synthetic `store/` and `memory/`, and a
local bare repo as `origin`.
· Verification: `test_evalrun.py`. `compare` exits non-zero unless no case
loses on a correctness grader and the suite gains on shape graders, three
runs each; a correctness grader that could not be judged blocks; an error
from the CLI stops the run and is never graded as an answer. **The gate has
never been exercised:** no baseline run exists (`evals/results/` was empty on
2026-11-24).
· Boundary: **act**, inside the synthetic workspace. **Never** touches the
real `store/`, memory bodies or `.env`.

Notes:
- Thirteen cases under `evals/cases/`, on an invented book
  (`evals/fixtures/build_fixture.py`). No screenshots, no multi-turn
  conversations, no live broker reads.
- Each run calls the model through the `claude` CLI, which must be signed in
  and current. `claude plugin eval` was not available on the installed CLI,
  so the runner is the repo's own and keeps that command's case layout.

```mermaid
flowchart LR
  REF["git ref of the skill"] --> WS["throwaway workspace with a synthetic book"]
  CASES["evals/cases, 13"] --> RUN["evalrun.py run"]
  WS --> RUN
  RUN -->|"claude CLI"| GRADE["correctness and shape graders"]
  GRADE --> RES["evals/results"]
  RES --> CMP["evalrun.py compare: adopt or not"]
```

Last reconciled: 2026-11-24

## SM — Session metrics

Trigger: **none.** `sessionstats.py` is run by hand. `AUDIT.md` (run
2026-11-24) fixes a baseline and targets and says to re-measure over the
first two weeks of sessions after the skill change; nothing schedules that.
· Reads: the Claude Code transcript files for this repo under
`~/.claude/projects/`.
· Writes: counts, medians and shares to stdout, and to a JSON file when
`--out` is given (the script's own advice is to keep it under `store/`). No
such file existed on 2026-11-24.
· Verification: `test_sessionstats.py`. The transcript format is not a
documented interface, so every figure is a parsing heuristic. **None** checks
the figures against a second method.
· Boundary: **act**, read-only on transcripts. **Never** returns or stores
message text, tickers or numbers from a conversation.

Notes:
- It measures: share of turns where the model commits, pushes or logs usage;
  minutes for the morning run; reply length to a short ask; share of turns
  that are a short go-ahead; replies carrying an internal id; replies that
  open with sync status; context per turn.
- Baseline window 2026-10-07 → 2026-11-24. No measurement after the
  2026-11-24 changes exists yet.

```mermaid
flowchart LR
  T["local session transcripts"] --> S["sessionstats.py, run by hand"]
  S --> OUT["counts to stdout or a JSON file"]
  OUT --> CMP["compared by hand with the targets in AUDIT.md"]
```

Last reconciled: 2026-11-24

## MH — Memory hygiene

Trigger: at every memory write (the description cap and the privacy check);
at every session end (the counts on the session-end line); by hand for
`archive_candidates`, `archive_fact`, `unarchive_fact` and
`compact_descriptions`.
· Writes: `memory/archive/<name>.md` and `memory/archive/INDEX.md`
(gitignored, on one machine only); a regenerated `memory/INDEX.md` (shared
with W3; W0 commits it). `compact_descriptions` rewrites fact files, moving
the old description text into the body; it is a dry run unless told
otherwise.
· Verification: `test_memory_hygiene.py`, `test_privacy.py`. `archive_fact`
refuses a machine-read fact and a parameter or rule fact; `unarchive_fact`
restores the body byte for byte; `get_fact` still finds an archived fact and
marks it. The one-time compaction ran on 2026-11-24 and was checked
afterwards (fact count unchanged, every old description found in its body,
every machine-read body still parses) — per B-047; not re-checked here.
· Boundary: **act** for the cap and the privacy check. **Ask** before
archiving: the candidate list is hers to approve (B-047) — a prose rule; the
code does not require it.

Notes:
- The privacy check gained a position-count rule: a count attached to a
  contract, or a number of shares, contracts or lots, is refused in a
  description, a usage event, a staged tracked file and a commit message.
  Rule caps, the contract multiple and public-company counts pass. At commit
  it judges added lines only.
- Archive candidates are dated analyses older than 60 days that no remaining
  fact links to.
- State on 2026-11-24: `memory/archive/` exists locally and is not
  empty (B-047 recorded nothing archived at build time). What is in it:
  `unknown`. Left open by B-047: seven shortened descriptions still carry a
  count and need rewording by hand; `watch-universe` was skipped by the
  compaction.
- Archiving removes a fact's line from the tracked index while its body stays
  on one machine. Any other machine then has neither.

```mermaid
flowchart LR
  WRITE["any write_fact or ratify_fact"] --> CAP["300-character cap and privacy check"]
  CAND["archive_candidates, by hand"] -->|"her approval"| ARCH["archive_fact"]
  ARCH --> TIER["memory/archive, gitignored"]
  ARCH --> INDEX["memory/INDEX.md regenerated"]
  STOP["Stop hook sweep"] --> LINE["counts on the session-end line"]
```

Last reconciled: 2026-11-24

## DB — Dashboard page

Trigger: both hooks. `dashboard.py --if-stale` runs at `Stop` and, quietly,
at `SessionStart`; it rebuilds only when a store input is newer than the page
or the day has changed.
· Writes: `store/dashboard/index.html` and `store/dashboard/model.json`,
atomically. PM writes its morning files into the same folder.
· Verification: `test_dashboard.py`. Every section degrades to "unavailable"
with a reason, and the command always exits 0. A crash prints one line at
`Stop` and nothing at `SessionStart`.
· Boundary: **act**. It only reads `store/` and `memory/`, fetches nothing,
and **never** feeds a gate, a size or a recommendation; the page never leaves
`store/`.

```mermaid
flowchart LR
  STOP["Stop hook"] --> D["dashboard.py --if-stale"]
  START["SessionStart hook"] --> D
  STORE["store positions, snapshots, scan; book-risk-params fact"] --> D
  D --> PAGE["store/dashboard/index.html and model.json"]
```

Last reconciled: 2026-11-24
