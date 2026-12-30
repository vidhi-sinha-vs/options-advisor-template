---
name: news-readout-preference
description: News-lens delivery rules: brief hits, unusual events only, unconfirmed leads allowed when labeled, deep dives only on request, minimal resources, and always context for risk posture — never a trade signal.
type: preference
kind: convention
---

**Convention:** The news lens (FW-7.14) is read out per SKILL.md Workflow 6 under these rules:
- Brief: at most three lines per hit — headline, why it is unusual, source and date. No reports.
- Unusual only: M&A, forced flows or ownership changes, regulatory action, guidance shocks. Routine coverage is noise.
- Unconfirmed leads are allowed when labeled as single-source or unconfirmed; you decide what gets chased. A lead presented as confirmed when it is not is never acceptable.
- Deep dives only when you ask.
- Least resources: bounded API calls inside the scan that already runs — no scraping, no background jobs.
- Context and risk posture only. A hit is never presented as a trade signal, and silence is normal.

**Why:** The value of the lens is knowing why a held name is moving while it still matters, not volume of coverage; a labeled lead is useful, a laundered one is dangerous (RESEARCH.md §4i frame).

**Yours to set:** How brief, what counts as unusual, which sectors get extra attention, and whether unconfirmed leads are welcome.
