"""Checkpoint by code (audit 2026-11-24, F-C2; plan decision 2).

Doctrine under test: the model ran commit + push + usage-log commands in 78% of
turns, in front of the answer. The routine checkpoint is a deterministic job,
so the Stop hook does it. It must (a) commit and push ONLY the routine tracked
outputs — usage log, memory index, dated research files — never a half-made
system change; (b) never stage a stray untracked file; (c) leave nothing
half-staged when the privacy gate refuses; (d) say plainly when a push did not
land and retry next time; (e) do nothing off `main`, nothing when she said
"don't sync", and always exit 0 so it can never wedge a turn.
All repos here are throwaway temp repos with a local bare remote.
"""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "checkpoint.sh"
ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
       "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
       "PATH": os.environ["PATH"]}


def git(cwd, *args, check=True):
    return subprocess.run(["git", *args], cwd=str(cwd), env=dict(ENV, HOME=str(cwd)),
                          capture_output=True, text=True, check=check)


@pytest.fixture
def repo(tmp_path):
    bare = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(bare))
    r = tmp_path / "repo"
    for d in ("usage", "memory", "research", "skills", "store"):
        (r / d).mkdir(parents=True)
    (r / ".gitignore").write_text("/store/*\n/memory/*.md\n!/memory/INDEX.md\n")
    (r / "usage" / "events.jsonl").write_text('{"n": 1}\n')
    (r / "memory" / "INDEX.md").write_text("# index\n")
    (r / "skills" / "engine.py").write_text("x = 1\n")
    git(r, "init", "-q", "-b", "main")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "init")
    git(r, "remote", "add", "origin", str(bare))
    git(r, "push", "-q", "-u", "origin", "main")
    install_gate(r)
    return r


def install_gate(repo, body="exit 0"):
    """The privacy pre-commit hook every clone must have (CLAUDE.md rule 2)."""
    hooks = repo / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    pre = hooks / "pre-commit"
    pre.write_text("#!/bin/sh\n" + body + "\n")
    pre.chmod(0o755)


def hook(repo):
    return subprocess.run(["bash", str(SCRIPT)], cwd=str(repo),
                          env=dict(ENV, HOME=str(repo), CLAUDE_PROJECT_DIR=str(repo)),
                          capture_output=True, text=True)


def ahead(repo):
    git(repo, "fetch", "-q", "origin", check=False)
    return git(repo, "rev-list", "--left-right", "--count", "origin/main...HEAD").stdout.split()


def last_files(repo):
    return set(git(repo, "show", "--name-only", "--format=", "HEAD").stdout.split())


def test_routine_outputs_are_committed_and_pushed(repo):
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    (repo / "memory" / "INDEX.md").write_text("# index\n- fact\n")
    r = hook(repo)
    assert r.returncode == 0
    assert last_files(repo) == {"usage/events.jsonl", "memory/INDEX.md"}
    assert ahead(repo) == ["0", "0"]
    assert git(repo, "status", "--porcelain").stdout.strip() == ""
    msg = git(repo, "log", "-1", "--format=%s").stdout
    assert msg.startswith("chore(checkpoint): auto")
    assert "$" not in msg
    # an ordinary success is silent: one more line under every reply would be
    # the same noise the audit set out to remove. Failures and recoveries speak.
    assert r.stdout.strip() == ""


def test_clean_tree_is_silent(repo):
    before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0 and r.stdout.strip() == ""
    assert git(repo, "rev-parse", "HEAD").stdout == before


def test_system_change_is_reported_not_committed(repo):
    (repo / "skills" / "engine.py").write_text("x = 2  # half-made change\n")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    r = hook(repo)
    assert r.returncode == 0
    assert last_files(repo) == {"usage/events.jsonl"}
    assert "skills/engine.py" in git(repo, "status", "--porcelain").stdout   # still dirty
    assert "skills/engine.py" in r.stdout and "not auto-committed" in r.stdout


