# qpda-partlist-review — agent rules

The closest `AGENTS.md` wins. Explicit user instructions override this file.

## Replies

- Follow the output style [Answer-first](/Users/wolski/.claude/output-styles/answer-first.md)
- One aspect per reply

## Verified commands

| Task | Command |
| --- | --- |
| Synchronize | `uv sync --group dev` |
| Format | `.venv/bin/ruff format src tests && .venv/bin/ruff check --fix src tests` |
| Lint | `.venv/bin/ruff check src tests` |
| Typecheck | `.venv/bin/pyright` |
| Dependencies | `.venv/bin/deptry .` |
| Tests | `.venv/bin/pytest --cov --cov-branch` |
| Build | `uv build && .venv/bin/twine check dist/*` |
| Viewer dependencies | `make sync-web` |
| Viewer type check and tests | `make test-web` |
| Build the viewer into the package | `make build-web` |
| Publish the site into `build/site/` | `make docs` |
| Full gate | `make check` |

## Code conventions

- Fully annotate every function and method in `src/` and `tests/`, including
  private functions, callbacks, generators, fixtures, and special methods.
- Standard Pyright strict and Ruff are mandatory. Do not create baselines,
  blanket exclusions, file-wide ignores, or unqualified `# type: ignore`.
- Ruff is the sole formatter and linter. Do not add Black, isort, Flake8, mypy,
  or another overlapping formatter/type checker.
- Keep `__init__.py` empty and import public objects from their defining modules.
- Use Google-style docstrings for public APIs and the configured 100-character
  line length.

## Dependency rules

### Required

- Declare every imported runtime dependency directly in `[project.dependencies]`.
- Put tests, linting, typing, building, and documentation tools in dependency
  groups; optional user-facing capabilities belong in extras.
- Update `pyproject.toml` and run `make check`; the repository commits no `uv.lock`.

### Recommended

- Prefer the standard library, then an existing direct dependency, then a small,
  maintained, typed dependency.
- Keep source independent of test, build, documentation, and CLI-only packages.

### Forbidden

- Depend on unpinned branches or undeclared transitive dependencies.
- Add parallel manifests, lockfiles, formatters, type checkers, or test runners.
- Silence a dependency or typing defect instead of fixing its source.

## Nomenclature

rOpenSci's terms, with the same rules for every chapter; there are no "parts" and no criteria.

- Chapter: one standards document in `config/standards/`: `general`, `eda`, `regression`, `unsupervised` (our versions of rOpenSci's categories, with entries and prose that name an R construct reworded for any language, and links replaced by what they pointed to) and `qp` (QPDA's own). `standards/` keeps rOpenSci's verbatim pinned copy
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
4. Run `make check` before handoff and report its actual result.
5. Add the `Assisted-by: AI coding agent` trailer to each commit that includes AI-assisted work.
