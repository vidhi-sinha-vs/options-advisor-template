---
name: monthly-ledger-convention
description: Monthly ledger pages cover full calendar months, count realized results and win rate by close date and premium written by open date, keep option premium, assignment equity and interest in separate buckets, and never print a win rate alone.
type: parameter
kind: convention
---

**Convention:** Every monthly ledger page follows the same rules (documented in reference/PORTFOLIO.md):
1. Period: the full calendar month, never a partial one.
2. Counting: a leg counts in the month it closes — realized results and win rate by close date; premium written by open date. This matches how broker statements count.
3. Buckets: option premium, assignment equity and interest are always separate, never merged.
4. Inside option premium, two sub-lines: short premium (closed short option legs) and long-dated harvests (closed long option legs). Win rate, median per winner and median capture are computed over short legs only. Harvests are lumpy and are never described as a run rate.
5. The win-rate line always carries the median amount per winning leg and median capture percent beside it, plus the loss count and gross losses.
6. Figures are gross of regulatory fees, taken from the store and reconciled to statements where in hand; interest stays "pending" until the broker statement arrives.

**Why:** A lumpy long-option harvest can make one month's headline read like a run rate, and a rising win rate with a falling median winner is a warning sign rather than an improvement — the companions keep the headline honest.

**Yours to set:** Close-date versus open-date counting, gross versus net of fees, which buckets and sub-lines you want, and whether you want monthly pages at all.