def test_stray_untracked_file_is_never_staged_but_dated_research_is(repo):
    (repo / "notes.txt").write_text("stray\n")
    (repo / "research" / "scratch.md").write_text("not a dated report\n")
    (repo / "research" / "2026-11-24-sample-read.md").write_text("# report\n")
    r = hook(repo)
    assert r.returncode == 0
    assert last_files(repo) == {"research/2026-11-24-sample-read.md"}
    status = git(repo, "status", "--porcelain").stdout
    assert "?? notes.txt" in status and "?? research/scratch.md" in status


def test_nothing_happens_off_main(repo):
    git(repo, "checkout", "-q", "-b", "evolve/x")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0
    assert git(repo, "rev-parse", "HEAD").stdout == before
    assert "usage/events.jsonl" in git(repo, "status", "--porcelain").stdout


def test_dont_sync_flag_is_honoured(repo):
    (repo / "store" / ".no-sync").write_text("")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0
    assert git(repo, "rev-parse", "HEAD").stdout == before
    assert "sync is off" in r.stdout


def test_failed_push_is_said_plainly_and_retried(repo, tmp_path):
    bare = tmp_path / "origin.git"
    parked = tmp_path / "origin-away.git"
    bare.rename(parked)                                  # the remote "goes offline"
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    r = hook(repo)
    assert r.returncode == 0
    assert last_files(repo) == {"usage/events.jsonl"}    # committed locally
    assert "NOT pushed" in r.stdout
    parked.rename(bare)                                  # back online; nothing dirty now
    r = hook(repo)
    assert r.returncode == 0
    assert ahead(repo) == ["0", "0"]
    assert "pushed" in r.stdout and "NOT pushed" not in r.stdout


def test_privacy_gate_refusal_leaves_nothing_staged(repo):
    install_gate(repo, "echo 'privacy: dollar amount in usage/events.jsonl' >&2\nexit 1")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"outcome": "made $500"}\n')
    before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0
    assert git(repo, "rev-parse", "HEAD").stdout == before
    assert git(repo, "diff", "--cached", "--name-only").stdout.strip() == ""   # not left staged
    assert "privacy: dollar amount" in r.stdout          # the hook's own words, not a guess at the cause
    assert "refused" in r.stdout.lower()


def test_remote_ahead_is_reported_not_forced(repo, tmp_path):
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(tmp_path / "origin.git"), str(other))
    (other / "skills" / "engine.py").write_text("x = 3\n")
    git(other, "commit", "-q", "-am", "other machine")
    git(other, "push", "-q", "origin", "main")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    r = hook(repo)
    assert r.returncode == 0
    assert "NOT pushed" in r.stdout
    assert "--force" not in SCRIPT.read_text()


def test_a_problem_is_left_for_the_next_session_and_cleared_on_success(repo, tmp_path):
    """Stop-hook output reaches her, not the model. A push that did not land or
    a refused commit must therefore be written where the SessionStart hook can
    hand it to the model at the next session — and removed once it is fixed."""
    status = repo / "store" / ".checkpoint-status"
    bare, parked = tmp_path / "origin.git", tmp_path / "origin-away.git"
    bare.rename(parked)
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    hook(repo)
    assert status.exists() and "NOT pushed" in status.read_text()
    parked.rename(bare)
    hook(repo)
    assert not status.exists()


def test_session_start_hook_reports_a_waiting_checkpoint_problem(repo):
    (repo / "store" / ".checkpoint-status").write_text("2 commit(s) committed locally but NOT pushed\n")
    # check-remote.sh finds the repo from its own location, so run a copy inside the temp repo
    src = Path(__file__).resolve().parents[1] / "scripts" / "check-remote.sh"
    start = repo / "skills" / "options-advisor" / "scripts" / "check-remote.sh"
    start.parent.mkdir(parents=True)
    start.write_text(src.read_text())
    r = subprocess.run(["bash", str(start)], cwd=str(repo),
                       env=dict(ENV, HOME=str(repo), CLAUDE_PROJECT_DIR=str(repo)),
                       capture_output=True, text=True)
    assert r.returncode == 0
    assert "NOT pushed" in r.stdout and "checkpoint" in r.stdout.lower()


