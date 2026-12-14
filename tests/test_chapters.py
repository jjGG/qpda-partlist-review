"""Tests for reading a chapter document into its intro, sections and standards."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.chapters import EntryText, SectionText, read_chapter
from qpda_partlist_review.errors import QpdaError

if TYPE_CHECKING:
    from pathlib import Path

CHAPTER_WITH_CODE = """\
## Chapter {#chapter}

Intro with a [link](https://example.org/intro).

### Inputs {#inputs}

<details><summary>Note</summary>
See [the guide](https://example.org/guide) and [**S1.0**]{#S1_0}.
</details>


#### Formats

- [**S1.0**]{#S1_0} *Inputs are checked.* ([original](https://example.org/S1.0))
  - References: doi:10.0/example

```r
## a comment, not a heading
read([**x**]{#x})
```
"""
"""A chapter whose only section ends in a code fence, with every markup prompts strip."""


def test_read_chapter_splits_the_fixture_chapter(repo: Path) -> None:
    chapter = read_chapter(repo, "config/standards/qp.md")
    assert (chapter.title, chapter.line) == ("QPDA standards (synthetic)", 1)
    assert chapter.sections == (SectionText("Normalisation", 7, 22), SectionText("UI", 22, 29))
    assert chapter.entries[0] == EntryText("QP1.0", 11, 0)
    assert [entry.code for entry in chapter.entries] == [
        "QP1.0",
        "QP1.1",
        "QP1.2",
        "QP1.3",
        "QP2.0",
    ]
    assert [entry.section for entry in chapter.entries] == [0, 0, 0, 0, 1]
    assert chapter.intro() == "Synthetic chapter intro."
    assert "References" not in chapter.section(0)
    assert chapter.section(1).startswith("Interactive use, graphical or web.\n\n- **QP2.0**")


def test_section_text_strips_markup_but_keeps_code_fences(tmp_path: Path) -> None:
    (tmp_path / "chapter.md").write_text(CHAPTER_WITH_CODE, encoding="utf-8")
    chapter = read_chapter(tmp_path, "chapter.md")
    assert (chapter.title, chapter.sections) == ("Chapter", (SectionText("Inputs", 5, 21),))
    assert chapter.entries == (EntryText("S1.0", 14, 0),)
    assert chapter.intro() == "Intro with a link."
    assert chapter.section(0) == (
        "Note\n"
        "See the guide and **S1.0**.\n"
        "\n"
        "### Formats\n"
        "\n"
        "- **S1.0** *Inputs are checked.*\n"
        "\n"
        "```r\n"
        "## a comment, not a heading\n"
        "read([**x**]{#x})\n"
        "```"
    )


def test_a_missing_chapter_document_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(QpdaError, match=r"absent\.md: file not found"):
        read_chapter(tmp_path, "absent.md")


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("## One\n\n## Two\n", r"^chapter\.md:3: a second chapter heading$"),
        (
            "## One\n- [**G1.0**]{#G1_0} Too early.\n### Section\n",
            r"^chapter\.md:2: standard G1\.0 outside any section$",
        ),
        (
            "### Section\n\n- [**G1.0**]{#G1_0} Orphan.\n",
            r"^chapter\.md: no chapter heading \(##\)$",
        ),
        ("```\n## Fenced\n```\n### Section\n", r"^chapter\.md: no chapter heading \(##\)$"),
    ],
)
def test_a_malformed_chapter_document_is_rejected(
    tmp_path: Path, content: str, message: str
) -> None:
    (tmp_path / "chapter.md").write_text(content, encoding="utf-8")
    with pytest.raises(QpdaError, match=message):
        read_chapter(tmp_path, "chapter.md")
