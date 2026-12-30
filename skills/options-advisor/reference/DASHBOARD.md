# Dashboard — the monitor's local rendering surface (2026-09-04)

`scripts/dashboard.py` renders ONE self-contained page,
`store/dashboard/index.html` (plus its model sidecar `model.json`, the
`build_model` dict, written next to it in the same atomic manner), from what
is already in `store/` and `memory/`.
It is the rendering surface of the net-worth + realized-income monitor
(`PORTFOLIO.md`) and inherits its HARD RULE verbatim: **a measuring stick,
never a sizing input.** Nothing on the page feeds a gate, a size, or a
recommendation; the page carries no pacing, no run-rate, no "you should".

## Generate and open

```bash
.venv/bin/python skills/options-advisor/scripts/dashboard.py            # always regenerate
.venv/bin/python skills/options-advisor/scripts/dashboard.py --if-stale # only if a store input changed
open store/dashboard/index.html                                         # macOS
```

The page opens from `file:///<repo>/store/dashboard/index.html` offline — no
external scripts, stylesheets, fonts or CDNs; inline CSS, inline SVG charts,
and a few lines of dependency-free JS (broker toggles on the open-book and
net-worth sections, a month range on realized income; the filters toggle a
CSS class, `.is-hidden`, on tables and SVG groups alike — the `hidden`
property is a no-op on SVG). Light/dark follows `prefers-color-scheme`; wide
tables scroll inside their own container.

Flags: `--store` (default `store`), `--memory` (default `memory`), `--out`
(default `<store>/dashboard/index.html`), `--if-stale`, `--quiet`, `--today`
(ISO override, tests), `--allow-outside-store`. The CLI prints ONE line and
**always exits 0** — any exception becomes that one line (`📊 dashboard regen
FAILED — …`), so the hooks below can never wedge a turn. An `--out` outside
the `--store` directory is **refused** (one line, nothing written) unless
`--allow-outside-store` is passed: the page and `model.json` carry every
dollar figure the store does, and the store is the gitignored place for them.

## Presentation (the "August Ledger" idiom, 2026-09-04)

The page (`<title>The Options Ledger</title>`)
now follows the idiom of an earlier monthly-ledger artifact — a warm one-column editorial layout (up to
1040px): masthead with an eyebrow kicker and a dateline, a compact "Where the
data stands" block carrying every header fact listed below, three
**descriptive** tiles (option premium realized this month — the option bucket
alone, never summed with the others; household net worth dated by its oldest
reading; open short legs with a 14-day *display* window for expiries), the
per-symbol realized totals as horizontal **tracks** (width ∝ |realized|, green
for a gain, amber for a loss, top 12 by magnitude with the full table in a
`<details>`), serif display headings over a sans body with tabular numerals,
and Ledger table styling. The font stacks name "Source Sans 3" / "Fraunces"
first but the page loads nothing — they fall back to "Segoe UI" / system-ui
and "Iowan Old Style" / Palatino / Georgia, and tests assert there is no
`<link>`, `<script src>`, `@import`, `url(` or URL anywhere. Light tokens sit
on `:root`; dark ones are defined under `prefers-color-scheme: dark` (guarded
`:root:not([data-theme="light"])`) and again under `:root[data-theme="dark"]`.
The two chart bugs seen on the real page are fixed at the render layer:
axes use round "nice" ticks (`_nice_ticks`, a step from {1, 2, 2.5, 5}×10^k)
and the line chart's floor is clamped at 0 when every value is ≥ 0 (it once
carried a negative floor label), while a realized month that is negative still shows 0 and a
negative floor; legends moved OUT of the SVG into an HTML `<ul class="legend">`
under each chart (flex-wrapped, a dashed swatch for the household line), and
the SVGs carry a `viewBox` + `preserveAspectRatio="xMinYMin meet"` so they
scale in the column. `build_model` did not change in this build.

## Up-to-date machinery

`needs_regen(store_dir, out_path, memory_dir=None, today=None)` is True when
the page is missing, when the page's own build-date stamp (`<meta
name="dashboard-today">`) differs from today — DTE, "expiration passed" and
`check_freshness` all move with the calendar, so yesterday's page is stale
today with no store change at all — or when any input `build_model` actually
reads is newer than the page: `store/positions`, `store/snapshots`,
`store/scan/last_scan.json`, and `memory/book-risk-params.md` (the loss
multiple). `store/trades` is not read by the dashboard and is not watched.

The page is **regenerated at session start and session end when stale; on
demand any time.** The `SessionStart` hook (`check-remote.sh`) and the `Stop`
hook (`check-checkpoint.sh`, after the read-path sweep), both wired in
`.claude/settings.json` and `hooks/hooks.json`, run `dashboard.py --if-stale`
(quiet at start, one line at stop) with the exit status swallowed. A session
that stored nothing and did not cross midnight prints `📊 dashboard fresh —
file://…` at stop and touches nothing.

## What it shows (in order)

1. **Header** — two separate ages: *generated at* (render age) and *data
   age*, the OLDEST input the page was built from (oldest of: per-broker
   snapshot `as_of`, oldest open-leg `as_of`, scan `as_of`), named and
   counted in days; brokers with open positions but no snapshot series (or
   "none"); per-broker snapshot `as_of` and the household `as_of` (dated by
   its OLDEST component); the `portfolio.check_freshness` warnings on OPEN
   legs as a one-line COUNT with a details toggle holding the full list; the
   last scan's `as_of` and `ranking_basis`.
