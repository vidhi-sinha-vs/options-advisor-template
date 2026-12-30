# Memory — learning the user's parameters

This advisor gets better by remembering *this user's* parameters, not by being
re-told them every session. Memory is one fact per file under `memory/` with an
always-loaded `memory/INDEX.md`, managed by `../scripts/usermemory.py`. This
mirrors the "dreaming" pattern described in `cowork-deep-research.md` (this
folder): store patterns/decisions (not raw transcripts), keep the index
high-signal, curate over time. Each fact also carries a `type` field in its
frontmatter (defaults to `parameter`).

## What to capture (and update as it changes)

| Slug (example) | What it records |
|---|---|
| `risk-tolerance` | Conservative / moderate / aggressive, in the user's own words |
| `max-single-name-size` | Cap on any one position as % of equity |
| `subindustry-caps` | Max exposure to a tech subindustry (semis, cloud, cyber…) |
| `preferred-delta` | The delta band the user actually trades (e.g. ~0.25) |
| `preferred-dte` | Preferred days-to-expiration band |
| `owned-names` | Tickers the user holds / is comfortable owning |
| `avoid-names` | Tickers the user refuses to trade |
| `assignment-stance` | How they feel about assignment per name / in general |
| `tax-sensitivity` | Account type, turnover sensitivity, QCC awareness |
| `semis-sizing` | How much smaller they size semis/hardware |
| `event-discipline` | Their actual adherence to the earnings-window rule |
| `behavioral-notes` | Observed drift (e.g. tends to over-cover winners) |

Each fact: a precise **description** (the recall signal) + a short **body** with
the value, the date observed, and *why* (what the user said or did).

## When to write

- The user states a preference, limit, or constraint → write/update the fact.
- You observe a repeated behavior across their stored trades → write a
  `behavioral-notes` fact (cite the trades).
