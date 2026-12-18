"""Stage the guides and report pages for the Zensical site under ``docs/site-src/``.

The published site serves this build under ``docs/``; the comparison itself is the viewer,
which reads ``qpdac export``.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

from qpda_partlist_review.assemble import load_comparison
from qpda_partlist_review.check import PROMPT_FILE, SESSION_FILE, SHARED_FILE
from qpda_partlist_review.feature_checks import ScanResult, completed_scans
from qpda_partlist_review.fields import as_mapping
from qpda_partlist_review.reports import ADVERSARY_FILE, REPORT_FILE, front_matter
from qpda_partlist_review.runinfo import RUN_INFO_FILE, load_run_info

if TYPE_CHECKING:
    from qpda_partlist_review.feature_checks import Findings
    from qpda_partlist_review.partlist import Partlist

SITE_SOURCE = Path("docs/site-src")
"""Staged site source, relative to the repository root."""

INDEX_PAGE = Path("index.md")
"""Start page of the guides, relative to the staged site source."""

INDEX = """\
---
title: Guides
---

# MethodMark guides

MethodMark reviews scientific software against published standards. Every review report is a page
of this site, linked from the comparison.

<a href="../">Open the comparison</a>
"""
"""Start page of the guides; the link leads back to the viewer one folder up."""

AGENT_FILES = frozenset({"AGENTS.md", "CLAUDE.md", "GEMINI.md"})
"""Instructions for coding agents in ``docs/``; they are not guides and stay off the site."""

ASSETS_DIR = "assets"
"""Folder of the site's style sheet and logos, below ``docs/``."""

HIDE_NAVIGATION = "hide:\n  - navigation"
"""Front matter lines that give a page the full width: reports are not in the navigation."""

PROMPT_TEXT = "prompt.txt"
"""A run's ``prompt.md`` as staged next to its page: the site would render a ``.md`` file."""

TAG_START = re.compile(r"<(?=[A-Za-z/!?])(?!https?://)(?!!--)")
"""A "<" that would open an HTML tag; reports use such text for placeholders like <run-dir>."""

BARE_BRACKETS = re.compile(r"(?<![\\!\]])\[([^\]\[]*)\](?![(\[:])")
"""Square brackets that are no link, as in "document[s]"; the site would read a reference."""

R_INDEX = re.compile(r"\[\[([^\[\]]+)\]\](?!\()")
"""An R double-bracket index, also found inside the text of Markdown links."""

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
    """Collect the guides and report pages under ``docs/site-src/``.

    The folder is emptied first. It receives a start page, the guides from ``docs/`` at its
    root (not the coding agents' instruction files), their style sheet and logos, and every
    review and adversary review of an active tool at its path under ``reviews/``, with its
    session file and ``run.json`` next to it.
    Reviews of tools archived under ``tools/archived/`` stay in the repository but are left
    off the site. Report pages are rewritten for reading, see :func:`report_page`; the files
    under ``reviews/`` stay as the agents wrote them.

    Args:
        root: Repository root.

    Returns:
        The staged folder.

    Raises:
        QpdaError: If the chapters are invalid or a report has no valid front matter.
    """
    comparison = load_comparison(root)
    partlist = comparison.partlist
    target = root / SITE_SOURCE
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    _write(target / INDEX_PAGE, INDEX)
    for page in sorted((root / "docs").glob("*.md")):
        if page.name not in AGENT_FILES:
            shutil.copyfile(page, target / page.name)
    if (root / "docs" / ASSETS_DIR).is_dir():
        shutil.copytree(root / "docs" / ASSETS_DIR, target / ASSETS_DIR)
    for run in (*comparison.runs, *comparison.supplementary):
        run_dir = (root / run.path).parent
        staged = target / run.path.parent
        adversaries = [root / check.path for check in run.adversaries]
        links = [
            f"[{model_name(path.parent)}](adversary/{path.parent.name}/{ADVERSARY_FILE})"
            for path in adversaries
        ]
        checked = f"Checked by: {', '.join(links)}." if links else "No adversary review yet."
        if run in comparison.supplementary:
            checked = "Supplementary report, excluded from scores. " + checked
        if not (run_dir / SESSION_FILE).is_file():
            checked += " The reviewer shared the prompt and run record without a session."
        _stage_run(run_dir, staged, REPORT_FILE, partlist, checked)
        for adversary in adversaries:
            folder = staged / "adversary" / adversary.parent.name
            checks = f"Checks the [review by {model_name(run_dir)}](../../{REPORT_FILE})."
            _stage_run(adversary.parent, folder, ADVERSARY_FILE, partlist, checks)
    for scan in completed_scans(root, comparison.sets, comparison.manifest):
        _stage_scan(root, target, scan)
    return target


