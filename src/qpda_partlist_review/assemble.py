"""Assembly of all reviews into the site's comparison page."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.partlist import Part, Partlist, load_partlist
from qpda_partlist_review.profile import GitHistory, ToolProfile, load_profile
from qpda_partlist_review.reports import (
    ADVERSARY_FILE,
    REPORT_FILE,
    AdversaryReview,
    Defect,
    Review,
    Verdict,
    load_adversary,
    load_review,
)
from qpda_partlist_review.runinfo import RunInfo, load_run_info
from qpda_partlist_review.tools import (
    ARCHIVED_TOOLS_DIR,
    Component,
    ToolEntry,
    load_tool,
    tool_ids,
    tool_path,
)

COMPARISON_FILE = Path("docs/site-src/index.md")
"""Assembled comparison, relative to the repository root."""

MARK = "†"
"""Marks a verdict disputed, or a feature found a false claim, by an adversary review."""

MISSING = "—"
"""Cell content for a value that does not exist."""

NOT_FOUND = "no"
"""Feature cell entry of a run that looked for the feature and did not find it."""

UNCLEAR = "?"
"""Feature cell entry of a run that could not decide whether the tool offers the feature."""

VERDICT_SYMBOLS = {"✓": "✓", "✗": "✗", "not claimed": "n/c"}
"""Verdicts as listed in a verdict cell, where runs are separated by spaces."""

VERDICT_KINDS = {"✓": "met", "✗": "not-met", "not claimed": "not-claimed"}
"""Colour of a verdict cell's headline, by verdict."""

FEATURE_LABELS = {"found": "found", "no": NOT_FOUND, "unclear": UNCLEAR}
"""Headline text of a feature cell, by answer."""

FEATURE_KINDS = {"found": "found", "no": "absent", "unclear": "unclear"}
"""Colour of a feature cell's headline, by answer."""

IDENTIFIER = re.compile(
    r"(?<![\w.$:/\"'])[A-Za-z][A-Za-z0-9_]*(?:(?:\.|::|\$)[A-Za-z_][A-Za-z0-9_]*)*"
)
"""A name in a feature's implementation, such as ``impute.counts`` or ``DataSet.preprocess``."""

SHORT_LENGTH = 30
"""Length of a feature cell's text when the implementation names no identifier."""

PROJECT_TITLE = "Quantitative Proteomics Downstream Analysis Comparison (QPDAC)"

SCORE_LEVELS = 5
"""Number of colour steps for an Overview score; step ``n`` covers ``n/5`` up to ``(n+1)/5``."""

FRONT_MATTER = f"""\
---
title: "{PROJECT_TITLE}"
hide:
  - navigation
template: results-tab.html
---
<!-- Assembled by `qpda assemble` from the part list, tools/ and reviews/. -->
"""


@dataclass(frozen=True)
class AdversaryRun:
    """An adversary review, with its folder name and path relative to the repository root."""

    label: str
    path: Path
    review: AdversaryReview


@dataclass(frozen=True)
class ReviewRun:
    """A review, with its folder name, path relative to the repository root, adversaries, and
    the runner's ``run.json`` if the folder has one."""

    label: str
    path: Path
    review: Review
    adversaries: tuple[AdversaryRun, ...]
    info: RunInfo | None = None

    def harness(self) -> str:
        """Return the harness with its version: from ``run.json``, else from the report."""
        return self.info.harness_label() if self.info else self.review.harness

    def model(self) -> str:
        """Return the model id: from ``run.json``, else from the report."""
        return self.info.model if self.info else self.review.model

    def short_model(self) -> str:
        """Return the model id without its provider, e.g. ``Qwen4-35B-A3B-FP8``."""
        return self.model().rsplit("/", 1)[-1]

    def model_label(self) -> str:
        """Return the model id, with the effort level when ``run.json`` records one."""
        return self.info.model_label() if self.info else self.review.model

    def name(self) -> str:
        """Return ``<harness>/<model>`` without the harness version, e.g. ``codex/gpt-6.2-sol``."""
        harness = self.info.harness if self.info else self.review.harness.split(" ", 1)[0]
        return f"{harness}/{self.model()}"

    def link(self) -> str:
        """Return a Markdown link from :meth:`name` to the report."""
        return f"[{self.name()}]({self.path.as_posix()})"

    def disputed(self) -> frozenset[str]:
        """Return the criteria whose verdicts any adversary review disputed."""
        return frozenset(c for run in self.adversaries for c in run.review.disputed())

    def false_claims(self) -> frozenset[str]:
        """Return the feature labels any adversary review found to be false claims."""
        return frozenset(label for run in self.adversaries for label in run.review.false_claims())