- A stated parameter changes → update the existing fact (don't duplicate). The
  update goes in the **body**. Leave the description alone unless what the fact
  *is* has changed — see the next section.

## Descriptions, history and the archive

A description is **one line of the index**: it says what the fact *is*, in one
or two sentences, so a reader of `INDEX.md` can decide whether to open the
body. It is not a changelog.

- **The cap.** `usermemory.DESCRIPTION_MAX` is 300 characters.
  `write_fact` **raises** on a longer description, and so does `ratify_fact`
  (it rewrites the file). The cap binds on write only — a fact already over it
  on disk still loads and lists.
- **Where history goes.** In the body, under a dated line or heading. **Never
  append ` | <update>` to a description.** That habit is how the index reached
  374 KB by 2026-11-24 (audit F-C6: median line 805 characters, one of 18,000)
  — every update of every fact, published in the one memory file that is
  tracked and pushed.
- **The migration** — `usermemory.compact_descriptions("memory")`. For each
  fact over the cap it keeps the text before the first ` | ` as the description
  (cut at the last sentence or clause end inside the cap, and marked with `…`,
  when that is still too long — most are, so expect to reword the ones that
  matter) and moves the full old description, verbatim, to the end of the body under
  `## Description history (moved from the index <date>)` (as `#` comment lines
  for a machine-read fact, so its parser still accepts the body). It is a dry
  run unless called with `dry_run=False`; it never bumps `updated:` and never
  touches `source`, `created`, `ratified` or `type`. Read its report:
  `skipped` are machine-read facts whose body would not parse (fix the body),
  and `needs_rewording` are facts whose shortened description the privacy gate
  refuses — reword those by hand with `write_fact`. Run it on the machine that
  holds the bodies; it refuses anywhere else.
- **The archive** — for dated analyses that have gone quiet.
  `usermemory.archive_candidates("memory")` lists facts whose name ends in
  `-YYYY-MM` or `-YYYY-MM-DD`, that are more than 60 days old, that are not a
  `parameter`, a `rule` or machine-read, and that no fact staying live links
  to. It returns names, ages and types only. Show her the list;
  `usermemory.archive_fact("memory", name)` then moves one body to
  `memory/archive/` (gitignored) and drops its line from the live index.
  An archived fact is filed, not forgotten: `get_fact` still returns it with
  `archived: True`, `list_facts(..., include_archived=True)` includes it, a
  `[[link]]` to it is not dangling, and `usermemory.unarchive_fact` puts it
  back exactly. Archived facts leave the stale and unratified queues.

## When to read

At the start of any advice, SEARCH `memory/INDEX.md` for the name, the structure and the account (grep — it is over 100 KB; never load it whole). Pull
the full fact only when a description looks relevant. **Apply the user's stored
parameters to every recommendation** — e.g. clamp suggested size to
`max-single-name-size`, bias delta toward `preferred-delta`.

## Curation ("dreaming")

Until 2026-07-29 this was a ritual with **no trigger, no stamp and no test**, and
it measurably did not run (the index grew 59% in the five days after an audit
scrubbed it). It now has tools; use them rather than reading 56 files by hand:

```python
usermemory.check_consistency("memory")   # dangling [[links]], confusable slugs, index orphans
usermemory.stale_facts("memory", 14)     # not updated in N days, plus every undated fact
usermemory.unratified_facts("memory")    # not yet confirmed as hers
usermemory.compact_descriptions("memory")  # dry run: descriptions over the cap
usermemory.archive_candidates("memory")  # old dated analyses nothing live cites
```

Then, with what they return:
1. Merge duplicates; repair wrong facts **in place** with a supersession marker
   (appending a correction below the wrong text leaves two live values).
2. Reconcile stated preferences against observed behavior in `store/trades/` via
   `portfolio.summarize_realized("store")` — flag contradictions to the user.
3. Keep descriptions short, qualitative and concrete; figures and history go
   in the body (the cap is enforced — "Descriptions, history and the archive").
4. Check dated plans whose trigger has passed — reconcile or ask, never
   re-surface as live. **This duty also fires at the INGEST TURN** (QF-026):
   any turn that stores a close or an assignment re-reads
   the `dated-plans` fact body and proposes resolve-or-keep for every line
   naming that instrument, in the same turn the fill arrives. Rationale: the
   sweep is deliberately position-blind and never auto-clears (SCREENER.md —
   resolution is HER edit), and the fill-ingest turn is the one moment the
   information is in hand — a close-or-accept line once sat live a day
   past her own close because the turn that stored the close never
   re-read the registry (the miss that parked G-035). PROPOSE, never clear:
   a flat position can mean the plan resolved or that it
   just ARMED (a plan removed
   on a close, then restored on the re-arm), and a roll leaves the named
   strike flat while the plan lives on in the new contract. Which of those it
   is stays her call, made on a same-turn prompt instead of a stale registry.

## Provenance — say who authored every value

Frontmatter carries `source: stated | inferred | research | unattributed` plus
`created:` / `updated:` stamps. `stated` means the user said it. `inferred` means
the agent concluded it, and shows up marked in the index and in
`unratified_facts()` until she confirms. **The default is `unattributed`, not
`stated`** — an agent that doesn't say must not be read as quoting her.

Facts written before 2026-07-29 are all `unattributed`; their `updated:` stamps
were backfilled from file mtimes (real evidence), but provenance was deliberately
NOT backfilled, because stamping them `stated` would invent exactly the
attribution this field exists to protect.

## Privacy — the index is published, the bodies are not

Fact **bodies** (`memory/<name>.md`) are gitignored and never committed.
**`memory/INDEX.md` is the exception: it is TRACKED and pushed to the remote on
every checkpoint.** A fact's `description` therefore leaves this machine; its
body does not.

So: **never put account values, net worth, position sizes, share/contract
counts, or dollar P&L in a `description`.** Those belong in the body. Rule caps
(a per-trade dollar limit, a sleeve limit), percentages, and public-company figures
are fine either place.

Counts were named by this rule and unchecked until 2026-11-24 (audit F-C6).
The gate now refuses a count attached to a position — an `x<n>` after a strike,
an instrument or a fill price, or before an account label — and a number in
front of `shares`, `contracts` or `lots`. Still fine: a rule cap ("max",
"up to", "no more than" next to the count), the contract multiple of 100,
multiples written the other way round (`2x`, `1.5x`), percentages, a company's
share count next to reporting vocabulary, and an `x<n>` after a tool name in
the usage log (a call tally, not a position).

This is enforced, not merely requested — `usermemory.write_fact` runs the
description through `scripts/privacy.py` and **raises** on a violation, and a
`pre-commit` hook scans staged content and commit messages
(`bash skills/options-advisor/scripts/privacy-scan.sh --install`, once per
clone). Corrected 2026-07-29: this section previously said memory files "are
gitignored and never get committed", which was false for INDEX.md and is the
belief that regenerated the 2026-07-24 privacy leak (audit F-A1, F-A12).
