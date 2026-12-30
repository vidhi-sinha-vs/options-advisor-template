---
name: crash-blackout-reconciliation
description: In a fast decline the put-selling lens and the LEAP-buying lens go dark together, because realized vol, the crash gate, broken support and crash-level IV all key off one state; the answer is sequencing, not weaker gates.
type: feedback
kind: method-note
---

**Finding:** The CSP blackout and the LEAP blackout arrive together by construction. A fast decline at once:
1. spikes trailing realized vol, so VRP reads negative and the sell side dies;
2. trips the crash-speed gate (−10% over 20 sessions), so new-capital CSPs hard-reject;
3. breaks support, so the core-LEAP checklist fails;
4. lifts IV to crash levels, so any IV ceiling you set for buying options blocks the LEAP even if speed and support recovered tomorrow.

All four key off the same state, so rotation between sleeves stalls exactly when quality names go on sale — in one measured scan about half of the LEAP-lens names were crash-flagged. A LEAP is usually the wrong vehicle mid-crash whatever the fundamentals: it pays crash prices for the vega.

**How to apply:** Sequence; do not weaken gates. During the blackout, run or refresh the fundamentals gate and write the invalidation and the re-entry trigger in advance, as a dated plan fact. For a crashed-but-strong name the vehicle ladder is, in order: staged shares (no vega bill), then defined-risk spreads (cheap vega at high IV), then a LEAP only after both decline speed and IV have normalized. Re-look when the crash flag ages out or the recovery lens fires, whichever comes first, and run the pre-written plan. No pipeline state yet holds "fundamentals pass, crash-blocked, trigger armed" — it is hand-carried in plan facts, so keep them current.