def collect_runs(root: Path, partlist: Partlist) -> list[ReviewRun]:
    """Read every review under ``reviews/`` with its adversary reviews.

    Reviews are ordered by tool, part and folder name.

    Raises:
        QpdaError: If a report is invalid, or its tool or part disagrees with its folder.
    """
    runs: list[ReviewRun] = []
    for report in sorted((root / "reviews").glob(f"*/*/*/{REPORT_FILE}")):
        review = load_review(report, partlist)
        _check_place(report, root, review.tool, review.part)
        adversaries: list[AdversaryRun] = []
        for path in sorted(report.parent.glob(f"adversary/*/{ADVERSARY_FILE}")):
            adversary = load_adversary(path, partlist)
            _check_place(path, root, adversary.tool, adversary.part)
            adversaries.append(AdversaryRun(path.parent.name, path.relative_to(root), adversary))
        runs.append(
            ReviewRun(
                report.parent.name,
                report.relative_to(root),
                review,
                tuple(adversaries),
                load_run_info(report.parent),
            )
        )
    return runs


def assemble(root: Path) -> Path:
    """Write the comparison under ``docs/site-src/``.

    Returns:
        Path of the written file.
    """
    markdown, _ = comparison_pages(root)
    path = root / COMPARISON_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown, encoding="utf-8")
    return path


def comparison_pages(root: Path) -> tuple[str, str]:
    """Render the comparison and its overview from the same part list and reviews.

    Args:
        root: Repository root.

    Returns:
        Markdown for the comparison page and the overview page, respectively.

    Raises:
        QpdaError: If any input is invalid.
    """
    partlist = load_partlist(root)
    entries = [load_tool(root, tool_id) for tool_id in tool_ids(root)]
    profiles = {entry.tool: load_profile(root, entry.tool) for entry in entries}
    runs = collect_runs(root, partlist)
    inactive = {run.review.tool for run in runs} - set(profiles)
    unknown = sorted(
        tool for tool in inactive if not (root / ARCHIVED_TOOLS_DIR / f"{tool}.yaml").is_file()
    )
    if unknown:
        raise QpdaError(f"reviews of {', '.join(unknown)} have no tool entry in tools/")
    ordered = [
        run
        for part in partlist.parts
        for run in runs
        if run.review.part == part.id and run.review.tool in profiles
    ]
    order = sorted({run.label for run in ordered})
    details = [
        *_details_section(partlist, ordered),
        *_defects_section(partlist, ordered),
    ]
    lines = [
        FRONT_MATTER,
        *_tables_section(partlist, entries, ordered, order, _profile_section(entries, profiles)),
        '=== "Review details"',
        "",
        *(f"    {line}" if line else "" for line in details),
    ]
    comparison = "\n".join(lines).rstrip("\n") + "\n"
    overview = "\n".join(_overview(partlist, entries, ordered, profiles))
    return comparison, overview


def short_name(implementation: str) -> str:
    """Return the first function- or option-like name in a feature's implementation.

    A name is function-like when a parenthesis follows (``impute_from_model()`` when the
    parentheses are empty, else ``impute.counts``), and option-like when it contains ".",
    "_", "::" or "$" (``DataSet.preprocess``) or an argument "=" follows. Names inside a
    version or file name such as ``pkg_1.2.3.tar.gz`` are skipped.

    Returns:
        The name, or the first 30 characters of the implementation, with "…" when cut.
    """
    for match in IDENTIFIER.finditer(implementation):
        name, rest = match.group(0), implementation[match.end() :]
        if rest.startswith("()"):
            return f"{name}()"
        if re.match(r"\.\d|\w", rest):
            continue
        if rest.startswith("(") or re.search(r"[._$]|::", name) or re.match(r"\s*=(?!=)", rest):
            return name
    flat = " ".join(implementation.split())
    return flat if len(flat) <= SHORT_LENGTH else flat[:SHORT_LENGTH].rstrip() + "…"


