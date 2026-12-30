---
description: First-time setup — install the plugin, then record your accounts, holdings and rules
---

You are setting this clone up for a new user. Work through the steps in order, one short step per
message. Do not dump the whole list. The user can stop at any point and run `/setup` again later;
pick up from the first step that is not done. Read `skills/options-advisor/SKILL.md` first — its
guardrails apply here (advice only, never guess data, provenance on every write, privacy).

Two rules for this whole flow:

- **Never ask for, read out or type an API key or a broker password.** The key is entered by the
  user in their own terminal (`bash init.sh`, hidden input). You only check that it is there.
- **Their words are `source="stated"`; the shipped defaults stay `source="inferred"`** until they
  confirm them. Never upgrade a default to "stated" on your own reading of what they would want.
  Fact *descriptions* are synced to their git remote: no account values, position sizes, share or
  contract counts, or dollar P&L in a description — those go in the body only.

## 0. Is the machine ready?

Run `.venv/bin/python starter/seed.py --check` and `bash skills/options-advisor/scripts/cowork-check.sh`.

- No `.venv`, or starter facts still to seed → ask them to run `bash init.sh` in a terminal at the
  repo root, then come back. Stop here until they have.
- No market-data key → say once that live prices, IV and the daily scan are off and they will be
  asked for those numbers; `bash init.sh` adds the key whenever they want. Carry on.

## 1. Install the plugin (they type these; you cannot)

```
/plugin marketplace add <absolute path of this folder>
/plugin install options-advisor@options-advisor-local
```

Deep research also needs **Dynamic workflows** switched on — see
`skills/options-advisor/reference/CLAUDE-CODE-SETUP.md` if the research skill does not appear.

## 2. What is theirs to set

Read `starter/README.md` for the full checklist. Ask in this order, a few questions at a time, and
write each answer the turn it is given with `usermemory.write_fact(..., source="stated")`:

1. **Accounts** — which brokers, what each account is for, which are tax-advantaged, and which can
   trade options → `account-roles` (prose) and `account-approvals` (machine-read).
2. **Objective** — income, growth, or both, and over what horizon. `four-sleeve-mandate` is one
   example framing; rewrite it in their words or delete it.
3. **Risk level** — walk them through the ladder in `reference/RISK-LEVELS.md` and ask where they
   stand → `weekly-risk-level` with a body line `current_level: <n>`. The ladder ships with
   no dollar caps; they are sized from this user's account in step 4.
4. **Names** — the tickers they want scanned → `watch-universe`; the ones they would accept owning
   through assignment → the `own_worthy` line of `csp-lens-params` (it ships with a placeholder
   name; keep its other lines); names they will never trade and why (an employer's stock, a compliance
   restriction) → a fact of their own, type `rule`.
5. **Assignment** — for each account and each name they hold or sell puts on, is assignment
   acceptable → `assignment-rulings`.
6. **Concentration** — which of their names tend to fall together → the cluster lines in
   `book-risk-params`.

`research/` already holds fundamentals notes on many tickers (list the directory to see which).
Mention it when they name tickers, and check each note's `Refresh-by:` date before leaning on it.

## 3. Holdings

Ask them to drop in a broker export — a positions CSV, a statement PDF or a screenshot — and follow
Workflow 1 (Ingest) in `SKILL.md`. Then add an `earnings-calendar` line for every name they hold or
watch; a date is `confirmed` only from the company's own notice.

## 4. Size the dollar caps from their account

No dollar cap is shipped; each is a share of the account (`reference/RISK-LEVELS.md`, "Your dollar
caps"). Take the live value of the account they trade options in from the holdings just ingested
(`store/`), or ask for it if nothing was ingested. Never estimate it. Then:

1. Run `.venv/bin/python starter/derive_caps.py --account-value <figure>` (no `--write` yet) and show
   them the table in plain words: the risk unit, the per-name put cap, and the caps at their level.
2. Ask whether the risk unit suits them. A different one is `--unit-pct <n>`; a single cap they want
   set by hand goes in `risk-caps` after the write, with their reason, `source="stated"`.
3. On their yes, run it again with `--write`. It records `risk-caps` and pins `cap_usd`
   (`csp-lens-params`) and `max_loss_usd` (`spread-lens-params`), all `source="inferred"`; their yes
   is what lets you `usermemory.ratify_fact` each of the three.

The account value and every cap stay in gitignored fact bodies. Never repeat them in a fact
description, a commit message or any tracked file. Then ask for the one account-sized number
that has no formula: the cash floor per account in `share-lot-rules`, if they buy shares.

## 5. Confirm the starter defaults

`usermemory.unratified_facts("memory")` lists every default still unconfirmed. Go through them by
group — call-writing, puts, long-dated calls and shares, readout conventions — a handful per
message, stating each rule in one plain sentence with its numbers. For each: **keep** (record their
sign-off with `usermemory.ratify_fact`), **change** (rewrite it with their value, `source="stated"`)
or **drop** (`usermemory.delete_fact`). Facts of kind `method-note` are findings about how the
checks behave, not choices; say what they are and move on.

Do not rush this step and do not ask for a blanket "yes to all": a default they have not read is
not their rule.

## 6. First scan

With a watch list and a key in place, run the day's scan and show the readout (Workflow 6). Without
a key, say what they would need to supply by hand for one name and offer to do that instead.

Finish by telling them what is still unset, in one short list.
