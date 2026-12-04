# keithah/steward-os fork notes

This fork tracks [nesquena/steward-os](https://github.com/nesquena/steward-os) and adds a local
review runtime on top of it. Upstream files are changed as little as possible; fork code lives in
its own paths so that syncing is a rebase, not a merge of conflicts.

## What the fork adds

| Path | What it is |
|---|---|
| `scripts/steward`, `scripts/steward_review.py` | Local-only, exact-SHA review gate for a committed branch. `steward` emits a manifest; the invoking agent finishes the review. |
| `skills/steward-pr-gate/` | Agent-neutral pre-PR procedure: run `steward`, check the manifest, review, report. |
| `skills/hermes-pr-review/` | The review procedure the gate hands off to. |
| `scripts/steward-scan`, `scripts/steward_scan_prs*.py`, `skills/pr-scanner/` | Fleet PR scanner. Posts comments on GitHub unless run with `--dry-run`. |
| `steward_runtime/`, `scripts/steward-*.py` | Private Level 2/3 runtime: scoreboard, add-only label sync, label watchdog. |
| `tests/` | Python tests for all of the above: `python3 -m unittest discover -s tests`. |
| `.github/workflows/pr-scan.yml` | Runs the scanner on every pull request from the trusted base branch. |
| `fork/design/` | Design notes and plans for the fork's additions. |

Upstream files the fork touches, and why:

- `.github/workflows/{ci,lint,pages}.yml`: `runs-on: ubicloud-standard-2`.
- `.gitignore`: Python bytecode.
- `skills/README.md`, `_data/skills.yml`: index the fork's skills; the skills-contract lint
  requires it. All three carry the injection guard.
- `docs/README.md`: links to the fork's reference pages.
- `docs/reference/index.md`: links the fork's reference pages from the Reference landing page
  (the sidebar comes from each page's front matter).
- `docs/reference/bug-shapes.md`: entry 20, appended so upstream numbering stays intact.
- `README.md`: one line pointing here.

## Install the pre-PR gate for every agent

```sh
git clone https://github.com/keithah/steward-os.git ~/steward-os
~/steward-os/scripts/install-steward --dry-run
~/steward-os/scripts/install-steward
```

This links `steward` and `steward-scan` into `~/.local/bin`, and `steward-pr-gate`,
`hermes-pr-review`, and `pr-scanner` into `~/.claude/skills`, `~/.codex/skills`, and
`~/.agents/skills`. Existing entries are left alone unless you pass `--force`, which backs them up
first. Set `STEWARD_SKILL_DIRS` to choose other directories (for example `~/.hermes/skills` or
`~/.opencode/skills`). Because they are links, `git pull` in the checkout updates every agent.

Then, from any repository on a clean, committed branch:

```sh
steward
```

and follow the `steward-pr-gate` skill.

## PR scanner

```sh
# Scan specific repositories without posting
python3 scripts/steward_scan_prs.py --repos owner/repo1 owner/repo2 --dry-run

# Scan one PR without posting (the GitHub Action runs this without --dry-run, so it posts)
python3 scripts/steward_scan_prs.py --repos owner/repo --pr-number 123 --dry-run

# Fleet-wide scan with config, preview only (drop --dry-run to post)
python3 scripts/steward_scan_prs_config.py --config setup/pr-scan-repos.json --dry-run
```

Without `--dry-run` the scanner posts PR comments. In a config file, `post_comments` defaults to
`true` when it is missing.

See [skills/pr-scanner/SKILL.md](skills/pr-scanner/SKILL.md) and
[docs/reference/pr-scanner.md](docs/reference/pr-scanner.md).

## Syncing with upstream

```sh
git remote add upstream https://github.com/nesquena/steward-os.git   # once per clone
git fetch upstream
git rebase upstream/main
```

Conflicts should only appear in the upstream files listed above. Run `bin/ci contracts` and the
Python tests before pushing.
