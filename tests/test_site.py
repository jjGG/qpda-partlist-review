"""Tests for staging the site source."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from qpda_partlist_review.catalog import CATALOG_PAGE
from qpda_partlist_review.partlist import load_partlist
from qpda_partlist_review.site import (
    OVERVIEW_PAGE,
    TOOL_CONFIGURATIONS_PAGE,
    escape_tags,
    report_page,
    results_first,
    split_front_matter,
    stage_site,
)
from support import ALPHA_ADVERSARY_RUN, ALPHA_RUN, BETA_RUN, CODEX_RUN, replace_in

LINK = re.compile(r'\]\(([^)#\s]+)(?:#[^)\s]*)?(?:\s+"[^"]*")?\)')


def test_site_has_the_comparison_docs_reports_and_downloads(repo: Path) -> None:
    (repo / "docs" / "assets").mkdir(parents=True)
    (repo / "docs" / "assets" / "site.css").write_text("body {}\n", encoding="utf-8")
    for name in ("partlist.md", "criteria.md", "running.md"):
        (repo / "docs" / name).write_text("# Page\n", encoding="utf-8")
    (repo / "config/review-grid.yaml").write_text("models: []\n", encoding="utf-8")
    site = stage_site(repo)
    assert site == repo / "docs" / "site-src"
    index = (site / "index.md").read_text(encoding="utf-8")
    assert index.startswith(
        '---\ntitle: "Quantitative Proteomics Downstream Analysis Comparison (QPDAC)"\nhide:\n  - navigation'
    )
    head, body = split_front_matter(index)
    assert "template: results-tab.html" in head
    assert body.lstrip().startswith(
        "<!-- Assembled by `qpda assemble` from the part list, tools/ and reviews/. -->\n"
        "\nOpen-source tools"
    )
    assert "\n# " not in body
    assert (site / "docs" / "partlist.md").is_file()
    assert 'id="parts-catalog-data"' in (site / CATALOG_PAGE).read_text(encoding="utf-8")
    assert (site / "docs" / "assets" / "site.css").is_file()
    assert (site / "config/review-grid.yaml").is_file()
    assert (site / "tools/alpha.yaml").read_bytes() == (repo / "tools/alpha.yaml").read_bytes()
    assert load_partlist(site) == load_partlist(repo)
    for run in (ALPHA_RUN, BETA_RUN, CODEX_RUN):
        assert (site / run / "report.md").is_file()
        assert (site / run / "session.jsonl").is_file()
    assert (site / CODEX_RUN / "run.json").is_file()
    assert (site / ALPHA_ADVERSARY_RUN / "adversary.md").is_file()


def test_overview_shows_checkmarks_and_limits_denominators_to_all_models(repo: Path) -> None:
    replace_in(repo / BETA_RUN / "report.md", 'verdict: "✓"', 'verdict: "✗"')
    site = stage_site(repo)
    overview = (site / OVERVIEW_PAGE).read_text(encoding="utf-8")
    head, body = split_front_matter(overview)
    assert 'title: "Quantitative Proteomics Downstream Analysis Comparison (QPDAC)"' in head
    assert "template: results-tab.html" in head
    assert body.lstrip().startswith(
        "*QPDAC is an agentic, part-by-part comparison of analysis tools.*"
    )
    assert "\n# " not in body
    assert "Compare open-source tools" in overview
    assert "✓ ✓ ✗ for one criterion gives 2/3" in overview
    assert (
        '<div class="qpda-tiles">\n'
        "<div><span>Tools compared</span><strong>2</strong></div>\n"
        "<div><span>Analysis parts</span><strong>2</strong></div>\n"
        "<div><span>Review criteria</span><strong>4</strong></div>\n"
        "<div><span>Part reviews</span><strong>3</strong></div>\n"
        "<div><span>Adversary checks</span><strong>1</strong></div>\n"
        "</div>"
    ) in overview
    assert '<span class="qpda-score" data-level="0">0\N{EN DASH}19%</span>' in overview
    assert '<span class="qpda-score" data-level="4">80\N{EN DASH}100%</span>' in overview
    assert overview.index('??? note "How the score is computed"') < overview.index("=== ")
    assert re.findall(r'^=== "(.+)"$', overview, re.MULTILINE) == [
        "All models",
        "claude-opus-4-1",
        "claude-sonnet-4-5",
        "gpt-6.2-sol",
    ]
    alpha = "[Alpha suite](tool-configurations.md#alpha-suite)"
    beta = "[Beta](tool-configurations.md#beta)"
    assert (
        '=== "All models"\n\n'
        "    | Tool | Overall <small>(4)</small> "
        "| [Normalisation](index.md#normalisation) <small>(3)</small> "
        "| [UI](index.md#ui) <small>(1)</small> | Cited by |\n"
        "    | --- | --- | --- | --- | --- |\n"
        f'    | {alpha} <span class="qpda-models">2 models</span> '
        f"| {_score(3, 6, 2, 50, total=True, agree=(2, 3))} "
        f"| {_score(3, 6, 2, 50, agree=(2, 3))} | — | — |\n"
        f'    | {beta} <span class="qpda-models">1 model</span> '
        f"| {_score(0, 2, 0, 0, total=True)} | {_score(0, 2, 0, 0)} | — | — |"
    ) in overview
    _, opus, sonnet, gpt = re.split(r'^=== ".+"\n\n', overview, flags=re.MULTILINE)[1:]
    assert "qpda-models" not in opus + sonnet + gpt
    assert "Cited by" not in opus + sonnet + gpt
    assert f"| {alpha} | {_score(1, 3, 1, 33, total=True)} | {_score(1, 3, 1, 33)} | — |" in opus
    assert f"| {alpha} | {_score(2, 3, 3, 67, total=True)} | {_score(2, 3, 3, 67)} | — |" in gpt
    assert sonnet.index(f"| {beta} | {_score(0, 2, 0, 0, total=True)} |") < sonnet.index(
        f"| {alpha} | — | — | — |"
    )
    comparison = (site / "index.md").read_text(encoding="utf-8")
    assert '=== "Overview"' not in comparison
    assert "| Tool | Total <small>" not in comparison


def test_overview_ranks_all_models_by_share_of_recorded_verdicts(repo: Path) -> None:
    replace_in(repo / CODEX_RUN / "report.md", 'verdict: "✓"', 'verdict: "✗"')
    overview = (stage_site(repo) / OVERVIEW_PAGE).read_text(encoding="utf-8")
    aggregate = overview.split('=== "All models"\n\n')[1].split("\n=== ")[0]
    assert aggregate.index(
        f"[Beta](tool-configurations.md#beta) {_models(1)} | {_score(1, 2, 2, 50, total=True)}"
    ) < aggregate.index(
        f"[Alpha suite](tool-configurations.md#alpha-suite) {_models(2)} | {_score(2, 6, 1, 33, total=True, agree=(1, 3))}"
    )


def test_overview_headings_use_short_part_titles_and_link_to_their_tabs(repo: Path) -> None:
    replace_in(
        repo / "config/parts/normalisation.yaml",
        "title: Normalisation\n",
        "title: Normalisation\nshort_title: Norm.\n",
    )
    overview = (stage_site(repo) / OVERVIEW_PAGE).read_text(encoding="utf-8")
    assert '| [Norm.](index.md#normalisation "Normalisation") <small>(3)</small> |' in overview
    assert "| [UI](index.md#ui) <small>(1)</small> |" in overview
    assert load_partlist(repo).part("ui").label() == "UI"


def _score(
    ticks: int,
    votes: int,
    level: int,
    percent: int,
    *,
    total: bool = False,
    agree: tuple[int, int] | None = None,
) -> str:
    kind = "qpda-score qpda-score--total" if total else "qpda-score"
    title = f"{ticks} of {votes} verdicts are ✓"
    low = ""
    if agree:
        title += f"; models agree on {agree[0]} of {agree[1]} criteria"
        low = ' data-agreement="low"' if agree[0] * 2 < agree[1] else ""
    return f'<span class="{kind}" data-level="{level}"{low} title="{title}">{percent}%</span>'


def _models(number: int) -> str:
    return f'<span class="qpda-models">{number} {"model" if number == 1 else "models"}</span>'


def test_tool_configurations_have_one_alphabetical_tab_per_active_tool(repo: Path) -> None:
    path = repo / "tools/alpha.yaml"
    replace_in(path, "title: Alpha suite", "title: zeta suite")
    replace_in(path, "papers:", "    parts: [ui]\npapers:")
    site = stage_site(repo)
    text = (site / TOOL_CONFIGURATIONS_PAGE).read_text(encoding="utf-8")
    head, body = split_front_matter(text)
    assert "title: Tool configurations" in head
    assert "template: results-tab.html" in head
    assert body.lstrip().startswith("Configured inputs for new reviews.")
    assert "\n# " not in body
    assert re.findall(r'^=== "(.+)"$', text, re.MULTILINE) == ["Beta", "zeta suite"]
    tab = text.split('=== "zeta suite"\n\n')[1]
    assert tab.startswith("    [tools/alpha.yaml](tools/alpha.yaml)")
    assert "| [alphalib](https://example.org/alpha/alphalib) | `v1.2.0` | All parts |" in tab
    assert (
        "| [alphaapp](https://example.org/alpha/alphaapp) | "
        "`0123456789abcdef0123456789abcdef01234567` | UI |" in tab
    )


def test_site_retains_archived_tool_reports(repo: Path) -> None:
    archived = repo / "tools/archived"
    archived.mkdir()
    (repo / "tools/beta.yaml").rename(archived / "beta.yaml")
    site = stage_site(repo)
    text = (site / TOOL_CONFIGURATIONS_PAGE).read_text(encoding="utf-8")
    assert '=== "Beta"' not in text
    assert (site / BETA_RUN / "report.md").is_file()


def test_report_page_has_a_title_and_a_line_about_the_run(repo: Path) -> None:
    site = stage_site(repo)
    report = (site / ALPHA_RUN / "report.md").read_text(encoding="utf-8")
    assert report.startswith("---\nhide:\n  - navigation\ntitle:")
    assert "\n# alpha: Normalisation, review\n" in report
    assert (
        "By claude-opus-4-1 with claude-code 2.1.309, 2026-12-05. Checked by: "
        "[pi-anthropic-claude-sonnet-4-5](adversary/pi-anthropic-claude-sonnet-4-5/adversary.md). "
        "Run files: [session.jsonl](session.jsonl)."
    ) in report
    codex = (site / CODEX_RUN / "report.md").read_text(encoding="utf-8")
    assert "By gpt-6.2-sol with codex 0.174.0, 2026-12-08. No adversary review yet." in codex
    assert "Run files: [session.jsonl](session.jsonl), [run.json](run.json)." in codex
    adversary = (site / ALPHA_ADVERSARY_RUN / "adversary.md").read_text(encoding="utf-8")
    assert "\n# alpha: Normalisation, adversary review\n" in adversary
    assert "Checks the [review by claude-code-claude-opus-4-1](../../report.md)." in adversary


def test_report_page_shows_results_before_the_prompt(repo: Path) -> None:
    page = report_page(repo / ALPHA_RUN / "report.md", load_partlist(repo), "Note.")
    assert page.index("## Headline") < page.index("## Prompt")
    assert "\n# Prompt" not in page


def test_results_first_reorders_sections_and_lowers_headings() -> None:
    body = "intro\n# Prompt\np\n## Sub\n# Method\n```\n# not a heading\n```\n# Verdicts\nv\n# Headline\nh"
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
    pages = [
        site / "index.md",
        site / TOOL_CONFIGURATIONS_PAGE,
        *site.rglob("report.md"),
        *site.rglob("adversary.md"),
    ]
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


def test_escape_tags_keeps_the_comparison_markup_only() -> None:
    kept = (
        '<span class="qpda-consensus" data-kind="met" data-agreement="all" '
        'title="2 models: 2 ✓">✓ <small>2/2</small></span><span class="qpda-runs">x</span>'
    )
    assert escape_tags(kept) == kept
    for unsafe in (
        '<span class="qpda-runs" onclick="x">',
        '<span class="qpda-runs" title="a" onmouseover="x">',
        '<span class="other">',
        '<span class="qpda-runs" data-x="Y()">',
        "<script>",
    ):
        assert escape_tags(unsafe) == "&lt;" + unsafe[1:]


def test_bare_brackets_are_escaped_and_links_kept() -> None:
    text = "it document[s] this [link](a.md) ![img](b.png) [ref][r] `x[1]` - [ ] todo\n[r]: c.md"
    assert escape_tags(text) == (
        "it document\\[s\\] this [link](a.md) ![img](b.png) [ref][r] `x[1]` - \\[ \\] todo\n[r]: c.md"
    )


def test_pages_without_front_matter() -> None:
    assert split_front_matter("# Title\n") == ("", "# Title\n")
    assert split_front_matter("---\ntitle: x\n") == ("", "---\ntitle: x\n")
