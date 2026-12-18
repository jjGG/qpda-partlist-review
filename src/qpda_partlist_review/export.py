"""The comparison as data: one JSON document the viewer reads and other tools can consume.

The export holds the chapters with their sections and standards, the runs, the tables as
configured, the active tool entries with their profiles, every review the comparison shows, and
the scores. The viewer draws it and computes no score of its own.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from fractions import Fraction
from typing import TYPE_CHECKING

from qpda_partlist_review.assemble import (
    PROJECT_TITLE,
    SCORE_LEVELS,
    Comparison,
    ReviewRun,
    adversary_findings,
    load_comparison,
    short_name,
)
from qpda_partlist_review.check import PROMPT_FILE
from qpda_partlist_review.feature_checks import completed_scans
from qpda_partlist_review.features import feature_scope
from qpda_partlist_review.prompts import split_prompt
from qpda_partlist_review.reports import VERDICTS
from qpda_partlist_review.runner import repository_state
from qpda_partlist_review.tools import ToolEntry, tool_path

if TYPE_CHECKING:
    from pathlib import Path

    from qpda_partlist_review.partlist import Chapter, Feature, Partlist, Run, Section, Standard
    from qpda_partlist_review.profile import ComponentProfile, ToolProfile
    from qpda_partlist_review.sets import ComparisonSet

EXPORT_FORMAT = 11
"""Version of the export's structure; the viewer refuses other versions."""

EXPORT_FILE = "qpdac.json"
"""File name of the export."""

REPOSITORY = "https://github.com/wolski/qpda-partlist-review"
"""Public repository of the comparison."""

STANDARDS_URL = "https://stats-devguide.ropensci.org/standards.html"
"""Published rOpenSci statistical software standards, with one anchor per standard."""

type Json = dict[str, object]
"""A JSON object."""


