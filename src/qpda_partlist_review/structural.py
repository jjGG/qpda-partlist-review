"""Advisory source ranges for feature citations. Never import reviewed code."""

from __future__ import annotations

import ast
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote

from qpda_partlist_review.citations import citation_error

if TYPE_CHECKING:
    from qpda_partlist_review.clones import Clone
    from qpda_partlist_review.features import Row

type Definition = tuple[str, int, int]
_LINK = re.compile(r"https?://[^\s#]+#L(\d+)(?:-L(\d+))?")
_WORD = re.compile(r"[\w.]+")
SKILL = Path("skills/qpdac-feature-adversary")


def _definitions(root: Path, path: Path) -> list[Definition]:
    if path.suffix == ".py":
        tree = ast.parse(path.read_bytes())
        return [
            (
                node.name,
                min(d.lineno for d in [node, *node.decorator_list]),
                node.end_lineno or node.lineno,
            )
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
    command = [
        "Rscript",
        "--vanilla",
        "--default-packages=NULL",
        str(root / SKILL / "functions.R"),
        str(path),
    ]
    result = subprocess.run(  # noqa: S603 (fixed parser script with filename argument)
        command, capture_output=True, text=True, timeout=15, check=True
    )
    return [
        (name, int(start), int(end))
        for name, start, end in (line.split("\t") for line in result.stdout.splitlines())
    ]


def _compare(path: Path, definitions: list[Definition], call: str, start: int, end: int) -> str:
    names = set(_WORD.findall(call))
    names.update(name.rsplit(".", 1)[-1] for name in list(names))
    overlap = [(name, a, b) for name, a, b in definitions if a <= end and start <= b]
    if not overlap or not names:
        return "unresolved"
    hits = [
        name
        for name, _, _ in overlap
        if name in names or (path.suffix.lower() == ".r" and name.split(".")[0] in names)
    ]
    status = "ambiguous" if len(overlap) > 1 else "match" if hits else "mismatch"
    return status + " " + ", ".join(f"{name} L{a}-L{b}" for name, a, b in overlap)


def inspect_claims(
    root: Path, source: Path, pins: tuple[Clone, ...], claims: dict[str, Row]
) -> dict[str, Row]:
    """Identify overlapping functions, caching only for this one immutable scan."""
    parse = lru_cache(maxsize=None)(_definitions)

    def inspect(link: re.Match[str], call: str) -> str:
        url = link[0]
        if problem := citation_error(pins, url, source):
            return problem
        pin = next(
            c
            for c in pins
            if url.startswith(f"{c.repository.rstrip('/').removesuffix('.git')}/blob/{c.commit}/")
        )
        path = Path(unquote(url.split(f"/blob/{pin.commit}/", 1)[1].split("#")[0]))
        if any(
            part.lower() in {"test", "tests", "testthat"} for part in path.parts
        ) or path.name.startswith("test_"):
            return "test"
        if path.suffix.lower() in {".md", ".rst", ".rd", ".rmd", ".qmd", ".ipynb"}:
            return "documentation"
        if path.suffix.lower() not in {".py", ".r"}:
            return "unsupported"
        try:
            definitions = parse(root, source / pin.name / path)
        except (SyntaxError, ValueError, OSError, subprocess.SubprocessError, RecursionError):
            return "unresolved"
        return _compare(path, definitions, call, int(link[1]), int(link[2] or link[1]))

    return {
        key: {m[0]: inspect(m, row["call"]) for m in _LINK.finditer(row["evidence"])}
        for key, row in claims.items()
    }
