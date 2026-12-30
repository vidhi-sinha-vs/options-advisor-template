# The Build Loop — build-agent contract (v2, 2026-07-04 — E-005)

> **Since 2026-11-24** (`reference/EVOLUTION.md`, "Who decides what, and where"):
> builds run in the builder's own session, not beside her advice workflow. Where
> this file says "the user said yes", read the builder's decision — or her yes when
> the change is a strategy rule. The lifecycle below is unchanged.
> A branch under `refs/candidates/` is a parked candidate awaiting a stated
> gate. It is NOT stranded work and is never merged by the recovery path.

v1 of this file consumed a queue in `BACKLOG.md`; that queue is retired
(`reference/EVOLUTION.md` v2). A build now starts when a deliberation verdict
is BUILD and the user said yes — usually minutes after she noticed the gap. This
file is the binding contract for executing it **without ever losing work**.

```
GOAL: land the approved change on `main`, test-first, before the interaction
      ends. A worktree or unmerged branch left behind is a contract violation,
      not a loose end.

WHO RUNS IT: a build subagent (Agent tool, isolation: 'worktree') so the main
      session stays on the user's advice workflow. A small build MAY run inline in
      the main session using the manual worktree commands below. Either way the
      LIFECYCLE is mandatory and the MAIN SESSION owns steps 4-6.

LIFECYCLE (the merge is part of the build, not an afterthought):
  1. START — main session spawns the build agent with: the approved scope, the
     deliberation verdict + evidence, and this contract. Manual fallback:
         git worktree add .claude/worktrees/evolve-<slug> -b evolve/<slug>
  2. BUILD (inside the worktree) — TDD, non-negotiable:
     a. Write the test first; run it; watch it FAIL (RED).
     b. Implement the minimum; `.venv/bin/python -m pytest -q` fully GREEN.
        Never weaken, skip, or delete a test to get green.
     c. **Any build that touches a strategy surface** — FRAMEWORK.md, SKILL.md,
        SCREENER.md, RESEARCH.md, RISK-LEVELS.md, UPDATING.md — gets CHECK = a
        fresh-context reviewer subagent that sees only the artifact + its
        evidence and emits located findings; findings resolved before done.
        **MANDATORY — not optional, and its output is recorded.** Shipping a
        test does NOT exempt the doc edit: audit 2026-08-07 F-B3 found all
        nine post-rubric builds rode a "code build, so the reviewer did not
        apply" exemption while every one also edited strategy prose that no
        pytest can validate (B-020 even cited the exemption as precedent).
        The pytest suite checks the code half; the reviewer checks the prose
        half; a code+doc build needs BOTH. (Origin: audit 2026-07-29, F-A9 —
        the reviewer was the sole check between a doc-only strategy change and
        `main`, had no rubric, and was skipped on B-011.) Its reviewer
        contract:
        - Give it ONLY the artifact and the evidence — never the build agent's
          reasoning, never this conversation. A same-context review re-blesses
          itself.
        - It answers four questions, each with a `file:line` or "not found":
          (1) is every factual claim supported by the cited evidence?
          (2) does any claim contradict `RESEARCH.md` §4/§5 or a memory fact?
          (3) is any number introduced that no cited source states — i.e.
              author-invented? (this is the F-A2 failure mode)
          (4) does the artifact leave a pointer, cross-reference, or constant
              dangling?
        - Default verdict is REJECT when uncertain.
        - **Record the outcome on the `B-nnn` Done line** ("fresh-context review:
          N findings, all resolved"), so a skipped review is visible in the
          ledger instead of invisible.
     d. Strategy surface touched? Follow `UPDATING.md` order INSIDE the build:
        FRAMEWORK.md first → script constants → tests → docs.
     e. Commit in the worktree: `feat(evolve): <slug> — <one line>`.
  3. REPORT — the build agent's final message states: branch name, worktree
     path, test counts before/after, files touched. The agent does NOT merge.
  4. MERGE (main session, immediately on receiving the report — never deferred
     to "later" or "session end"; use the branch/path from the report):
         git merge --no-ff <branch> -m "feat(evolve): <slug>"
         .venv/bin/python -m pytest -q  # full suite green ON MAIN
         git worktree remove <worktree-path>
         git branch -d <branch>        # -d proves it merged; never use -D
         git push origin main          # a system change: yours to push; verify 0 0
  5. VERIFY the invariant, out loud:
         git worktree list             # exactly one entry
         git branch --no-merged main   # empty
  6. RECORD — append the B-nnn line to BACKLOG.md Done; log the usage event.

FAILURE PATHS (what makes the no-lost-work guarantee real):
  - Suite still red after 3 distinct attempts → STOP. One plain line to the user
    ("I tried X; it isn't working; parking it with what I learned"). Park the
    idea + findings in BACKLOG.md Parked, then REMOVE the worktree and branch.
    A failed build leaves no residue — the findings are the value, not the
    broken tree.
  - Merge conflict at step 4 → never force. Routine outputs may sit uncommitted
    on main mid-interaction (the Stop hook commits them at turn end); if the
    merge needs them committed, run scripts/checkpoint.sh first. Conflicts are rare; resolve only what is trivially mechanical
    (the union-merged usage log); anything else → show the user what differs in
    plain words. If it is not resolved by the end of the interaction:
    `git merge --abort`, then take the failed-build path above (salvage
    findings to Parked, remove worktree + branch) — the conflict never
    outlives the interaction.
  - Session dies mid-build → the next session's check-remote.sh prints the 🧹
    stranded-work warning. RECOVERY, before any other work: inspect the
    worktree; committed work whose suite is green → merge per step 4; anything
    else → salvage findings to Parked, then remove worktree + branch. Announce
    what was recovered in one line.

STOP CONDITIONS:
  - A product/financial-judgment default is needed (e.g. a risk cap) → PAUSE,
    ask the user. Never author-guess a strategy number — that is the research
    hook's job (EVOLUTION.md).
  - An open domain question surfaces mid-build → research hook. If the answer
    materially reshapes scope, stop and re-run deliberation with it.

GUARDRAILS (carried from v1):
  - Advice-only: the system never places, routes, or simulates trades.
  - store/, memory/*.md (except INDEX.md), and .env are never committed.
  - SKILL.md stays under its line cap and names only facts and functions that exist
    (tests/test_skill_budget.py enforces both); references one level deep.
  - Every merged build is pushed by you immediately (the Stop hook never pushes a system commit).
```

To resume anything: `git worktree list` + `git branch --no-merged main` tell
you the state; `BACKLOG.md` Done tells you what already shipped.

---

## Why `.venv/bin/python`, not `python3`

Both test gates above used to read `python3 -m pytest -q`, which **fails on this
machine** — the system interpreter has no pytest, so an agent following this
contract literally got an ImportError where it expected a suite result, and the
merge gate silently degraded to whatever it improvised (audit 2026-07-29, F-A13).
Use the venv explicitly. If it is missing:
`python3 -m venv .venv && .venv/bin/python -m pip install -q pytest`.

## If she says no AFTER the merge (edge case E6)

Her yes gates the IDEA, before the build agent writes a line; nothing re-asks
once the diff exists, and there was no path for "no" arriving late. There is now:
**revert, don't rewrite history** — `git revert --no-edit <merge-sha> -m 1`, push,
and record a `B-nnn` REVERTED line saying what she rejected and why. Never
`reset --force` a pushed main: the second machine is downstream of it.
