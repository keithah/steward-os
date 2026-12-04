---
title: Steward PR scanner
layout: default
parent: Reference
nav_order: 12
---

# Steward PR scanner

Scan open pull requests across configured repositories, run the Steward review gate on each, and post review comments with findings.

## Overview

The PR scanner extends Steward from a single-repo, local-only review tool into a fleet-wide PR review system. It:

1. Lists open PRs on configured repositories via the `gh` CLI (first 30 per repository; see [Known limits](#known-limits))
2. Clones each PR into `<work-dir>/pr-N`
3. Runs the existing `steward_review.py` manifest/lane engine against the PR checkout
4. Posts a structured review comment on each PR with status, lane, evidence gaps, and command results
5. Writes a JSON summary report of all scanned PRs

## Quick start

### Installed command (`steward-scan`)

`scripts/install-steward` links `steward-scan` into `~/.local/bin`. Run it inside a checkout: it scans the open pull request for the current branch, or every open pull request with `--all`. It **posts comments** unless you pass `--dry-run`.

```sh
steward-scan --dry-run
```

### One-shot scan (explicit repos)

```sh
python3 scripts/steward_scan_prs.py \
  --repos owner/repo1 owner/repo2 \
  --dry-run
```

### Config-driven scan

```sh
# Copy and edit the example config
cp setup/pr-scan-repos.example.json setup/pr-scan-repos.json
# Edit setup/pr-scan-repos.json to list your repos

# Preview first; drop --dry-run to post public comments
python3 scripts/steward_scan_prs_config.py \
  --config setup/pr-scan-repos.json \
  --dry-run
```

Without `--dry-run`, a config with `post_comments: true` (the default) posts a public comment on
every open pull request in every listed repository.

### GitHub Action (automatic)

The included `.github/workflows/pr-scan.yml` runs on `pull_request_target` for every opened, synchronized, reopened, or ready-for-review pull request. It checks out the trusted base branch, asks the scanner for that one pull request in the current repository (`--pr-number`), and **posts a public comment** (no `--dry-run`). It does not read `setup/pr-scan-repos.json`.

### Known limits

These are current scanner behaviours, not design intent:

- Each triggering event adds a new comment; earlier Steward comments are not updated.
- Every scan mode lists open pull requests with `gh pr list` and its default limit of 30. Fleet, `--repos` and `steward-scan --all` scans silently skip pull requests beyond the first 30. With `--pr-number`, a pull request outside that list is skipped with "is not open", and nothing is posted.
- Failures the scanner catches still exit 0. A failed `gh pr list` (non-zero exit) returns no pull requests. A missing `gh` or non-JSON output stops the run with a traceback and no summary. A failed PR checkout or comment post is printed and recorded in the summary, and nothing is posted. Missing `--repos`, or a repositories file that `steward_scan_prs_config.py` cannot read or that lists no repositories, exits 1.
- A review error (`ReviewError`, for example a failed git command, or a review configuration that cannot be read: `--config` or `--config-dir` in `steward_scan_prs.py`, `--review-config` or `--review-config-dir` in `steward_scan_prs_config.py`) is posted as a public comment with status `error` on every scanned pull request when posting is on, and the run exits 0. The reason is not logged, posted, or recorded. Preview with `--dry-run` after changing any of them. A `--config` path inside the checkout is refused instead: it is printed and recorded, and nothing is posted.
- The scanner fetches `pull/N/head` when it runs, not the event's commit, and the workflow has no concurrency group. Quick successive pushes start overlapping runs that can review the same newer head and post out of order.
- A failure before the scanner runs, such as the base-branch checkout, fails the job.

## CLI reference

### `steward_scan_prs.py`

| Flag | Description |
|------|-------------|
| `--repos REPOS [REPOS ...]` | Repositories to scan (`owner/repo` format) |
| `--pr-number N` | Scan only this pull request (used by the GitHub Action) |
| `--config CONFIG` | Path to a steward review configuration file |
| `--config-dir CONFIG_DIR` | Directory containing per-repository review configs |
| `--work-dir WORK_DIR` | Working directory for PR checkouts (default: `<tmp>/steward-pr-scan`) |
| `--output OUTPUT` | Path to write the summary report (default: `~/.config/steward-os/pr-scan-summary.json`) |
| `--dry-run` | Run the review but don't post comments to GitHub |

### `steward_scan_prs_config.py`

| Flag | Description |
|------|-------------|
| `--config CONFIG` | **Required.** Path to the repositories configuration file |
| `--review-config CONFIG` | Path to a steward review configuration file |
| `--review-config-dir CONFIG_DIR` | Directory containing per-repository review configs |
| `--dry-run` | Run the review but don't post comments to GitHub |

## Repos config format

```json
{
  "repositories": [
    "owner/repository"
  ],
  "scan": {
    "post_comments": true,
    "work_dir": "/tmp/steward-pr-scan",
    "output": "~/.config/steward-os/pr-scan-summary.json"
  }
}
```

## Review comment format

Each PR receives a comment like:

````markdown
## 🤖 Steward PR Review

**Repository:** owner/repository
**Branch:** `feature-branch`
**Head SHA:** `abc12345`
**Base:** `main`
**Lane:** deep
**Status:** ready

### 🔍 Quality Commands
- ✅ **test**: passed
- ❌ **lint**: failed
  ```
  error: unused import
  ```

---
*Generated by Steward PR Scanner*
````

## Summary report

The scanner writes a JSON summary to `~/.config/steward-os/pr-scan-summary.json` (or the path you configure):

```json
{
  "total_prs": 5,
  "by_status": {"ready": 3, "blocked": 2},
  "by_repo": {
    "owner/repo": {"total": 2, "by_status": {"ready": 1, "blocked": 1}}
  },
  "prs": [...]
}
```

## Prerequisites

- `gh` CLI installed and authenticated (`gh auth login`)
- `git` installed
- Python 3.10+
- The target repositories must be accessible via the authenticated `gh` account

## Security

- The scanner uses `gh` CLI for all GitHub API access — no tokens are stored in config files
- PR checkouts go to `<work-dir>/pr-N` (default `<tmp>/steward-pr-scan`). A checkout is deleted only when the same slot is reused, so clones stay on disk after a scan
- Review comments are posted via `gh pr comment` — the scanner never modifies PR state (labels, merge, close)
- The `--dry-run` flag lets you verify behavior before posting real comments
