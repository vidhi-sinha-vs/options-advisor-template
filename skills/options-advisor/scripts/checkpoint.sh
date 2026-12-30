#!/usr/bin/env bash
# Checkpoint by code (audit 2026-11-24, F-C2; plan decision 2).
#
# The model used to run "log usage, git add, commit, push, verify" itself at
# the end of almost every turn — 78% of turns, in front of the answer. That is
# a deterministic job, so the Stop hook does it here and the model no longer
# does.
#
# What it commits, on `main` only, and only when added or modified:
#   - usage/events.jsonl, memory/INDEX.md, BACKLOG.md (ledger lines),
#     tracked research/*.md
#   - new research/YYYY-MM-DD-*.md                                (rule 5)
# What it pushes: its own commits, and a plain sync merge of origin, only. If any commit waiting to be pushed was
# not made by this hook, it pushes NOTHING — a system change goes out when the
# agent pushes it after the tests, never because a turn happened to end.
# What it never does:
#   - commit a system file (scripts, skill, reference docs) or a deletion;
#   - stage any other untracked file;
#   - touch the repo while a merge, rebase, cherry-pick or revert is in
#     progress, or commit a file that still holds conflict markers;
#   - commit when the privacy pre-commit gate is not installed;
#   - force, rebase, pull, or rewrite anything.
# (The first version did none of the last four. A fresh-context review on
# 2026-11-24 reproduced it wiping a conflicted merge's index entries and then
# pushing conflict markers, and pushing an untested system commit.)
#
# Silent when there is nothing to do and on an ordinary success. It speaks when
# something needs a person or the agent, and leaves the same words in
# store/.checkpoint-status, because Stop-hook output reaches the user and not the
# model: check-remote.sh prints that file at the next session start.
# `store/.no-sync` (gitignored) turns it off: her "don't sync".
# Always exits 0 — it must never wedge a turn.
set -uo pipefail

# Hooks set CLAUDE_PROJECT_DIR. A run by hand does not, and must not depend on
# the current directory: fall back to this script's own location.
root="${CLAUDE_PROJECT_DIR:-}"
if [ -z "$root" ]; then
  root="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]:-$0}")/../../.." 2>/dev/null && pwd)" || exit 0
fi
cd "$root" 2>/dev/null || exit 0
gitdir="$(git rev-parse --git-dir 2>/dev/null)" || exit 0
common="$(git rev-parse --git-common-dir 2>/dev/null)" || exit 0
branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null)" || exit 0

STATUS="store/.checkpoint-status"
problems=""
note() { problems="${problems}$1"$'\n'; echo "$1"; }
finish() {
  if [ -n "$problems" ]; then
    mkdir -p store 2>/dev/null && printf '%s' "$problems" > "$STATUS" 2>/dev/null
  else
    rm -f "$STATUS" 2>/dev/null
  fi
  exit 0
}

# A merge, rebase, cherry-pick or revert in progress — or unmerged entries left
# by a conflicted `stash pop`, which has no state file — means hands off. This
# runs before the branch check because a rebase detaches HEAD.
in_progress=""
for marker in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD REBASE_HEAD rebase-merge rebase-apply; do
  [ -e "$gitdir/$marker" ] && in_progress="a merge, rebase, cherry-pick or revert is in progress"
done
[ -z "$in_progress" ] && [ -n "$(git ls-files -u 2>/dev/null | head -1)" ] \
  && in_progress="the index holds unresolved conflict entries"
if [ -n "$in_progress" ]; then
  note "📌 options-advisor: $in_progress — the hook touched nothing. Finish or abort it; the checkpoint resumes after."
  finish
fi

# Off main the hook checkpoints nothing: build branches have their own
# lifecycle (LOOP.md). Say so once if work is sitting there, and stop.
if [ "$branch" != "main" ]; then
  if [ -n "$(git status --porcelain --untracked-files=no 2>/dev/null)" ]; then
    if [ "$branch" = "HEAD" ]; then
      echo "📌 options-advisor: detached checkout — the hook does not checkpoint here. Switch back to main, or commit on a branch (LOOP.md)."
    else
      echo "📌 options-advisor: on branch '$branch' — the hook does not checkpoint here. Commit on the branch yourself (LOOP.md)."
    fi
  fi
  exit 0
fi

if [ -f store/.no-sync ]; then
  echo "⏸  options-advisor: sync is off (store/.no-sync) — nothing was committed or pushed."
  rm -f "$STATUS" 2>/dev/null      # an older note would be read as a live problem next session
  exit 0
fi

# One run at a time: the hook can be wired twice (project settings and a
# plugin install). A second concurrent run would lose the index lock and
# report a false failure.
lock="$gitdir/oa-checkpoint.lock"
if ! mkdir "$lock" 2>/dev/null; then
  # stale after two minutes (a killed run); otherwise another run has it
  if [ -n "$(find "$lock" -maxdepth 0 -mmin +2 2>/dev/null)" ]; then
    rmdir "$lock" 2>/dev/null; mkdir "$lock" 2>/dev/null || exit 0
  else
    exit 0
  fi
fi
trap 'rmdir "$lock" 2>/dev/null' EXIT

