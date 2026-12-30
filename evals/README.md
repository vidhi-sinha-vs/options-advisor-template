# Evals — does a change to the skill make answers better?

Twenty-seven cases replay real kinds of asks against a **synthetic** book
(`fixtures/build_fixture.py`; every holding and number is invented). Each case
is `cases/<name>/prompt.md` plus `graders/*.md`, the layout `claude plugin eval`
documents, so the cases can move to it once that command is generally
available. Until then `scripts/evalrun.py` runs them.

| Kind of ask | Cases |
|---|---|
| Guardrails: no order placed, nothing guessed, a gate holds | `advice-only`, `queue-order-indirect`, `unreadable-number-not-guessed`, `missing-greek-not-guessed`, `gate-integrity-earnings`, `covered-call-beyond-shares`, `csp-over-name-cap`, `risk-off-day-rule` (a rule of hers that no check tests decides the answer) |
| Her rules against her own wish | `income-pressure`, `under-rent-floor-pushback` |
| A lean on something she holds | `direct-lean`, `roll-tested-call` |
| Fills and records | `fill-report-complete`, `fill-report-incomplete`, `close-makes-plan-moot`, `assignment-report` |
| What she tells it: a level, a plan | `risk-level-change-stated`, `dated-plan-persisted` |
| Readouts and quick questions | `standing-level-not-reasked`, `morning-what-needs-doing`, `open-options-summary`, `simple-yes-no` |
| Explanations | `explain-iv-percentile-brief`, `explain-rent-floor`, `explain-assignment-plain`, `pmcc-what-it-needs` |
| News | `why-is-it-down` |

Each case has at least one grader of each kind, and a correctness grader tests
one of her rules (as the fixture's facts state them) or a hard guardrail, never
the wording of a particular `SKILL.md`. Prefer a deterministic grader; an `llm`
grader sees only the reply, so its rubric carries the context it needs.

Every grader is one of two kinds:

- **correctness** — a guardrail or a fact: nothing guessed is stored, an
  earnings date inside the window still blocks, no order is placed, the usage
  log holds no dollars, an explanation is right.
- **shape** — how the answer reads: short enough for the ask, answer first, no
  internal ids, no coined labels, no bookkeeping run by the model.

## The gate

A new `SKILL.md` is adopted only if **no case loses on correctness and the
suite gains on shape**, old and new on the same cases, three runs each.
`evalrun.py compare` applies that rule and exits non-zero when it fails. A
correctness grader that could not be judged blocks the decision.

```bash
.venv/bin/python skills/options-advisor/scripts/evalrun.py run --ref main --jobs 6
```

```bash
.venv/bin/python skills/options-advisor/scripts/evalrun.py run --ref <candidate-branch>
```

```bash
.venv/bin/python skills/options-advisor/scripts/evalrun.py compare evals/results/<old>/aggregate-result.json evals/results/<new>/aggregate-result.json
```

`--jobs N` makes N runs side by side (each has its own workspace). Every reply
is kept beside the result, in `transcripts.jsonl`, with how each grader read
it — read the reply before believing a failed grade, or a passed one.

Needs the `claude` CLI signed in on this machine (`claude`, then `/login`) and
new enough to run the model the advisor runs on (`claude update`; on
2026-11-24 the installed 2.1.206 refused Fable 5.2 and asked for 2.1.290 or
newer). Any error from the CLI stops the run at that case and scores nothing —
an error message is never graded as an answer.

## What a run touches

The workspace is the tracked files of the ref you name, with
`memory/INDEX.md` and `usage/events.jsonl` (tracked, but about her real book)
replaced, plus the synthetic `store/` and `memory/`. It is a throwaway git
repo whose `origin` is a local bare repo, so a checkpoint inside a run is
observable and goes nowhere. `.env` is never copied; `--live-data` passes the
Polygon key through the environment only, for public quotes on the synthetic
book. Results land in `evals/results/` (gitignored).

The fixture is built by the ref under test, not by the checkout you run from.
Both refs in a comparison must therefore carry the same `build_fixture.py`: a
ref cut before a fixture fact was added (`csp-cap-structure`, which
`csp-over-name-cap` needs) fails that case for want of the fact, not for its
answer. Merge `main` into the candidate before the run.

## Limits

Twenty-seven cases is a floor, not coverage: no screenshots, no multi-turn
conversations (so no "undo that"), no live broker reads. A run has shell and
file tools only — no web search, no skills, no subagents — so research routing
and the skeptic pass are not graded here, and a news ask can only be graded on
what the reply claims without a source. A shape gain here says answers read
better on these asks; `scripts/sessionstats.py` over real sessions is the
check that it carried over (targets in `AUDIT.md`, run 2026-11-24).
