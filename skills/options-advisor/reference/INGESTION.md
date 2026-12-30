# Ingestion — turning dropped files into stored records

The user drops in a **screenshot, PDF, or CSV** from TradeStation or Robinhood.
*You* (Claude) do the reading — vision for screenshots, the file tools for
PDF/CSV. Your job is to extract a clean list of **normalized records**, then run
them through the validation gate. The scripts never read broker files; they only
validate and store the structured records you produce.

This sidesteps Robinhood's export gap: a *screenshot* of a Robinhood options
position works exactly as well as a TradeStation CSV.

## Procedure (plan → validate → execute)

1. **Read** the dropped file. Identify the broker and whether each row is a
   current **position** (a holding) or a **trade** (an executed transaction).
2. **Normalize** each into the schema below. Set `record_type` on every record.
3. **Plan:** call `plan_ingest(records)` (import from `scripts/`; the module is
   import-only, not a CLI) — or just show the user the normalized list. Report
   what you extracted and any errors. Nothing is written yet.
4. **Confirm** with the user if anything was ambiguous (especially hand-read
   numbers from a screenshot).
5. **Execute:** call `apply_ingest(records, store_dir)`. It is atomic — if any
   record is invalid it writes nothing, so fix and retry.

## Record schemas

**Position** (a current holding):
```json
{
  "record_type": "position",
  "broker": "tradestation" | "robinhood",
  "symbol": "XYZ",
  "instrument": "equity" | "option",
  "quantity": 100,                     // shares; for options, contracts (negative = short)
  "as_of": "2026-06-18",
  "option": {                          // required iff instrument == "option"
    "type": "call" | "put",
    "strike": 130.0,
    "expiration": "2026-07-17",
    "side": "long" | "short",
    // --- recommended metrics (the "greeks and stuff"): not required to STORE,
    //     but advice is weak without them. If a screenshot lacks these, ASK. ---
    "delta": -0.28,                    // recommended
    "iv": 0.42,                        // recommended (implied vol)
    "theta": 0.05, "gamma": 0.01, "vega": 0.12,   // recommended
    "open_interest": 1840,             // recommended (liquidity)
    "bid": 2.30, "ask": 2.40           // recommended (spread)
  },
  "cost_basis": 11500.0,               // recommended (P&L / roll math)
  "mark": 12100.0,                     // recommended (current value)
  "source": "screenshot" | "pdf" | "csv",   // optional provenance
  "raw_ref": "filename.png"            // optional
}
```

**Required vs recommended.** Only `broker, symbol, instrument, quantity, as_of`
(plus the option `type/strike/expiration/side`) are required to store a record.
Everything else above is **recommended** — the per-option greeks/metrics that
make advice sound. After normalizing, run `completeness.check_position(rec)`:
store what's present, and **ask** for the missing greeks/metrics rather than
guessing them — in your own plain words and only for what matters to this
record (`missing_data_prompt(...)` lists the gaps; do not paste it to her). See SKILL.md
Workflow 1. A `sell_to_open` / `buy_to_open` **option trade** is asked for its
entry delta / IV / `greeks_source` the same way (`completeness.check_trade(rec)`
→ `missing_data_prompt`; `plan_ingest` surfaces both under `completeness`) —
closes, assignments and equity fills are not asked, and trades stored before the
field existed **cannot be back-filled**: say so when a
readout wants an entry delta that was never recorded, never reconstruct one.

**Trade** (an executed transaction):
```json
{
  "record_type": "trade",
  "broker": "tradestation" | "robinhood",
  "symbol": "XYZ",
  "action": "buy" | "sell" | "sell_to_open" | "buy_to_close" | "buy_to_open" | "sell_to_close",
  "instrument": "equity" | "option",
  "quantity": 1,
  "price": 2.35,
  "timestamp": "2026-06-10T14:32:00",
  "option": {                          // required iff instrument == "option"
    "type": "call" | "put",
    "strike": 130.0,
    "expiration": "2026-07-17",
    "side": "long" | "short",
    // --- recommended ENTRY greeks (build 2026-10-07): the delta and IV she
    //     traded AT, off the fill card. Never required, never defaulted — a
    //     missing field stays missing. A stated delta or iv with no
    //     greeks_source is REFUSED by the validator (provenance is required). ---
    "delta": 0.82,                     // recommended; signed as the store does (puts negative)
    "iv": 0.42,                        // recommended; implied vol as a fraction, like positions
    "greeks_source": "broker" | "delayed" | "stated" | "model"
                                       // exact enum, required when delta or iv is stated.
                                       // model = estimate — label it as one in any readout.
  },
  "fees": 0.65                         // optional
}
```

## Broker notes

- **TradeStation** exports everything to CSV (trades + positions + options) from
  the Hub: Activity tab and Positions tab. Cleanest source.
- **Robinhood** has no positions export — positions still come from a **screenshot**
  or a live Chrome-MCP read. For **history**, the **Account activity report**
  (Account > Reports and statements > Account activity reports > Generate report,
  ~1h to build, then "Download CSV") DOES carry every option leg with signed
  amounts: columns Activity/Process/Settle Date, Instrument, Description
  (`SYM M/D/YYYY Call|Put $strike`, expirations prefixed "Option Expiration for "),
  Trans Code (STO/BTC/BTO/STC, OEXP, OASGN, OEXCS, Buy/Sell, ACH/INT/GOLD), Quantity
  (a trailing `S` marks one spread leg), Price, Amount. Rows are newest-first
  **including within a day** — reverse before a stable date sort. OEXP/OASGN/OEXCS
  rows have no price; resolve the side from a per-contract running ledger and
  store them as closes at 0.00. The older history export was equity-only — that
  limitation no longer applies (verified 2026-09-08, QF-034). The store is
  content-keyed, so two identical same-day fills collapse to one file: merge them
  into one record with the summed quantity and say so in the note.

## Rules

- **Any assignment, partial sale or partial close that changes a lot's share or contract count restates the TOTAL `cost_basis` from the broker's own figure at the time** (the Fidelity average-cost column, the Robinhood average-cost line) — never the old record's total. The store refuses a quantity change that arrives with no basis (QF-019) or with the old total carried unchanged (QF-064: an assignment once carried the pre-assignment total for weeks); a FULL close (quantity to zero with `closed_on`) is exempt from both — nothing is left to restate (QF-065, 2026-11-18); at every re-mark, the broker's own total-return percentage is the cheap cross-check against the stored basis.
- Re-dropping a position **merges onto the stored record in place** (audit F-A10: `new` wins on what it states, the stored record supplies what the new snapshot omits, and a backwards `as_of` is refused). Fields not in the schema below — `note`, `close_note`, `status`, `closed_on`, `realized_pnl`, `close_price` — are preserved across a re-drop rather than dropped (keyed by broker + symbol +
  option signature). Trades are append-only and deduped by content.
- **Re-opening a contract the store holds as closed** (status `closed`, or
  quantity 0 with a `closed_on`) does **not** merge: the closed lifecycle is
  archived to `<key>__archived-closed-<closed_on>.json` in the same directory and
  the new leg is written fresh, carrying none of the old close fields. Archives
  load as ordinary closed records, so their `realized_pnl` is counted exactly
  once. A closed record with no close date refuses the re-open — supply the date
  first, never invent one (B-036).
- Quantities: short options and short stock are **negative**.
- Never guess a number you can't read — ask. Bad data poisons every downstream
  recommendation.
