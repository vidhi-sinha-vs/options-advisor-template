#!/usr/bin/env bash
# Encrypted backup of store/ and memory/ (audit 2026-11-24, F-C8).
#
# These two folders are gitignored by design and hold the ONLY copy of her
# trade history, broker exports, dated plans and rules. The setup docs said
# Time Machine covered them, but nothing checked that a backup destination
# was actually configured. This script is the copy.
#
#   backup.sh                     write one encrypted archive to the destination
#   backup.sh --verify ARCHIVE    decrypt ARCHIVE to a temp dir and diff it
#                                 against the live folders (the restore test)
#   backup.sh --status            print when the last backup ran
#   backup.sh --nag DAYS          the same, but silent while the last backup is
#                                 younger than DAYS (what the Stop hook calls)
#
# Destination (first that is set): --dest DIR, $OA_BACKUP_DIR, store/.backup-dest.
# It must already exist (an unmounted disk must fail, not be created as a local
# folder) and must sit OUTSIDE the repo.
#
# Passphrase: read from the macOS Keychain item "options-advisor-backup". You
# create it once, yourself; the advisor never sees or types it:
#     security add-generic-password -a "$USER" -s options-advisor-backup -w
# ($OA_BACKUP_PASSPHRASE_FILE overrides, for tests and non-macOS machines.)
#
# Exit codes: 0 done · 1 verify found a difference or decryption failed ·
# 2 not configured (nothing was written).
set -uo pipefail

ROOT="${OA_ROOT:-${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)}}"
STAMP="$ROOT/store/.last-backup"
KEYCHAIN_ITEM="options-advisor-backup"
CIPHER=(-aes-256-cbc -pbkdf2 -iter 200000 -md sha256)

die2() { echo "backup: $*" >&2; exit 2; }

status() {
  if [ ! -f "$STAMP" ]; then
    echo "💾 backup: never run — store/ and memory/ exist on this disk only (scripts/backup.sh)"
    return 0
  fi
  local when now age
  when="$(sed -n 's/^epoch=//p' "$STAMP" | head -1)"
  now="$(date +%s)"
  case "$when" in ''|*[!0-9]*) echo "💾 backup: stamp unreadable — run scripts/backup.sh"; return 0 ;; esac
  age=$(( (now - when) / 86400 ))
  # --nag N: stay silent while the last backup is younger than N days.
  if [ -n "${1:-}" ] && [ "$age" -lt "$1" ]; then return 0; fi
  echo "💾 backup: last run $age day(s) ago${1:+ — run scripts/backup.sh}"
}

passphrase_file() {
  # Echoes the path of a file holding the passphrase; creates a private temp
  # file when it comes from the Keychain. Caller removes $PASS_TMP if set.
  PASS_TMP=""
  if [ -n "${OA_BACKUP_PASSPHRASE_FILE:-}" ]; then
    [ -s "$OA_BACKUP_PASSPHRASE_FILE" ] || die2 "passphrase file is empty or missing"
    PASS_FILE="$OA_BACKUP_PASSPHRASE_FILE"
    return 0
  fi
  if [ -z "${OA_BACKUP_NO_KEYCHAIN:-}" ] && command -v security >/dev/null 2>&1; then
    PASS_TMP="$(mktemp)"
    chmod 600 "$PASS_TMP"
    if security find-generic-password -s "$KEYCHAIN_ITEM" -w >"$PASS_TMP" 2>/dev/null && [ -s "$PASS_TMP" ]; then
      PASS_FILE="$PASS_TMP"
      return 0
    fi
    rm -f "$PASS_TMP"; PASS_TMP=""
  fi
  cat >&2 <<EOF
backup: no passphrase found — nothing was written.
Create the Keychain item once (it prompts you; nobody else sees it):
    security add-generic-password -a "\$USER" -s $KEYCHAIN_ITEM -w
EOF
  exit 2
}

