# options-advisor

A personal, self-learning **options advisor** that runs inside **Claude Code**,
packaged as a Claude plugin (its skill lives at `skills/options-advisor/`). You
drop in your broker data; it stores your positions and trades, advises on
covered calls, cash-secured puts, LEAPs and PMCCs under a research-backed
framework, and learns *your* rules over time. **It advises only — it never
places trades.**

This repo is a template made from a system one person used daily for six
months. The engine, the strategy research, the starter rules and the lessons
learned are included. Her positions, accounts and personal choices are not —
those are yours to fill in.

## Set it up (about fifteen minutes)

You need: a Mac or Linux machine, Python 3.9 or newer, git, and Claude Code
(the desktop app or the CLI) on a Claude plan.

1. **Get your own copy.** On GitHub, click **Use this template → Create a new
   repository**, choose **Private**, and clone that. Or just download the
   folder. Do not use the *Fork* button — a fork of a public repository is
   public; see "Keeping a backup" below.
2. **Prepare the machine.** In a terminal, from the folder:

   ```bash
   bash init.sh
   ```

   It creates the Python environment, asks for your market-data key (optional,
   typed hidden, stored only in `.env`), installs the privacy check, loads the
   starter rules and runs the tests.
3. **Open the folder in Claude Code and type `/setup`.** It installs the
   plugin and then interviews you: your accounts, your risk level, the names
   you follow, your holdings, and which of the starter rules you want to keep.
   It also sizes every dollar cap from your own account value — none is
   shipped.

After that, just talk to it: drop in a statement or screenshot, or ask "what
needs a decision today?" or "should I sell a covered call on my MSFT?".

### The market-data key

Live prices, implied volatility and the daily scan come from one service,
Polygon.io (now branded Massive). As built, the scan needs both the stocks and
the options data plans at the "Starter" tier; details and the free route are in
[`skills/options-advisor/reference/CLAUDE-CODE-SETUP.md`](skills/options-advisor/reference/CLAUDE-CODE-SETUP.md).
**Without a key everything still works** — the advisor asks you for the price,
IV and greeks, which your broker shows for free. Use your own key; never share
one.

## What you get, and what you decide

See [`starter/README.md`](starter/README.md) for the full list. In short:

- **Carried over:** the engine and its test suite; the strategy research; about
  a hundred dated research notes on individual companies and market questions;
  starter rules and reporting conventions, loaded as *defaults for you to
  confirm*; and a file of working lessons.
- **Yours to set:** your accounts, risk level, watch list, the names you would
  accept owning, assignment answers, earnings dates, and any name you never
  trade. Nothing is assumed for these.
- **Sized from your account:** every dollar cap (per-name put collateral,
  max loss per trade, weekly risk). The template ships them as shares of the
  account, and `starter/derive_caps.py` turns them into dollars for the
  account value you give it.

**Brokers.** Ingestion and the account labels are built for TradeStation,
Robinhood and Fidelity (taxable, Roth, rollover IRA, HSA and BrokerageLink).
Another broker's export can still be read from a statement or screenshot, but
its account label has to be added to the engine first; ask Claude to do that
in a building session.

## Your data stays on your machine

| Stays local (gitignored) | Committed (and pushed, if you add a remote) |
|---|---|
| `store/` — positions, trades, statements | the engine and docs |
| `memory/*.md` — the full text of your rules | `memory/INDEX.md` — one-line *descriptions* of your facts |
| `.env` — your key | `usage/events.jsonl` — what kind of question was asked, never amounts |
| | `research/` notes and `BACKLOG.md` |

A privacy check blocks account values, position sizes and dollar P&L from the
committed side. There are no background services: the only automatic git
action is a hook that commits those routine files at the end of an interaction.

## Keeping a backup

No GitHub account is needed. With no remote, nothing is ever pushed.

If you want an off-machine copy, create **your own private repository** and add
it as `origin` (`init.sh` prints the commands). **Do not fork a public copy of
this template:** a fork of a public repository is public, and the end-of-turn
hook would publish your memory index and usage log to it.

`store/` and `memory/` exist on one disk only. `scripts/backup.sh` writes an
encrypted archive to another disk; the setup guide explains how.

## How it is put together

```
options-advisor/                    # repo root = plugin root = local marketplace
├── init.sh                         # one-time machine setup
├── CLAUDE.md                       # project instructions Claude Code reads every session
├── .claude/commands/setup.md       # the /setup interview
├── .claude/settings.json           # session-start and end-of-turn hooks
├── .claude-plugin/                 # plugin manifest + local marketplace
├── starter/                        # starter facts, the seed script, what is yours to set
├── skills/
│   ├── options-advisor/
│   │   ├── SKILL.md                # entry point — how to answer, guardrails, workflows
│   │   ├── reference/              # framework, risk ladder, research, ingestion, lessons
│   │   ├── scripts/                # the engine: scan, gates, readout, records, sync
│   │   └── tests/                  # pytest suite
│   └── directing-research/         # frames a research question before any search
├── research/                       # dated research notes (each has a Refresh-by date)
├── evals/                          # synthetic cases for testing changes to the skill
├── store/  memory/  usage/         # YOUR data (see the table above)
└── LOOP.md  BACKLOG.md             # how the system is changed, and its ledger
```

Changing the system itself (code, prompts, strategy rules) follows
`skills/options-advisor/reference/EVOLUTION.md` and `LOOP.md`: never in the
middle of a trading session, always test-first.

## Disclaimer

Decision support, not financial advice, and not a recommendation to trade any
security. The strongest evidence behind the framework is index-based (Cboe
BXM/BXY/BXMD, S&P DJI, AQR); applying it to single stocks is an evidence-based
synthesis, not a guarantee. The starter rules reflect one person's choices for
her own circumstances. Options can lose more than the premium received. You
make and place every trade yourself.

## Licence

MIT — see [`LICENSE`](LICENSE). The licence covers the code and documents; it is
not advice and carries no warranty.
