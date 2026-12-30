---
name: overwrite-lens-downtrend-ruling
description: The overwrite lens must agree with the entry gate - a covered call on held stock in a slow downtrend with a high IV regime is a partial-only write, not blocked; crash-speed and normal-IV downtrends stay blocked; a name with no trend label reads no gate reading.
type: parameter
kind: rule-default
---

**Rule:**
- The overwrite lens (the readout that says which held names can be written) must show the same posture the entry gate would give. A covered call on held stock in a SLOW downtrend with a HIGH IV regime is a **partial-only write** (FW-1.5), not blocked.
- Crash-speed downtrends and normal-IV downtrends stay blocked.
- A held name with no trend label (under 200 daily bars of history) and no crash flag reads `no_gate_reading` instead of `standard`.
- On a question about writing calls after a selloff, the readout adds one line with the index rebound-cost history.
- Scope: lens posture mapping and the FW-7.10 table only - no change to the gate, no new constant. A crash-flagged name with no trend label, and a name with no IV-regime reading, are not ruled and keep their existing behaviour.

**Why:** A lens stricter than the gate hides legitimate partial writes exactly when premium is richest (high IV after a slow decline); a lens that prints "standard" for a name it has no trend data on overstates what is known.

**Yours to set:** Nothing - confirm or change the thresholds above.
