"""Stage the comparison, guides and report pages for the site under ``docs/site-src/``."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from qpda_partlist_review.assemble import (
    COMPARISON_FILE,
    comparison_pages,
    tool_configurations_markdown,
)
from qpda_partlist_review.catalog import CATALOG_PAGE, catalog_page
from qpda_partlist_review.check import SESSION_FILE
from qpda_partlist_review.fields import as_mapping
from qpda_partlist_review.partlist import PARTLIST_FILE, Partlist, load_partlist
from qpda_partlist_review.reports import ADVERSARY_FILE, REPORT_FILE, front_matter
from qpda_partlist_review.runinfo import RUN_INFO_FILE, load_run_info
from qpda_partlist_review.tools import TOOLS_DIR, tool_ids, tool_path

SITE_SOURCE = COMPARISON_FILE.parent
"""Staged site source, relative to the repository root."""

OVERVIEW_PAGE = Path("overview.md")
"""Generated overview page, relative to the staged site source."""

TOOL_CONFIGURATIONS_PAGE = Path("tool-configurations.md")
"""Generated tool configurations page, relative to the staged site source."""

ASSETS_DIR = "assets"
"""Folder of the site's style sheet, below ``docs/``."""

HIDE_NAVIGATION = "hide:\n  - navigation"
"""Front matter lines that give a page the full width: reports are not in the navigation."""

CONFIG_FILES = (PARTLIST_FILE, "config/review-grid.yaml")
"""Configuration files linked from the guides and staged as downloads."""

SITE_TAG = (
    r'span class="qpda-[a-z]+"(?: data-[a-z]+="[a-z-]+")*(?: title="[^"<>]*")?'
    r"|/span|small|/small"
)
"""The tags the comparison itself writes, see ``assemble``: a styled span or ``<small>``.

Their attributes are limited to a class, ``data-*`` values of lowercase letters and hyphens, and
a title without quotes or angle brackets, so nothing a review writes can carry a script.
"""

TAG_START = re.compile(rf"<(?=[A-Za-z/!?])(?!https?://)(?!!--)(?!(?:{SITE_TAG})>)")
"""A "<" that would open an HTML tag; reports use such text for placeholders like <run-dir>."""

BARE_BRACKETS = re.compile(r"(?<![\\!\]])\[([^\]\[]*)\](?![(\[:])")
"""Square brackets that are no link, as in "document[s]"; the site would read a reference."""

RESULTS_FIRST = (
    "Headline",
    "Verdicts",
    "Verdict checks",
    "Features",
    "Feature checks",
    "Details",
    "Defects noticed",
    "Not run",
)
"""Report sections shown first, in this order; the prompt and the method follow."""


def stage_site(root: Path) -> Path:
    """Assemble the comparison and collect the site source under ``docs/site-src/``.

    The folder is emptied first. It receives the comparison as ``index.md``, the overview,
    the tool configurations, the guide pages and their linked files, and every review and adversary
    review at its path under ``reviews/``, with its
    session file and ``run.json`` next to it. Report pages are rewritten for reading, see
    :func:`report_page`; the files under ``reviews/`` stay as the agents wrote them.

    Args:
        root: Repository root.

    Returns:
        The staged folder.

    Raises:
        QpdaError: If assembling the comparison fails or a report has no valid front matter.
    """
    comparison, overview = comparison_pages(root)
    partlist = load_partlist(root)
    tool_configurations = tool_configurations_markdown(root, partlist)
    target = root / SITE_SOURCE
    if target.exists():
        shutil.rmtree(target)
    (target / "docs").mkdir(parents=True)
    _write(root / COMPARISON_FILE, escape_tags(comparison))
    _write(target / OVERVIEW_PAGE, overview)
    _write(target / TOOL_CONFIGURATIONS_PAGE, tool_configurations)
    for page in sorted((root / "docs").glob("*.md")):
        shutil.copyfile(page, target / "docs" / page.name)
    if (root / "docs" / ASSETS_DIR).is_dir():
        shutil.copytree(root / "docs" / ASSETS_DIR, target / "docs" / ASSETS_DIR)
    shutil.copytree(root / "config/parts", target / "config/parts")
    for name in CONFIG_FILES:
        if (root / name).is_file():
            shutil.copyfile(root / name, target / name)
    (target / TOOLS_DIR).mkdir()
    for tool in tool_ids(root):
        shutil.copyfile(tool_path(root, tool), tool_path(target, tool))
    for vocabulary in partlist.vocabularies:
        path = Path(PARTLIST_FILE).parent / vocabulary.path
        (target / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / path, target / path)
    _write(target / CATALOG_PAGE, catalog_page(partlist))
    for report in sorted((root / "reviews").glob(f"*/*/*/{REPORT_FILE}")):
        run_dir = report.parent
        staged = target / run_dir.relative_to(root)
        adversaries = sorted(run_dir.glob(f"adversary/*/{ADVERSARY_FILE}"))
        links = [
            f"[{model_name(path.parent)}](adversary/{path.parent.name}/{ADVERSARY_FILE})"
            for path in adversaries
        ]
        checked = f"Checked by: {', '.join(links)}." if links else "No adversary review yet."
        _stage_run(run_dir, staged, REPORT_FILE, partlist, checked)
        for adversary in adversaries:
            folder = staged / "adversary" / adversary.parent.name
            checks = f"Checks the [review by {model_name(run_dir)}](../../{REPORT_FILE})."
            _stage_run(adversary.parent, folder, ADVERSARY_FILE, partlist, checks)
    return target


