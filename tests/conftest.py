"""Shared fixtures: a copy of the synthetic repository and fake executables on PATH."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import sys
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.assemble import load_comparison
from qpda_partlist_review.prompts import render_prompt
from qpda_partlist_review.rounds import load_round, prepare_round
from qpda_partlist_review.sessions import first_user_message
from support import (
    ALPHA_ADVERSARY_RUN,
    ALPHA_RUN,
    BETA_RUN,
    CODEX_RUN,
    DATA,
    FAKE_HARNESS,
    FAKE_R_LIBS_USER,
    REPO_ROOT,
    make_executable,
    replace_in,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a writable copy of the synthetic repository in ``tests/data/repo``, with the real
    schema ``config/schema.sql``."""
    target = tmp_path / "repo"
    shutil.copytree(DATA / "repo", target)
    shutil.copy(REPO_ROOT / "config/schema.sql", target / "config/schema.sql")
    return target


@pytest.fixture
def verified(repo: Path) -> None:
    """Complete the historical parser examples and replay their inputs for the current round."""
    prepare_round(repo)
    manifest = load_round(repo)
    replace_in(
        repo / BETA_RUN / "report.md",
        "  features:",
        """    - standard: QP1.3
      verdict: "NA"
      reason: "No uncertainty in this section."
  features:""",
    )
    replace_in(
        repo / ALPHA_ADVERSARY_RUN / "adversary.md",
        "  feature_checks:",
        """  feature_checks:
    - label: choice among several normalisation methods
      outcome: "not checked"
      reason: "No additional check."
""".rstrip(),
    )
    for rel in (ALPHA_RUN, BETA_RUN, CODEX_RUN, ALPHA_ADVERSARY_RUN):
        folder = repo / rel
        prompt = render_prompt(
            repo,
            "adversary" if rel == ALPHA_ADVERSARY_RUN else "review",
            rel.parts[1],
            rel.parts[2],
            repo / ALPHA_RUN if rel == ALPHA_ADVERSARY_RUN else None,
        )
        session = folder / "session.jsonl"
        old = first_user_message(session)
        replace_in(session, json.dumps(old)[1:-1], json.dumps(prompt)[1:-1])
        (folder / "prompt.md").write_text(prompt, encoding="utf-8")
        if rel != CODEX_RUN:
            who = manifest.reviewers[rel.name]
            version = "2.1.309" if who.harness == "claude-code" else "1.8.0"
            record = json.loads((repo / CODEX_RUN / "run.json").read_text(encoding="utf-8"))
            record.update(harness=who.harness, harness_version=version, model=who.model)
            (folder / "run.json").write_text(json.dumps(record), encoding="utf-8")

    assert not load_comparison(repo).issues


@pytest.fixture
def fake_bin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Put fake ``claude``, ``pi``, ``codex`` and ``Rscript`` first on PATH; HOME is empty.

    The fake ``Rscript`` prints ``FAKE_R_LIBS_USER`` whatever it is asked.

    Returns:
        The fake home directory.
    """
    bin_dir = tmp_path / "bin"
    for name in ("claude", "pi", "codex"):
        make_executable(bin_dir, name, f'exec "{sys.executable}" "{FAKE_HARNESS}" {name} "$@"')
    git = shutil.which("git")
    assert git is not None
    make_executable(
        bin_dir,
        "git",
        'if [ "$1" = ls-remote ] && [ "$5" = https://example.org/alpha/alphalib ]; then\n'
        "  printf '%s\\t%s\\n' a1b2c3d4e5f60718293a4b5c6d7e8f9012345678 refs/tags/v1.2.0\n"
        "else\n"
        f'  exec {shlex.quote(git)} "$@"\n'
        "fi",
    )
    make_executable(bin_dir, "Rscript", f"printf '%s' '{FAKE_R_LIBS_USER}'")
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(home))
    for name in ("CLAUDE_CONFIG_DIR", "PI_CODING_AGENT_DIR", "QPDA_CODEX_HOME", "CODEX_HOME"):
        monkeypatch.delenv(name, raising=False)
    return home
