# AGENTS.md - documentation

## Overview

Applies to the guides in `docs/`, built by zensical from `docs/site-src/`, which `qpdac site` stages with the review report pages.

## Setup

Install the locked documentation group from the repository root: `uv sync --frozen --group docs`.

## Commands

| Task | Command |
| --- | --- |
| Strict build | `uv run --frozen qpdac site && cd docs && uv run --frozen --group docs zensical build --strict --clean` |
| Links and navigation | `uv run --frozen python scripts/check_docs_links.py` |
| Whole site into `build/site/` | `make docs` |

## Code style

- One H1 page title and relative links for internal pages.
- Every guide is listed in the `nav` of `mkdocs.yml`.
- Keep commands synchronized with `.pre-commit-config.yaml`.
- Keep each paragraph and list item on one line.

## Security

- Never include credentials, internal hosts, or sensitive datasets.

## Checklist

- Run the strict build and the links check.
- Check that every documented path and command exists.

## When stuck

Read `mkdocs.yml`, then compare the command with the `docs-strict` and `docs-links` hooks.
