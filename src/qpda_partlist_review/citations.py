"""Check evidence locations in a report against the sources supplied to its reviewer."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote

from qpda_partlist_review.errors import QpdaError

if TYPE_CHECKING:
    from qpda_partlist_review.clones import Clone

_LINK = re.compile(r"([^#?]+)#L([1-9]\d*)(?:-L([1-9]\d*))?")
_BLOB = re.compile(r"""https?://[^\s<>"'`]+?/blob/[^\s<>"'`]+""")


def citation_error(pins: tuple[Clone, ...], url: str, source: Path | None) -> str | None:
    """Return a correction for a bad citation. Published scans may lack local sources."""
    for pin in pins:
        prefix = f"{pin.repository.rstrip('/').removesuffix('.git')}/blob/{pin.commit}/"
        if not url.startswith(prefix):
            continue
        match = _LINK.fullmatch(url.removeprefix(prefix))
        if not match:
            return "Cite a file with #Lstart or #Lstart-Lend"
        name, start, end = match.groups()
        relative = Path(unquote(name))
        last = int(end or start)
        if relative.is_absolute() or ".." in relative.parts or last < int(start):
            return "Use a relative repository path and an increasing line range"
        return None if source is None else _check_file(source / pin.name, relative, last)
    return "Use only bare URLs at the supplied repository and commit"


def _check_file(folder: Path, relative: Path, last: int) -> str | None:
    file = folder / relative
    if not file.resolve().is_relative_to(folder.resolve()) or not file.is_file():
        return f"No such source file in {folder.name}"
    with file.open("rb") as stream:
        lines = sum(1 for _ in stream)
    if last > lines:
        return f"Requested line {last} exceeds the file length ({lines} lines)"
    return None


def check_report_citations(path: Path, pins: tuple[Clone, ...], source: Path) -> None:
    """Check explicit blob URLs in chapter drafts, including Markdown and YAML links."""
    errors: list[str] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for token in _BLOB.findall(line):
            url = token.rstrip(").,;:]")
            if problem := citation_error(pins, url, source):
                errors.append(f"{path.name} line {number}: {problem}: {url}")
    if errors:
        raise QpdaError("\n".join(errors))
