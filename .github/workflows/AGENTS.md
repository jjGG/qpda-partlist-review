# AGENTS.md - GitHub workflows

## Overview

Applies to the GitHub Actions workflows in this directory.

## Files

| File | Purpose |
| --- | --- |
| `ci.yml` | Pull-request and main-branch quality gate; tests on Python 3.12 lowest and 3.14 highest |
| `security.yml` | Weekly and manual dependency audit |

## Design

- `.pre-commit-config.yaml` owns quality commands.
- `ci.yml` invokes the complete pre-commit and pre-push stages so local and remote checks cannot drift.
- `DIFF_COVER_BASE` is `main` locally and the pull request base branch in CI.
- All dependency installation uses the frozen uv lockfile; Node installs the viewer from `viewer/package-lock.json`.

## Code style

- Keep permissions minimal and declare them explicitly.
- Pin actions to explicit released versions.
- Preserve full Git history where changed-line coverage needs the base branch.

## Security

- Do not add secrets or `secrets: inherit`.
- Add a local hook before adding a new blocking CI-only command.

## Checklist

- Lint the workflow YAML (`uvx --from actionlint-py actionlint .github/workflows/*.yml`).
- Run both hook stages locally.
- Confirm the scheduled audit invokes the manual local hook.

## When stuck

Compare workflow commands with `.pre-commit-config.yaml`; the hook definition is the command source of truth.
