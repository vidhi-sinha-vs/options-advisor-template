# research/ — market & thesis research reports (tracked, synced)

One file per deep-research run: `YYYY-MM-DD-<slug>.md`, containing the **full
report** — the verdict against the decision it served, findings with confidence
+ sources, the claims that were killed/refuted, and open questions. The memory
fact for the thesis links here; this dir is the durable copy (memory bodies are
gitignored and machine-local).

**Scope split:** *strategy/rule* research (thresholds, formulas, gate rules)
does NOT go here — it lands in `skills/options-advisor/reference/RESEARCH.md`
§4 per its §2 method. This dir is for everything else: market landscapes,
investment theses, name-specific deep dives.

One exception in kind: `2026-06-27-llm-research-execution-guardrails.md` is
*methodology* research (imported from another project) —
the evidence base for why the deep-research harness verifies with 3 votes in
both tiers. It backs the workflow itself, not a trade thesis.

## Refresh-by discipline (added 2026-07-29, audit F-A15)

Every report carries a **`Refresh-by:` date** under its title. Before 2026-07-29
**zero of 13 did**, including the five fundamentals reports that satisfy QF-001's
hard gate on all LEAP entries — undated quarter snapshots gating real money.
Undated knowledge is a bet wearing a verified badge.

Horizons by kind (run date + N days):
| kind | horizon | why |
|---|---|---|
| `*-fundamentals` | 90d | quarter snapshot; the next print supersedes it |
| thesis / landscape | 180d | slower-moving, not immortal |
| strategy/rule, methodology | 365d | re-verify before it gates a new decision |

Sweep it — do not eyeball it:
```python
import research_index
research_index.check("research")     # expired, orphaned runs, unadjudicated runs
```
`AUDIT.md` notes no Refresh-by sweep happens automatically outside a cairn
instance, so run this during a curation pass (Workflow 3) or at the next audit.

## Single-copy rule (audit F-A6)

A completed `.runs/*.verified.json` with no tracked report means the only copy is
gitignored. `research_index.orphaned_runs()` finds them (heuristically — confirm
by hand). Two live items at the 2026-07-29 audit:
- **Visa, 2026-07-23** — completed, untracked, no memory link, no RESEARCH.md
  mention. **Exported** to `2026-07-23-visa-fundamentals.md`. This was F5
  recurring one day *before* F5 was marked APPLIED, from a directory its backfill
  never looked at.
- **A run dated 2026-07-25 died mid-verify** (`.claims.json` with no
  `.verified.json`) and was never resumed. Left as-is and recorded rather than
  adjudicated — inventing a verdict for it would be exactly the failure F-A2 is
  about. Resume or drop it deliberately.

## Backfill — DONE 2026-07-24 (audit)

The pre-dir runs turned out to be **four**, not two, with full reports sitting
in `store/research/` (gitignored) on the first user's machine. All four exported here
2026-07-24; the linking memory facts now point at these tracked copies:

- [x] `2026-07-10-space-datacenters.md`
- [x] `2026-07-11-ai-robotics-bottlenecks.md`
- [x] `2026-07-12-robotics-inputs.md`
- [x] `2026-07-12-lite-ocs-moat.md`