cleanup() { [ -n "${PASS_TMP:-}" ] && rm -f "$PASS_TMP"; [ -n "${WORK:-}" ] && rm -rf "$WORK"; return 0; }
trap cleanup EXIT

verify() {
  local archive="$1"
  [ -f "$archive" ] || die2 "archive not found: $archive"
  passphrase_file
  WORK="$(mktemp -d)"
  if ! openssl enc -d "${CIPHER[@]}" -pass "file:$PASS_FILE" -in "$archive" 2>/dev/null \
       | tar -xzf - -C "$WORK" 2>/dev/null; then
    echo "restore check FAILED: could not decrypt or unpack $archive"
    exit 1
  fi
  local bad=0 d
  for d in store memory; do
    [ -d "$ROOT/$d" ] || continue
    if ! diff -r -q -x .last-backup -x .backup-dest -x .DS_Store "$ROOT/$d" "$WORK/$d" >/dev/null 2>&1; then
      echo "restore check: $d/ differs from the archive (changed since the backup, or a bad archive)"
      bad=1
    fi
  done
  [ "$bad" -eq 0 ] || exit 1
  echo "restore check OK: archive unpacks and matches store/ and memory/"
}

DEST=""
while [ $# -gt 0 ]; do
  case "$1" in
    --status) status; exit 0 ;;
    --nag)    case "${2:-}" in ''|*[!0-9]*) die2 "--nag needs a number of days" ;; esac
              status "$2"; exit 0 ;;
    --verify) [ $# -ge 2 ] || die2 "--verify needs an archive path"; verify "$2"; exit 0 ;;
    --dest)   [ $# -ge 2 ] || die2 "--dest needs a directory"; DEST="$2"; shift 2 ;;
    -h|--help) sed -n '2,24p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die2 "unknown argument: $1" ;;
  esac
done

[ -d "$ROOT/store" ] || [ -d "$ROOT/memory" ] || die2 "no store/ or memory/ under $ROOT"

[ -n "$DEST" ] || DEST="${OA_BACKUP_DIR:-}"
if [ -z "$DEST" ] && [ -f "$ROOT/store/.backup-dest" ]; then
  DEST="$(head -1 "$ROOT/store/.backup-dest")"
fi
[ -n "$DEST" ] || die2 "no destination set — pass --dest DIR, set OA_BACKUP_DIR, or put the path in store/.backup-dest"
[ -d "$DEST" ] || die2 "destination does not exist (disk not mounted?): $DEST"

root_real="$(cd "$ROOT" && pwd -P)"
dest_real="$(cd "$DEST" && pwd -P)"
case "$dest_real/" in
  "$root_real"/*) die2 "destination is inside the repo — a copy on the same folder tree is not a backup: $DEST" ;;
esac

passphrase_file

name="options-advisor-$(date +%Y%m%d-%H%M%S).tar.gz.enc"
out="$dest_real/$name"
tmp="$out.partial"
dirs=()
for d in store memory; do [ -d "$ROOT/$d" ] && dirs+=("$d"); done

if ! tar -czf - -C "$ROOT" --exclude '.DS_Store' "${dirs[@]}" 2>/dev/null \
     | openssl enc "${CIPHER[@]}" -salt -pass "file:$PASS_FILE" -out "$tmp" 2>/dev/null; then
  rm -f "$tmp"
  echo "backup: FAILED while writing $out" >&2
  exit 1
fi
[ -s "$tmp" ] || { rm -f "$tmp"; echo "backup: FAILED — empty archive" >&2; exit 1; }
mv "$tmp" "$out"

mkdir -p "$ROOT/store"
{
  echo "epoch=$(date +%s)"
  echo "when=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "archive=$name"
  echo "sha256=$(shasum -a 256 "$out" | cut -d' ' -f1)"
} >"$STAMP"

size="$(du -h "$out" | cut -f1 | tr -d ' ')"
echo "💾 backup written: $name ($size). Check it restores:"
echo "     bash skills/options-advisor/scripts/backup.sh --verify \"$out\""
