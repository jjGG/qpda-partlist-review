# qpda-partlist-review — agent rules

The closest `AGENTS.md` wins. Explicit user instructions override this file.

## Replies

- Follow the output style [Answer-first](/Users/wolski/.claude/output-styles/answer-first.md)
- One aspect per reply

## Verified commands

| Task | Command |
| --- | --- |
| Install | `uv sync --frozen --group workflow --group docs` |
| Install the hooks | `uv run --frozen pre-commit install --install-hooks` |
| Fast checks | `uv run --frozen pre-commit run --hook-stage pre-commit --all-files` |
| Full gate | `uv run --frozen pre-commit run --hook-stage pre-push --all-files` (`make check` runs both stages) |
| Single test | `uv run --frozen pytest tests/test_cli.py -q` |
| Security audit | `uv run --frozen pre-commit run dependency-audit --hook-stage manual --all-files` |
| Viewer dependencies | `make sync-web` |
| Build the viewer into the package | `make build-web` |
| Publish the site into `build/site/` | `make docs` |

## File map

| Path | Purpose |
| --- | --- |
| `src/qpda_partlist_review/` | The package and the `qpdac` CLI. `workflow.py` defines targets for Snakemake. |
| `tests/` | One `test_<module>.py` per source module, plus fixtures |
| `scripts/` | Changed-line coverage, package smoke test, docs-link check |
| `viewer/` | TypeScript viewer sources; the bundle is committed in the package |
| `docs/` | Guides built by zensical; see `docs/AGENTS.md` |
| `.github/workflows/` | CI and the weekly audit; see its `AGENTS.md` |
| `workflow.smk` | Review grid for Snakemake |

## Code conventions

- Follow the [FGCZ Python Project Reference](https://github.com/fgcz/fgcz_python_project_template); its golden samples for a typed function, the CLI boundary and tests apply here.
- Fully annotate every function and method in `src/`, `tests/` and `scripts/`, including private functions, callbacks, generators, fixtures, and special methods.
- Pyright strict mode, the reference's Ruff rules and 100% line and branch coverage are blocking. Every source module has `tests/test_<module>.py` (the `check-tests-structure` hook).
- Do not create baselines, blanket exclusions or unqualified `# type: ignore`. Per-file Ruff ignores exist only for `tests/` and `scripts/`, as in the reference; in `src/` an exception is a per-line `# noqa: CODE (reason)`.
- Ruff is the sole formatter and linter. Do not add Black, isort, Flake8, mypy, or another overlapping formatter/type checker.
- Keep `__init__.py` empty and import public objects from their defining modules.
- Use Google-style docstrings and the configured 100-character line length.
- CLIs use Cyclopts; logging uses Loguru. Library modules only emit log records; the CLI entry point configures sinks and levels.
- Add a domain-specific check as a hook in `.pre-commit-config.yaml`; CI runs the hook stages, never its own copy of a command.

## Dependency rules

### Required

- uv and the committed `uv.lock` are the only dependency workflow; hooks and CI run `--frozen`. Never add `requirements.txt`.
- Declare every imported runtime dependency directly in `[project.dependencies]`.
- Put tests, linting, typing, building, and documentation tools in dependency groups; optional user-facing capabilities belong in extras.
- After changing `pyproject.toml`, run `uv lock`, commit `uv.lock`, and run the full gate.

### Recommended

- Prefer the standard library, then an existing direct dependency, then a small, maintained, typed dependency.
- Keep source independent of test, build, documentation, and CLI-only packages.

### Forbidden

- Depend on unpinned branches or undeclared transitive dependencies.
- Add parallel manifests, formatters, type checkers, or test runners.
- Silence a dependency or typing defect instead of fixing its source.

## Nomenclature

rOpenSci's terms, with the same rules for every chapter; there are no "parts" and no criteria.

- Chapter: one standards document in `config/standards/`. The chapters `general`, `eda`, `regression`, `unsupervised` adapt rOpenSci's categories, with entries and prose that name an R construct reworded for any language, and links replaced by what they pointed to. QPDA's own chapters are `qp` (Quantitative Proteomics Downstream Analysis) and `sp` (Software Packaging and Usability). `standards/` keeps rOpenSci's verbatim pinned copy
- Section: a numbered `###` heading of a chapter with its intro, e.g. G2 Input Structures, QP3 Normalisation
- Standard: a numbered entry of a section, sub-items included (G2.3a), judged Y, N or NA; a chapter's score is Y / (Y + N + NA)
- Run: the sections of one chapter that one agent session reviews (`config/runs.tsv`); review: one tool × run × model session; adversary review: its check by the next model
- Feature: a row of what a tool offers, listed under a section; found or not found, never scored
- A tool entry's `chapters` decide which runs it gets; its `excluded_sections` only leave sections out of its scores, and agents never see them

## Planning

- Timing is the maintainer's decision. In design discussions and plans, do not raise deadlines, round schedules or time pressure, and do not tie a design to a date.

## Workflow

1. Preserve unrelated worktree changes.
2. Add or update focused tests with each behavioral change.
3. Run the smallest relevant check while iterating.
4. Run the full gate (`make check`) before handoff and report its actual result.
5. Add the `Assisted-by: AI coding agent` trailer to each commit that includes AI-assisted work.

## Deployment to 39

Host 39 is the QPDAC CI and review host. All code and configuration changes reach it through GitHub.

### Viewer and results

- Use the [release procedure](docs/running.md#publish-methodmark) and a separate destination for the read-only Caddy mount. Keep the previous directory intact for cutover rollback. Never synchronize a preview over the public root.
- Viewer-only deployments can run during reviews. Use the separate installed release CLI and the GitHub artifact from a successful CI run on the approved exact `main` commit. Verify the full commit, the SHA-256 from the run summary and the installed base. Apply the same checks on rollback. Leave the runner checkout, Docker image, private rounds and result generation untouched.
- Publish a comparison explicitly from saved evidence on the verified runner. Check the base catalog generation and preserve public release identities. An update to the runner alone publishes nothing.

### Runner

1. Run `make check` locally, commit the release and push it to GitHub.
2. Verify that GitHub CI passes for the exact commit on `main`. Run the GitHub Docker workflow for that commit if it did not trigger automatically. Wait for both image architectures to pass and for the workflow to publish the image.
3. Wait for active reviews on 39 to exit. Connect with `ssh -l wolski 39`. Preserve existing rounds and local changes. Fast-forward the mounted checkout from GitHub to the verified commit.
4. Run `./bin/qpdacdock update` on 39. Verify that the installed image revision and the checkout both match the approved GitHub commit. Preview the selected grid before launching it.

Never copy or stage local source, patches, scripts, bundles or images on 39, edit deployed code there, or build the image there. If CI, image verification or the checkout update fails, stop the rollout and fix the source through GitHub. Review evidence stays separate from deployments.

## Scoped AGENTS.md

- [Documentation](./docs/AGENTS.md)
- [GitHub workflows](./.github/workflows/AGENTS.md)
