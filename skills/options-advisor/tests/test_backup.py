"""Private-data backup (audit 2026-11-24, F-C8).

Doctrine under test: `store/` and `memory/` hold the only copy of her trade
history and plans, and the docs claimed Time Machine covered them while no
destination was configured. `backup.sh` must (a) produce an archive that is
actually encrypted, (b) prove it restores byte-for-byte, (c) refuse to run
half-configured instead of writing a plaintext or empty archive, and
(d) leave a stamp the Stop hook can read. All fixtures synthetic.
"""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "backup.sh"
MARKER = "SYNTHETIC-PRIVATE-MARKER-7f3a"


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "repo"
    (r / "store" / "positions").mkdir(parents=True)
    (r / "memory").mkdir()
    (r / "store" / "positions" / "a.json").write_text('{"note": "%s"}' % MARKER)
    (r / "memory" / "dated-plans.md").write_text("plan line " + MARKER + "\n")
    (r / "memory" / "INDEX.md").write_text("# index\n")
    return r


@pytest.fixture
def passfile(tmp_path):
    p = tmp_path / "pass.txt"
    p.write_text("synthetic-test-passphrase\n")
    return p


def run(root, *args, passfile=None, dest=None, extra_env=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("OA_")}
    env["OA_ROOT"] = str(root)
    env["OA_BACKUP_NO_KEYCHAIN"] = "1"      # tests never touch the real Keychain
    if passfile is not None:
        env["OA_BACKUP_PASSPHRASE_FILE"] = str(passfile)
    if dest is not None:
        env["OA_BACKUP_DIR"] = str(dest)
    env.update(extra_env or {})
    return subprocess.run(["bash", str(SCRIPT), *args], env=env,
                          capture_output=True, text=True)


def archives(dest):
    return sorted(Path(dest).glob("options-advisor-*.tar.gz.enc"))


def test_backup_writes_one_encrypted_archive(root, passfile, tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    r = run(root, passfile=passfile, dest=dest)
    assert r.returncode == 0, r.stderr
    found = archives(dest)
    assert len(found) == 1
    blob = found[0].read_bytes()
    assert len(blob) > 100
    assert MARKER.encode() not in blob          # not plaintext
    assert not blob.startswith(b"\x1f\x8b")     # not a bare gzip either


def test_verify_restores_byte_for_byte(root, passfile, tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    assert run(root, passfile=passfile, dest=dest).returncode == 0
    r = run(root, "--verify", str(archives(dest)[0]), passfile=passfile)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "restore check OK" in r.stdout


def test_verify_fails_when_live_data_differs_from_archive(root, passfile, tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    assert run(root, passfile=passfile, dest=dest).returncode == 0
    (root / "memory" / "dated-plans.md").write_text("changed after the backup\n")
    r = run(root, "--verify", str(archives(dest)[0]), passfile=passfile)
    assert r.returncode == 1
    assert "differs" in r.stdout


def test_verify_fails_on_wrong_passphrase(root, passfile, tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    assert run(root, passfile=passfile, dest=dest).returncode == 0
    wrong = tmp_path / "wrong.txt"
    wrong.write_text("not-the-passphrase\n")
    r = run(root, "--verify", str(archives(dest)[0]), passfile=wrong)
    assert r.returncode != 0
    assert "restore check OK" not in r.stdout


def test_refuses_without_destination(root, passfile):
    r = run(root, passfile=passfile)
    assert r.returncode == 2
    assert "destination" in (r.stdout + r.stderr).lower()


def test_refuses_without_passphrase_and_writes_nothing(root, tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    r = run(root, dest=dest)
    assert r.returncode == 2
    assert archives(dest) == []
    assert "security add-generic-password" in (r.stdout + r.stderr)


def test_refuses_missing_destination_directory(root, passfile, tmp_path):
    r = run(root, passfile=passfile, dest=tmp_path / "not-mounted")
    assert r.returncode == 2
    assert not (tmp_path / "not-mounted").exists()   # never creates the mount point


def test_refuses_destination_inside_the_repo(root, passfile):
    inside = root / "store" / "backups"
    inside.mkdir()
    r = run(root, passfile=passfile, dest=inside)
    assert r.returncode == 2      # a backup on the same disk tree is not a backup


def test_stamp_written_and_status_reports_age(root, passfile, tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    r = run(root, "--status")
    assert r.returncode == 0
    assert "never" in r.stdout.lower()
    assert run(root, passfile=passfile, dest=dest).returncode == 0
    stamp = root / "store" / ".last-backup"
    assert stamp.exists()
    assert MARKER not in stamp.read_text()
    r = run(root, "--status")
    assert r.returncode == 0
    assert "0 day" in r.stdout


def test_nag_is_silent_when_fresh_and_speaks_when_stale_or_never(root, passfile, tmp_path):
    """The Stop hook calls --nag: one line when a backup is owed, nothing otherwise."""
    r = run(root, "--nag", "7")
    assert r.returncode == 0 and "never" in r.stdout.lower()
    dest = tmp_path / "dest"
    dest.mkdir()
    assert run(root, passfile=passfile, dest=dest).returncode == 0
    r = run(root, "--nag", "7")
    assert r.returncode == 0 and r.stdout.strip() == ""
    stamp = root / "store" / ".last-backup"
    stamp.write_text("epoch=1000000000\nwhen=2001-09-09T01:46:40Z\n")
    r = run(root, "--nag", "7")
    assert r.returncode == 0 and "day(s) ago" in r.stdout


def test_dest_file_fallback(root, passfile, tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    (root / "store" / ".backup-dest").write_text(str(dest) + "\n")
    r = run(root, passfile=passfile)
    assert r.returncode == 0, r.stderr
    assert len(archives(dest)) == 1
