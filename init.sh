#!/usr/bin/env bash
# One-time setup for a new clone. Run from the repo root:
#
#     bash init.sh
#
# It prepares this machine; it asks nothing about your holdings or your rules.
# Those come next, inside Claude Code, with the /setup command.
#
# What it does, in order — each step is safe to run again:
#   1. creates .venv and installs pytest (the engine itself needs no packages)
#   2. asks for your market-data key and writes it to .env (optional; hidden input)
#   3. installs the privacy check as a git pre-commit hook
#   4. loads the starter facts into memory/
#   5. runs the test suite and the environment check
#   6. tells you how to keep a private backup on GitHub (optional; it creates nothing)
set -uo pipefail

cd "$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]:-$0}")" && pwd)" || exit 1
say()  { printf '\n\033[1m%s\033[0m\n' "$1"; }
ok()   { printf '  ok    %s\n' "$1"; }
note() { printf '  note  %s\n' "$1"; }
fail=0

say "1/6  Python environment"
PYBIN="$(command -v python3 || true)"
if [ -z "$PYBIN" ]; then
  echo "  python3 was not found. Install Python 3.9 or newer, then run this again."; exit 1
fi
if [ ! -x .venv/bin/python ]; then
  "$PYBIN" -m venv .venv || { echo "  could not create .venv"; exit 1; }
fi
if .venv/bin/python -c "import pytest" 2>/dev/null; then
  ok ".venv ready (pytest present)"
else
  .venv/bin/python -m pip install --quiet --upgrade pip pytest \
    && ok ".venv ready (pytest installed)" \
    || { note "pytest could not be installed (offline?). Re-run later; the advisor still works."; fail=1; }
fi

say "2/6  Market-data key (optional)"
if [ -f .env ] && grep -q '^POLYGON_API_KEY=.' .env; then
  ok ".env already holds a key — left as it is"
else
  echo "  Live prices, IV and the daily scan use a Polygon.io (Massive) key. See"
  echo "  skills/options-advisor/reference/CLAUDE-CODE-SETUP.md for which plan it needs."
  echo "  Without one the advisor still works and asks you for prices and IV."
  if [ -t 0 ]; then
    printf "  Paste your key and press Enter (input is hidden; leave empty to skip): "
    IFS= read -rs key; echo
    if [ -n "${key:-}" ]; then
      ( umask 077; { [ -f .env ] && grep -v '^POLYGON_API_KEY=' .env; printf 'POLYGON_API_KEY=%s\n' "$key"; } > .env.tmp && mv .env.tmp .env )
      ok "key written to .env (gitignored — it never leaves this machine)"
    else
      note "skipped — add it later: copy .env.example to .env and fill it in"
    fi
    unset key
  else
    note "not an interactive terminal — copy .env.example to .env and fill it in"
  fi
fi

say "3/6  Privacy check on commits"
if git rev-parse --git-dir >/dev/null 2>&1; then
  bash skills/options-advisor/scripts/privacy-scan.sh --install >/dev/null 2>&1 \
    && ok "pre-commit and commit-message hooks installed" \
    || { note "could not install the hooks — run: bash skills/options-advisor/scripts/privacy-scan.sh --install"; fail=1; }
else
  note "this folder is not a git repository yet — run 'git init -b main' and then this script again"
fi

say "4/6  Starter facts"
.venv/bin/python starter/seed.py || fail=1

say "5/6  Checks"
if .venv/bin/python -c "import pytest" 2>/dev/null; then
  if .venv/bin/python -m pytest -q -p no:cacheprovider >/tmp/options-advisor-init-tests.$$ 2>&1; then
    ok "test suite: $(tail -1 /tmp/options-advisor-init-tests.$$)"
  else
    fail=1; echo "  the test suite did not pass:"; tail -15 /tmp/options-advisor-init-tests.$$ | sed 's/^/    /'
  fi
  rm -f /tmp/options-advisor-init-tests.$$
fi
bash skills/options-advisor/scripts/cowork-check.sh 2>/dev/null | sed 's/^/  /' || true

say "6/6  Backup on GitHub (optional)"
if git remote get-url origin >/dev/null 2>&1; then
  ok "origin is $(git remote get-url origin | sed -E 's#//[^@/]*@#//#')"
  echo "  Make sure that repository is PRIVATE: the sync hook pushes your memory index and usage log to it."
else
  cat <<'EOF'
  No remote is set, and none is needed: without one the sync hooks do nothing and
  everything stays on this machine.

  If you want an off-machine copy of the engine and your memory index, create a
  PRIVATE repository of your own and point this clone at it, for example:

      gh auth login
      gh repo create <your-name>/options-advisor --private --source=. --remote=origin --push

  Do NOT use GitHub's "Fork" button on a public template: a fork of a public
  repository is public, and the sync hook would publish your memory index to it.
  Your positions (store/), fact bodies (memory/*.md) and .env are gitignored
  either way and never leave this machine.
EOF
fi

say "Done"
if [ "$fail" -eq 0 ]; then
  echo "  Next: open this folder in Claude Code and type  /setup"
  echo "  It installs the plugin, then walks you through your accounts, holdings and rules."
else
  echo "  Finished with the notes above. Fix those, re-run 'bash init.sh', then open Claude Code and type /setup."
fi