def _stage_scan(root: Path, target: Path, scan: ScanResult | Findings) -> None:
    report = Path(scan.report)
    folder = (root / report).parent
    staged = target / report.parent
    staged.mkdir(parents=True)
    for name in (SESSION_FILE, RUN_INFO_FILE, PROMPT_FILE):
        shutil.copyfile(folder / name, staged / (PROMPT_TEXT if name == PROMPT_FILE else name))
    raw = (root / report).read_text(encoding="utf-8")
    links = f"[Prompt]({PROMPT_TEXT}) · [Session]({SESSION_FILE}) · [Run]({RUN_INFO_FILE})"
    if report.name == ADVERSARY_FILE:
        shutil.copyfile(folder / "structural.json", staged / "structural.json")
        links += " · [Function ranges](structural.json)"
    _write(
        target / report,
        f"# {report.parts[1]} · {scan.label}\n\n{links}\n\n"
        + "\n".join("    " + s for s in raw.splitlines())
        + "\n",
    )
    if isinstance(scan, ScanResult):
        for check in scan.adversaries:
            _stage_scan(root, target, check)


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
                BARE_BRACKETS.sub(
                    r"\\[\1\\]", R_INDEX.sub(r"\\[\\[\1\\]\\]", TAG_START.sub("&lt;", piece))
                )
                for piece in pieces[::2]
            ]
            lines.append("`".join(pieces))
            continue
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

    The page's front matter holds only the report's title and the full-width setting: the site
    reads nothing else, and Zensical would take model-written text there, such as
    ``.var['n_missing']``, for link references. The page gets a heading built from the tool and
    the run, a line naming the model, the harness, the date and the run files, and then the
    report with its results first (:func:`results_first`) and its text escaped
    (:func:`escape_tags`).

    Args:
        path: The report as the agent wrote it, with ``run.json`` next to it if it has one.
        partlist: The chapters and runs, for the run's title.
        note: Sentence linking the adversary reviews, or the checked report.

    Raises:
        QpdaError: If the report has no valid front matter or names an unknown run.
    """
    _, body = split_front_matter(path.read_text(encoding="utf-8"))
    meta = front_matter(path)
    qpda = as_mapping(meta.get("qpda")) or {}
    run = partlist.run(str(qpda.get("run")))
    kind = "adversary review" if qpda.get("kind") == "adversary" else "review"
    info = load_run_info(path.parent)
    model = info.model_label() if info else str(qpda.get("model"))
    harness = info.harness_label() if info else str(qpda.get("harness"))
    date = info.started[:10] if info else str(meta.get("date"))
    files = [
        staged
        for name, staged in (
            (PROMPT_FILE, PROMPT_TEXT),
            (SESSION_FILE, SESSION_FILE),
            (RUN_INFO_FILE, RUN_INFO_FILE),
        )
        if (path.parent / name).is_file()
    ]
    downloads = ", ".join(f"[{name}]({name})" for name in files) or "none"
    lines = [
        f"---\n{HIDE_NAVIGATION}\ntitle: {json.dumps(str(meta['title']), ensure_ascii=False)}\n---",
        "",
        f"# {qpda.get('tool')}: {run.title}, {kind}",
        "",
        f"By {model.rsplit('/', 1)[-1]} with {harness}, {date}. {note} Run files: {downloads}.",
        "",
        escape_tags(results_first(body)).strip("\n"),
        "",
    ]
    return "\n".join(lines)


def _stage_run(run_dir: Path, staged: Path, name: str, partlist: Partlist, note: str) -> None:
    staged.mkdir(parents=True)
    evidence = SESSION_FILE if (run_dir / SESSION_FILE).is_file() else SHARED_FILE
    for file, copy in (
        (PROMPT_FILE, PROMPT_TEXT),
        (evidence, evidence),
        (RUN_INFO_FILE, RUN_INFO_FILE),
    ):
        shutil.copyfile(run_dir / file, staged / copy)
    _write(staged / name, report_page(run_dir / name, partlist, note))


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
