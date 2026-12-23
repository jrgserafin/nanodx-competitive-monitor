"""D9: snapshot and restore round trip, tamper detection, and the weekly artifact step."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "data"
    (d / "digests").mkdir(parents=True)
    (d / "weekly").mkdir()
    (d / "items.json").write_text(json.dumps([{"id": "a", "title": "Ünï"}]), encoding="utf-8")
    (d / "state.json").write_bytes(b'{"digested": []}')
    (d / "digests" / "2026-12-10.json").write_bytes(b"x" * 5000)
    (d / "weekly" / "2026-W49.html").write_bytes("<p>wk</p>\n".encode())
    return d


def tree(d):
    return {f.relative_to(d).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(d.rglob("*")) if f.is_file()}


def test_round_trip_restores_every_file_byte_for_byte(data, tmp_path):
    z = monitor.make_snapshot(tmp_path / "snaps", data, today=monitor.today_et())
    assert z.name.startswith("nanodx-data-") and z.suffix == ".zip"
    out = tmp_path / "restored"
    m = monitor.restore_snapshot(z, out)
    assert tree(out) == tree(data) and len(m["files"]) == 4


def test_the_real_data_folder_round_trips(tmp_path):
    z = monitor.make_snapshot(tmp_path / "s")
    monitor.restore_snapshot(z, tmp_path / "r")
    assert tree(tmp_path / "r") == tree(monitor.DATA)


def rebuild(src, dst, edit):
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, "w") as b:
        for n in a.namelist():
            b.writestr(*edit(n, a.read(n)))


def test_tampered_missing_extra_and_unsafe_snapshots_are_refused_without_writing(data, tmp_path):
    z = monitor.make_snapshot(tmp_path / "s", data)
    cases = {
        "tampered": lambda n, raw: (n, raw + b"!" if n == "data/items.json" else raw),
        "unsafe": lambda n, raw: ("data/../evil.txt" if n == "data/state.json" else n, raw),
        "absolute": lambda n, raw: ("/etc/x" if n == "data/state.json" else n, raw),
    }
    for name, edit in cases.items():
        bad = tmp_path / f"{name}.zip"
        rebuild(z, bad, edit)
        out = tmp_path / f"out-{name}"
        with pytest.raises(ValueError):
            monitor.restore_snapshot(bad, out)
        assert not out.exists(), name
    missing = tmp_path / "missing.zip"
    with zipfile.ZipFile(z) as a, zipfile.ZipFile(missing, "w") as b:
        for n in a.namelist():
            if n != "data/state.json":
                b.writestr(n, a.read(n))
    with pytest.raises(ValueError):
        monitor.verify_snapshot(missing)
    extra = tmp_path / "extra.zip"
    rebuild(z, extra, lambda n, raw: (n, raw))
    with zipfile.ZipFile(extra, "a") as b:
        b.writestr("data/extra.json", "{}")
    with pytest.raises(ValueError):
        monitor.verify_snapshot(extra)
    plain = tmp_path / "plain.zip"
    with zipfile.ZipFile(plain, "w") as b:
        b.writestr("data/a", "x")
    with pytest.raises(ValueError, match="not a NanoDx snapshot"):
        monitor.verify_snapshot(plain)


def test_existing_data_is_only_replaced_with_force_and_is_moved_aside(data, tmp_path):
    z = monitor.make_snapshot(tmp_path / "s", data)
    live = tmp_path / "live"
    live.mkdir()
    (live / "old.json").write_text("old", encoding="utf-8")
    with pytest.raises(SystemExit):
        monitor.restore_snapshot(z, live)
    assert (live / "old.json").exists() and not (live / "items.json").exists()      # nothing changed without --force
    monitor.restore_snapshot(z, live, force=True)
    assert tree(live) == tree(data)
    aside = [p for p in tmp_path.iterdir() if p.name.startswith("live.before-restore-")]
    assert len(aside) == 1 and (aside[0] / "old.json").read_text(encoding="utf-8") == "old"


def test_an_empty_folder_cannot_be_snapshotted(tmp_path):
    (tmp_path / "d").mkdir()
    with pytest.raises(SystemExit):
        monitor.make_snapshot(tmp_path / "s", tmp_path / "d")


def test_cli_commands_and_the_weekly_artifact_step_exist(tmp_path):
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "monitor.py"), "restore", str(tmp_path / "nope.zip")], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode != 0
    wf = (ROOT / ".github" / "workflows" / "monitor.yml").read_text(encoding="utf-8")
    assert "python monitor.py snapshot --out snapshots" in wf and "name: nanodx-data-snapshot" in wf and "retention-days: 90" in wf
    assert "steps.plan.outputs.weekly == 'true'" in wf.split("Weekly data snapshot")[1][:200]
    assert "snapshots/" in (ROOT / ".gitignore").read_text(encoding="utf-8")
    doc = (ROOT / "docs" / "RESTORE.md").read_text(encoding="utf-8")
    assert "python monitor.py restore" in doc and "--force" in doc and "90 days" in doc
