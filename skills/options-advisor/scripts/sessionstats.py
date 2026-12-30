"""Session measurements from local Claude Code transcripts (audit 2026-11-24).

The audit's behaviour numbers — how often a turn ends in commit/push/log, how
long the morning run takes, how long a reply to a short ask is — decide whether
the fixes worked. They were first computed by throwaway scripts in a temp
folder, which is how the 2026-10-11 review's scripts were lost. This is the
tracked version, so the same measurement can be re-run after every change and
compared with the targets fixed in AUDIT.md.

COUNTS ONLY. Nothing here returns or stores message text, tickers or numbers
from a conversation — only tallies, medians and shares. Output goes to stdout,
or with --out to a file (put it under store/, which never syncs).

The transcript format is not a documented stable API. Every figure is a
parsing heuristic; treat a jump as a prompt to look, not as proof.

    .venv/bin/python skills/options-advisor/scripts/sessionstats.py \
        --since 2026-11-25 --out store/sessionstats/2026-12-09.json
"""
import argparse
import glob
import json
import os
import re
import statistics
import sys
from datetime import datetime

# A turn "does the ritual" when the model itself runs the checkpoint or the
# usage log. After Phase 4 the Stop hook does both, so this share should fall.
RITUAL = re.compile(r"log_event|git (add|commit|push)\b")
MORNING = re.compile(
    r"(update|refresh).{0,40}(record|robinhood).{0,80}(screener|scan)"
    r"|run the (daily |morning )?(screener|scan)", re.I)
INTERNAL_ID = re.compile(r"\b(QF|FW|B|G|CL|DR|RW|ST|E)-\d+(\.\d+)?\b|§\d")
SYNC_STATUS = re.compile(r"push|checkpoint|\b0 0\b|stored and|logged", re.I)
EXPLAIN = re.compile(
    r"^\s*explain\b.{0,4}[\"'“‘-]|what do(es)? (you|that|this|it) mean|"
    r"i (do not|don.?t) understand", re.I)
# An approval is a short go-ahead or a registry housekeeping command the advisor
# teed up: at most six words, opening with a yes-word or a housekeeping verb, and
# not a question. Longer messages that merely open with "yes" carry a decision.
_APPROVAL_OPEN = re.compile(
    r"^\s*(yes|y|ok|okay|sure|go|do it|proceed|yep|yeah|approved?|agreed|fine"
    r"|resolve|retire|ratify|remove|seed|arm|clear|hold with reason|level \d)\b", re.I)


def is_approval(text):
    text = text.strip()
    return bool(_APPROVAL_OPEN.match(text)) and len(text.split()) <= 6 and "?" not in text
_WRAPPERS = ("<command-", "<local-command", "<task-notification",
             "[Request interrupted", "Base directory for this skill",
             "This session is being continued", "<side-sessions", "<ci-monitor")
_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


def project_dir_for(repo_path, home=None):
    """Where Claude Code keeps this repo's transcripts."""
    home = home or os.path.expanduser("~")
    slug = os.path.abspath(repo_path).replace("/", "-").replace(".", "-")
    return os.path.join(home, ".claude", "projects", slug)


def _ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:
        return None


def _user_text(row):
    """The typed text of a user row, or None for tool results and wrappers."""
    if row.get("isMeta") or row.get("isSidechain"):
        return None
    c = (row.get("message") or {}).get("content")
    if isinstance(c, str):
        text = c
    elif isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return None
        text = "\n".join(b.get("text", "") for b in c
                         if isinstance(b, dict) and b.get("type") == "text")
    else:
        return None
    text = _REMINDER.sub("", text).strip()
    if "Stop hook feedback" in text[:200] or text.startswith(_WRAPPERS):
        return None
    return text


