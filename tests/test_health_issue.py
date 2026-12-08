"""A2: the monitor-health issue logic, with a mocked GitHub API (no network)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402


class FakeGitHub:
    """Tiny in-memory stand-in for the three issue endpoints the app uses."""

    def __init__(self):
        self.issues, self.comments, self.calls = [], [], []

    def __call__(self, method, path, json=None):
        self.calls.append((method, path))
        if method == "GET":
            return [i for i in self.issues if i["state"] == "open" and monitor.HEALTH_LABEL in i["labels"]]
        if method == "POST" and path.endswith("/issues"):
            self.issues.append({"number": len(self.issues) + 1, "state": "open", "labels": json["labels"],
                                "title": json["title"], "body": json["body"]})
            return self.issues[-1]
        num = int(path.split("/issues/")[1].split("/")[0])
        issue = next(i for i in self.issues if i["number"] == num)
        if method == "POST":
            self.comments.append((num, json["body"]))
        else:
            issue.update({k: v for k, v in json.items() if k in ("body", "state")})
        return issue


def hs(entity, source, ok, skipped=False):
    return {"entity": entity, "source": source, "ok": ok, "skipped": skipped}


def test_streaks_track_first_failure_and_reset_on_success():
    st = {}
    monitor.update_failure_streaks(st, [hs("Abbott", "News", False), hs("Roche", "SEC", True), hs("X", "Patents", True, True)], "2026-12-01")
    monitor.update_failure_streaks(st, [hs("Abbott", "News", False)], "2026-12-02")
    assert st["fail_since"] == {"Abbott | News": "2026-12-01"}
    monitor.update_failure_streaks(st, [hs("Abbott", "News", True)], "2026-12-03")
    assert st["fail_since"] == {}


def test_problems_need_three_days_or_a_failed_run():
    st = {"fail_since": {"A | News": "2026-12-05", "B | SEC": "2026-12-07"}}
    assert monitor.health_problems(st, False, "2026-12-07") == ["A | News: failing for 3 days (since 2026-12-05)."]
    assert monitor.health_problems(st, False, "2026-12-06") == []
    assert monitor.health_problems({}, True, "2026-12-07") == ["The latest workflow run failed."]


def test_one_issue_is_opened_updated_then_closed_on_recovery():
    gh = FakeGitHub()
    assert monitor.sync_health_issue(["The latest workflow run failed."], gh, "o/r", "https://run/1") == "opened"
    assert monitor.sync_health_issue(["The latest workflow run failed.", "A | News: failing for 3 days."], gh, "o/r") == "updated"
    assert len(gh.issues) == 1 and "failing for 3 days" in gh.issues[0]["body"]
    assert gh.issues[0]["labels"] == ["monitor-health"]
    assert monitor.sync_health_issue([], gh, "o/r") == "closed"
    assert gh.issues[0]["state"] == "closed" and gh.comments and "Recovered" in gh.comments[0][1]
    assert monitor.sync_health_issue([], gh, "o/r") == "none"          # healthy and nothing open: no calls that change anything
    assert monitor.sync_health_issue(["Run failed."], gh, "o/r") == "opened"   # a later problem opens a fresh issue
    assert len(gh.issues) == 2


def test_simulated_failed_run_end_to_end(tmp_path, monkeypatch):
    gh = FakeGitHub()
    monkeypatch.setattr(monitor, "DATA", tmp_path)
    monkeypatch.setattr(monitor, "github_api", lambda token: gh)
    monkeypatch.setenv("GITHUB_TOKEN", "x"); monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("RUN_STATUS", "failure")
    monitor.health_issue()
    assert len(gh.issues) == 1 and "workflow run failed" in gh.issues[0]["body"]
    monkeypatch.setenv("RUN_STATUS", "success")
    monitor.health_issue()
    assert gh.issues[0]["state"] == "closed"


def test_no_token_means_no_calls(monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monitor.health_issue()
    assert "skipped" in capsys.readouterr().out
