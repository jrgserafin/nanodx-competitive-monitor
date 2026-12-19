# Backup and restore

## What is backed up
Every Monday (and on any manual `weekly` run) the monitor zips its `data/` folder (collected items, digests, weekly reviews, trials, hiring, health, state) into `nanodx-data-<date>.zip`. The zip is kept for **90 days** as a GitHub Actions artifact named `nanodx-data-snapshot` (Actions, the run, Artifacts at the bottom). The same data is also in the repository history, so the artifact is the quick copy and git is the long one.

Not in it: secrets (they only exist as repository secrets), and anything stored in a browser (notes, watchlist, saved views). Those stay on the device by design.

Inside the zip: `data/...` plus `SNAPSHOT.json`, a list of every file with its size and SHA-256 hash.

## Restore, step by step
1. Download the artifact zip from the run page and unzip the outer wrapper GitHub adds. You should have `nanodx-data-<date>.zip`.
2. In the repository folder, check the copy and restore into a fresh folder first:
   ```
   python monitor.py restore nanodx-data-2026-12-07.zip --into restored-data
   ```
   It verifies every file before writing anything. Any damaged, missing, extra or unsafe file stops it with "Restore stopped, nothing was changed".
3. Look at `restored-data` (for example `items.json` has the items you expect).
4. To make it live, replace the real folder. The current one is moved aside, never deleted:
   ```
   python monitor.py restore nanodx-data-2026-12-07.zip --force
   ```
   The old data is kept as `data.before-restore-<time>`.
5. Commit the restored `data/` folder to main and run the monitor workflow once (Actions, Competitive monitor, Run workflow, mode `deploy`) so the site is rebuilt from it.

## Make a snapshot by hand
```
python monitor.py snapshot --out snapshots
```
The `snapshots/` folder is ignored by git.

## Checked by tests
`tests/test_snapshot.py` snapshots a data folder, restores it into an empty folder and compares every file byte for byte; it also checks that a tampered, truncated or path-escaping zip is refused and that an existing folder is only replaced with `--force`.
