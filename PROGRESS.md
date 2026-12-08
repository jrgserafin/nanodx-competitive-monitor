# PROGRESS

## Manager summary

- 1 of 23 features passing (4%). T1 (honest feature-status flags) finished on branch `claude/work`, PR #2.
- The Overview alerts tile now says "detected (email not set up)" until email is really on, and the Help tab lists what is on and off.
- Still blocked on George (see BLOCKERS.md): email, AI and data secrets, protecting main, the company login.
- Next: T2, the noise filter overhaul.

## Resume here

- Branch `claude/work`. Next feature: **T2** (noise filter overhaul). Nothing is half-done.
- Test setup used here: a venv outside the repo (`C:/Code/pages-work/venv-nxapp`) with requirements.txt, pytest and playwright.
  On Windows set `PYTHONUTF8=1` before `python monitor.py build-site` (monitor.py reads files without an encoding; Linux CI is fine).
- Commands: `python -m py_compile monitor.py`, `python -m pytest -q`, `python monitor.py build-site`, then serve `_site`.

## Run log
_(One line per finished or attempted feature: date · id · result · commit · notes.)_

- 2026-12-07 · setup · CLAUDE.md, features.json, DESIGN.md, PROGRESS.md, DECISIONS.md and BLOCKERS.md created by the conductor.
- 2026-12-07 · T1 · passing · c8d9f92 · pytest 7 passed; Playwright at 1440x900 and 390x844 shows 'detected (email not set up)' with email off and 0 console errors; grep of data/ for secrets found none. Screenshots in tests/screenshots/ (gitignored): T1-overview-desktop.png, T1-help-desktop.png and the phone versions.
