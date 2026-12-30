#!/usr/bin/env bash
# check-remote.sh — SessionStart drift check. READ-ONLY: it never pulls, commits,
# or writes to the repo. It only fetches and reports: origin ahead, unpushed
# local commits, stranded build worktrees, a checkpoint the Stop hook could not
# complete, or sync switched off.
#
# Acting on the report is the agent's job (SKILL.md Workflow 0): pull when
# provably safe (clean tree + fast-forward), surface anything murkier. The
# routine commit + push is the Stop hook's job (checkpoint.sh), not this
# script's and not the agent's.
#
# Always exits 0 so it can never block a session from starting (offline, no
# remote, not a git repo, or a hung network all degrade to a silent no-op).
set -uo pipefail

# Repo root, derived from this script's location (scripts/ is 3 levels deep):
# skills/options-advisor/scripts -> ../../.. = repo root. Robust regardless of
# which env var (CLAUDE_PLUGIN_ROOT / CLAUDE_PROJECT_DIR) the caller set.
root="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]:-$0}")/../../.." && pwd)" || exit 0
cd "$root" || exit 0

gitdir="$(git rev-parse --git-dir 2>/dev/null)" || exit 0  # not a git repo -> no-op

# ── Stale-lock check (2026-07-02 incident): a git process dying mid-operation
# leaves .git/index.lock behind, and every later git command — including the
# checkpoint pull — then fails while the session *looks* like it synced.
# Report-only, like everything else here.
if [ -e "$gitdir/index.lock" ]; then
  echo ""
  echo "────────────────────────────────────────────────────────────────────────"
  echo "🔒 options-advisor: $gitdir/index.lock exists — a previous git operation"
  echo "   likely died mid-run. Git commands (including checkpoint pulls) will"
  echo "   fail until it is removed. If no git process is running on this repo:"
  echo "       rm '$gitdir/index.lock'"
  echo "────────────────────────────────────────────────────────────────────────"
fi

# ── Waiting checkpoint problem (audit 2026-11-24, F-C2). The Stop hook now does
# the routine commit + push, and its output reaches the user, not the model. When
# a push did not land or the privacy gate refused a commit it leaves the
# message here; this is where the model gets to see it. Report-only.
if [ -f store/.no-sync ]; then
  echo ""
  echo "⏸  options-advisor: sync is OFF (store/.no-sync) — nothing is being committed"
  echo "   or pushed, by the hook or by you, until the user says to resume (then delete the file)."
fi
if [ -s store/.checkpoint-status ]; then
  echo ""
  echo "────────────────────────────────────────────────────────────────────────"
  echo "📌 options-advisor: checkpoint note left by the Stop hook at the end of the last interaction:"
  sed 's/^/   /' store/.checkpoint-status | head -40
  echo "   Act on it before other work (SKILL.md Workflow 0 step 3)."
  echo "────────────────────────────────────────────────────────────────────────"
fi

# ── Worktree invariant (EVOLUTION.md): exactly one worktree, zero unmerged
# local branches. A violation means a build died mid-lifecycle — LOOP.md
# "FAILURE PATHS" says recover it before any other work. Report-only; runs
# before the remote check because it needs no network.
wt_extra="$(git worktree list 2>/dev/null | tail -n +2)"
unmerged="$(git branch --no-merged main --format='%(refname:short)' 2>/dev/null | grep -v '^main$' || true)"
if [ -n "$wt_extra" ] || [ -n "$unmerged" ]; then
  echo ""
  echo "────────────────────────────────────────────────────────────────────────"
  echo "🧹 options-advisor: possible stranded build work — recover it FIRST"
  echo "   (LOOP.md 'FAILURE PATHS'). CAUTION (audit 2026-08-07, F-B10): this"
  echo "   check false-positived on a LIVE session's worktree on 2026-08-02,"
  echo "   and following the old cleanup verbatim DESTROYED uncommitted tests."
  echo "   1. Is another session alive in it? (check the worktree's .git lock,"
  echo "      or just ask the user) — if maybe, LEAVE IT."
  echo "   2. RESCUE-COMMIT before any removal (uncommitted work must survive):"
  echo "        git -C <worktree-path> add -A && git -C <worktree-path> commit -m 'rescue(evolve): stranded work'"
  echo "   3. Then: merge if suite-green, else salvage to BACKLOG.md Parked;"
  echo "      only AFTER the rescue commit: git worktree remove <path> ; git branch -D <branch> is"
  echo "      safe because the commit still exists in the repo."
  [ -n "$wt_extra" ] && printf '   extra worktree:  %s\n' "$wt_extra"
  [ -n "$unmerged" ] && printf '   unmerged branch: %s\n' $unmerged
  echo "────────────────────────────────────────────────────────────────────────"