def _check_place(path: Path, root: Path, tool: str, part: str) -> None:
    folder_tool, folder_part = path.relative_to(root).parts[1:3]
    if (tool, part) != (folder_tool, folder_part):
        raise QpdaError(
            f"{path}: reports on {tool}/{part} but is filed under {folder_tool}/{folder_part}"
        )


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def _inline(value: str) -> str:
    return " ".join(value.split())


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    return [
        "| " + " | ".join(_cell(value) for value in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
        *("| " + " | ".join(_cell(value) for value in row) + " |" for row in rows),
        "",
    ]


def tool_configurations_markdown(root: Path, partlist: Partlist) -> str:
    """Render the tool configurations page in alphabetical display-name order."""
    entries = [load_tool(root, tool) for tool in tool_ids(root)]
    lines = [
        "---",
        "title: Tool configurations",
        "hide:",
        "  - navigation",
        "template: results-tab.html",
        "---",
        "",
        "Configured inputs for new reviews. Each report records the commits it used.",
        "",
    ]
    for entry in sorted(entries, key=lambda entry: entry.title.casefold()):
        path = tool_path(Path(), entry.tool).as_posix()
        rows = [
            [
                f"[{_link_text(component.name)}]({component.repository})",
                f"`{component.version}`",
                "All parts"
                if component.parts is None
                else ", ".join(partlist.part(part).title for part in component.parts),
                component.licence,
                component.language,
            ]
            for component in entry.components
        ]
        panel = [
            f"[{path}]({path})",
            "",
            *_table(["Repository", "Version pin", "Review parts", "Licence", "Language"], rows),
        ]
        if entry.papers:
            papers = ", ".join(f"[{doi}](https://doi.org/{doi})" for doi in entry.papers)
            panel += [f"Papers · {papers}", ""]
        lines += [f'=== "{entry.title}"', "", *(f"    {line}" if line else "" for line in panel)]
    return "\n".join(lines).rstrip("\n") + "\n"


def _profile_section(
    entries: list[ToolEntry], profiles: dict[str, ToolProfile | None]
) -> list[str]:
    components: list[list[str]] = []
    measured: list[str] = []
    for entry in entries:
        profile = profiles[entry.tool]
        measured.append(f"{entry.tool} {profile.measured_on if profile else 'not profiled'}")
        history = (
            {(c.name, c.repository, c.version): c.history for c in profile.components}
            if profile
            else {}
        )
        components += [
            _component_row(entry.title, c, history.get((c.name, c.repository, c.version)))
            for c in entry.components
        ]
    header = [
        "Tool",
        "Repository",
        "First commit",
        "Last commit",
        "Commits",
        "Contributors",
        "Tags",
        "First AI attribution",
        "Source LOC",
        "CI configs",
        "Test coverage",
    ]
    return [
        "Statistics are measured at each [tool configuration](tool-configurations.md)'s pinned "
        "revision. AI attribution counts explicit commit trailers. "
        "[How stats are measured](docs/tool-entry.md#repository-statistics).",
        "",
        *_table(header, components),
        f"Profile dates · {', '.join(measured) or 'no tools'}",
        "",
    ]


def _component_row(tool: str, component: Component, history: GitHistory | None) -> list[str]:
    repo = component.repository.rstrip("/").removesuffix(".git")
    row = [tool, f"[{_link_text(component.name)}]({repo})"]
    if history is None:
        return [*row, *[MISSING] * 9]
    counts = [history.commits, history.contributors, history.tags]
    stats = history.stats
    first = (
        _commit_link(repo, history.first_commit, stats.first_revision)
        if stats
        else history.first_commit
    )
    last = (
        _commit_link(repo, history.last_commit, stats.last_revision)
        if stats
        else history.last_commit
    )
    row += [first, last, *(str(count) for count in counts)]
    if stats is None:
        return [*row, *[MISSING] * 4]
    ai = "None found"
    if stats.first_ai_date and stats.first_ai_revision:
        ai = _commit_link(repo, stats.first_ai_date, stats.first_ai_revision)
        ai += f" ({stats.ai_commits} attributed)"
    ci = str(len(stats.ci_paths))
    coverage = "Configured, no report" if stats.coverage_configured else "Unavailable"
    if stats.coverage_percent is not None:
        coverage = f"{stats.coverage_percent:g}%"
        if stats.coverage_source:
            source = stats.coverage_source
            if not source.startswith("https://") and repo.startswith("https://github.com/"):
                source = f"{repo}/blob/{stats.revision}/{source}"
            if source.startswith("https://"):
                coverage = f"[{coverage}]({source})"
    return [*row, ai, f"{stats.source_lines:,}", ci, coverage]


def _commit_link(repo: str, date: str, revision: str) -> str:
    return f"[{date}]({repo}/commit/{revision})" if repo.startswith("https://github.com/") else date


def slug(title: str) -> str:
    """Return the anchor the site gives a heading, e.g. "Missing values" -> "missing-values"."""
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def tab_anchor(title: str) -> str:
    """Return the id the site gives a content tab, e.g. "prolfqua + prolfquapp" -> "prolfqua--prolfquapp".

    ``docs/mkdocs.yml`` has ``pymdownx.tabbed`` slugify tab titles in lower case: characters other
    than word characters, hyphens and spaces are dropped, and each space becomes a hyphen.
    """
    return re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-")


def _overview(
    partlist: Partlist,
    entries: list[ToolEntry],
    runs: list[ReviewRun],
    profiles: dict[str, ToolProfile | None],
) -> list[str]:
    models: dict[str, list[ReviewRun]] = defaultdict(list)
    for run in runs:
        models[run.model()].append(run)
    panels = [("All models", runs)]
    panels.extend(
        sorted(
            ((group[0].short_model(), group) for group in models.values()),
            key=lambda panel: panel[0].casefold(),
        )
    )
    total_criteria = sum(len(part.criteria) for part in partlist.parts)
    adversaries = sum(len(run.adversaries) for run in runs)
    tiles = [
        ("Tools compared", len(entries)),
        ("Analysis parts", len(partlist.parts)),
        ("Review criteria", total_criteria),
        ("Part reviews", len(runs)),
        ("Adversary checks", adversaries),
    ]
    legend = " ".join(
        f'<span class="qpda-score" data-level="{level}">{_level_range(level)}</span>'
        for level in range(SCORE_LEVELS)
    )
    lines = [
        "---",
        f'title: "{PROJECT_TITLE}"',
        "hide:",
        "  - navigation",
        "  - toc",
        "template: results-tab.html",
        "---",
        "",
        "*QPDAC is an agentic, part-by-part comparison of analysis tools.*",
        "",
        "Compare open-source tools for processing proteomics quantification tables and testing "
        "for differential expression. AI reviewers read each tool's code and judge, one analysis "
        "step at a time, which review criteria it meets. Each cell shows the share of criteria "
        "met; darker is better. Select a step for its criteria and evidence, or a tool for its "
        "configuration.",
        "",
        '<div class="qpda-tiles">',
        *(f"<div><span>{label}</span><strong>{value:,}</strong></div>" for label, value in tiles),
        "</div>",
        "",
        f'<p class="qpda-legend">Share of criteria met: {legend} · '
        '<span class="qpda-score" data-level="0" data-agreement="low">dashed</span> '
        "models disagree on most criteria</p>",
        "",
        '??? note "How the score is computed"',
        "",
        "    *All models* ranks tools by the share of recorded verdicts that are checkmarks. "
        "For example, ✓ ✓ ✗ for one criterion gives 2/3. Hover over a cell for the counts. "
        "The tabs of individual models sort by total checkmarks.",
        "",
        "    Tools reviewed by more models have more verdicts, so compare shares, not counts. "
        "The numbers under the column headings show how many criteria each part has.",
        "",
        "    A criterion is *agreed* when every model that judged it gave the same verdict; "
        "criteria judged by one model only are not compared. A dashed outline marks a score "
        "whose models agree on fewer than half of the compared criteria: read its reports "
        "before relying on it.",
        "",
        "    Skipped reviews contribute no votes. Disputed checkmarks still count. "
        "An em dash (—) marks missing data. Citation counts come from OpenAlex.",
        "",
    ]
    header = [
        "Tool",
        f"Overall <small>({total_criteria})</small>",
        *(_part_heading(part) for part in partlist.parts),
    ]
    for index, (title, group) in enumerate(panels):
        rows = _overview_rows(partlist, entries, group, all_models=index == 0)
        if index == 0:
            table = _table(
                [*header, "Cited by"],
                [[*row, _citations(entry, profiles[entry.tool])] for row, entry in rows],
            )
        else:
            table = _table(header, [row for row, _ in rows])
        lines += [f'=== "{title}"', "", *(f"    {line}" if line else "" for line in table)]
    return lines


def _level_range(level: int) -> str:
    """Return the percentages a colour step covers, e.g. ``20\N{EN DASH}39%``."""
    low = 100 * level // SCORE_LEVELS
    high = 100 if level == SCORE_LEVELS - 1 else 100 * (level + 1) // SCORE_LEVELS - 1
    return f"{low}\N{EN DASH}{high}%"


def _part_heading(part: Part) -> str:
    title = f' "{part.title}"' if part.label() != part.title else ""
    target = f"index.md#{tab_anchor(part.title)}{title}"
    return f"[{part.label()}]({target}) <small>({len(part.criteria)})</small>"


def _citations(entry: ToolEntry, profile: ToolProfile | None) -> str:
    counts = {paper.doi: paper.cited_by_count for paper in profile.papers} if profile else {}
    links = [
        f'[{counts[doi]:,}](https://doi.org/{doi} "{doi}")' for doi in entry.papers if doi in counts
    ]
    return " + ".join(links) or MISSING


def _score(ticks: int, votes: int, agreement: tuple[int, int], *, total: bool = False) -> str:
    """Return a coloured score; ``agreement`` counts unanimous and compared criteria.

    A criterion is compared when at least two models judged it. When the models agree on fewer
    than half of the compared criteria, the score is marked ``data-agreement="low"``.
    """
    share = Fraction(ticks, votes)
    level = min(SCORE_LEVELS - 1, int(share * SCORE_LEVELS))
    percent = int(share * 100 + Fraction(1, 2))
    kind = "qpda-score qpda-score--total" if total else "qpda-score"
    title = f"{ticks} of {votes} verdicts are ✓"
    unanimous, compared = agreement
    low = ""
    if compared:
        title += f"; models agree on {unanimous} of {compared} criteria"
        low = ' data-agreement="low"' if unanimous * 2 < compared else ""
    return f'<span class="{kind}" data-level="{level}"{low} title="{title}">{percent}%</span>'


def _overview_rows(
    partlist: Partlist, entries: list[ToolEntry], runs: list[ReviewRun], *, all_models: bool
) -> list[tuple[list[str], ToolEntry]]:
    counts: Counter[tuple[str | None, str]] = Counter()
    recorded: Counter[tuple[str | None, str]] = Counter()
    models: dict[str, set[str]] = defaultdict(set)
    judged: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    voters: Counter[tuple[str, str, str]] = Counter()
    for run in runs:
        review = run.review
        models[review.tool].add(run.model())
        for verdict in review.verdicts:
            judged[review.tool, review.part, verdict.criterion].add(verdict.verdict)
            voters[review.tool, review.part, verdict.criterion] += 1
        ticks = sum(verdict.verdict == "✓" for verdict in review.verdicts)
        for part_id in (review.part, None):
            counts[part_id, review.tool] += ticks
            recorded[part_id, review.tool] += len(review.verdicts)

    def agreement(part_id: str | None, tool: str) -> tuple[int, int]:
        keys = [
            key
            for key in voters
            if key[0] == tool and part_id in (None, key[1]) and voters[key] > 1
        ]
        return sum(len(judged[key]) == 1 for key in keys), len(keys)

    def cell(part_id: str | None, tool: str) -> str:
        votes = recorded[part_id, tool]
        if votes == 0:
            return MISSING
        return _score(counts[part_id, tool], votes, agreement(part_id, tool), total=part_id is None)

    def name(entry: ToolEntry) -> str:
        link = f"[{entry.title}](tool-configurations.md#{tab_anchor(entry.title)})"
        number = len(models[entry.tool])
        if not all_models or number == 0:
            return link
        plural = "model" if number == 1 else "models"
        return f'{link} <span class="qpda-models">{number} {plural}</span>'

    def rank(entry: ToolEntry) -> tuple[bool, Fraction | int]:
        votes = recorded[None, entry.tool]
        ticks = counts[None, entry.tool]
        score = Fraction(ticks, votes) if all_models and votes else ticks
        return votes > 0, score

    return [
        (
            [
                name(entry),
                cell(None, entry.tool),
                *(cell(p.id, entry.tool) for p in partlist.parts),
            ],
            entry,
        )
        for entry in sorted(entries, key=rank, reverse=True)
    ]


def _tables_section(
    partlist: Partlist,
    entries: list[ToolEntry],
    ordered: list[ReviewRun],
    order: list[str],
    profiles: list[str],
) -> list[str]:
    names = [next(run.short_model() for run in ordered if run.label == label) for label in order]
    answers = (
        "Each cell leads with the majority answer and how many models give it, e.g. ✓ 3/4: "
        "solid when all models agree, outlined when most do, and *split* when no answer has a "
        "majority. Below it, each model's own answer links to its report, in this order: "
        + ", ".join(f"{number}. {name}" for number, name in enumerate(names, start=1))
        + "."
        if names
        else "No reviews yet."
    )
    lines = [
        "Open-source tools for the downstream analysis of quantitative proteomics data, reviewed "
        "one part at a time by AI agents that read the code at a pinned commit. A second model "
        "then tries to refute each review. [How the reviews are run](docs/running.md).",
        "",
        answers,
        "",
        '??? note "How to read the tables"',
        "",
        "    | Mark | Meaning |",
        "    | --- | --- |",
        "    | ✓ | criterion met; the mark links to the report |",
        "    | ✗ | criterion not met |",
        f"    | {VERDICT_SYMBOLS['not claimed']} | not claimed: the tool does not offer this |",
        "    | a function name | feature found; the name links to the code |",
        f"    | {NOT_FOUND} | feature not found |",
        f"    | {UNCLEAR} | the reviewer could not decide |",
        f"    | {MARK} | an adversary review disputes the answer |",
        f"    | {MISSING} | no review yet |",
        "    | (candidate) | criterion from a family still under discussion |",
        "",
        '    <span class="qpda-consensus" data-kind="met" data-agreement="all">✓ 4/4</span> '
        '<span class="qpda-consensus" data-kind="met" data-agreement="most">✓ 3/4</span> '
        '<span class="qpda-consensus" data-kind="split" data-agreement="split">split</span> '
        "all models agree, most agree, no majority. Hover over a headline for the breakdown, "
        "or over a model's answer for the model.",
        "",
        '=== "Repository stats"',
        "",
        *(f"    {line}" if line else "" for line in profiles),
    ]
    tools = [entry.tool for entry in entries]
    titles = [entry.title for entry in entries]
    for part in partlist.parts:
        runs = [run for run in ordered if run.review.part == part.id]
        by_tool = {tool: [_run_of(runs, tool, label) for label in order] for tool in tools}
        panel = [
            *_part_criteria(part, tools, titles, by_tool),
            *_part_reasons(part, by_tool),
            *_part_features(part, tools, titles, by_tool, runs),
        ]
        lines += [f'=== "{part.title}"', "", *(f"    {line}" if line else "" for line in panel)]
    return lines


def _part_criteria(
    part: Part, tools: list[str], titles: list[str], by_tool: dict[str, list[ReviewRun | None]]
) -> list[str]:
    rows = [
        [
            f"[{criterion.markdown_label()}](docs/criteria.md#{slug(part.title)})"
            + (" (candidate)" if criterion.status == "candidate" else ""),
            *(_verdict_cell(by_tool[tool], criterion.id) for tool in tools),
        ]
        for criterion in part.criteria
    ]
    return _table(["Criterion", *titles], rows)


def _part_features(
    part: Part,
    tools: list[str],
    titles: list[str],
    by_tool: dict[str, list[ReviewRun | None]],
    runs: list[ReviewRun],
) -> list[str]:
    labels = list(part.feature_labels())
    new = sorted({feature.label for run in runs for feature in run.review.new_features})
    if not labels and not new:
        return ["No feature rows.", ""]

    def rows(row_labels: list[str]) -> list[list[str]]:
        return [
            [label, *(_feature_cell(by_tool[tool], label) for tool in tools)]
            for label in row_labels
        ]

    lines = _table(["Feature", *titles], rows(labels)) if labels else []
    if new:
        proposed = _table(["Proposed feature (new)", *titles], rows(new))
        lines += [
            f'??? note "Feature rows proposed by the reviews: {len(new)}"',
            "",
            *(f"    {line}" if line else "" for line in proposed),
        ]
    return lines


def _consensus(answers: list[str], labels: dict[str, str], kinds: dict[str, str]) -> str:
    """Return the headline of a cell: the majority answer and how many runs give it.

    ``data-agreement`` is ``all`` when every run agrees, ``most`` when more than half do, and
    ``split`` otherwise; a split cell lists each answer with its count instead.
    """
    counts = Counter(answers)
    top, votes = counts.most_common(1)[0]
    total = len(answers)
    breakdown = ", ".join(f"{count} {labels[answer]}" for answer, count in counts.most_common())
    title = f"{total} {'model' if total == 1 else 'models'}: {breakdown}"
    if votes * 2 > total:
        agreement = "all" if votes == total else "most"
        text = f"{labels[top]} <small>{votes}/{total}</small>"
        kind = kinds[top]
    else:
        agreement = "split"
        parts = " · ".join(f"{labels[answer]} {n}" for answer, n in counts.most_common())
        text = f"split <small>{parts}</small>"
        kind = "split"
    return (
        f'<span class="qpda-consensus" data-kind="{kind}" data-agreement="{agreement}" '
        f'title="{title}">{text}</span>'
    )


def _answers_cell(answers: list[str], entries: list[str], separator: str, headline: str) -> str:
    """Return a cell with ``headline`` over the linked answer of each run, in model order."""
    if not answers:
        return MISSING
    return f'{headline}<span class="qpda-runs">{separator.join(entries)}</span>'


def _feature_cell(runs: list[ReviewRun | None], label: str) -> str:
    answers = [
        answer for run in runs if run and (answer := _feature_answer(run, label)) is not None
    ]
    entries = [_feature(run, label) if run else MISSING for run in runs]
    headline = _consensus(answers, FEATURE_LABELS, FEATURE_KINDS) if answers else ""
    return _answers_cell(answers, entries, "; ", headline)


def _feature_answer(run: ReviewRun, label: str) -> str | None:
    feature = run.review.feature(label)
    if feature is None:
        return None
    if feature.found():
        return "found"
    return "unclear" if feature.unclear() else "no"


def _feature(run: ReviewRun, label: str) -> str:
    feature = run.review.feature(label)
    name = run.short_model()
    if feature is None:
        return MISSING
    if not feature.found():
        answer = UNCLEAR if feature.unclear() else NOT_FOUND
        return f'[{answer}]({run.path.as_posix()} "{name}")'
    mark = MARK if label in run.false_claims() else ""
    text = _link_text(short_name(feature.implementation))
    return f'[{text}]({feature.evidence} "{name}"){mark}'


def _link_text(value: str) -> str:
    """Escape what would end a link text: "[" and "]"."""
    return re.sub(r"([\[\]])", r"\\\1", value)


def _part_reasons(part: Part, by_tool: dict[str, list[ReviewRun | None]]) -> list[str]:
    reasons = [
        _reason_line(criterion.id, tool, run, verdict)
        for criterion in part.criteria
        for tool, runs in by_tool.items()
        for run in runs
        if run is not None and (verdict := run.review.verdict(criterion.id)) is not None
    ]
    if not reasons:
        return []
    return ['??? note "Reasons"', "", *(f"    {reason}" for reason in reasons), ""]


def _run_of(runs: list[ReviewRun], tool: str, label: str) -> ReviewRun | None:
    for run in runs:
        if (run.review.tool, run.label) == (tool, label):
            return run
    return None


def _verdict_cell(runs: list[ReviewRun | None], criterion: str) -> str:
    answers = [
        verdict.verdict
        for run in runs
        if run and (verdict := run.review.verdict(criterion)) is not None
    ]
    entries = [_verdict(run, criterion) if run else MISSING for run in runs]
    headline = _consensus(answers, VERDICT_SYMBOLS, VERDICT_KINDS) if answers else ""
    return _answers_cell(answers, entries, " ", headline)


def _verdict(run: ReviewRun, criterion: str) -> str:
    verdict = run.review.verdict(criterion)
    if verdict is None:
        return MISSING
    mark = MARK if criterion in run.disputed() else ""
    symbol = VERDICT_SYMBOLS[verdict.verdict]
    return f'[{symbol}]({run.path.as_posix()} "{run.short_model()}"){mark}'


def _reason_line(criterion: str, tool: str, run: ReviewRun, verdict: Verdict) -> str:
    mark = MARK if criterion in run.disputed() else ""
    link = f"[{run.short_model()}]({run.path.as_posix()})"
    return f"- {criterion}, {tool}, {link}: {verdict.verdict}{mark} {_inline(verdict.reason)}"


def _details_section(partlist: Partlist, ordered: list[ReviewRun]) -> list[str]:
    lines = ["## Reports", ""]
    if not ordered:
        return [*lines, "No reviews yet.", ""]
    rows = [
        [
            run.review.tool,
            partlist.part(run.review.part).title,
            f"[{run.short_model()}]({run.path.as_posix()})",
            run.harness() + (f", effort {run.info.effort}" if run.info and run.info.effort else ""),
            "; ".join(_adversary_summary(adversary, run.review) for adversary in run.adversaries)
            or "none yet",
        ]
        for run in ordered
    ]
    lines += [
        "Every review, with the adversary reviews that checked it.",
        "",
        *_table(["Tool", "Part", "Review by", "Harness", "Checked by"], rows),
    ]
    return lines


def _adversary_summary(run: AdversaryRun, target: Review) -> str:
    review = run.review
    verdicts = {verdict.criterion for verdict in target.verdicts}
    checked = verdicts.intersection(check.criterion for check in review.verdict_checks)
    findings = [f"{len(review.disputed() & checked)} of {len(checked)} verdicts disputed"]
    features = target.feature_labels_to_check()
    false = len(review.false_claims() & features)
    if false:
        findings.append(f"{false} false feature claim{'s' if false > 1 else ''}")
    if review.prompt_check == "failed":
        findings.append("prompt check failed")
    unchecked_verdicts = len(verdicts - checked)
    if unchecked_verdicts:
        findings.append(
            f"{unchecked_verdicts} unchecked verdict{'s' if unchecked_verdicts != 1 else ''}"
        )
    unchecked_features = len(
        features.difference(
            check.label for check in review.feature_checks if check.outcome != "not checked"
        )
    )
    if unchecked_features:
        findings.append(
            f"{unchecked_features} unchecked feature{'s' if unchecked_features != 1 else ''}"
        )
    name = review.model.rsplit("/", 1)[-1]
    return f"[{name}]({run.path.as_posix()}): {', '.join(findings)}"


def _defects_section(partlist: Partlist, ordered: list[ReviewRun]) -> list[str]:
    lines = [
        "## Defects noticed",
        "",
        "Places where a tool's code contradicts its own documentation. Reviews judge the "
        "documented design, so a defect never changes a verdict; it is listed here for the "
        "tool's authors.",
        "",
    ]
    tools = sorted({run.review.tool for run in ordered if run.review.defects})
    if not tools:
        return [*lines, "None noticed.", ""]
    for tool in tools:
        runs = [run for run in ordered if run.review.tool == tool]
        lines += [f"### {tool}", ""]
        lines += [_defect_item(partlist, run, d) for run in runs for d in run.review.defects]
        lines.append("")
    return lines


def _defect_item(partlist: Partlist, run: ReviewRun, defect: Defect) -> str:
    title = partlist.part(run.review.part).title
    evidence = defect.evidence.strip()
    if re.fullmatch(r"https?://\S+", evidence):
        evidence = f"[evidence]({evidence})"
    else:
        evidence = f"evidence: {_inline(evidence)}"
    return f"- {title}, {run.link()}: {_inline(defect.summary)} ({evidence})"