def _turns(path):
    cur = None
    try:
        fh = open(path)
    except OSError:
        return
    with fh:
        for line in fh:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("isSidechain"):
                continue
            kind, when = row.get("type"), _ts(row.get("timestamp"))
            if kind == "user":
                text = _user_text(row)
                if text is None:
                    continue
                if cur is not None:
                    yield cur
                cur = {"t0": when, "t_end": when, "words": len(text.split()),
                       "morning": bool(MORNING.search(text)) and len(text) < 220,
                       "explain": bool(EXPLAIN.search(text)),
                       "approval": is_approval(text),
                       "ritual": False, "final": "", "ctx": 0, "replied": False}
            elif kind == "assistant" and cur is not None:
                msg = row.get("message") or {}
                u = msg.get("usage") or {}
                ctx = sum(u.get(k, 0) or 0 for k in (
                    "input_tokens", "cache_read_input_tokens",
                    "cache_creation_input_tokens"))
                cur["ctx"] = max(cur["ctx"], ctx)
                cur["replied"] = True
                if when:
                    cur["t_end"] = when
                for b in msg.get("content") or []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text":
                        cur["final"] = b.get("text", "")
                    elif b.get("type") == "tool_use" and b.get("name") == "Bash":
                        if RITUAL.search(str((b.get("input") or {}).get("command", ""))):
                            cur["ritual"] = True
    if cur is not None:
        yield cur


def _median(xs):
    xs = list(xs)
    return statistics.median(xs) if xs else None


def _share(n, d):
    return (n / d) if d else None


def measure(project_dir, since=None, until=None):
    """Tallies over every session file in `project_dir`.

    since / until are inclusive YYYY-MM-DD bounds on the turn's start (UTC).
    Returns a flat dict of counts, medians and shares — never message text.
    """
    turns, sessions = [], 0
    for path in sorted(glob.glob(os.path.join(str(project_dir), "*.jsonl"))):
        kept = []
        for t in _turns(path):
            day = t["t0"].date().isoformat() if t["t0"] else None
            if since and (day is None or day < since):
                continue
            if until and (day is None or day > until):
                continue
            kept.append(t)
        if kept:
            sessions += 1
            turns += kept

    n = len(turns)
    replied = [t for t in turns if t["replied"]]
    short = [t for t in replied if t["words"] <= 12]
    dur = [(t["t_end"] - t["t0"]).total_seconds() for t in replied
           if t["t0"] and t["t_end"]]
    morning = [(t["t_end"] - t["t0"]).total_seconds() / 60 for t in replied
               if t["morning"] and t["t0"] and t["t_end"]]
    return {
        "since": since, "until": until,
        "sessions": sessions,
        "turns": n,
        "active_days": len({t["t0"].date() for t in turns if t["t0"]}),
        "ritual_turns": sum(t["ritual"] for t in turns),
        "ritual_turn_share": _share(sum(t["ritual"] for t in turns), n),
        "morning_runs": len(morning),
        "morning_run_median_min": _median(morning),
        "short_asks": len(short),
        "short_ask_reply_median_chars": _median(len(t["final"]) for t in short),
        "reply_median_chars": _median(len(t["final"]) for t in replied),
        "reply_internal_id_share": _share(
            sum(bool(INTERNAL_ID.search(t["final"])) for t in replied), len(replied)),
        "reply_sync_status_share": _share(
            sum(bool(SYNC_STATUS.search(t["final"][:400])) for t in replied), len(replied)),
        "explain_turn_share": _share(sum(t["explain"] for t in turns), n),
        "approval_turn_share": _share(sum(t["approval"] for t in turns), n),
        "context_median_tokens": _median(t["ctx"] for t in replied),
        "turn_median_seconds": _median(dur),
        "turns_over_10_min": sum(d > 600 for d in dur),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", default=".", help="repo root (default: cwd)")
    ap.add_argument("--project", help="transcript folder (default: derived from --repo)")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--out", help="write JSON here (keep it under store/)")
    a = ap.parse_args(argv)
    project = a.project or project_dir_for(a.repo)
    if not os.path.isdir(project):
        print(f"sessionstats: no transcript folder at {project}", file=sys.stderr)
        return 2
    m = measure(project, since=a.since, until=a.until)
    text = json.dumps(m, indent=1)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w") as f:
            f.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
