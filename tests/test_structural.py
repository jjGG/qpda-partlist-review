"""Language parsers only see data. An overlap is a hint, never a verdict."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

from qpda_partlist_review.clones import Clone
from qpda_partlist_review.structural import inspect_claims
from support import REPO_ROOT, make_executable

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

PIN = Clone("lib", "https://example.org/lib", "v1", "a" * 40)
PREFIX = f"{PIN.repository}/blob/{PIN.commit}/"


def test_static_ranges(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "lib"
    source.mkdir()
    files = {
        "lib.py": """raise RuntimeError("must not run")
class Export:
    @staticmethod
    def save(format="csv"):
        if format == "csv":
            raise NotImplementedError
    async def other(self): pass
""",
        "test_lib.py": "assert True",
        "README.md": "Supports CSV export",
        "lib.cc": "// nothing",
        "bad.py": "def (",
        "impl.R": """stop("must not run")
save <- function(x) UseMethod("save")
save.table <- function(x) write.csv(x)
setMethod("save", "matrix", function(x) print(x))
""",
    }
    for path, body in files.items():
        (source / path).write_text(body)
    if not shutil.which("Rscript"):
        make_executable(tmp_path, "Rscript", r"printf 'save\t2\t2\nsave.table\t3\t3\nsave\t4\t4\n'")
        monkeypatch.setenv("PATH", str(tmp_path))
    paths = [
        "lib.py#L5",
        "lib.py#L7",
        "lib.py#L3-L7",
        "lib.py#L1",
        "test_lib.py#L1",
        "README.md#L1",
        "lib.cc#L1",
        "bad.py#L1",
        "lib.py#L9",
        "impl.R#L3",
        "impl.R#L4",
    ]
    claims = {
        "features:1": {"call": "Export.save()", "evidence": " ".join(PREFIX + p for p in paths)}
    }
    result = inspect_claims(REPO_ROOT, tmp_path, (PIN,), claims)["features:1"]
    assert [result[PREFIX + p].split()[0] for p in paths] == [
        "match",
        "mismatch",
        "ambiguous",
        "unresolved",
        "test",
        "documentation",
        "unsupported",
        "unresolved",
        "Requested",
        "match",
        "match",
    ]
    assert "save.table L3-L3" in result[PREFIX + "impl.R#L3"]
