---
name: volume-surge-watch
description: At each daily scan the advisor reports any watched or held name whose latest complete daily bar shows a volume surge against its trailing average — a readout line only, never a gate, size or rank input.
type: parameter
kind: convention
---

**Convention:** On each daily scan day, for every name in scope, the advisor compares the volume of the latest complete daily bar with the trailing 20-day average. The partial intraday bar is excluded — it always understates the day. Volume at or above 1.5 times the average produces a mandatory readout line naming the ticker, the multiple and the day's price change. It is report-only: no edge is claimed and it never feeds a gate, a size or a ranking.

Default scope is the watch universe plus every held long name (shares or LEAP underlyings, in any account); money-market funds are excluded. Held names outside the scan universe need one extra bars pull each on scan day. If a pull fails, the name is reported as "unevaluable" — never silently skipped.

**Why:** Whether a price move is volume-backed is useful context for reading it, and a standing line means you do not have to ask each time.

**Yours to set:** The surge multiple and averaging window (the 1.5 times figure is a house heuristic with no evidence behind it), the scope, and whether you want the line at all.
