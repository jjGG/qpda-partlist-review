"""Tests for staging the guides and report pages."""

from __future__ import annotations

import re
import shutil
from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.partlist import load_partlist
from qpda_partlist_review.site import (
    INDEX_PAGE,
    escape_tags,
    report_page,
    results_first,
    split_front_matter,
    stage_site,
)
from support import ALPHA_ADVERSARY_RUN, ALPHA_RUN, BETA_RUN, CODEX_RUN, replace_in

pytestmark = pytest.mark.usefixtures("verified")

if TYPE_CHECKING:
    from pathlib import Path

LINK = re.compile(r"\]\(([^)#]+)(?:#[^)]*)?\)")


def test_site_has_an_index_the_guides_assets_and_reports(repo: Path) -> None:
    (repo / "docs" / "assets").mkdir(parents=True)
    (repo / "docs" / "assets" / "site.css").write_text("body {}\n", encoding="utf-8")
    for name in ("partlist.md", "criteria.md", "running.md", "AGENTS.md"):
        (repo / "docs" / name).write_text("# Page\n", encoding="utf-8")
    site = stage_site(repo)
    assert site == repo / "docs" / "site-src"
    assert not (site / "AGENTS.md").exists()
    index = (site / INDEX_PAGE).read_text(encoding="utf-8")
    assert index.startswith("---\ntitle: Guides\n---\n")
    assert "# MethodMark guides" in index
    assert '<a href="../">Open the comparison</a>' in index
    assert (site / "partlist.md").read_text(encoding="utf-8") == "# Page\n"
    assert (site / "assets" / "site.css").is_file()
    assert not (site / "config").exists()
    assert not (site / "tools").exists()
    for run in (ALPHA_RUN, BETA_RUN, CODEX_RUN):
        assert (site / run / "report.md").is_file()
        assert (site / run / "session.jsonl").is_file()
        assert (site / run / "prompt.txt").read_bytes() == (repo / run / "prompt.md").read_bytes()
        assert not (site / run / "prompt.md").exists()
    assert (site / CODEX_RUN / "run.json").is_file()
    assert (site / ALPHA_ADVERSARY_RUN / "adversary.md").is_file()


def test_site_leaves_out_archived_tool_reports(repo: Path) -> None:
    archived = repo / "tools/archived"
    archived.mkdir()
    (repo / "tools/beta.yaml").rename(archived / "beta.yaml")
    replace_in(repo / "config/set_tools.tsv", "qpda\tbeta\tmember\t\n", "")
    site = stage_site(repo)
    assert not (site / "reviews/beta").exists()
    assert (repo / BETA_RUN / "report.md").is_file()
    assert (site / ALPHA_RUN / "report.md").is_file()


def test_reports_of_excluded_sections_keep_their_pages(repo: Path) -> None:
    replace_in(repo / "tools/alpha.yaml", "papers:", "excluded_sections: [QP1]\npapers:")
    site = stage_site(repo)
    assert (site / ALPHA_RUN / "report.md").is_file()
    assert (site / ALPHA_ADVERSARY_RUN / "adversary.md").is_file()


def test_report_page_has_a_title_and_a_line_about_the_run(repo: Path) -> None:
    site = stage_site(repo)
    report = (site / ALPHA_RUN / "report.md").read_text(encoding="utf-8")
    assert report.startswith(
        '---\nhide:\n  - navigation\ntitle: "alpha — Normalisation: AI-assisted part review"\n---\n'
    )
    assert "\n# alpha: Normalisation, review\n" in report
    assert (
        "By claude-opus-4-1 with claude-code 2.1.309, 2026-12-08. Checked by: "
        "[claude-sonnet-4-5](adversary/pi-anthropic-claude-sonnet-4-5/adversary.md). "
        "Run files: [prompt.txt](prompt.txt), [session.jsonl](session.jsonl), [run.json](run.json)."
    ) in report
    codex = (site / CODEX_RUN / "report.md").read_text(encoding="utf-8")
    assert "By gpt-6.2-sol with codex 0.174.0, 2026-12-08. No adversary review yet." in codex
    assert (
        "Run files: [prompt.txt](prompt.txt), [session.jsonl](session.jsonl), [run.json](run.json)."
    ) in codex
    adversary = (site / ALPHA_ADVERSARY_RUN / "adversary.md").read_text(encoding="utf-8")
    assert "\n# alpha: Normalisation, adversary review\n" in adversary
    assert "Checks the [review by claude-opus-4-1](../../report.md)." in adversary