fi

# ── Dashboard day-rollover (review findings 2026-09-04): the page stamps the
# day it was built for, and DTE / "expiration passed" / freshness all move
# with the calendar, so a page left current at last night's Stop hook is stale
# this morning. Same --if-stale call as check-checkpoint.sh, quiet, exit
# status swallowed — report-only by contract (reference/DASHBOARD.md), it can
# never wedge session start. Runs before the network check so an offline
# session still gets a current page.
PY=".venv/bin/python"
[ -x "$PY" ] || PY="python3"
"$PY" skills/options-advisor/scripts/dashboard.py --if-stale --quiet 2>/dev/null || true

git remote get-url origin >/dev/null 2>&1 || exit 0      # no origin -> nothing to check

branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null)" || exit 0
[ -z "$branch" ] || [ "$branch" = "HEAD" ] && exit 0     # detached -> skip

# Read-only fetch of just this branch. The low-speed guard aborts a stalled
# transfer (≈8s) so a half-awake network can't wedge session start.
if ! git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=8 \
        fetch --quiet origin "$branch" 2>/dev/null; then
    # SAY SO. Silence used to mean both "in sync" and "the fetch failed", so the
    # agent could not distinguish a healthy session from a broken remote, and
    # SKILL.md's "if the hook didn't print, run it yourself" was unactionable
    # (audit 2026-07-29, F-A13). Still exits 0 — this never blocks a session.
    cat <<EOF

────────────────────────────────────────────────────────────────────────
⚠️  options-advisor: could NOT reach origin/$branch (offline, timeout, or auth).
   Drift is UNKNOWN this session — not "in sync". Nothing was changed.
   If you expected to sync, fix push access per reference/CLAUDE-CODE-SETUP.md ("Push access"), then:

       bash skills/options-advisor/scripts/check-remote.sh
────────────────────────────────────────────────────────────────────────
EOF
    exit 0
fi

behind="$(git rev-list --count "HEAD..origin/$branch" 2>/dev/null || echo 0)"
ahead_only="$(git rev-list --count "origin/$branch..HEAD" 2>/dev/null || echo 0)"

if [ "${behind:-0}" -eq 0 ] 2>/dev/null; then
    # Unpushed local commits are the "failed push, announced once, then forgotten
    # forever" case (audit F-A13): nothing ever noticed the machines had drifted.
    if [ "${ahead_only:-0}" -gt 0 ] 2>/dev/null; then
        cat <<EOF

────────────────────────────────────────────────────────────────────────
⬆️  options-advisor: $ahead_only local commit(s) NOT pushed to origin/$branch.
   The Stop hook retries its own checkpoint commits every turn. If a system
   commit of yours is among them, nothing goes out until you push it — once
   the suite is green on main:

       git push origin $branch
────────────────────────────────────────────────────────────────────────
EOF
    fi
    exit 0                                               # in sync -> silent
fi

ahead="$(git rev-list --count "origin/$branch..HEAD" 2>/dev/null || echo 0)"
plural=$([ "$behind" -eq 1 ] && echo commit || echo commits)

cat <<EOF

────────────────────────────────────────────────────────────────────────
⬇️  options-advisor: origin/$branch is ahead of your local by $behind $plural.
$([ "$ahead" -gt 0 ] && echo "   Heads up: local is also $ahead ahead — this is a divergence; review before pulling.")
   Checkpoint sync (SKILL.md Workflow 0): if the tree is clean and this
   fast-forwards, pull now and say so:

       git pull --ff-only origin $branch

   Dirty tree or divergence → show what differs before changing anything.
────────────────────────────────────────────────────────────────────────
EOF
exit 0