2. **Realized income** — the three buckets by month as a GROUPED bar chart
   (one bar per bucket, never combined) and a table; per-bucket totals;
   interest as unavailable-with-reason; closed legs with / without
   `realized_pnl` (the latter is visible debt, never skipped); per-symbol ×
   broker realized TOTALS (an honest sum) with leg counts. No win/loss
   counts and no capture histogram — see Limits.
3. **Open book** — one table per broker: leg, signed quantity
   (`datastore.signed_contracts`, never the raw field), `as_of`, entry credit
   or basis, mark, unrealized where both exist, and for short options the
   mark ÷ credit multiple, capture so far, and a **loss line** flag when the
   multiple ≥ `loss_trigger_multiple` from the `book-risk-params` fact (QF-016
   convention). PMCC pairing: a short call is paired with a long call on the
   same symbol + broker ONLY when the long's expiration is on or after the
   short's; the pair sits adjacent with contract counts on both sides ("1
   short covered by 1 long (…)", "1 long covers 1 short (…)"). A short call
   whose long calls all expire first is labeled "no qualifying long call
   (expiry order)", never "covered by". Per-broker totals for mark and
   unrealized, with the count of legs that have each.
4. **Expiry calendar** — open options grouped by expiration for the next 60
   calendar days (a DISPLAY window, labeled as such — not a strategy number);
   counts beyond the window and of expirations that have passed on a record
   still open.
5. **Net worth** — one line per broker (x = snapshot `as_of`); a household
   line only on dates where every broker series has a snapshot within
   `portfolio`'s alignment tolerance of the anchor AND all the picked
   snapshots lie within that tolerance of each other (the pairwise-spread
   rule of `portfolio._blended_delta`), each point dated by its oldest
   component — otherwise the line is omitted and the page says why. Per-broker
   latest value and change vs prior snapshot from `networth_report`;
   change-ex-contributions only where `net_contributions` was stated (absent
   = unknown, never zero).
6. **Attention** — a READOUT of `store/scan/last_scan.json`: loss triggers
   fired, written price levels fired, dated plans overdue and due today, each
   stamped with the scan's `as_of`. No scan file → it says so.
7. **Sleeve & collateral** — Robinhood long-call (LEAP) marks and short-put
   collateral (strike × 100 × contracts) as a share of the latest Robinhood
   snapshot. The caps live in prose facts (`core-leap-sleeve`,
   `csp-cap-structure`) that are not machine-readable, so the page shows the
   percentages and labels the cap column exactly that way; no cap number is
   hardcoded.
8. **Footer** — the monitor rule and the privacy note.

Every section degrades to `unavailable — <reason>` rather than crashing when
its source is missing; an empty `store/` renders a complete page of reasons.

## What it never does

- Never fetches market data or anything else; never writes outside
  `store/dashboard/` (an `--out` elsewhere is refused without
  `--allow-outside-store`). `build_model` is a pure reader; tests assert no
  other file under `store/` or `memory/` changes when it runs.
- Never sums the three realized buckets into one income number; never shows
  interest as a figure.
- Never declares a strategy constant: freshness day counts come from
  `portfolio.check_freshness`, the loss multiple from `book-risk-params` via
  `bookrisk.parse_book_risk_params` (the `screener._loss_triggers_from_store`
  path), the alignment tolerance from `portfolio`. If the fact is missing or
  malformed the open book says `loss line: parameter unavailable
  (book-risk-params)` and draws no line.
- Never recommends, paces, or projects. It measures.

## Privacy posture

The page holds every dollar figure the store does. It lives at
`store/dashboard/index.html`, covered by the `/store/*` gitignore, so it is
never committed, pushed, or synced to another machine. The generator, its
tests (synthetic fixtures only) and this document are tracked and carry no
figures; the staged-content privacy gate applies to them like any other file.

## Limits

- **No interest history** — there is no data source in this repo; the bucket
  is shown unavailable-with-reason until the broker's figure is supplied.
- **No open/close pairing** beyond the structured `realized_pnl` field on a
  closed record; the trades-based summary is not re-derived here.
- **No win rate, no capture statistics on closed legs** — leg-level
  realized P&L does not pair rolls: a rolled short leg is a closed record
  whose `realized_pnl` is the buyback (negative) while the roll credit sits
  on a new record, so any per-leg win/loss count or capture histogram would
  read every roll as a loss. Only per-symbol × broker sums are shown.
- **Caps not machine-readable** — sleeve / CSP caps are shown as computed
  percentages next to a pointer to the prose facts, not as pass/fail.
- **Mark semantics** — the top-level `mark` (total dollars, the
  ingest-validated field) wins; `option.mark` (per contract) is the fallback.
  A leg lacking a mark or basis is listed with a "missing: …" note and left
  out of the totals it cannot contribute to; the totals row says how many
  legs it covers.
- **Freshness is age-based only**, exactly as `check_freshness` is.
- The household line on the chart requires every broker WITH a series;
  the household DELTA figure comes from `networth_report`, which additionally
  requires the three core brokers — the two can disagree, and both say why.

## Owner rulings

- The per-leg capture-so-far gauge and the
  LEAP-sleeve / CSP-collateral share-of-account readouts STAY, and the Attention
  and expiry-calendar sections STAY — overruling the skeptical evaluator's
  remove/park recommendation on B-033. The evaluator's correctness findings were
  fixed, not overruled. Re-open only on her word or on evidence that a gauge
  steered a decision the monitor is forbidden to influence (memory fact
  `dashboard-rulings`).
