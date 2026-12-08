"""R1: build-site and every file read/write work without UTF-8 mode, under a non-UTF-8 locale (the Windows default)."""
import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _build(env_extra, tmp_path):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING", "LC_ALL", "LANG")}
    env.update(env_extra)
    env["PYTHONIOENCODING"] = "cp1252"          # a console that cannot print most non-ASCII
    return subprocess.run([sys.executable, "-X", "utf8=0", "monitor.py", "build-site"], cwd=ROOT, env=env,
                          capture_output=True, text=True, encoding="cp1252", errors="replace", timeout=300)


@pytest.mark.parametrize("extra", [{"PYTHONUTF8": "0"}, {}])
def test_build_site_without_utf8_mode(extra, tmp_path):
    r = _build(extra, tmp_path)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
    page = (ROOT / "_site" / "index.html").read_text(encoding="utf-8")
    assert "<html" in page and len(page) > 50000


def test_every_text_read_and_write_names_its_encoding():
    bad = []
    for f in [ROOT / "monitor.py"] + sorted((ROOT / "tests").glob("*.py")):
        if f.name == "test_utf8_safe.py":
            continue
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            kind = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if kind not in ("read_text", "write_text", "open"):
                continue
            if kind == "open" and isinstance(fn, ast.Attribute) and not (isinstance(fn.value, ast.Name) and fn.value.id in ("io", "codecs", "os")):
                continue                      # Image.open, zf.open and similar are not text-file opens
            if kind == "open" and isinstance(fn, ast.Attribute) and fn.value.id == "os":
                continue
            mode = next((a.value for a in node.args[1:2] if isinstance(a, ast.Constant)), "")
            mode = next((k.value.value for k in node.keywords if k.arg == "mode" and isinstance(k.value, ast.Constant)), mode)
            if "b" in str(mode) or any(k.arg == "encoding" for k in node.keywords):
                continue
            if kind == "open" and not isinstance(fn, ast.Name):
                continue
            bad.append(f"{f.name}:{node.lineno} {kind}")
    assert not bad, bad
