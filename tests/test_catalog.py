"""Public catalog contract and release inventory validation."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from zipfile import ZipFile

import jsonschema
import pytest

from qpda_partlist_review.bundle import sha256
from qpda_partlist_review.catalog import catalog, check_id, entry, write_json
from qpda_partlist_review.errors import QpdaError
from support import REPO_ROOT

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("name", ["current", "../bad", "@generation", "", "/etc"])
def test_reserved_paths(name: str) -> None:
    with pytest.raises(QpdaError, match="Invalid comparison ID"):
        check_id(name)


def test_public_catalog(tmp_path: Path) -> None:
    group = {"id": "qpda", "title": "Proteomics"}
    path = tmp_path / "data/qpdac.json"
    write_json(path, {"format": 10, "sets": [group], "reviews": []})
    write_json(tmp_path / "rounds/versions.json", [])
    with pytest.raises(QpdaError, match="Missing guides"):
        entry(tmp_path, "qpda", "sets/qpda/", verify=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/index.html").touch()
    record = entry(tmp_path, "qpda", "sets/qpda/", verify=True)
    result = catalog("preview", [record])
    schema = json.loads((REPO_ROOT / "schema/catalog.schema.json").read_bytes())
    jsonschema.validate(result, schema)
    assert record["release"] is None
    assert result["default"] == "qpda"
    with pytest.raises(QpdaError, match="Missing comparison"):
        entry(tmp_path, "other", "sets/other/", verify=True)
    write_json(
        path,
        {
            "format": 10,
            "sets": [group],
            "reviews": [{"report": "reviews/missing.md", "adversaries": list[object]()}],
        },
    )
    with pytest.raises(QpdaError, match="Missing current release"):
        entry(tmp_path, "qpda", "sets/qpda/", verify=True)
    write_json(
        path,
        {
            "format": 10,
            "sets": [group],
            "reviews": list[object](),
            "supplementary": [{"report": "reviews/missing.md"}],
        },
    )
    with pytest.raises(QpdaError, match="Missing evidence"):
        entry(tmp_path, "qpda", "sets/qpda/", verify=True)


def test_feature_evidence(tmp_path: Path) -> None:
    directory = tmp_path / "docs/reviews/tool"
    data: dict[str, object] = {
        "format": 11,
        "sets": [{"id": "qpda", "title": "Proteomics"}],
        "reviews": [],
        "feature_scans": [
            {
                "report": "reviews/tool/features.md",
                "adversaries": [{"report": "reviews/tool/adversary/check/adversary.md"}],
            }
        ],
    }
    export = tmp_path / "data/qpdac.json"
    write_json(export, data)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/index.html").touch()
    path = tmp_path / "rounds/qpdac-reviews-check.zip"
    write_json(path.with_suffix(".json"), data)
    with ZipFile(path, "w") as archive:
        archive.write(export, "qpdac.json")
    write_json(
        path.parent / "versions.json",
        [
            {
                "current": True,
                "release": 1,
                "zip": path.name,
                "sha256": sha256(path),
                "json": path.with_suffix(".json").name,
            }
        ],
    )
    with pytest.raises(QpdaError, match="Missing structural"):
        entry(tmp_path, "qpda", "sets/qpda/", verify=True)
    for name in (
        "features/index.html",
        "adversary/check/structural.json",
        "adversary/check/adversary/index.html",
    ):
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    entry(tmp_path, "qpda", "sets/qpda/", verify=True)
