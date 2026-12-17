"""Tests for rendering a review's self-contained prompt."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.clones import load_clones
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.partlist import load_partlist
from qpda_partlist_review.prompts import (
    PROMPT_FILES,
    pinned_prompt,
    prompt_kind,
    render_prompt,
    split_prompt,
    write_prompts,
)
from qpda_partlist_review.tools import load_tool
from support import ALPHA_RUN, BETA_RUN, REPO_ROOT, replace_in

if TYPE_CHECKING:
    from pathlib import Path

ALPHA_TASK = """\
# Task

Review one run of one tool with the qpda-review skill, which follows.

Tool: alpha
Run: normalisation
Components, each a read-only copy at the given commit:
- alphalib: https://example.org/alpha/alphalib at v1.2.0, \
commit a1b2c3d4e5f60718293a4b5c6d7e8f9012345678, in ./src/alphalib
- alphaapp: https://example.org/alpha/alphaapp at 0123456789abcdef0123456789abcdef01234567, \
commit 0123456789abcdef0123456789abcdef01234567, in ./src/alphaapp

Write the report to ./report.md in the current directory.

"""


def test_review_prompt_holds_the_task_the_rules_and_the_run(repo: Path) -> None:
    prompt = render_prompt(repo, "review", "alpha", "normalisation")
    assert prompt.startswith(ALPHA_TASK)
    assert [line for line in prompt.splitlines() if line.startswith("#")] == [
        "# Task",
        "# Rules",
        "# Required standard IDs",
        "# Standards: QPDA standards (synthetic)",
        "## QP1 Normalisation",
        "# Report template",
    ]
    assert "# Rules\n\nFixture.\n\n# Required standard IDs\n\n" in prompt
    assert "- `QP1.0`\n- `QP1.1`\n- `QP1.2`\n- `QP1.3`\n\n# Standards:" in prompt
    assert (
        "# Standards: QPDA standards (synthetic)\n\nSynthetic chapter intro.\n\n"
        "## QP1 Normalisation\n\nMaking intensities comparable across samples.\n\n"
        "- **QP1.0** *The normalisation method has a primary reference.*\n"
    ) in prompt
    assert (
        "  - Typical Y: The raw values next to the normalised ones.\n"
        "  - Typical N: The input matrix overwritten.\n"
    ) in prompt
    assert "# Feature rows" not in prompt
    assert "References:" not in prompt
    assert "UI" not in prompt
    assert "config/standards" not in prompt
    assert "<" not in prompt.removeprefix(ALPHA_TASK)
    assert prompt.endswith("# Report template\n\nFixture report-template.\n")


def test_a_run_quotes_every_section_with_its_sub_items(repo: Path) -> None:
    replace_in(
        repo / "config/standards/general.md",
        "- [**G1.3**]{#G1_3}",
        "- [**G1.2**]{#G1_2} Parent item: ([original](../../standards/general.md#L9))\n"
        "    - [**G1.2a**]{#G1_2a} first\n- [**G1.3**]{#G1_3}",
    )
    replace_in(
        repo / "config/standards.tsv",
        "G1.3\tG1\tStatistical terminology\tconfig/standards/general.md#L8",
        "G1.2\tG1\tParent\tconfig/standards/general.md#L8\n"
        "G1.2a\tG1\tFirst\tconfig/standards/general.md#L9\n"
        "G1.3\tG1\tStatistical terminology\tconfig/standards/general.md#L10",
    )
    prompt = render_prompt(repo, "review", "alpha", "general")
    checklist = prompt.split("# Required standard IDs\n\n")[1].split("\n\n# Standards:")[0]
    assert "4 in total" in checklist
    assert checklist.split("\n\n")[1:] == ["- `G1.0`\n- `G1.2`\n- `G1.2a`\n- `G1.3`"]
    assert "](" not in checklist
    assert (
        "## G1 Documentation\n\n"
        "- **G1.0** Statistical software should list at least one primary reference.\n"
        "- **G1.2** Parent item:\n"
        "    - **G1.2a** first\n"
        "- **G1.3** All statistical terminology"
    ) in prompt
    assert "original" not in prompt
    assert "# Feature rows" not in prompt


def test_standards_keep_their_text_without_links_html_or_anchors(repo: Path) -> None:
    with (repo / "config/standards/general.md").open("a", encoding="utf-8") as chapter:
        chapter.write(
            "\nSee the [`srr`\npackage](https://example.org/srr).\n\n"
            "<details>\n<summary>\nNotes on <b>types</b>.\n</summary>\n<p>\n\n\n"
            "#### Types\n\n```r\n## a comment, [not](a link)\n```\n\n</p>\n</details><br>\n"
        )
    prompt = render_prompt(repo, "review", "alpha", "general")
    assert (
        "unambiguously defined.\n\nSee the `srr`\npackage.\n\nNotes on types.\n\n"
        "### Types\n\n```r\n## a comment, [not](a link)\n```\n\n# Report template\n"
    ) in prompt


def test_adversary_prompt_adds_the_reviewed_run(repo: Path) -> None:
    prompt = render_prompt(repo, "adversary", "alpha", "normalisation", repo / ALPHA_RUN)
    assert prompt.startswith("# Task\n\nCheck one review report with the qpda-adversary-review")
    assert "# Required standard IDs\n\n" in prompt
    assert "- `QP1.0`\n- `QP1.1`\n- `QP1.2`\n- `QP1.3`\n\n# Standards:" in prompt
    assert "# Report template\n\nFixture adversary-template.\n\n# Reviewed report\n" in prompt
    report = (repo / ALPHA_RUN / "report.md").read_text(encoding="utf-8").strip()
    assert f"# Reviewed report\n\n```markdown\n{report}\n```\n\n# Prompt check\n" in prompt
    assert (
        "# Prompt check\n\n```text\n"
        "passed: the session's first user message equals prompt.md\n```\n\n# Scope\n"
    ) in prompt
    scope = json.loads(prompt.split("# Scope\n\n```json\n")[1].split("\n```\n")[0])
    assert scope == {
        "reviewed_report": {"harness": "claude-code 2.1.309", "model": "claude-opus-4-1"},
        "standard_codes": ["QP1.0", "QP1.1", "QP1.2", "QP1.3"],
        "feature_labels": [
            "choice among several normalisation methods",
            "median centring",
            "robust z-score",
        ],
    }
    assert prompt.endswith(
        "# Session digest\n\nThe review session's 1 tool calls, one per line.\n\n```text\n"
        'Bash {"command": "git clone --depth 1 --branch v1.2.0 '
        'https://example.org/alpha/alphalib src/alphalib"}\n```\n'
    )


def test_a_reviewed_report_with_code_fences_gets_a_longer_fence(repo: Path) -> None:
    with (repo / ALPHA_RUN / "report.md").open("a", encoding="utf-8") as report:
        report.write("\n```r\nx <- 1\n```\n")
    prompt = render_prompt(repo, "adversary", "alpha", "normalisation", repo / ALPHA_RUN)
    assert "# Reviewed report\n\n````markdown\n---\n" in prompt
    assert "x <- 1\n```\n````\n\n# Prompt check" in prompt


def test_adversary_prompt_needs_a_matching_reviewed_run(repo: Path) -> None:
    with pytest.raises(QpdaError, match="adversary prompt needs the reviewed run"):
        render_prompt(repo, "adversary", "alpha", "normalisation")
    with pytest.raises(QpdaError, match="adversary prompt needs the reviewed run"):
        render_prompt(repo, "review", "alpha", "normalisation", repo / ALPHA_RUN)
    with pytest.raises(QpdaError, match="reviews beta/normalisation, not alpha/normalisation"):
        render_prompt(repo, "adversary", "alpha", "normalisation", repo / BETA_RUN)


def test_prompt_only_includes_components_configured_for_the_run(repo: Path) -> None:
    replace_in(repo / "tools/alpha.yaml", "papers:", "    sections: [QP2]\npapers:")
    assert "- alphalib:" in render_prompt(repo, "review", "alpha", "normalisation")
    assert "- alphaapp:" not in render_prompt(repo, "review", "alpha", "normalisation")
    assert "- alphaapp:" in render_prompt(repo, "review", "alpha", "ui")


def test_prompt_needs_current_clones(repo: Path) -> None:
    replace_in(repo / "tools/alpha.yaml", "version: v1.2.0", "version: v1.3.0")
    with pytest.raises(
        QpdaError, match=r"no clone of alphalib at v1\.3\.0; run `qpdac clone alpha`"
    ):
        render_prompt(repo, "review", "alpha", "normalisation")
    shutil.rmtree(repo / "clones" / "alpha")
    with pytest.raises(QpdaError, match=r"clones\.json: not found; run `qpdac clone alpha`"):
        render_prompt(repo, "review", "alpha", "normalisation")


def test_rules_without_front_matter_are_quoted_whole(repo: Path) -> None:
    (repo / "skills/qpda-review/SKILL.md").write_text("Plain rules.\n", encoding="utf-8")
    prompt = render_prompt(repo, "review", "alpha", "normalisation")
    assert "# Rules\n\nPlain rules.\n\n# Required standard IDs\n\n" in prompt


def test_unknown_run_is_rejected(repo: Path) -> None:
    with pytest.raises(QpdaError, match="unknown run 'io'"):
        render_prompt(repo, "review", "alpha", "io")


def test_missing_template_is_reported(repo: Path) -> None:
    (repo / "prompts" / "review.md").unlink()
    with pytest.raises(QpdaError, match=r"review\.md: file not found"):
        render_prompt(repo, "review", "alpha", "normalisation")
    (repo / "skills/legacy/qpda-adversary-review/references/adversary-template.md").unlink()
    with pytest.raises(QpdaError, match=r"adversary-template\.md: file not found"):
        render_prompt(repo, "adversary", "alpha", "normalisation", repo / ALPHA_RUN)


def test_write_prompts_covers_every_run_of_each_tools_chapters(repo: Path, tmp_path: Path) -> None:
    replace_in(repo / "tools/beta.yaml", "chapters: [general, qp]", "chapters: [general]")
    replace_in(
        repo / "tools/alpha.yaml", "tool: alpha\n", "tool: alpha\nexcluded_sections: [QP2]\n"
    )
    written = write_prompts(repo, tmp_path / "prompts")
    assert [path.relative_to(tmp_path / "prompts").as_posix() for path in written] == [
        "alpha/general.md",
        "alpha/normalisation.md",
        "alpha/ui.md",
        "beta/general.md",
    ]
    assert written[1].read_text(encoding="utf-8") == render_prompt(
        repo, "review", "alpha", "normalisation"
    )


def test_real_templates_have_every_placeholder() -> None:
    for name in PROMPT_FILES.values():
        template = (REPO_ROOT / "prompts" / name).read_text(encoding="utf-8")
        for placeholder in ("{tool}", "{run}", "{components}"):
            assert placeholder in template, f"{placeholder} missing in prompts/{name}"


def test_prompt_kind() -> None:
    assert prompt_kind("review") == "review"
    assert prompt_kind("adversary") == "adversary"
    with pytest.raises(QpdaError, match="unknown kind 'audit'"):
        prompt_kind("audit")


@pytest.mark.parametrize("adversary", [False, True])
def test_draft_check_is_only_in_new_chapter_prompts(repo: Path, adversary: bool) -> None:
    run = load_partlist(repo).run("normalisation")
    clones = load_clones(repo, "alpha", load_tool(repo, "alpha").components_for(run))
    folder = "qpda-adversary-review" if adversary else "qpda-review"
    skill = f"skills/{folder}/SKILL.md"
    shutil.copy(REPO_ROOT / skill, repo / skill)

    def render(commit: str | None) -> str:
        return pinned_prompt(
            repo,
            "adversary" if adversary else "review",
            "alpha",
            run,
            clones,
            repo / ALPHA_RUN if adversary else None,
            skill_commit=commit,
        )

    previous = render("dc38e08e4b36852ebc0ea80ca28eabf5129d0148")
    current = render(None)
    assert "qpdac check-draft" in current
    assert "qpdac check-draft" not in previous
    assert (
        current.split("# Required standard IDs")[1] == previous.split("# Required standard IDs")[1]
    )


def test_a_prompt_splits_into_its_task_and_the_rest_from_the_rules_on(repo: Path) -> None:
    prompt = render_prompt(repo, "review", "alpha", "normalisation")
    task, rest = split_prompt(prompt)
    assert f"{task}\n\n{rest}" == prompt
    assert task == ALPHA_TASK.rstrip("\n")
    assert rest.startswith("# Rules\n")
    with pytest.raises(QpdaError, match="no '# Rules' part after its task"):
        split_prompt(task)


def test_a_prompt_of_an_earlier_round_splits_before_its_skill_file(repo: Path) -> None:
    prompt = (repo / ALPHA_RUN / "prompt.md").read_text(encoding="utf-8")
    task, rest = split_prompt(prompt)
    assert f"{task}\n\n{rest}" == prompt
    assert rest.startswith('<file path="SKILL.md">')


def test_only_the_original_revisions_use_the_sets_archived_template(repo: Path) -> None:
    run = load_partlist(repo).run("normalisation")
    clones = load_clones(repo, "alpha", load_tool(repo, "alpha").components_for(run))
    revision = "0331113b34b8b8a4f760633756ef5d174c011451"

    def render(commit: str | None) -> str:
        return pinned_prompt(repo, "review", "alpha", run, clones, skill_commit=commit)

    current = render(None)
    assert render(revision) == current
    archive = repo / "prompts/pre-checklist"
    archive.mkdir()
    shutil.copy(repo / "prompts/review.md", archive)
    replace_in(archive / "review.md", "Review one", "Original one")
    original = render(revision)
    assert "Original one" in original
    assert "# Required standard IDs" not in original
    assert original.split("# Standards:")[1] == current.split("# Standards:")[1]
    assert render("0" * 40) == current
    combined = pinned_prompt(
        repo, "review", "alpha", run, clones, skill_commit=revision, legacy_features=True
    )
    assert "Original one" in combined
    assert "# Feature rows" in combined
    assert "# Required standard IDs" not in combined
