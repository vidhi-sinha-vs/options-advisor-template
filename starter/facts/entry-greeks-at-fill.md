---
name: entry-greeks-at-fill
description: When you place a covered-call trade, send the broker's contract-page greeks at the time of the fill so entry delta and IV are stored as broker values; entry greeks are never back-filled from a later-day page.
type: rule
kind: rule-default
---

**Rule:**
- When you place a covered-call trade, send the broker's contract page (stats + greeks) alongside the fill confirmation, at the time of the fill.
- Entry delta and IV are stored on the trade with the greeks source marked as broker.
- If only the fill confirmation arrives, the advisor asks ONCE for the contract page, in the same batch of questions.
- Never back-fill entry greeks from a later-day page. A page captured on a later day is stored as a re-mark, not as entry greeks.
- Scope: covered-call fills at the broker you name. Extending the habit to cash-secured puts or to other brokers is not assumed - the advisor asks before treating it as a rule there.

**Why:** Entry greeks cannot be recovered days after a fill, and the cohort reviews and delta-cap checks depend on them. Broker values captured at the fill beat a delayed-data estimate or a blank.

**Yours to set:** Which broker(s) and which trade types (covered calls only, or cash-secured puts too) this habit covers - SET YOUR OWN.