# --- fresh-context review of 2026-11-24: four blocking findings, each reproduced ---

def _diverge(repo, tmp_path):
    """Both machines appended to memory/INDEX.md; ours is committed locally."""
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(tmp_path / "origin.git"), str(other))
    (other / "memory" / "INDEX.md").write_text("# index\n- fact from the other machine\n")
    git(other, "commit", "-q", "-am", "other machine")
    git(other, "push", "-q", "origin", "main")
    (repo / "memory" / "INDEX.md").write_text("# index\n- fact from this machine\n")
    git(repo, "commit", "-q", "-am", "chore(checkpoint): auto — memory index")
    git(repo, "fetch", "-q", "origin")


def test_merge_in_progress_is_left_completely_alone(repo, tmp_path):
    _diverge(repo, tmp_path)
    m = git(repo, "merge", "origin/main", check=False)
    assert m.returncode != 0                                    # a real conflict
    unmerged_before = git(repo, "ls-files", "-u").stdout
    assert unmerged_before
    head_before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0
    assert git(repo, "ls-files", "-u").stdout == unmerged_before   # conflict entries intact
    assert (repo / ".git" / "MERGE_HEAD").exists()
    assert git(repo, "rev-parse", "HEAD").stdout == head_before
    assert "merge" in r.stdout.lower() and "in progress" in r.stdout.lower()
    assert "privacy" not in r.stdout.lower()


def test_conflict_markers_are_never_committed(repo, tmp_path):
    _diverge(repo, tmp_path)
    git(repo, "merge", "origin/main", check=False)
    git(repo, "merge", "--abort")                # marker text can survive in an edited file
    (repo / "memory" / "INDEX.md").write_text(
        "# index\n<<<<<<< HEAD\n- a\n=======\n- b\n>>>>>>> origin/main\n")
    head_before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0
    assert git(repo, "rev-parse", "HEAD").stdout == head_before
    assert "conflict marker" in r.stdout.lower()
    assert git(repo, "diff", "--cached", "--name-only").stdout.strip() == ""


def test_a_system_commit_is_never_pushed_by_the_hook(repo):
    (repo / "skills" / "engine.py").write_text("x = 2\n")
    git(repo, "commit", "-q", "-am", "feat(evolve): a merge whose suite has not run on main yet")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    r = hook(repo)
    assert r.returncode == 0
    assert last_files(repo) == {"usage/events.jsonl"}           # routine output still committed locally
    assert ahead(repo) == ["0", "2"]                            # nothing pushed
    assert "did not make" in r.stdout and "feat(evolve)" in r.stdout


def test_backlog_ledger_lines_are_routine(repo):
    (repo / "BACKLOG.md").write_text("- [ ] G-999 parked idea\n")
    git(repo, "add", "BACKLOG.md")
    git(repo, "commit", "-q", "-m", "chore(checkpoint): auto — ledger")
    git(repo, "push", "-q", "origin", "main")
    (repo / "BACKLOG.md").write_text("- [ ] G-999 parked idea\n- [ ] G-1000 another\n")
    r = hook(repo)
    assert r.returncode == 0
    assert last_files(repo) == {"BACKLOG.md"}
    assert ahead(repo) == ["0", "0"]


def test_waiting_system_files_reach_the_next_session(repo):
    (repo / "skills" / "engine.py").write_text("x = 2\n")
    hook(repo)
    status = repo / "store" / ".checkpoint-status"
    assert status.exists() and "skills/engine.py" in status.read_text()