def model_name(run_dir: Path) -> str:
    """Return the model of a run without its provider: from ``run.json``, else the folder name."""
    info = load_run_info(run_dir)
    return info.model.rsplit("/", 1)[-1] if info else run_dir.name


def escape_tags(text: str) -> str:
    """Escape what the site would misread in running text, outside code.

    Every "<" that would open an HTML tag is escaped, and so are square brackets that are no
    link, as in "document[s]". Fenced code blocks and inline code spans are left alone, and so
    are links, comments and autolinks such as ``<https://example.org>``.
    """
    lines: list[str] = []
    fenced = False
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced:
            pieces = line.split("`")
            pieces[::2] = [
                BARE_BRACKETS.sub(r"\\[\1\\]", TAG_START.sub("&lt;", piece))
                for piece in pieces[::2]
            ]
            line = "`".join(pieces)
        lines.append(line)
    return "\n".join(lines)


def split_front_matter(text: str) -> tuple[str, str]:
    """Split a page into its front matter, with the closing line, and its body.

    Returns:
        ``("", text)`` when the page has no closed front matter.
    """
    lines = text.split("\n")
    if lines and lines[0].rstrip() == "---":
        for end in range(1, len(lines)):
            if lines[end].rstrip() in ("---", "..."):
                return "\n".join(lines[: end + 1]), "\n".join(lines[end + 1 :])
    return "", text


def results_first(body: str) -> str:
    """Reorder the top-level sections of a report and lower every heading by one level.

    The sections named in ``RESULTS_FIRST`` come first, in that order; the others (prompt,
    skill, method) follow in their original order. Headings move down one level because the
    page gets its own title. Lines inside fenced code blocks are left alone.
    """
    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    fenced = False
    for line in body.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        heading = not fenced and line.startswith("#")
        if heading and line.startswith("# "):
            sections.append((line[2:].strip(), ["#" + line]))
        else:
            (sections[-1][1] if sections else preamble).append("#" + line if heading else line)
    rank = {name: position for position, name in enumerate(RESULTS_FIRST)}
    sections.sort(key=lambda section: rank.get(section[0], len(rank)))
    return "\n".join([*preamble, *(line for _, lines in sections for line in lines)])


def report_page(path: Path, partlist: Partlist, note: str) -> str:
    """Return a review or adversary review as a page of the site.

    The page keeps the front matter, gets a title built from the tool and the part, a line
    naming the model, the harness, the date and the run files, and then the report with its
    results first (:func:`results_first`) and its text escaped (:func:`escape_tags`).

    Args:
        path: The report as the agent wrote it, with ``run.json`` next to it if it has one.
        partlist: The part list, for the part's title.
        note: Sentence linking the adversary reviews, or the checked report.

    Raises:
        QpdaError: If the report has no valid front matter or names an unknown part.
    """
    head, body = split_front_matter(path.read_text(encoding="utf-8"))
    meta = front_matter(path)
    qpda = as_mapping(meta.get("qpda")) or {}
    part = partlist.part(str(qpda.get("part")))
    kind = "adversary review" if qpda.get("kind") == "adversary" else "review"
    info = load_run_info(path.parent)
    model = info.model_label() if info else str(qpda.get("model"))
    harness = info.harness_label() if info else str(qpda.get("harness"))
    date = info.started[:10] if info else str(meta.get("date"))
    files = [name for name in (SESSION_FILE, RUN_INFO_FILE) if (path.parent / name).is_file()]
    downloads = ", ".join(f"[{name}]({name})" for name in files) or "none"
    lines = [
        head.replace("---", f"---\n{HIDE_NAVIGATION}", 1),
        "",
        f"# {qpda.get('tool')}: {part.title}, {kind}",
        "",
        f"By {model.rsplit('/', 1)[-1]} with {harness}, {date}. {note} Run files: {downloads}.",
        "",
        escape_tags(results_first(body)).strip("\n"),
        "",
    ]
    return "\n".join(lines)


def _stage_run(run_dir: Path, staged: Path, name: str, partlist: Partlist, note: str) -> None:
    staged.mkdir(parents=True)
    for file in (SESSION_FILE, RUN_INFO_FILE):
        if (run_dir / file).is_file():
            shutil.copyfile(run_dir / file, staged / file)
    _write(staged / name, report_page(run_dir / name, partlist, note))


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
