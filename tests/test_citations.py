"""Tests for the local citation checks shared by the review skills."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from qpda_partlist_review.citations import check_report_citations, citation_error
from qpda_partlist_review.clones import Clone
from qpda_partlist_review.errors import QpdaError

if TYPE_CHECKING:
    from pathlib import Path

PIN = Clone("pkg", "https://github.com/org/pkg.git", "1.0", "a" * 40)
PREFIX = f"https://github.com/org/pkg/blob/{PIN.commit}/"


def test_chapter_draft_reports_all_bad_locations(tmp_path: Path) -> None:
    package = tmp_path / "src/pkg"
    package.mkdir(parents=True)
    (package / "API file").write_text("first\nlast")
    url = PREFIX + "API%20file"
    report = tmp_path / "report.md"
    report.write_text(
        f'evidence: "{url}#L2-L23"\n[docs]({url})\n[code]({url}#L1-L2)\n'
        f"See {PREFIX}missing#L1.\n{url.replace(PIN.commit, 'main')}#L1\n"
    )
    with pytest.raises(QpdaError) as error:
        check_report_citations(report, (PIN,), package.parent)
    lines = str(error.value).splitlines()
    assert len(lines) == 4
    assert "line 1:" in lines[0]
    assert "2 lines" in lines[0]
    assert "line 2:" in lines[1]
    assert "#Lstart" in lines[1]
    assert "line 4:" in lines[2]
    assert "No such source file" in lines[2]
    assert "line 5:" in lines[3]
    assert "commit" in lines[3]
    report.write_text(f"[docs]({url}#L1-L2) and {url}#L2.\n")
    check_report_citations(report, (PIN,), package.parent)


def test_link_cannot_escape_the_component(tmp_path: Path) -> None:
    (tmp_path / "pkg").mkdir()
    other = tmp_path / "private"
    other.write_text("not source")
    (tmp_path / "pkg/link").symlink_to(other)
    assert citation_error((PIN,), PREFIX + "link#L1", tmp_path)
    assert citation_error((PIN,), PREFIX + "%2E%2E/private#L1", tmp_path)
    assert citation_error((PIN,), PREFIX + "/private#L1", tmp_path)