def test_refuses_to_commit_when_the_privacy_gate_is_not_installed(repo):
    (repo / ".git" / "hooks" / "pre-commit").unlink()
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    head_before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0
    assert git(repo, "rev-parse", "HEAD").stdout == head_before
    assert "privacy-scan.sh --install" in r.stdout


def test_a_deleted_research_file_is_not_auto_committed(repo):
    f = repo / "research" / "2026-11-01-old-read.md"
    f.write_text("# old\n")
    git(repo, "add", str(f))
    git(repo, "commit", "-q", "-m", "chore(checkpoint): auto — 1 research file(s)")
    git(repo, "push", "-q", "origin", "main")
    f.unlink()
    head_before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0
    assert git(repo, "rev-parse", "HEAD").stdout == head_before
    assert "research/2026-11-01-old-read.md" in r.stdout


def test_off_main_says_so_when_work_is_waiting(repo):
    git(repo, "checkout", "-q", "-b", "evolve/x")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    r = hook(repo)
    assert r.returncode == 0
    assert "evolve/x" in r.stdout and "does not checkpoint" in r.stdout


def test_run_by_hand_from_a_subdirectory_finds_the_repo_from_its_own_location(repo):
    """The Bash tool does not set CLAUDE_PROJECT_DIR; a manual run must not
    depend on the current directory (the reviewer saw store/.no-sync missed)."""
    dst = repo / "skills" / "options-advisor" / "scripts"
    dst.mkdir(parents=True)
    (dst / "checkpoint.sh").write_text(SCRIPT.read_text())
    (repo / "store" / ".no-sync").write_text("")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    head_before = git(repo, "rev-parse", "HEAD").stdout
    r = subprocess.run(["bash", str(dst / "checkpoint.sh")], cwd=str(repo / "research"),
                       env=dict(ENV, HOME=str(repo)), capture_output=True, text=True)
    assert r.returncode == 0
    assert "sync is off" in r.stdout
    assert git(repo, "rev-parse", "HEAD").stdout == head_before


# --- second fresh-context review, 2026-11-24: one blocking finding and minors ---

def test_a_sync_merge_from_origin_does_not_block_the_hook_forever(repo, tmp_path):
    """Both machines committed; the agent merged origin/main per Workflow 0.
    The merge commit is not a hook commit, but it is not a system change either —
    the hook must still push, or every later turn stays local."""
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(tmp_path / "origin.git"), str(other))
    (other / "skills" / "engine.py").write_text("x = 3\n")
    git(other, "commit", "-q", "-am", "feat: other machine")
    git(other, "push", "-q", "origin", "main")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    hook(repo)                                              # commits locally, push rejected
    git(repo, "fetch", "-q", "origin")
    git(repo, "merge", "-q", "--no-edit", "origin/main")    # clean merge, as step 2 prescribes
    r = hook(repo)
    assert r.returncode == 0
    assert ahead(repo) == ["0", "0"], r.stdout
    assert not (repo / "store" / ".checkpoint-status").exists()


def test_a_build_merge_is_still_never_pushed(repo):
    git(repo, "checkout", "-q", "-b", "evolve/x")
    (repo / "skills" / "engine.py").write_text("x = 9\n")
    git(repo, "commit", "-q", "-am", "feat(evolve): x")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "evolve/x", "-m", "feat(evolve): x")
    r = hook(repo)
    assert r.returncode == 0
    assert ahead(repo)[1] != "0"
    assert "did not make" in r.stdout


def test_a_routine_file_staged_then_deleted_is_not_committed_as_a_deletion(repo):
    (repo / "memory" / "INDEX.md").write_text("# index\n- fact\n")
    git(repo, "add", "memory/INDEX.md")
    (repo / "memory" / "INDEX.md").unlink()
    head_before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0
    assert git(repo, "rev-parse", "HEAD").stdout == head_before
    assert git(repo, "ls-tree", "-r", "--name-only", "HEAD").stdout.count("memory/INDEX.md") == 1


