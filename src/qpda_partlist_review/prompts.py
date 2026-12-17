"""Rendering of a review's self-contained prompt, as plain Markdown in parts.

The prompt holds everything the agent reads besides the code, each part under a ``#`` heading:
the task from ``prompts/``, the rules from the skill's ``SKILL.md``, the required standard IDs,
the chapter intro, the run's sections and the report template. Older prompts include features.
An adversary prompt adds the reviewed report, its prompt check, the scope to check and a digest
of the reviewed session.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Literal

from qpda_partlist_review.chapters import read_chapter
from qpda_partlist_review.check import SESSION_FILE, check_prompt
from qpda_partlist_review.clones import SOURCE_DIR, Clone, load_clones
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.partlist import Run, load_partlist
from qpda_partlist_review.reports import REPORT_FILE, load_review
from qpda_partlist_review.sessions import tool_calls
from qpda_partlist_review.sets import load_registry
from qpda_partlist_review.sync import feature_rows
from qpda_partlist_review.tools import load_tool

if TYPE_CHECKING:
    from pathlib import Path

type PromptKind = Literal["review", "adversary"]
"""The two kinds of review: a review of a run, or an adversary review of such a review."""

PROMPTS_DIR = "prompts"
"""Folder of the task templates, relative to the repository root."""

PROMPT_FILES: dict[PromptKind, str] = {"review": "review.md", "adversary": "adversary_review.md"}
"""Task template per kind of run."""

SKILLS_DIR = "skills"
"""Folder of the skills, relative to the repository root."""

SKILL_NAMES: dict[PromptKind, str] = {"review": "qpda-review", "adversary": "qpda-adversary-review"}
"""Skill folder per kind of run."""

TEMPLATE_FILES: dict[PromptKind, str] = {
    "review": "references/report-template.md",
    "adversary": "references/adversary-template.md",
}
"""Report template per kind of run, relative to the skill folder."""

RULES = "# Rules"
"""Heading of the part after the task: the skill's rules, then the run's standards."""

TASK_ENDS = (f"\n\n{RULES}\n", '\n\n<file path="SKILL.md">')
"""Where a prompt's task ends: before its rules, or in the prompts of rounds before the parts,
before the skill's ``SKILL.md`` as a ``<file>`` element."""


def prompt_kind(value: str) -> PromptKind:
    """Return ``value`` as a prompt kind.

    Raises:
        QpdaError: If ``value`` is neither "review" nor "adversary".
    """
    if value == "review":
        return "review"
    if value == "adversary":
        return "adversary"
    msg = f'unknown kind {value!r}; expected "review" or "adversary"'
    raise QpdaError(msg)


def components_block(clones: tuple[Clone, ...]) -> str:
    """Render the clones as the ``{components}`` placeholder, one line each.

    Returns:
        Lines ``- <name>: <repository> at <version>, commit <SHA>, in ./src/<name>`` joined by
        newlines, no trailing newline.
    """
    return "\n".join(
        f"- {clone.name}: {clone.repository} at {clone.version}, commit {clone.commit}, "
        f"in ./{SOURCE_DIR}/{clone.name}"
        for clone in clones
    )


def split_prompt(text: str) -> tuple[str, str]:
    r"""Split a rendered prompt into its task and the rest, so that ``f"{task}\n\n{rest}"`` is it.

    The task names the tool and its components; the rest, from the rules on, depends only on
    the run and on the repository's skill and standards.

    Raises:
        QpdaError: If the prompt has no rules after its task.
    """
    ends = [index for end in TASK_ENDS if (index := text.find(end)) >= 0]
    if not ends:
        msg = f"the prompt has no {RULES!r} part after its task"
        raise QpdaError(msg)
    return text[: min(ends)], text[min(ends) + 2 :]


def render_prompt(
    root: Path, kind: PromptKind, tool: str, run: str, reviewed: Path | None = None
) -> str:
    """Render the whole prompt of one review.

    The prompt depends only on the repository, the tool's clones and, for an adversary review,
    the reviewed one, so every model reviewing a tool and run gets the same text.

    Args:
        root: Repository root.
        kind: "review" or "adversary".
        tool: Tool id.
        run: Run id.
        reviewed: Adversary reviews: the reviewed review's folder, with ``report.md``,
            ``prompt.md`` and ``session.jsonl``; None for a review.

    Returns:
        The task, rules, required standard IDs, standards and report template.
        An adversary review also includes the reviewed report, prompt check, scope and session
        digest.

    Raises:
        QpdaError: If a template, the tool entry, a clone or the reviewed review is missing or
            invalid, or the run is unknown.
    """
    spec = load_partlist(root).run(run)
    clones = load_clones(root, tool, load_tool(root, tool).components_for(spec))
    legacy = reviewed is not None and bool(
        load_review(reviewed / REPORT_FILE, load_partlist(root)).feature_labels_to_check()
    )
    return pinned_prompt(root, kind, tool, spec, clones, reviewed, legacy_features=legacy)


# These revisions predate the required-ID checklist. Only a set that ships the
# original task templates can replay them. New runs always use the current templates.
PRE_CHECKLIST = frozenset(
    {
        "0331113b34b8b8a4f760633756ef5d174c011451",
        "4a4fff91da5adea9530eacea5217cbc18866ce63",
        "fe57b248406f17f760e47db00e0860ab91d1d174",
    }
)

# These releases used the separate chapter skills before the draft check was added.
# Replay their exact rules without relaxing the prompt or first-message comparison.
PRE_DRAFT_CHECK = frozenset(
    {
        "a8e78e084cb3a95cbf985921b6654b61a8377c3a",
        "dc38e08e4b36852ebc0ea80ca28eabf5129d0148",
        "8dfa4d1e57f23fe71480732de654c2536a3b95c5",
        "ba5564aad56efb8e62c5ce2234b36295e47a78ea",
        "2036dba33e4553eb48e025291081793b5b31b7a3",
    }
)


