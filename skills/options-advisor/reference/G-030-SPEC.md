# G-030 Draft Spec — Recovery Watch (CONVALESCENT-PIPELINE lens, FW-7.13)

**Status: DRAFT — AWAITING HER YES. Do not merge into FRAMEWORK.md until the user
signs off (scope pre-agreed per
the G-030 backlog entry, deliberation verdict BUILD, bloat gate 3/3).**

Provenance: snapshotted 2026-08-02 from the build worktree
(`worktree-agent-a838f6300da746122`) while its edit to FRAMEWORK.md was still
uncommitted. The startup hook flagged the tree as stranded, but the lock-holder
turned out to be a live resumed Claude session (pid 47292), so the worktree was
left in place — this file is loss insurance only (this repo has lost uncommitted
work before). If that session completes the build and merges FW-7.13, delete
this file. If the tree does die stranded, this is the salvage: on her yes,
paste the text below into FRAMEWORK.md (numbered rule 13 under §7) and resume
the build test-first per LOOP.md. Her roster pick is still missing.

---

13. **The recovery watch (FW-7.13, G-030)** — **a registry plus a readout: no new
    gate math, no new threshold, and a fired trigger yields a RE-GATE, never an
    entry.** Why it exists: the CSP blackout and the LEAP blackout are mechanically
    simultaneous — a fast decline spikes trailing RV (kills sell-side VRP), trips
    the FW-1.5 crash gate (kills new-capital structures), breaks support (kills the
    core-LEAP checklist), and spikes IV past her buy ladder, all off one underlying
    state (memory fact `crash-blackout-reconciliation`).
    Measured once: 6 of 13 leap-lens names crash-flagged, both B-005 passes
    non-crashed, crash breadth 18/41; the anchor class was two names with a value
    verdict on file (one PASS, one marginal) — both
    crash-blocked. So fundamentals-passed names waiting out price/vol blockers were
    hand-carried in prose facts, the exact hand-assembly failure mode B-018 closed
    for overwrites.
    The `recovery-watch` memory fact is a machine-read registry of names **with a
    fundamentals verdict on file** — verdict `pass` or `marginal` ONLY; a FAIL or
    INCOMPLETE name may not be listed (an unscored gate is not a passing gate,
    RESEARCH §4l) — each carrying its verdict date, refresh-by date, source slug,
    and an `active`/`dormant` state. The scan joins the registry daily to signals
    it ALREADY computes; **triggers are mechanical only**:
    - **crash-flag aging** (the workhorse): the flag clearing is reported as a
      re-gate prompt, with the warning that **aging can clear the flag at a FLAT
      price — clearance is not recovery** (memory fact
      `crash-gate-clears-by-aging-not-recovery`); the full §1 gate path applies
      at today's prices.
    - **IV vs her ladder**: ATM IV read against the fact's `iv_ceiling_pct` header
      (HER never-buy-options-above-IV-80 ladder — her number, from her fact; no
      header → the IV trigger reports unavailable, never a default).
    - **golden cross as CORROBORATION only**: G-024 measured crosses firing ~2x/yr
      universe-wide and RESEARCH HLD-1 records no out-of-sample predictivity, so a
      cross may corroborate a re-look, never drive one. Chart patterns are
      excluded entirely per G-025's kill.
    A `dormant` name reports nothing until the crash flag APPEARS (it then reads
    active-with-triggers-armed); an expired `refresh_by` flags the verdict stale —
    refresh the fundamentals before acting on it. A watched name absent from the
    scan is reported with the reason, never dropped (B-016 posture). The roster is
    HER call: the lens ships with no roster, and the fact is written from her
    stated picks. No expected-edge claim attaches to anything here.
