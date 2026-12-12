"""D11: the secret patterns, shared by the test and usable by hand: python tests/secretscan.py"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {
    "GitHub token": re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}"),
    "Anthropic or OpenAI key": re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{32,}"),
    "AWS access key id": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "Slack webhook": re.compile(r"hooks\.slack\.com/services/T[A-Z0-9]{8,}/B[A-Z0-9]{8,}/[A-Za-z0-9]{20,}"),
    "Cloudflare token": re.compile(r"\bcfut_[A-Za-z0-9]{30,}"),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY"),
    "credential assigned a long literal": re.compile(
        r"(?i)\b(?:api[_-]?key|secret|passwd|password|app[_-]?password|auth[_-]?token|access[_-]?token|ics[_-]?token)\b[\"']?\s*[:=]\s*[\"'][A-Za-z0-9_\-+/=]{20,}[\"']"),
    "Gmail app password": re.compile(r"(?i)app[ _-]?password\W{0,6}[a-z]{4}(?: ?[a-z]{4}){3}\b"),
}
TEXT = {".py", ".md", ".yml", ".yaml", ".json", ".html", ".js", ".css", ".txt", ".toml", ".cfg", ".ini", ".xml", ".svg", ".ics", ".env", ""}
# (relative path, exact matched text) pairs that are known fakes used by tests
ALLOW = {("tests/test_calendar.py", 'TOKEN = "Zk3Qn-9vT_pL2xWm8RcYb4HdUe7AfGs1"'),
         ("tests/test_status.py", 'APP_PASSWORD": "abcd efgh ijkl mnop')}


def tracked():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True).stdout.decode("utf-8", "replace")
    return [ROOT / p for p in out.split("\0") if p]


def scan(files, base):
    hits = []
    for f in files:
        if f.suffix.lower() not in TEXT or not f.is_file() or f.stat().st_size > 3_000_000:
            continue
        text = f.read_text(encoding="utf-8", errors="ignore")
        rel = f.relative_to(base).as_posix()
        if rel == "tests/secretscan.py":          # holds the allow-list text itself
            continue
        for name, rx in PATTERNS.items():
            for m in rx.finditer(text):
                if (rel, m.group(0)) not in ALLOW:
                    hits.append(f"{rel}: {name}: {m.group(0)[:12]}...")
    return hits


if __name__ == "__main__":
    h = scan(tracked(), ROOT) + scan([p for p in (ROOT / "_site").rglob("*") if p.is_file()], ROOT)
    print("\n".join(h) or "no secrets found")
    sys.exit(1 if h else 0)
