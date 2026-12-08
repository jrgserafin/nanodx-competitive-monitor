"""S1: the workflow parses and the Cloudflare job is skipped cleanly when its secrets are missing."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
import yaml

WF = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "monitor.yml"


def load():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def test_yaml_parses_and_has_jobs():
    wf = load()
    assert {"monitor", "deploy", "cloudflare"} <= set(wf["jobs"])
    assert wf["jobs"]["cloudflare"]["needs"] == "monitor"
    assert wf["jobs"]["deploy"]["environment"]["name"] == "github-pages"   # GitHub Pages stays live


def test_cloudflare_steps_are_gated_on_secret_check():
    steps = load()["jobs"]["cloudflare"]["steps"]
    assert steps[0]["id"] == "cf"
    assert all(s.get("if") == "steps.cf.outputs.ready == 'true'" for s in steps[1:])


@pytest.mark.skipif(not shutil.which("bash"), reason="needs bash")
@pytest.mark.parametrize("env,expected", [({}, "ready=false"), ({"CLOUDFLARE_API_TOKEN": "t"}, "ready=false"),
                                          ({"CLOUDFLARE_ACCOUNT_ID": "a"}, "ready=false"),
                                          ({"CLOUDFLARE_API_TOKEN": "t", "CLOUDFLARE_ACCOUNT_ID": "a"}, "ready=true")])
def test_secret_check_output(env, expected):
    script = load()["jobs"]["cloudflare"]["steps"][0]["run"]
    with tempfile.NamedTemporaryFile("r+", suffix=".out", delete=False) as out:
        path = out.name
    try:
        e = {k: v for k, v in os.environ.items() if not k.startswith("CLOUDFLARE_")}
        e.update(env, GITHUB_OUTPUT=path)
        subprocess.run(["bash", "-c", script], env=e, check=True, capture_output=True)
        assert Path(path).read_text(encoding="utf-8").strip() == expected
    finally:
        os.unlink(path)


def test_repository_dispatch_and_cron_backup():
    wf = load()
    on = wf.get("on", wf.get(True))        # PyYAML reads the bare key `on` as True
    assert on["repository_dispatch"]["types"] == ["digest", "alerts"]
    assert on["schedule"], "cron stays as a backup"