def test_non_ascii_research_filename_is_committed_not_fatal(repo):
    (repo / "research" / "2026-11-24-café-read.md").write_text("# report\n")
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    r = hook(repo)
    assert r.returncode == 0
    assert ahead(repo) == ["0", "0"], r.stdout
    names = git(repo, "-c", "core.quotePath=false", "show", "--name-only", "--format=", "HEAD").stdout
    assert "café" in names and "usage/events.jsonl" in names


def test_unmerged_entries_without_a_merge_head_are_left_alone(repo):
    (repo / "memory" / "INDEX.md").write_text("# index\n- stashed line\n")
    git(repo, "stash", "push", "-q", "-m", "t")
    (repo / "memory" / "INDEX.md").write_text("# index\n- committed line\n")
    git(repo, "commit", "-q", "-am", "chore(checkpoint): auto — memory index")
    pop = git(repo, "stash", "pop", check=False)
    assert pop.returncode != 0
    (repo / "memory" / "INDEX.md").write_text("# index\n- hand-resolved text, markers removed\n")
    unmerged = git(repo, "ls-files", "-u").stdout
    assert unmerged
    head_before = git(repo, "rev-parse", "HEAD").stdout
    r = hook(repo)
    assert r.returncode == 0
    assert git(repo, "ls-files", "-u").stdout == unmerged
    assert git(repo, "rev-parse", "HEAD").stdout == head_before
    assert "unresolved" in r.stdout.lower() or "in progress" in r.stdout.lower()


def test_sync_off_clears_a_stale_problem_note(repo):
    (repo / "store" / ".checkpoint-status").write_text("old problem\n")
    (repo / "store" / ".no-sync").write_text("")
    hook(repo)
    assert not (repo / "store" / ".checkpoint-status").exists()


def test_session_start_prints_the_whole_note_and_does_not_call_it_a_failure(repo):
    lines = ["📌 options-advisor: changed and not auto-committed (commit these yourself once the tests pass):"]
    lines += [f"     skills/file{i}.py" for i in range(14)]
    lines += ["⚠️  options-advisor: 2 commit(s) committed locally but NOT pushed (offline or sign-in problem)."]
    (repo / "store" / ".checkpoint-status").write_text("\n".join(lines) + "\n")
    src = Path(__file__).resolve().parents[1] / "scripts" / "check-remote.sh"
    start = repo / "skills" / "options-advisor" / "scripts" / "check-remote.sh"
    start.parent.mkdir(parents=True)
    start.write_text(src.read_text())
    r = subprocess.run(["bash", str(start)], cwd=str(repo),
                       env=dict(ENV, HOME=str(repo), CLAUDE_PROJECT_DIR=str(repo)),
                       capture_output=True, text=True)
    assert "NOT pushed" in r.stdout                      # not truncated away
    assert "did not go through cleanly" not in r.stdout  # a waiting-files note is not a failure


# --- third pass, 2026-11-24: accepted, with the allow-rule tightened ---

def test_a_merge_like_subject_on_an_ordinary_commit_does_not_get_pushed(repo):
    """The sync-merge allowance is judged by what the commit IS (two parents,
    the second already on origin), never by its subject line."""
    (repo / "skills" / "engine.py").write_text("x = 7\n")
    git(repo, "commit", "-q", "-am", "Merge branch 'hotfix' of local work")
    r = hook(repo)
    assert r.returncode == 0
    assert ahead(repo) == ["0", "1"]
    assert "did not make" in r.stdout


def test_detached_head_is_named_as_such(repo):
    sha = git(repo, "rev-parse", "HEAD").stdout.strip()
    git(repo, "checkout", "-q", sha)
    (repo / "usage" / "events.jsonl").write_text('{"n": 1}\n{"n": 2}\n')
    r = hook(repo)
    assert r.returncode == 0
    assert "detached" in r.stdout.lower() and "'HEAD'" not in r.stdout
