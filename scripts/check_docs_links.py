"""Check that the README's and the guides' relative links resolve and every guide is in the nav."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
EXTERNAL = ("http://", "https://", "mailto:")
AGENT_FILES = frozenset({"AGENTS.md", "CLAUDE.md", "GEMINI.md"})


def problems() -> list[str]:
    """Return one line per broken relative link and per guide missing from the navigation."""
    guides = sorted(
        page for page in (REPO_ROOT / "docs").glob("*.md") if page.name not in AGENT_FILES
    )
    found = [
        f"{page.relative_to(REPO_ROOT)}: {target}"
        for page in [REPO_ROOT / "README.md", *guides]
        for target in LINK.findall(page.read_text(encoding="utf-8"))
        if not target.startswith(EXTERNAL) and not (page.parent / target).exists()
    ]
    navigation = (REPO_ROOT / "docs" / "mkdocs.yml").read_text(encoding="utf-8")
    found.extend(
        f"docs/mkdocs.yml: {page.name} is not in the navigation"
        for page in guides
        if f": {page.name}" not in navigation
    )
    return found


def main() -> None:
    """Print every problem and exit non-zero if there is one."""
    found = problems()
    for line in found:
        print(line)
    if found:
        sys.exit(1)


if __name__ == "__main__":
    main()