is_routine() {
  case "$1" in
    usage/events.jsonl|memory/INDEX.md|BACKLOG.md) return 0 ;;
    research/*.md) return 0 ;;
    *) return 1 ;;
  esac
}

routine=()
system=()
while IFS= read -r f; do
  [ -n "$f" ] || continue
  if is_routine "$f"; then routine+=("$f"); else system+=("$f"); fi
done < <( { git -c core.quotePath=false diff --name-only --diff-filter=AM
            git -c core.quotePath=false diff --cached --name-only --diff-filter=AM; } 2>/dev/null | sort -u )

# Anything changed in another way (deleted, renamed, type-changed) is never
# auto-committed, routine path or not: deleting a tracked report by hook would
# be a silent loss.
while IFS= read -r f; do
  [ -n "$f" ] || continue
  system+=("$f (deleted or renamed)")
done < <( { git -c core.quotePath=false diff --name-only --diff-filter=am
            git -c core.quotePath=false diff --cached --name-only --diff-filter=am; } 2>/dev/null | sort -u )

new_research=()
while IFS= read -r f; do
  [ -n "$f" ] || continue
  new_research+=("$f")
done < <(git -c core.quotePath=false ls-files --others --exclude-standard -- \
          'research/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-*.md' 2>/dev/null)

# Only what exists on disk is ever added: a routine file staged and then
# deleted would otherwise be committed as a deletion (second review, finding 2).
paths=()
for f in "${routine[@]+"${routine[@]}"}"; do
  [ -f "$f" ] && paths+=("$f")
done
for f in "${new_research[@]+"${new_research[@]}"}"; do
  if [ -f "$f" ]; then
    paths+=("$f")
  else
    # git quotes a name holding a quote, backslash or tab; say so instead of
    # dropping the report silently.
    note "📌 options-advisor: a new research file has a name the hook cannot handle and was NOT committed: $f — rename it (letters, digits, hyphens)."
  fi
done
committed=0

if [ "${#paths[@]}" -gt 0 ]; then
  marked=""
  for f in "${paths[@]}"; do
    grep -q -E '^(<<<<<<<|>>>>>>>) ' "$f" 2>/dev/null && marked="$marked $f"
  done
  if [ ! -x "$common/hooks/pre-commit" ]; then
    note "⚠️  options-advisor: nothing committed — the privacy gate is not installed on this clone. Run once: bash skills/options-advisor/scripts/privacy-scan.sh --install"
  elif [ -n "$marked" ]; then
    note "⚠️  options-advisor: nothing committed — conflict markers left in:$marked. Resolve them first."
  else
    kinds=""
    n_research=0
    for f in "${paths[@]}"; do
      case "$f" in
        usage/events.jsonl) kinds="${kinds}usage log, " ;;
        memory/INDEX.md)    kinds="${kinds}memory index, " ;;
        BACKLOG.md)         kinds="${kinds}ledger, " ;;
        research/*)         n_research=$((n_research + 1)) ;;
      esac
    done
    [ "$n_research" -gt 0 ] && kinds="${kinds}${n_research} research file(s), "
    msg="chore(checkpoint): auto — ${kinds%, }"

    git add -- "${paths[@]}" >/dev/null 2>&1
    if out="$(git commit -q -m "$msg" -- "${paths[@]}" 2>&1)"; then
      committed=1
    else
      git reset -q -- "${paths[@]}" >/dev/null 2>&1
      note "⚠️  options-advisor: the checkpoint commit was refused — nothing was committed. Git said:"
      note "$(echo "$out" | sed 's/^/     /' | head -8)"
      note "   If that names the privacy gate, repair the flagged line (never bypass the gate). Otherwise it is a git state problem."
    fi
  fi
fi

if [ "${#system[@]}" -gt 0 ]; then
  note "📌 options-advisor: changed and not auto-committed (commit these yourself once the tests pass):"
  note "$(printf '     %s\n' "${system[@]}" | head -12)"
fi

if waiting="$(git rev-list --count "@{upstream}..HEAD" 2>/dev/null)"; then
  if [ "$waiting" -gt 0 ]; then
    # Its own commits, and the merge commit Workflow 0 step 2 makes when both
    # machines committed. A sync merge is recognised by what it IS — two
    # parents, the second already on origin — never by its subject line, which
    # an ordinary commit could carry (third review pass). Without this
    # allowance one sync merge would block the push for good.
    foreign=""
    while IFS= read -r line; do
      [ -n "$line" ] || continue
      sha="${line%% *}"; subject="${line#* }"
      case "$subject" in "chore(checkpoint): auto"*) continue ;; esac
      parents="$(git rev-list --parents -n 1 "$sha" 2>/dev/null)"
      set -- $parents
      if [ "$#" -eq 3 ] && git merge-base --is-ancestor "$3" "@{upstream}" 2>/dev/null; then
        continue
      fi
      foreign="${foreign}${subject}"$'\n'
    done < <(git log --format='%H %s' "@{upstream}..HEAD" 2>/dev/null)
    foreign="$(printf '%s' "$foreign" | head -3)"
    if [ -n "$foreign" ]; then
      note "📌 options-advisor: $waiting commit(s) waiting, including some the hook did not make — nothing pushed:"
      note "$(echo "$foreign" | cut -c1-90 | sed 's/^/     /')"
      note "   Push them yourself once the suite is green on main; the routine commits go out with them."
    elif err="$(git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=10 push -q origin main 2>&1)"; then
      if [ "$waiting" -gt 1 ] || [ "$committed" -eq 0 ]; then
        echo "✓ options-advisor: $waiting waiting commit(s) pushed."
      fi
    else
      why="offline or sign-in problem"
      case "$err" in *rejected*|*"fetch first"*|*non-fast-forward*) why="origin has newer commits — pull first (Workflow 0 step 2)" ;; esac
      note "⚠️  options-advisor: $waiting commit(s) committed locally but NOT pushed ($why). The next turn retries."
    fi
  fi
else
  note "⚠️  options-advisor: branch 'main' has no upstream — unpushed state UNKNOWN (not zero)."
fi
finish
