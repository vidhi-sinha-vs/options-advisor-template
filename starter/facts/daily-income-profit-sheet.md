---
name: daily-income-profit-sheet
description: An on-demand daily report built from the stored trade records: profit booked today, new premium collected, interest as its own bucket, capital movements labeled as not income, and open premium in force.
type: parameter
kind: convention
---

**Convention:** When you ask for the daily income and profit sheet, the advisor builds it from the `store/` trade records in this order:
1. Profit bookings realized today — closed positions with capture percent, holding period and a short-term/long-term flag.
2. New premium collected — opening credits, and what they would book at your exit band.
3. Interest, as its own bucket, never merged with anything else.
4. Capital movements, labeled as not income.
5. Open premium in force.

Fees are shown. Buckets follow the same separation as the monthly ledger (option premium, capital/assignment bookings, interest). It is produced on request only; the weekly premium wrap remains its own standing report. Amounts stay in chat and `store/`, never in tracked files.

**Why:** Mixing premium, capital movements and interest into one figure overstates income; a fixed layout makes one day comparable with the next.

**Yours to set:** The report's name, its sections and order, and whether it is on-demand or part of the daily readout.