def test_report_page_shows_results_before_the_prompt(repo: Path) -> None:
    page = report_page(repo / ALPHA_RUN / "report.md", load_partlist(repo), "Note.")
    assert page.index("## Headline") < page.index("## Prompt")
    assert "\n# Prompt" not in page


def test_results_first_reorders_sections_and_lowers_headings() -> None:
    body = (
        "intro\n# Prompt\np\n## Sub\n# Method\n```\n# not a heading\n```\n"
        "# Verdicts\nv\n# Headline\nh"
    )
    assert results_first(body).split("\n") == [
        "intro",
        "## Headline",
        "h",
        "## Verdicts",
        "v",
        "## Prompt",
        "p",
        "### Sub",
        "## Method",
        "```",
        "# not a heading",
        "```",
    ]


def test_relative_links_of_staged_pages_resolve(repo: Path) -> None:
    (repo / "docs").mkdir()
    for name in ("criteria.md", "running.md", "tool-entry.md"):
        (repo / "docs" / name).write_text("# Page\n", encoding="utf-8")
    site = stage_site(repo)
    pages = [site / "index.md", *site.rglob("report.md"), *site.rglob("adversary.md")]
    for page in pages:
        for target in LINK.findall(page.read_text(encoding="utf-8")):
            if not target.startswith(("http://", "https://")):
                assert (page.parent / target).exists(), f"{page}: {target}"


def test_staging_replaces_an_earlier_site(repo: Path) -> None:
    stale = stage_site(repo) / "stale.md"
    stale.write_text("old", encoding="utf-8")
    shutil.rmtree(repo / BETA_RUN)
    site = stage_site(repo)
    assert not stale.exists()
    assert not (site / BETA_RUN).exists()


def test_placeholders_in_reports_stay_visible(repo: Path) -> None:
    replace_in(repo / ALPHA_RUN / "report.md", "Synthetic report", "Cloned to <run-dir>; `a<b>`")
    report = (stage_site(repo) / ALPHA_RUN / "report.md").read_text(encoding="utf-8")
    assert "Cloned to &lt;run-dir>; `a<b>`" in report


def test_escape_tags_leaves_code_comments_and_autolinks() -> None:
    text = "a <b> c `<d>` <https://example.org> 1 < 2\n```\n<e>\n```\n</f> <!-- g -->"
    assert escape_tags(text) == (
        "a &lt;b> c `<d>` <https://example.org> 1 < 2\n```\n<e>\n```\n&lt;/f> <!-- g -->"
    )


def test_bare_brackets_are_escaped_and_links_kept() -> None:
    assert escape_tags("[x[[col]]](url) and `x[[v]]`") == r"[x\[\[col\]\]](url) and `x[[v]]`"
    text = "it document[s] this [link](a.md) ![img](b.png) [ref][r] `x[1]` - [ ] todo\n[r]: c.md"
    assert escape_tags(text) == (
        "it document\\[s\\] this [link](a.md) ![img](b.png) [ref][r] `x[1]` - \\[ \\] todo"
        "\n[r]: c.md"
    )


def test_pages_without_front_matter() -> None:
    assert split_front_matter("# Title\n") == ("", "# Title\n")
    assert split_front_matter("---\ntitle: x\n") == ("", "---\ntitle: x\n")
