# Metrics — what "better" means for this system

One user (the user), real money, advice-only. Every proposed change must name the
metric it moves — that's now a bloat-gate requirement (`EVOLUTION.md`). This doc
defines the metrics so that naming is honest.

## North Star: clean-decision rate

**The share of advisory interactions that reach a research-backed verdict
end-to-end — no manual workaround, no guessed or stale data, no "reasoned from
principles because no gate exists."**

Measured from `usage/events.jsonl` via the `handled` field
(`full | partial | manual`, set by agent judgment at the end of each
interaction, same as `friction`):

```python
import usagelog
s = usagelog.summarize("usage")
s["clean_decision_rate"]                 # lifetime: full / tagged advise events
s["clean_decision_rate_recent"]          # last 10 tagged — the one that moves
s["clean_decision_regression"]           # True when recent is >=0.15 below lifetime
s["advise_untagged"]                     # events outside the denominator
s["clean_decision_rate_if_untagged_counted"]   # the pessimistic reading
```

**Read the WINDOWED number, not the lifetime one.** Added 2026-07-29 (audit
F-A7): the lifetime figure is a cumulative average with no window, so with ~134
tagged events one interaction moves it by ~0.006 and a sustained bad run is
invisible. At the audit the headline read **0.761** while the last 10 tagged
events were at **0.400** and the post-audit run was **0.514** — the metric fell
0.813 → 0.761 and nothing computed or looked at either number.
`clean_decision_regression` is the signal that was missing.

`advise_untagged` is reported rather than hidden because untagged events leave
the denominator entirely. All 57 in the log predate 2026-07-08; `log_event` now
**refuses** an advise event with no `handled`, so the count is a fixed legacy
tail rather than a live lever.

Legacy events (pre-2026-07-03) are untagged and never counted as misses.
Baseline context: ~7–9 of the first 19 advise events (~40%) hit the missing
CSP/short-put path alone.

**Why not the obvious alternatives** (settled — don't re-litigate):
- *P&L / premium collected*: privacy-prohibited in the synced log, confounded
  by the market (one user = no statistical power), and it rewards overtrading.
  A system whose job includes saying **no** can't be scored on income.
- *Usage volume*: activity, not value.

## Supporting metrics

Each names a distinct way a decision fails to be clean. All are read from the
friction stream (`USAGE-TRACKING.md` friction kinds map onto these).

| Metric | Question it answers | Signal |
|---|---|---|
| Path coverage | Does a gated path exist for each intent family? (CC ✓ · CSP ✗ · LEAP/PMCC mgmt ✗ · event-risk partial · income screen ✗) | *missing analysis path* frictions |
| Data completeness | Were all needed inputs fetched, fresh, unconflicted at advise time? | *missing/unreliable data* frictions (staleness, date conflicts, scrape failures) |
| Personalization hit rate | Did the system already know her parameters, or ask/default? | *had to ask / defaulted* frictions |
| Reliability | Did anything crash, mis-parse, or return empty? | *error/breakage* frictions |

## Guardrail metrics (never trade these for coverage)

1. **Advice integrity** — every constant in a live path traces to a verified
   claim in `RESEARCH.md`'s provenance map; **zero** HARD-STOP topics built
   before re-verification; zero WEAKENED/REFUTED claims encoded in passing
   tests without a surfaced conflict. This is what stops "coverage" being
   gamed by shipping shallow wrong gates (a CSP path on the |delta| EV formula
   would have raised coverage while being systematically optimistic).
2. **Surface budget** — module/LOC/doc count stays roughly flat; every
   `type:add` names what it reuses; watch the add : (simplify+remove) ratio.
3. **Privacy** — zero private financials in the synced log. Absolute.
4. **Never-guess** — zero advise runs where a missing greek/input was invented
   instead of asked for (`SKILL.md`).

## How the metrics drive the loop

- **Ranking Parked ideas**: order by coverage-gained per unit of surface-added;
  guardrail items that prevent *irreversible* loss (e.g. private-data backup)
  jump the queue regardless of coverage. Recurrence (friction-event count on
  the Parked line) is the evidence weight.
- **Bloat gate**: an idea that can't name its metric doesn't clear the
  gate (`EVOLUTION.md`).
- **Owner review** (periodic, owner-side — *collect continuously, curate
  periodically*): read `summarize()` — clean-decision rate, `by_handled`, the
  friction list clustered against backlog IDs — and check the loop itself:
  frictions closed vs. opened since last review. A Parked list that only
  grows means hygiene pruning isn't happening.
