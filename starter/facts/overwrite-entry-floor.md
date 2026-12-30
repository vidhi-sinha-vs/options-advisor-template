---
name: overwrite-entry-floor
description: Entry discipline for overwrite / PMCC short calls - a mandatory IV-percentile read used as a sizing dial (never a gate), an 8.0% annualized rent floor with a re-write exemption, and pacing caps on new and open tickets.
type: parameter
kind: rule-default
---

**Rule:**
1. **IV-percentile read** - mandatory for every name you pursue for an overwrite or PMCC short call, read one ticker at a time before the proposal. It is a sizing dial, never a gate. Floors: 50 general / 66 semiconductors (low-confidence sizing lines). Under the floor the strike goes to the shield end and coverage is bound at the first tranche (see `ivp-coverage-binding`).
2. **Rent floor** - annualized credit on spot (credit / spot x 365 / days to expiry) must clear **8.0%**. Under it the proposal says "below the rent floor - default no-write"; your one-word override is allowed. The floor is a pinned number: a cash-yield reading that disagrees with it is a reason to ask you, never to re-derive it silently.
3. **Re-write exemption** - a new short leg on the SAME name against the SAME capacity within the same strike ladder, after a resting-exit fill or close of the prior leg, is exempt from the rent floor. The readout still states the annualized rent and labels the row "floor-exempt re-write". Fresh tickets (a name not written in the prior cycle, or a new ladder) face the floor unchanged.
4. **Pacing** - the unit is a TICKET = one name + one expiry, regardless of contract count; contracts inside a ticket stay within the regime coverage band, and an add-on to an open ticket is not a new ticket. Caps, all applied side by side: max **3 new** tickets per calendar week (Mon-Sun), max **2 new** per day, max **5 open** at once across all accounts, max **2 open** per correlation cluster. A close frees an OPEN slot but never a NEW-ticket slot for the week. A write that would breach a cap defaults to no-write; your one-word override covers that one instance only.
5. Cash-secured puts are NOT overwrites (their own slot / collateral caps govern them). Overwrite / PMCC tickets are not counted under the risk-level "one new trade per sector with an open position" line - the cluster cap is the sector control for overwrites.
6. **Monthly cohort review** of closed overwrites (entry rent, IVP at entry, capture, which exit fired).

Every proposal states IVP vs its floor, annualized rent vs the floor, and the pacing counts ("open N of 5 (cluster k of 2), week n of 3, today n of 2") beside the strike and the resting order.

**Why:** The rent floor stops you capping upside for trivial premium; the pacing caps stop every short call going on the same day into one regime; the IVP dial sizes down when volatility is cheap. All are house conventions, not evidence-backed - the validation path is the monthly cohort review (RESEARCH.md §4p).

**Yours to set:** The rent floor - SET YOUR OWN (the 8.0% default started life as 2x a cash yield and was then pinned). The four pacing caps and the cluster map - SET YOUR OWN. Whether short calls you opened before adopting this system count toward the open cap - SET YOUR OWN.