def pinned_prompt(  # noqa: PLR0913 (replay needs both the revision and report format)
    root: Path,
    kind: PromptKind,
    tool: str,
    run_spec: Run,
    clones: tuple[Clone, ...],
    reviewed: Path | None = None,
    *,
    skill_commit: str | None = None,
    legacy_features: bool = False,
) -> str:
    """Render from resolved component identities, including on hosts without checkouts."""
    run = run_spec.id
    if (kind == "adversary") != (reviewed is not None):
        msg = "an adversary prompt needs the reviewed run, and a review prompt none"
        raise QpdaError(msg)
    templates = root / PROMPTS_DIR
    historical = skill_commit in PRE_CHECKLIST and (templates / "pre-checklist").is_dir()
    skill = root / SKILLS_DIR / SKILL_NAMES[kind]
    if legacy_features:
        skill = root / SKILLS_DIR / "legacy" / SKILL_NAMES[kind]
        if not historical:
            templates = skill
    if historical:
        templates /= "pre-checklist"
    template_path = templates / PROMPT_FILES[kind]
    if not template_path.is_file():
        msg = f"{template_path}: file not found"
        raise QpdaError(msg)
    task = (
        template_path.read_text(encoding="utf-8")
        .replace("{tool}", tool)
        .replace("{run}", run)
        .replace("{components}", components_block(clones))
    )
    rules = _without_front_matter(_read(skill / "SKILL.md"))
    if skill_commit in PRE_DRAFT_CHECK:
        rules = rules.partition("\n## Validate the draft\n")[0]
    parts = [
        _part("# Task", task),
        _part(RULES, rules),
        *([] if historical else [_required_standard_ids(run_spec)]),
        _standards(root, run_spec),
        *([_part("# Feature rows", feature_rows(run_spec, "##"))] if legacy_features else []),
        _part("# Report template", _read(skill / TEMPLATE_FILES[kind])),
    ]
    if reviewed is not None:
        parts += _reviewed_run(root, tool, run, reviewed)
    return "\n\n".join(parts) + "\n"


def write_prompts(root: Path, folder: Path, set_id: str | None = None) -> list[Path]:
    """Write the review prompt of every tool and run to ``<folder>/<tool>/<run>.md``.

    Each tool gets the runs of its chapters. The prompts can be read before a review grid; the
    runner renders the same text at the start of each review.

    Returns:
        The files written.

    Raises:
        QpdaError: As :func:`render_prompt`, for example if a tool has no clones yet.
    """
    written: list[Path] = []
    for entry, run in load_registry(root).select(set_id):
        path = folder / entry.tool / f"{run.id}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_prompt(root, "review", entry.tool, run.id), encoding="utf-8")
        written.append(path)
    return written


def _read(path: Path) -> str:
    if not path.is_file():
        msg = f"{path}: file not found"
        raise QpdaError(msg)
    return path.read_text(encoding="utf-8")


def _part(heading: str, content: str) -> str:
    return f"{heading}\n\n{content.strip()}"


def _fenced(content: str, language: str) -> str:
    """Return ``content`` in a code fence longer than any run of backticks in it."""
    longest = max((len(run) for run in re.findall(r"`+", content)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{language}\n{content.strip()}\n{fence}"


def _without_front_matter(content: str) -> str:
    if not content.startswith("---\n"):
        return content
    end = content.index("\n---\n", 4)
    return content[end + len("\n---\n") :]


def _required_standard_ids(run: Run) -> str:
    """List the IDs checked by the report validator, with parents and sub-items at one level."""
    codes = run.standard_codes()
    instructions = (
        f"The review needs one verdict per ID ({len(codes)} in total). "
        "Count parent standards and sub-items separately."
    )
    items = "\n".join(f"- `{code}`" for code in codes)
    return _part("# Required standard IDs", f"{instructions}\n\n{items}")


def _standards(root: Path, run: Run) -> str:
    """Return the Standards part: the chapter's intro, then each of the run's sections in full."""
    text = read_chapter(root, run.chapter.path())
    blocks = [f"# Standards: {run.chapter.title}", text.intro()]
    for section in run.sections:
        index = next(i for i, found in enumerate(text.sections) if found.line == section.line())
        blocks += [f"## {section.id} {section.title}", text.section(index)]
    return "\n\n".join(block for block in blocks if block)


def _reviewed_run(root: Path, tool: str, run: str, reviewed: Path) -> list[str]:
    report = reviewed / REPORT_FILE
    review = load_review(report, load_partlist(root))
    if (review.tool, review.run) != (tool, run):
        msg = f"{report}: reviews {review.tool}/{review.run}, not {tool}/{run}"
        raise QpdaError(msg)
    scope = {
        "reviewed_report": {"harness": review.harness, "model": review.model},
        "standard_codes": [verdict.standard for verdict in review.verdicts],
        "feature_labels": sorted(review.feature_labels_to_check()),
    }
    calls = tool_calls(reviewed / SESSION_FILE)
    return [
        _part("# Reviewed report", _fenced(report.read_text(encoding="utf-8"), "markdown")),
        _part("# Prompt check", _fenced(check_prompt(reviewed).summary(), "text")),
        _part("# Scope", _fenced(json.dumps(scope, ensure_ascii=False, indent=2), "json")),
        _part(
            "# Session digest",
            f"The review session's {len(calls)} tool calls, one per line.\n\n"
            + _fenced("\n".join(calls), "text"),
        ),
    ]
