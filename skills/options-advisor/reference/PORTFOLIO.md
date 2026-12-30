# Portfolio — size, concentration, and sizing caps

`scripts/portfolio.py` answers "how big is the book and is any name too large?"
from the stored positions + current prices.

```python
from portfolio import build_portfolio_summary, check_caps
summary = build_portfolio_summary("store")          # prices each name live via Polygon
warnings = check_caps(summary, max_single_name_pct=<your memory cap or None>)
```

`summarize_portfolio(positions, prices)` returns:
- `total_exposure` — total long underlying notional ($).
- `by_symbol` / `weights` — exposure and % weight per name.
- `short_call_notional` — aggregate short-call notional (coverage/obligation).
  **Reported only** — `check_caps` does not yet enforce a short-call-notional cap
  (the framework names it as a control; surface it for judgment, don't assume it's
  gated).
- `short_put_notional` — aggregate short-put assignment notional (U19).
- `long_call_symbols` — names held via long calls (LEAP/PMCC-like).
- `short_put_symbols` — names with short (cash-secured) puts.

`check_freshness(positions, max_age_days=3, today=None)` (U25) — warn-only list
of **option** positions whose stored `as_of` is older than the cap (or missing).
No live option quotes on this plan, so the warning asks for a fresh mark rather
than guessing. Equity is skipped (spot re-fetches live).

## How exposure is valued

Exposure = **underlying notional**, because the research's controls are
exposure-based (single-name sizing, subindustry exposure, short-call notional):
- Equity: `quantity × price`.
- Long call (LEAP): `contracts × 100 × spot` (the underlying exposure it controls).
- Short call: added to `short_call_notional` only — it caps a long, it is not
  itself long exposure.
- Short (cash-secured) put: `contracts × 100 × strike` added to the name's
  exposure **and** `short_put_notional` (U19) — it obligates purchase at the
  strike, so assignment notional counts toward per-name concentration.
- Long puts / short stock: out of scope (hedges, not exposure).

## Sizing-cap policy (important honesty note)

The research deliberately does **not** give a single-name % number — it says only
that sizing should be *small*, that **PMCCs should be sized smaller than equity
covered calls**, and that **semis/hardware should be sized smaller** still ("the
exact percentage is personal, but the logic is not").

So `check_caps`:
- **Warns, never blocks.**
- Uses your `max-single-name-size` memory fact when set.
- Falls back to a **5% placeholder** when unset — clearly flagged as a placeholder,
  *not* a research figure (`default_cap: true` on the warning). Set your own cap in
  memory and it takes over.

When advising, also surface the two research-backed qualitative rules the numeric
check can't enforce on its own: size PMCCs smaller than equity covered calls, and
size semis/hardware smaller than software/cloud.

## Net-worth + realized-income monitor (2026-08-02)

A measuring stick, never a sizing input (HARD RULE,
`memory/monthly-networth-target.md`): nothing this monitor emits may enter a
gate, a size, a recommendation, or the synced usage log. Cadence is **MONTHLY
+ on-demand**; the daily check-in carries at most one neutral "snapshot
recorded" line. All dollar values live in gitignored `store/` only.

**Snapshot record** (`datastore.save_snapshot(rec, "store")` →
`store/snapshots/<broker>__<as_of>.json`, an append-forward series):

```python
{"record_type": "snapshot", "broker": "robinhood|fidelity|tradestation",
 "as_of": "YYYY-MM-DD", "total_value": <number > 0>, "source": "stated|...",
 "net_contributions": <optional number>}   # SHE-STATED deposits(+)/withdrawals(-)
```

- Only the three brokers above are accepted; each snapshot is dated honestly.
- Per-broker `as_of` regression guard, same as positions: an older date after a
  fresher one is refused, not merged.
- **Deposits caveat:** `net_contributions` is what she states was deposited or
  withdrawn since the prior snapshot. Absent = **unknown, never 0** — a zero
  default would silently claim "no deposits" and fake the ex-contributions
  change. "Change ex-contributions" is therefore shown only where it was stated.

**Realized buckets** (`summarize_realized("store")["realized_income"]`): sums
the structured `realized_pnl` field over CLOSED position records (status
closed / quantity 0), grouped by `closed_on` month, in three buckets that are
**always shown separately and never merged into one income number**:
`option_premium_realized`, `assignment_equity_realized`, and `interest` —
reported unavailable-with-reason (no interest-history source exists; ask, never
estimate). Closed legs without a structured `realized_pnl` are counted as
`closed_missing_realized_pnl` — visible debt, never silently skipped. No
open/close pairing is ever guessed; the trades-based summary is unchanged.

**Monthly ledger convention (`monthly-ledger-convention`
fact).** The monthly ledger pages (the monthly Ledger artifacts and any
successor) count a leg in the month it CLOSES — realized and win rate by
`closed_on`, premium written by open date — over a FULL calendar month, matching
the broker statements. The three buckets above stay separate. Inside the
option-premium bucket the tile and the tracks carry two sub-lines: **short
premium** (closed legs with `option.side == "short"`) and **long-dated
harvests** (closed legs with `option.side == "long"` — the branch
`_realized_income_buckets` already takes); win rate, median $ per winner and
median capture are computed over short legs only — harvests are lumpy and are never described as a run
rate (a couple of harvests can dominate one month's headline and make the next read
as a bad month). The win rate is never printed alone: median $ per winning leg,
median capture %, and the loss count with gross losses sit beside it — a rising
win rate with a falling median winner is the shield-end signature, not an
improvement. Still a measuring stick: nothing on a ledger page enters a gate.

**`networth_report("store", target_monthly=None)`** — pure reader, no fetching:
per-broker latest value + its own `as_of`; the household composite **dated by
its OLDEST component** ("household as of <oldest>", house convention);
month-over-month deltas per broker; the blended household delta reported only
when both endpoints have all three brokers within the alignment tolerance
(`tolerance_days=5` default — an engineering data-alignment constant, house
convention, not a strategy number), otherwise unavailable-with-reason. Passing
`target_monthly` adds ONE descriptive gap line — no pacing, no run-rate, no
recommendation language.

**Rendering surface (2026-09-04):** `scripts/dashboard.py` renders this
monitor — the three realized buckets (still separate), the open book, the
expiry calendar, the per-broker net-worth series with the honestly-dated
household composite, the scan readout, and the sleeve/collateral shares — to
a self-contained local page, `store/dashboard/index.html`, under the SAME
HARD RULE: a measuring stick, never a sizing input. It is a pure reader (no
fetching, no writes outside `store/dashboard/`), the SessionStart and Stop
hooks keep it current with `--if-stale`, and the page never leaves
`store/`. Details, flags, and limits: `reference/DASHBOARD.md`.

## Limits

- Needs a live price per held name (skips names it can't price).
- No subindustry/sector concentration yet — there's no reliable name→subindustry
  map in the project. Capture sector groupings in memory if you want that check.
