"""The public catalog and integrity checks for immutable comparison releases."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING
from zipfile import ZipFile

from qpda_partlist_review.bundle import CATALOG_FORMAT, checksums, sha256
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import flag, integer, mapping, mappings, text

if TYPE_CHECKING:
    from qpda_partlist_review.export import Json

CATALOG = "sets/current/catalog.json"


def require(condition: bool, message: str) -> None:
    """Reject an invalid candidate before it can affect publication."""
    if not condition:
        raise QpdaError(message)


def check_id(name: str) -> None:
    """Keep aliases inside the sets directory, separate from the active pointer."""
    require(
        bool(re.fullmatch("[a-z][a-z0-9_-]*", name)) and name != "current",
        f"Invalid comparison ID {name!r}",
    )


def read_object(path: Path) -> Json:
    """Read a required JSON object."""
    return mapping(json.loads(path.read_bytes()), str(path))


def versions(folder: Path) -> list[Json]:
    """Read the release ledger, in ascending order."""
    path = folder / "rounds/versions.json"
    data = json.loads(path.read_bytes())
    rows = [row for row, _ in mappings({"versions": data}, "versions", str(path))]
    return sorted(rows, key=lambda row: integer(row, "release", str(path)))


def tree_digest(folder: Path) -> str:
    """Identify the exact files, including guides and download metadata."""
    return hashlib.sha256(json.dumps(checksums(folder), sort_keys=True).encode()).hexdigest()


def _check_downloads(folder: Path, rows: list[Json], export: Path) -> None:
    rounds = folder / "rounds"
    names: set[str] = set()
    for number, row in enumerate(rows, 1):
        name = text(row, "zip", "versions")
        require(
            bool(re.fullmatch(r"qpdac-reviews-[\w.-]+\.zip", name)) and name not in names,
            f"Invalid archive name {name}",
        )
        names.add(name)
        path = rounds / name
        require(
            row["release"] == number and sha256(path) == row["sha256"],
            f"Release number or checksum mismatch for {name}",
        )
        document = path.with_suffix(".json")
        with ZipFile(path) as archive:
            raw = archive.read("qpdac.json")
        require(
            row["json"] == document.name and raw == document.read_bytes(),
            f"Archive JSON mismatch for {name}",
        )
        require(not row["current"] or raw == export.read_bytes(), f"Wrong active export for {name}")
    require(names == {p.name for p in rounds.glob("*.zip")}, "Unlisted archive in release")


def _check_evidence(folder: Path, data: Json) -> None:
    rows = mappings(data, "reviews", "export")
    checks = [pair for row, where in rows for pair in mappings(row, "adversaries", where)]
    for key in ("feature_scans", "supplementary"):
        rows.extend(mappings(data, key, "export", optional=True))
    for scan, where in mappings(data, "feature_scans", "export", optional=True):
        for check, location in mappings(scan, "adversaries", where, optional=True):
            checks.append((check, location))
            path = Path(text(check, "report", location)).with_name("structural.json")
            require(
                path.is_relative_to("reviews")
                and ".." not in path.parts
                and (folder / "docs" / path).is_file(),
                f"Missing structural evidence for {path}",
            )
    for row, where in rows + checks:
        report = Path(text(row, "report", where))
        page = folder / "docs" / report.with_suffix("") / "index.html"
        require(
            report.is_relative_to("reviews") and ".." not in report.parts and page.is_file(),
            f"Missing evidence page for {report}",
        )


def entry(folder: Path, name: str, url: str, *, verify: bool) -> Json:
    """Describe one result. Verify all evidence and downloads before public activation."""
    check_id(name)
    export = folder / "data/qpdac.json"
    data = read_object(export)
    groups = {s["id"]: s for s, _ in mappings(data, "sets", "export")}
    require(name in groups, f"Missing comparison {name} in export")
    rows = versions(folder)
    active = [row["release"] for row in rows if flag(row, "current", "versions")]
    require(len(active) <= 1, "Multiple current releases")
    if verify:
        require(
            bool(active) or not (data["reviews"] or data.get("feature_scans")),
            "Missing current release for reviewed data",
        )
        require((folder / "docs/index.html").is_file(), "Missing guides")
        _check_downloads(folder, rows, export)
        _check_evidence(folder, data)
    return {
        "id": name,
        "title": text(groups[name], "title", "comparison"),
        "format": integer(data, "format", "export"),
        "release": next(iter(active), None),
        "folder": url,
        "sha256": sha256(export),
        "digest": tree_digest(folder),
    }


def catalog(generation: str, entries: list[Json]) -> Json:
    """Keep the default first, regardless of when each set was refreshed."""
    require(bool(entries), "No published comparisons. Run qpdac build-site first.")
    return {
        "format": CATALOG_FORMAT,
        "generation": generation,
        "default": entries[0]["id"],
        "sets": entries,
    }


def write_json(path: Path, data: object) -> None:
    """Write a stable UTF-8 manifest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
