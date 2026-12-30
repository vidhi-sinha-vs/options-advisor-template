#!/usr/bin/env bash
# Preflight: verify every piece of functionality the advisor needs works in THIS
# environment (especially a Cowork sandbox, where hooks and the host .env don't
# carry over). Prints a checklist; exits 0 always so it's safe to run anywhere.
#
#   bash skills/options-advisor/scripts/cowork-check.sh
set -uo pipefail

ok()   { printf '  [ OK ]  %s\n' "$1"; }
warn() { printf '  [WARN]  %s\n' "$1"; }
miss() { printf '  [MISS]  %s\n' "$1"; }

root="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "Not a git repo."; exit 0; }
cd "$root" || exit 0
echo "Options-advisor preflight — $root"
echo

echo "Core (ingest / advise / learn engine):"
command -v python3 >/dev/null 2>&1 && ok "python3 present" || miss "python3 missing — engine won't run"
( cd skills/options-advisor/scripts && python3 -c "import filter,regime,scorecard,datastore,ingest,completeness,marketdata,usermemory,portfolio,usagelog" 2>/dev/null ) \
  && ok "all engine modules import" || miss "engine modules fail to import"
echo

echo "Git (read-only drift check on start; you pull/push manually):"
if git remote get-url origin >/dev/null 2>&1; then
  ok "origin remote: $(git remote get-url origin)"
  if git ls-remote origin -h >/dev/null 2>&1; then
    ok "can reach + read origin (the start-of-session drift check will work)"
  else
    miss "cannot reach origin — network or read auth missing"
  fi
  # Push auth is only needed when YOU choose to push your own commits back.
  if git push --dry-run origin HEAD >/dev/null 2>&1; then
    ok "push auth works (you can push your commits back when you choose to)"
  else
    warn "push auth NOT set up — you won't be able to push until fixed (run: gh auth login)"
  fi
  if [ -x skills/options-advisor/scripts/check-remote.sh ]; then
    ok "check-remote.sh present — session start notifies you if origin is ahead"
  else
    warn "check-remote.sh missing — no automatic out-of-date notice on session start"
  fi
else
  miss "no origin remote configured"
fi
echo

echo "Live market data (optional — advise degrades gracefully without it):"
if [ -n "${POLYGON_API_KEY:-}" ]; then
  ok "POLYGON_API_KEY in environment"
elif [ -f .env ] && grep -q '^POLYGON_API_KEY=' .env 2>/dev/null; then
  ok "POLYGON_API_KEY in .env"
else
  warn "no POLYGON_API_KEY — auto price/IV regime off; you'll be asked to supply them manually"
fi
echo
echo "Done. [MISS] = fix before use; [WARN] = reduced functionality only."
exit 0
