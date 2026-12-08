"""P4: the docs are checked against the code: every secret, command, file and setting they name must exist."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
README = (ROOT / "README.md").read_text(encoding="utf-8")
OPS = (ROOT / "docs" / "OPERATIONS.md").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github" / "workflows" / "monitor.yml").read_text(encoding="utf-8")
YAML = (ROOT / "competitors.yaml").read_text(encoding="utf-8")
CODE = (ROOT / "monitor.py").read_text(encoding="utf-8")


def secrets_in(text):
    return set(re.findall(r"`([A-Z][A-Z0-9_]{5,})`", text)) - {"README", "NOTE"}


def test_every_secret_named_in_the_docs_is_used_by_the_workflow():
    known = set(re.findall(r"secrets\.([A-Z_]+)", WORKFLOW))
    named = {s for s in secrets_in(README + OPS) if s.endswith(("_KEY", "_PASSWORD", "_USER", "_RECIPIENTS", "_TOKEN", "_ID", "_CONTACT", "_CONTEXT"))}
    assert named and not (named - known), f"docs name secrets the workflow does not use: {named - known}"


def test_every_secret_the_workflow_uses_is_documented():
    known = set(re.findall(r"secrets\.([A-Z_]+)", WORKFLOW))
    assert not (known - secrets_in(README + OPS)), known - secrets_in(README + OPS)


def test_commands_in_the_readme_exist():
    cmds = set(re.findall(r"python monitor\.py ([a-z-]+)", README))
    assert {"collect", "alerts", "digest", "weekly", "build-site", "health-issue"} <= cmds
    for c in cmds:
        assert f'"{c}"' in CODE, f"monitor.py has no command {c}"
    assert "--weekly" in README and 'add_argument("--weekly"' in CODE


def test_settings_and_files_named_exist():
    for key in ("publish_strategy", "ai_cap_run_usd", "ai_cap_month_usd"):
        assert key in YAML and key in (README + OPS)
    for rel in re.findall(r"`((?:docs|assets|data|tests)/[A-Za-z0-9_./<>-]+)`", README + OPS):
        if "<" in rel:
            continue
        assert (ROOT / rel).exists(), f"missing file named in the docs: {rel}"
    assert 'HEALTH_TITLE = "Monitor health: attention needed"' in CODE and "monitor-health" in CODE
    assert "FAIL_DAYS = 3" in CODE and "three days in a row" in OPS


def test_workflow_inputs_named_in_the_runbook_exist():
    for opt in ("digest", "collect"):
        assert opt in WORKFLOW
    assert "send_email" in WORKFLOW and "only:" in WORKFLOW
