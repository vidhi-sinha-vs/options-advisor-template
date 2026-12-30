---
name: pullback-iv-csp-timing
description: High IV in a pullback is real but is not a timing edge for selling puts: richness is lowest and the tail worst in pullbacks, and IV-level rules are supported in-sample only — a sizing input, never a go/no-go.
type: research
kind: method-note
---

**Finding:** "IV is high in a pullback" is true, but it does not make a pullback the time to sell a put. Both results live in reference/RESEARCH.md.
- §4q, index-level house test (SPX/VIX 1990–2026, PUT index 2007–2026): index moves and VIX changes correlate at about −0.75, yet implied minus subsequent realized is lowest in pullbacks (about +1.9 to +2.3 points versus +3.8 to +5.0 elsewhere); the PUT index's forward 21-day return after a −10% to −5% pullback is below unconditional (+0.47% versus +0.63%); bad-decile outcomes roughly triple. The best cell is a dip without a vol spike, on very few episodes.
- §4r, literature: conditioning on VIX level improves the mean in-sample (Malkiel–Rinaudo–Saha 2018, AQR 2015, Bondarenko 2019), non-monotonically, with the top bucket carrying very negative months; the unconditional premium shrank after 2012 (Dew-Becker and Giglio). There is no out-of-sample threshold test and no single-name evidence at all.

**How to apply:** When a pullback-timed or IV-timed CSP comes up, cite §4q and §4r: the correlation is real; a higher IV level improves the mean in-sample and worsens the tail. Treat that as a sizing input (FW-1.4 and the IV-percentile advisory), never as a go/no-go, and the FW-1.5 decline-speed reject stands. Never present high pullback IV as richness. A single-name version needs at least six months of accumulated `iv_history.jsonl`; check the research's Refresh-by date before leaning on it.
