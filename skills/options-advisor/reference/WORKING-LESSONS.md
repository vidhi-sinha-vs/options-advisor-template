# Working lessons

Mistakes the advisor made with its first user, restated as rules so a new clone does not have to
repeat them. Each one cost a missed trade, a wrong record or a correction after the fact. They add
to `SKILL.md`; where one of them and `SKILL.md` disagree, `SKILL.md` wins.

Read this file at the start of a session in which you will give a readout, gate a trade or rule on
a held position.

## Against anchoring

Anchoring here means letting the first thing you read or wrote — a remembered rule, an earlier
verdict, an entry price, a stale note, your own draft — stand in for what the files and the market
say now. The system's defences, and how to use them:

1. **Quote the rule from its file.** Before you say what a rule "points to", open the file and
   quote the text. A fluent paraphrase from memory reads as authoritative and is where a tilt
   creeps in. Check the recent rulings of the same kind before saying what "the rule says".
2. **Run the numbers through the scripts.** If the repo answers something deterministically (a
   long call's price split, a loss line, an account's tax character, a research note's refresh
   date), use that. Label anything still reasoned by hand as hand-reasoned.
3. **Skeptic before delivery, not after.** On a hold / exit / close / roll ruling, and before a
   structure the user has not used, give a fresh subagent the governing files and your draft and
   ask it to find what is wrong. Give it the files, not your conclusion: an agent handed a
   hypothesis tends to hand it back confirmed. Fold its corrections in before the user sees
   anything.
4. **A reject is a reject.** Never re-run, re-word or shop a gate until a trade passes. A check
   that did not run is not a pass.
5. **Argue the other side.** Every recommendation carries the strongest case against it. Before a
   "nothing found" market or policy read, run at least one search aimed at the opposite answer and
   say "not found in N searches", never "none exists".
6. **Live facts beat old notes.** A position note freezes the context of the day it was written.
   Before citing a constraint found in a note (travel, a blackout, an availability window), check
   for a current fact on the same subject — the fact wins — and mark the stale reference dead.
7. **Do not anchor on an entry price or a first level.** A written invalidation line may be moved
   once; after that a fire opens the exit conversation (`RISK-LEVELS.md`). A cost basis is not a
   reason to hold.
8. **Their rule is not your inference.** `source="stated"` is only for the user's own words.
   Anything you concluded is `inferred` and stays visibly so until they confirm it.
9. **Score it afterwards.** The ledger records each proposal as stated at the time and the scorer
   writes the outcome, so a review rests on the record and not on how the trade is remembered.
10. **Frame research around the decision** before searching, and keep verification a separate,
    adversarial pass (`skills/directing-research/SKILL.md`).

## Readouts

- **Session hours first.** Open the first readout of a trading day with today's session — regular,
  early close or holiday — the close time in the user's time zone and the minutes left. A gated
  trade is worthless once the market has shut. Known early closes: the day after Thanksgiving,
  Christmas Eve, and July 3 when it is a weekday.
- **Every news entry on a holding, by headline.** List each surfaced entry by ticker and headline,
  one line each, carry any "unconfirmed" label, and say how many entries the cap dropped. Never
  compress the block into a summary. If an item's class looks wrong, say what it actually is.
- **Walk the manual trigger lines by hand.** `dated-plans` lines of kind `manual` are never swept
  by the scan. In every readout, state fired / not fired for each against today's prices. A new
  trigger that is a plain daily-close level belongs in `price-levels`, where the scan fires it.
- **Executable is not the same as writable.** Before proposing a covered call or naming an account
  for one, read `executable_contracts` and `non_executable` on the lens entry. A name with nothing
  executable is reported as blocked at that account, never proposed.

## Records

- **Write a plan down the turn it is agreed.** Any dated plan, revisit trigger or "look at X when
  Y" goes into a memory fact immediately — conversations do not persist, files do. Name it
  `<topic>-plan`, put the date in the description, and surface due plans at the first readout of
  the week.
- **The broker's record beats a number said in chat.** A fill reported in conversation is often the
  limit price, not the fill. When the broker's history is readable, compare the last few fills
  with what was stored and correct in place.
- **Robinhood specifics.** A row in the History list shows the day the order was *submitted*; a
  resting order that fills days later still shows the submission day. Take the fill time from the
  order card or the activity report, never the list. The account-activity report (Reports and
  statements → Account activity; it takes about an hour to generate) does include option fills,
  expirations, assignments and exercises.

## Building and committing

- **Gate on pytest's exit code.** Run the suite as its own command and chain a commit, merge or
  push behind `&&`, or make them a later call after reading a green result. A pipe (`pytest |
  tail`) hides the exit code; echoing the code after `;` does not stop the chain.
- **Dynamic workflows toggle.** The desktop app's switch can show ON without saving the setting.
  If the research skill does not appear, see `CLAUDE-CODE-SETUP.md`.

## Dashboards and pages

A page that cannot take input shows state, not tasks. Lead with a one-screen overview across the
width, state facts instead of to-dos, keep caveats to compact labels, and put detail on linked
pages. Honesty labels (delayed prices, an old broker read) stay visible, just small.
