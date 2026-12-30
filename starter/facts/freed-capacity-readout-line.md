---
name: freed-capacity-readout-line
description: Every resting-exit fill that frees overwrite / PMCC capacity or a cash-secured-put slot puts a "FREED ... re-gate now?" line at the top of the next readout, repeating until the capacity is re-written, ruled idle, or blocked.
type: parameter
kind: rule-default
---

**Rule:**
- Trigger: any resting-exit fill you report or the store records - a buy-to-close of an overwrite / PMCC short-call leg, or a buy-to-close of a cash-secured put that frees a slot under the slot / collateral caps. Regardless of posture.
- Line, at the top of the overwrite-lens / CSP-lens readout: "FREED: <name> <leg> closed <date> at <capture>% - <contracts / collateral> free - re-gate now?"
- Persistence: the line repeats every readout until (a) a re-write fills, (b) you rule it idle in one word, or (c) the name's posture is blocked / event-blocked - then the line says so and names the post-print re-gate date.
- Cap-blocked: when a pacing or coverage cap is at its line (3 new tickets per week, 2 per day, 5 open tickets with at most 2 per cluster, or the per-name contract cap) the line reads "cap-blocked (<which cap>) - no proposal" and does NOT repeat until a slot opens.
- Exception: if the cap-blocked name also carries a live FW-5.5 momentum prompt (uncovered with prompt in the scan), the line keeps repeating every readout as "FREED: <name> - prompt live since <date> - cap-blocked (<which cap>) - override?" until a re-write fills, you rule it idle, or the name is event-blocked.
- The re-gate itself follows the normal path: IVP read, FW-1.5 posture, rent floor, pacing caps, both rows per `overwrite-band-pricing-rule`. This rule adds the nudge, not a shortcut.

**Why:** Fast profit-take fills free capacity that tends not to be re-written at the same pace, so premium written decays quietly. Going quiet at a cap stops the line becoming a daily invitation to override your own caps; the momentum-prompt exception accepts that cost for names where sitting uncovered is itself the risk. The put half is a convention, not a finding.

**Yours to set:** The cap figures come from `overwrite-entry-floor` - SET YOUR OWN there. The per-name contract cap is SET YOUR OWN.
