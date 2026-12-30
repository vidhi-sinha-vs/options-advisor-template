#!/usr/bin/env bash
# End-of-interaction hook (audit 2026-07-29 F-A13; 2026-08-07 F-B1/F-B10;
# 2026-11-24 F-C2).
#
# Runs on `Stop`. Three report-only lines (read-path sweep, dashboard
# freshness, backup reminder), then the checkpoint itself.
#
# HISTORY OF THE SCOPE, because it changed twice: until 2026-08-07 the header
# claimed this told the agent to checkpoint before the turn closed (false —
# with exit 0 the output reaches THE USER after the model has stopped). It was
# then made an honest report-only reminder. Since 2026-11-24 the routine
# checkpoint is DONE here by `checkpoint.sh`, because the model was spending
# 78% of its turns running commit/push/log commands in front of the answer.
# This file still never blocks: every step exits 0 so it cannot wedge a turn,
# and the blocking exit code 2 stays deliberately unused.
# Wired in .claude/settings.json (and hooks/hooks.json for a plugin install).
set -uo pipefail

cd "${CLAUDE_PROJECT_DIR:-.}" 2>/dev/null || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0

branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null)" || exit 0
# A detached HEAD (mid-rebase) still runs: checkpoint.sh says "in progress" and touches nothing.
[ -z "$branch" ] && exit 0

# F-B1: the read-path sweep. Everything here is a read-time mechanism the
# 2026-07-29 remediation shipped WITHOUT a trigger (memory curation, research
# staleness, the windowed north star) — invoked zero times in nine days while
# its queues grew. This line is the trigger: every session end, one line,
# report-only. sweep.py degrades per component and never raises.
PY=".venv/bin/python"
[ -x "$PY" ] || PY="python3"
"$PY" skills/options-advisor/scripts/sweep.py . 2>/dev/null \
  || echo "🧹 read-path sweep FAILED to run (check .venv and sweep.py)"

# Dashboard freshness (build 2026-09-04): regenerate store/dashboard/index.html
# only when a store input is newer than the page. One line, report-only, exits
# 0 by contract (reference/DASHBOARD.md); the page never leaves store/.
"$PY" skills/options-advisor/scripts/dashboard.py --if-stale 2>/dev/null \
  || echo "📊 dashboard regen FAILED to run"

# Backup reminder (audit 2026-11-24, F-C8): store/ and memory/ are the only
# copy of her data and nothing backed them up. One line when a backup is owed
# (never run, or older than 7 days); silent otherwise. Report-only — the
# backup itself needs her disk and her Keychain passphrase.
bash skills/options-advisor/scripts/backup.sh --nag 7 2>/dev/null || true

# The checkpoint (audit 2026-11-24, F-C2): commit and push the routine tracked
# outputs — usage log, memory index, BACKLOG lines, dated research files — by code. System
# files are named and left for a deliberate commit; stray untracked files are
# never staged; a refused commit or a push that did not land is said plainly.
# (Skipped quietly where the script is absent: a plugin install fires this
# hook in other projects too.)
if [ -f skills/options-advisor/scripts/checkpoint.sh ]; then
  bash skills/options-advisor/scripts/checkpoint.sh 2>/dev/null \
    || echo "📌 options-advisor: checkpoint hook FAILED to run (scripts/checkpoint.sh)"
fi
exit 0
