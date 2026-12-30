---
name: price-levels
description: MACHINE-READ written price levels (invalidation lines, triggers) the scan sweeps against daily closes. EMPTY until you write a level for a name.
type: parameter
kind: registry
---

# One level per line:
#   SYMBOL: level=<number>; dir=below|above; kind=close|manual; set=YYYY-MM-DD; note=<what it is>
