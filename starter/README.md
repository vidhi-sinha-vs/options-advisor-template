# Starter kit

This repo was started from a working system built for one person. So that you do not have to redo
her groundwork, it ships with what carries over — and leaves empty what is yours to decide.

`starter/facts/` holds 70 starter facts. `bash init.sh` loads them into `memory/` (through
`starter/seed.py`), marked `inferred`: they are **defaults, not your rules**, until you confirm
them in `/setup`. Re-running the seed never overwrites a fact you have changed.

| Kind | Count | What it is | What you do |
|---|---|---|---|
| `rule-default` | 31 | Strategy rules with their thresholds: when a covered call may be written, strike bands, profit-take orders, put caps, long-dated-call and share rules | Read each one; keep, change or drop it |
| `convention` | 14 | How the advisor reports: daily check-in, weekly premium wrap, monthly ledger, how verdicts are labelled | Keep what suits you |
| `method-note` | 8 | Findings about how the checks behave (for example, why a crash gate clears with time and not with recovery) | Nothing — these are not choices |
| `params` | 4 | Machine-read settings with starter values | Check the numbers; two hold placeholders (below) |
| `registry` | 8 | Machine-read lists, shipped **empty** | Fill in as you go |
| `yours` | 5 | Personal settings, shipped **unset** | Answer once in `/setup` |

Also carried over, outside the facts:

- `research/` — about a hundred dated notes: company fundamentals, market reads and strategy
  research. Each carries a `Refresh-by:` date; many are past it and need a refresh before you lean
  on them. Personal context has been removed.
- `skills/options-advisor/reference/RESEARCH.md` — the strategy research the rules rest on.
- `skills/options-advisor/reference/WORKING-LESSONS.md` — mistakes already made once.

## Sized from your account

No dollar cap is shipped. A cap that fit the first user's account would be wrong for yours, so the
template ships shares of the account and works the dollars out from the one figure you give it:

    .venv/bin/python starter/derive_caps.py --account-value <live value of your options account> --write

| What it sizes | Share | Where it lands |
|---|---|---|
| Per-name put collateral cap | 20% of the account | `cap_usd` in `csp-lens-params`, and `risk-caps` |
| Level-3 max loss per trade | the risk unit, 1% of the account | `max_loss_usd` in `spread-lens-params`, and `risk-caps` |
| Every other ladder cap (weekly, correlated, Levels 4 and 5, small-sleeve lines) | multiples of the risk unit, or a percent of the account | `risk-caps` |

The full table is in `reference/RISK-LEVELS.md` under "Your dollar caps". The shares are starter
defaults, not research findings: change the risk unit with `--unit-pct`, or overwrite any figure in
`risk-caps` by hand. Your account value is written only to a gitignored fact body. Re-run the script
when the account has moved and you want the caps resized.

## Yours to set

Nothing below has a sensible default. `/setup` asks for each; until then the system treats it as
not set and will not guess.

| Topic | Fact | Until you set it |
|---|---|---|
| Which names to scan | `watch-universe` | the scan has nothing to read |
| Your risk level (1–5) | `weekly-risk-level` | nothing is sized; you are asked |
| Your options-account value (sizes every dollar cap, above) | `risk-caps` | caps read as "not set"; the put and spread lenses **block** |
| Names you would own through assignment | `csp-lens-params` | a placeholder name stands in; set your own before reading the put lens |
| Cash floor per account for share buying | `share-lot-rules` | asked before the first share tranche |
| Accounts and what each is for | `account-roles` | asked when it matters |
| Which accounts can trade options | `account-approvals` | no covered call is proposed at an unlisted account |
| Whether assignment is acceptable, per account and name | `assignment-rulings` | asked once per name |
| Names that fall together | cluster lines in `book-risk-params` | cluster caps cannot be checked |
| Earnings dates | `earnings-calendar` | every name reads as "date unknown" and the event window does not clear |
| Names you never trade (employer stock, compliance) | a `rule` fact of your own | — |
| Per-name preferences (delta bands, must-not-be-assigned holdings) | facts of your own | house bands apply |
| Monthly goal | `monthly-networth-target` | optional; a measuring stick only |
| Price levels, dated plans, recovery watch, share campaigns | the registries of those names | empty |

## Not included

The first user's positions, trades, account figures, statements, per-name rulings, plans, watch
list and usage history. The build log and audits are not included either: ids in code comments
(`U…`, `B-…`, `QF-…`, `G-…`, `F-…`) point at them and can be ignored.