def export_data(root: Path, now: datetime | None = None) -> Json:
    """Return the comparison as one JSON object, in the structure of ``schema/qpdac.schema.json``.

    Args:
        root: Repository root.
        now: Time to record as the export time; defaults to the current time.

    Raises:
        QpdaError: If any input is invalid.
    """
    comparison = load_comparison(root)
    partlist = comparison.partlist
    commit, dirty = repository_state(root)
    generated = (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")
    prompts, sent = _prompts(root, comparison.runs)
    return {
        "format": EXPORT_FORMAT,
        "title": PROJECT_TITLE,
        "repository": REPOSITORY,
        "build": {"commit": commit, "dirty": dirty, "generated": generated},
        "standards_source": {
            "url": STANDARDS_URL,
            "repository": partlist.standards_source.repository,
            "commit": partlist.standards_source.commit,
        },
        "chapters": [_chapter(root, chapter) for chapter in partlist.chapters],
        "sections": [_section(section) for section in partlist.sections()],
        "standards": [_standard(standard) for standard in partlist.standards()],
        "runs": [_run_spec(run) for run in partlist.runs],
        "tables": [
            {
                "id": t.name,
                "path": t.path,
                "columns": list(t.columns),
                "rows": [list(r) for r in t.rows],
            }
            for t in partlist.tables
        ],
        "vocabularies": _vocabularies(partlist),
        "models": _models(comparison.runs),
        "reviewers": [
            {"label": label, **asdict(r)}
            for label, r in comparison.manifest.reviewers.items()
            if r.primary
        ],
        "issues": [asdict(issue) for issue in comparison.issues],
        "supplementary": [
            {
                "tool": run.review.tool,
                "title": partlist.run(run.review.run).title,
                "model": run.short_model(),
                "report": run.path.as_posix(),
            }
            for run in comparison.supplementary
        ],
        "feature_scans": [
            asdict(scan) for scan in completed_scans(root, comparison.sets, comparison.manifest)
        ],
        "sets": [_comparison_set(comparison, group) for group in comparison.sets],
        "tools": [
            _tool(root, entry, comparison.profiles[entry.tool]) for entry in comparison.entries
        ],
        "prompts": prompts,
        "reviews": [
            _review(run, *prompt) for run, prompt in zip(comparison.runs, sent, strict=True)
        ],
        "scores": [row for group in comparison.sets for row in _scores(comparison, group)],
    }


def write_export(root: Path, folder: Path) -> Path:
    """Write the export to ``folder/qpdac.json``, creating the folder.

    Returns:
        Path of the written file.
    """
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / EXPORT_FILE
    text = json.dumps(export_data(root), ensure_ascii=False, indent=1)
    path.write_text(text + "\n", encoding="utf-8")
    return path


def _chapter(root: Path, chapter: Chapter) -> Json:
    path = chapter.location.split("#", 1)[0]
    return {
        "id": chapter.id,
        "title": chapter.title,
        "short_title": chapter.short_title,
        "source": chapter.source,
        "location": chapter.location,
        "sections": [section.id for section in chapter.sections],
        "text": (root / path).read_text(encoding="utf-8"),
    }


def _run_spec(run: Run) -> Json:
    return {
        "id": run.id,
        "chapter": run.chapter.id,
        "title": run.title,
        "sections": list(run.section_ids()),
    }


def _standard(standard: Standard) -> Json:
    return {
        "code": standard.code,
        "section": standard.section,
        "label": standard.label,
        "location": standard.location,
    }


def _section(section: Section) -> Json:
    return {
        "id": section.id,
        "chapter": section.chapter,
        "title": section.title,
        "location": section.location,
        "standards": [standard.code for standard in section.standards],
        "features": [_feature(f) for f in section.features],
    }


def _feature(feature: Feature) -> Json:
    return {
        "id": feature.id,
        "label": feature.label,
        "description": feature.description,
        "prepaired_row": feature.prepaired_row,
        "class": feature.feature_class,
        "caution": feature.caution,
        "references": list(feature.references),
        "terms": [
            {"snapshot": ref.snapshot, "id": ref.term.id, "relation": ref.relation}
            for ref in feature.psi_terms
        ],
    }


def _vocabularies(partlist: Partlist) -> list[Json]:
    return [
        {
            "id": vocabulary.id,
            "title": vocabulary.title,
            "source_url": vocabulary.source_url,
            "path": f"config/{vocabulary.path.as_posix()}",
            "terms": [asdict(term) for term in vocabulary.terms.values()],
        }
        for vocabulary in partlist.vocabularies
    ]


def _models(runs: tuple[ReviewRun, ...]) -> list[Json]:
    first = {run.label: run for run in reversed(runs)}
    return [
        {
            "label": label,
            "name": first[label].name(),
            "model": first[label].model(),
            "short": first[label].short_model(),
        }
        for label in sorted(first)
    ]


def _tool(root: Path, entry: ToolEntry, profile: ToolProfile | None) -> Json:
    measured = {(c.name, c.repository, c.version): c for c in profile.components} if profile else {}
    citations = {paper.doi: paper.cited_by_count for paper in profile.papers} if profile else {}
    return {
        "id": entry.tool,
        "title": entry.title,
        "chapters": list(entry.chapters),
        "excluded_sections": list(entry.excluded_sections),
        "yaml": tool_path(root, entry.tool).read_text(encoding="utf-8"),
        "profiled_on": profile.measured_on if profile else None,
        "papers": [{"doi": doi, "cited_by": citations.get(doi)} for doi in entry.papers],
        "components": [
            {
                "name": component.name,
                "repository": component.repository,
                "version": component.version,
                "licence": component.licence,
                "language": component.language,
                "sections": list(component.sections) if component.sections is not None else None,
                "profile": _component_profile(
                    measured.get((component.name, component.repository, component.version))
                ),
            }
            for component in entry.components
        ],
    }


def _component_profile(component: ComponentProfile | None) -> Json | None:
    if component is None:
        return None
    history = component.history
    stats = history.stats
    return {
        "first_commit": history.first_commit,
        "last_commit": history.last_commit,
        "commits": history.commits,
        "contributors": history.contributors,
        "tags": history.tags,
        "stats": None
        if stats is None
        else {
            "revision": stats.revision,
            "first_revision": stats.first_revision,
            "last_revision": stats.last_revision,
            "first_ai_date": stats.first_ai_date,
            "first_ai_revision": stats.first_ai_revision,
            "ai_commits": stats.ai_commits,
            "source_lines": stats.source_lines,
            "ci_configs": len(stats.ci_paths),
            "coverage_configured": stats.coverage_configured,
            "coverage_percent": stats.coverage_percent,
            "coverage_source": stats.coverage_source,
        },
    }


def _prompts(root: Path, runs: tuple[ReviewRun, ...]) -> tuple[list[Json], list[tuple[str, str]]]:
    """The prompts the reviews were sent.

    Each run's distinct texts after the task are numbered per run in order of first appearance
    (``<run>-1``); each review gets its task and the id of its text.
    """
    ids: dict[tuple[str, str], str] = {}
    texts: list[Json] = []
    sent: list[tuple[str, str]] = []
    for run in runs:
        path = root / run.path.parent / PROMPT_FILE
        task, rest = split_prompt(path.read_text(encoding="utf-8"))
        key = (run.review.run, rest)
        if key not in ids:
            ids[key] = (
                f"{run.review.run}-{sum(1 for other, _ in ids if other == run.review.run) + 1}"
            )
            texts.append({"id": ids[key], "run": run.review.run, "text": rest})
        sent.append((task, ids[key]))
    return texts, sent


def _review(run: ReviewRun, task: str, prompt: str) -> Json:
    review = run.review
    disputed = run.disputed()
    false_claims = run.false_claims()
    findings = [
        *(
            {
                "label": feature.label,
                "status": feature.status,
                "proposed": False,
                "name": short_name(feature.implementation) if feature.found() else None,
                "implementation": feature.implementation,
                "evidence": feature.evidence,
                "documentation": feature.documentation,
                "note": feature.note,
                "false_claim": feature.label in false_claims,
            }
            for feature in review.features
        ),
        *(
            {
                "label": feature.label,
                "status": "found",
                "proposed": True,
                "name": short_name(feature.implementation),
                "implementation": feature.implementation,
                "evidence": feature.evidence,
                "documentation": feature.documentation,
                "note": "",
                "false_claim": feature.label in false_claims,
            }
            for feature in review.new_features
        ),
    ]
    return {
        "tool": review.tool,
        "run": review.run,
        "label": run.label,
        "harness": run.harness(),
        "effort": run.info.effort if run.info else None,
        "report": run.path.as_posix(),
        "task": task,
        "prompt": prompt,
        "verdicts": [
            {
                "standard": verdict.standard,
                "verdict": verdict.verdict,
                "reason": " ".join(verdict.reason.split()),
                "disputed": verdict.standard in disputed,
            }
            for verdict in review.verdicts
        ],
        "features": findings,
        "defects": [
            {
                "summary": " ".join(defect.summary.split()),
                "evidence": defect.evidence.strip(),
                "standard": defect.standard,
            }
            for defect in review.defects
        ],
        "adversaries": [
            {
                "label": adversary.label,
                "model": adversary.review.model,
                "report": adversary.path.as_posix(),
                "findings": adversary_findings(adversary, review),
            }
            for adversary in run.adversaries
        ],
    }


def _comparison_set(comparison: Comparison, group: ComparisonSet) -> Json:
    """Export the ordered scopes as JSON arrays, including for in-process callers."""
    scope = feature_scope(comparison.partlist, group.id)
    grouped = {f.id for section in comparison.partlist.sections() for f in section.features}
    return {
        "id": group.id,
        "feature_scope": scope,
        "unsectioned": [
            _feature(f)
            for f in comparison.partlist.catalogue
            if f.id in scope and f.id not in grouped
        ],
        "title": group.title,
        "question": group.question,
        "is_default": group.is_default,
        "chapters": list(group.chapters),
        "members": [
            {**asdict(m), "chapters": list(m.chapters), "runs": list(m.runs)} for m in group.members
        ],
        "coverage": _coverage(comparison, group),
    }


def _coverage(comparison: Comparison, group: ComparisonSet) -> list[Json]:
    """Count expected and eligible primary reports per tool, chapter and reviewer."""
    roster = [label for label, r in comparison.manifest.reviewers.items() if r.primary]
    completed = {
        (r.review.tool, r.review.run, r.label): len(r.adversaries) for r in comparison.runs
    }
    chapters = {run.id: run.chapter.id for run in comparison.partlist.runs}
    result: list[Json] = []
    for member in group.members:
        for chapter in (None, *member.chapters):
            runs = [rid for rid in member.runs if chapter is None or chapters[rid] == chapter]
            for model in (None, *roster):
                labels = roster if model is None else [model]
                keys = [(member.tool, rid, label) for rid in runs for label in labels]
                result.append(
                    {
                        "tool": member.tool,
                        "chapter": chapter,
                        "model": model,
                        "expected": len(keys),
                        "completed": sum(key in completed for key in keys),
                        "checks": sum(completed.get(key, 0) for key in keys),
                    }
                )
    return result


def _scores(comparison: Comparison, group: ComparisonSet) -> list[Json]:
    """Return the share of Y verdicts, Y / (Y + N + NA), with the Y, N and NA counts.

    Shares are per model (``None``: all models), tool, chapter (``None``: every chapter) and
    section (``None``: the whole chapter), for every combination with at least one verdict.
    Verdicts on a section the tool excludes are left out.
    """
    section_of = {s.code: s.section for s in comparison.partlist.standards()}
    chapter_of = {run.id: run.chapter.id for run in comparison.partlist.runs}
    excluded = {entry.tool: set(entry.excluded_sections) for entry in comparison.entries}
    counts: dict[tuple[str | None, str, str | None, str | None], Counter[str]] = {}
    pairs = group.pairs()
    for run in comparison.runs:
        review = run.review
        if (review.tool, review.run) not in pairs:
            continue
        chapter = chapter_of[review.run]
        for verdict in review.verdicts:
            section = section_of[verdict.standard]
            if section in excluded[review.tool]:
                continue
            for model in (None, run.label):
                for scope, part in ((None, None), (chapter, None), (chapter, section)):
                    key = (model, review.tool, scope, part)
                    counts.setdefault(key, Counter())[verdict.verdict] += 1
    return [{"set_id": group.id, **_score(key, tally)} for key, tally in counts.items()]


def _score(key: tuple[str | None, str, str | None, str | None], tally: Counter[str]) -> Json:
    model, tool, chapter, section = key
    ticks, votes = tally["Y"], tally.total()
    share = Fraction(ticks, votes)
    return {
        "model": model,
        "tool": tool,
        "chapter": chapter,
        "section": section,
        "ticks": ticks,
        "votes": votes,
        "counts": {verdict: tally[verdict] for verdict in VERDICTS},
        "percent": int(share * 100 + Fraction(1, 2)),
        "level": min(SCORE_LEVELS - 1, int(share * SCORE_LEVELS)),
    }
