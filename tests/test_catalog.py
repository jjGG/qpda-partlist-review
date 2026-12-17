"""Public catalog contract and release inventory validation."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import jsonschema
import pytest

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
