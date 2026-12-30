#!/usr/bin/env bash
# Privacy gate for the two channels the write-path hooks cannot see:
# staged file content and the commit message (audit 2026-07-29, F-A1 channels 2-4).
#
# Install the git hooks (once per clone — .git/hooks is not tracked):
#   bash skills/options-advisor/scripts/privacy-scan.sh --install
#
# Manual use:
#   bash skills/options-advisor/scripts/privacy-scan.sh --staged
#   bash skills/options-advisor/scripts/privacy-scan.sh --message .git/COMMIT_EDITMSG
#
# Exits non-zero on a violation so the commit is blocked. A false positive is
# THE USER'S call, never the committing agent's: `--no-verify` skips BOTH hooks
# (including the unrewritable commit-message gate), the allowlist would
# auto-approve it, and a bypass leaves no trace she can find (audit 2026-08-07,
# F-B10; the QF-014 precedent — three consecutive FPs, correctly not bypassed,
# held on judgment alone).
set -uo pipefail

repo_root="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "privacy-scan: not a git repo"; exit 0; }
cd "$repo_root" || exit 0

PY=".venv/bin/python"
[ -x "$PY" ] || PY="python3"

# Effective scan scope is the skip-list inside scan_staged below: every staged
# tracked file EXCEPT store/, gitignored memory bodies, and AUDIT.md. (An old
# SCAN_GLOBS variable here described a narrower scope and was read by nothing —
# dead code that misdocumented the gate's coverage; audit 2026-08-07, F-B10.)

scan_staged() {
  local files
  files="$(git diff --cached --name-only --diff-filter=ACM)"
  [ -z "$files" ] && return 0
  "$PY" - "$files" <<'PYEOF'
import sys, subprocess, pathlib
sys.path.insert(0, 'skills/options-advisor/scripts')
import privacy

SKIP_PREFIX = ('store/',)
SKIP_EXACT = {'AUDIT.md'}          # the audit trail quotes findings by file:line only
bad = 0
for f in sys.argv[1].split('\n'):
    f = f.strip()
    if not f or f.startswith(SKIP_PREFIX) or f in SKIP_EXACT:
        continue
    if f.startswith('memory/') and not f.endswith('INDEX.md'):
        continue                    # gitignored bodies are where figures belong
    if not pathlib.Path(f).suffix in ('.md', '.jsonl', '.py', '.json', '.sh', '.js', ''):
        continue
    try:
        # Only judge ADDED lines, so historical content never blocks a new commit.
        diff = subprocess.run(['git', 'diff', '--cached', '-U0', '--', f],
                              capture_output=True, text=True).stdout
    except Exception:
        continue
    for line in diff.splitlines():
        if not line.startswith('+') or line.startswith('+++'):
            continue
        for v in privacy.find_violations(line[1:]):
            # The gate's own source and tests contain example patterns by
            # construction; both use synthetic values only.
            if f.endswith(('test_privacy.py', 'privacy.py')):
                continue
            print(f"  {f}: [{v['kind']}] {v['match']}  — {v['why']}")
            bad += 1
sys.exit(1 if bad else 0)
PYEOF
}

scan_message() {
  local msgfile="$1"
  [ -f "$msgfile" ] || return 0
  "$PY" - "$msgfile" <<'PYEOF'
import sys
sys.path.insert(0, 'skills/options-advisor/scripts')
import privacy
text = open(sys.argv[1]).read()
# Ignore the comment block git appends to the editor template.
text = "\n".join(l for l in text.splitlines() if not l.startswith('#'))
bad = privacy.find_violations(text)
for v in bad:
    print(f"  commit message: [{v['kind']}] {v['match']}  — {v['why']}")
sys.exit(1 if bad else 0)
PYEOF
}

case "${1:---staged}" in
  --install)
    mkdir -p .git/hooks
    cat > .git/hooks/pre-commit <<'EOF'
#!/usr/bin/env bash
exec bash skills/options-advisor/scripts/privacy-scan.sh --staged
EOF
    cat > .git/hooks/commit-msg <<'EOF'
#!/usr/bin/env bash
exec bash skills/options-advisor/scripts/privacy-scan.sh --message "$1"
EOF
    chmod +x .git/hooks/pre-commit .git/hooks/commit-msg
    echo "privacy-scan: installed .git/hooks/pre-commit and .git/hooks/commit-msg"
    echo "NOTE: .git/hooks is per-clone and NOT tracked — run --install on every machine."
    ;;
  --staged)
    if ! scan_staged; then
      echo "" >&2
      echo "BLOCKED by the privacy gate (audit F-A1)." >&2
      echo "Move the figure to a gitignored body (store/ or memory/<fact>.md) and keep" >&2
      echo "the synced text qualitative. See skills/options-advisor/reference/USAGE-TRACKING.md:28-29." >&2
      echo "False positive? STOP — show the user the flagged line and ask. Only SHE may" >&2
      echo "authorize a bypass (git commit --no-verify skips the message gate too," >&2
      echo "and a bypass leaves no trace). Agents never bypass on their own judgment." >&2
      exit 1
    fi
    ;;
  --message)
    if ! scan_message "${2:-.git/COMMIT_EDITMSG}"; then
      echo "" >&2
      echo "BLOCKED: commit message carries private financials (audit F-A1 channel 3)." >&2
      echo "Commit messages are pushed and cannot be rewritten after the fact." >&2
      exit 1
    fi
    ;;
  *) echo "usage: privacy-scan.sh [--install|--staged|--message <file>]"; exit 2 ;;
esac
