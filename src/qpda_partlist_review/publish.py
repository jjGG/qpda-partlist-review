"""Build comparison results from evidence and compose local previews."""

from __future__ import annotations

import fcntl
import hashlib
import json
import shutil
from functools import partial
from html import escape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from loguru import logger

from qpda_partlist_review.bundle import write_viewer
from qpda_partlist_review.catalog import entry, write_json
from qpda_partlist_review.directory import CATALOG, catalog
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.export import EXPORT_FILE, Json, write_export
from qpda_partlist_review.fields import integer, mapping, mappings, text
from qpda_partlist_review.portable import release_tools
from qpda_partlist_review.sets import load_registry
from qpda_partlist_review.snapshot import SNAPSHOT_DIR, archive_export
from qpda_partlist_review.workflow import set_workspace

GUIDES_SITE = Path("docs/site")
"""The Zensical build of the guides and report pages, relative to the repository root."""

PUBLISHED_SITE = Path("build/site")
"""Default folder of the published site, relative to the repository root."""

DATA_DIR = "data"
"""Folder of the export in the published site."""

DOCS_DIR = "docs"
"""Folder of the guides and report pages in the published site."""

ROUNDS_DIR = "rounds"
"""Folder of the review rounds' zips and their index page in the published site."""

ROUND_ZIPS = "qpdac-reviews-*.zip"
"""Names of the zips ``qpdac snapshot`` writes."""

VIEW_PORT = 8102
"""Port of ``qpdac view``."""


def publish_site(root: Path, site: Path, *, history: Path | None = None) -> Path:
    """Write the viewer, the export, the guides and the round zips into ``site``.

    The viewer goes to ``site``, the export to ``site/data``, the guides to ``site/docs`` and
    the round zips of ``build/snapshots/`` to ``site/rounds``.

    Args:
        root: Repository root.
        site: Folder to write; it must be empty or not exist.
        history: Persistent folder for versions of this comparison across rounds.

    Returns:
        The site folder.

    Raises:
        QpdaError: If ``site`` is not empty, the viewer is not built, or the guides are not
            built.
    """
    if site.exists() and any(site.iterdir()):
        msg = f"publish into an empty folder: {site}"
        raise QpdaError(msg)
    write_viewer(site)
    write_results(root, site, history or root / SNAPSHOT_DIR)
    return site


def write_results(root: Path, site: Path, history: Path) -> None:
    """Write a comparison from one frozen workspace, without any viewer files."""
    guides = root / GUIDES_SITE
    if not (guides / "index.html").is_file():
        msg = f"no guides in {guides}: run qpdac site, then the Zensical build"
        raise QpdaError(msg)
    write_export(root, site / DATA_DIR)
    shutil.copytree(guides, site / DOCS_DIR)
    publish_versions(root, site, history)


def _version_entry(path: Path, current: Path | None, export: Path) -> Json:
    """Offer the exact JSON from each ZIP, including archives from earlier export formats."""
    with ZipFile(path) as archive:
        raw = archive.read(EXPORT_FILE)
        names = archive.namelist()
        tools = release_tools(archive)
    data = mapping(json.loads(raw), EXPORT_FILE)
    generated = text(mapping(data["build"], "build"), "generated", "build")
    document = path.with_suffix(".json")
    document.write_bytes(raw)
    active = current is not None and path.name == current.name
    if active:
        export.write_bytes(raw)
    with path.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    extra = [row for row, _ in mappings(data, "supplementary", EXPORT_FILE, optional=True)]
    return {
        "generated": generated,
        "current": active,
        "zip": path.name,
        "json": document.name,
        "bytes": path.stat().st_size,
        "sha256": checksum,
        "reviews": sum(name.endswith("/report.md") for name in names) - len(extra),
        "supplementary": extra,
        "scans": sum(name.endswith("/features.md") for name in names),
        "checks": sum(name.endswith("/adversary.md") for name in names),
        "tools": tools,
    }


def _write_releases(folder: Path, history: Path, versions: list[Json]) -> None:
    """Number each set independently and keep the number when older ZIPs arrive later."""
    history.mkdir(parents=True, exist_ok=True)
    with (history / "releases.txt").open("a+", encoding="utf-8") as ledger:
        fcntl.flock(ledger, fcntl.LOCK_EX)
        ledger.seek(0)
        numbers = {name: index for index, name in enumerate(ledger.read().splitlines(), 1)}
        for item in sorted(versions, key=lambda v: (str(v["generated"]), str(v["zip"]))):
            name = text(item, "zip", "versions.json")
            if name not in numbers:
                numbers[name] = len(numbers) + 1
                ledger.write(name + "\n")
            item["release"] = numbers[name]
        ledger.flush()
    versions.sort(key=lambda item: integer(item, "release", "versions.json"), reverse=True)
    (folder / "versions.json").write_text(json.dumps(versions, indent=2) + "\n", encoding="utf-8")


def publish_versions(root: Path, site: Path, history: Path) -> None:
    """Keep review data across viewer builds and expose one version list per comparison."""
    export = site / DATA_DIR / EXPORT_FILE
    data = mapping(json.loads(export.read_text(encoding="utf-8")), EXPORT_FILE)
    history.mkdir(parents=True, exist_ok=True)
    for old in (root / SNAPSHOT_DIR).glob(ROUND_ZIPS):
        if not (history / old.name).exists():
            shutil.copy2(old, history / old.name)
    current = (
        archive_export(root, history, data)
        if data["reviews"] or data.get("feature_scans")
        else None
    )
    folder = site / ROUNDS_DIR
    folder.mkdir(exist_ok=True)
    versions: list[Json] = []
    for path in sorted(history.glob(ROUND_ZIPS)):
        copy = folder / path.name
        shutil.copy2(path, copy)
        versions.append(_version_entry(copy, current, export))
    _write_releases(folder, history, versions)
    zips = [folder / str(item["zip"]) for item in versions]
    (folder / "index.html").write_text(_rounds_page(zips), encoding="utf-8")


def _rounds_page(zips: list[Path]) -> str:
    items = "\n".join(
        f'<li><a href="{escape(path.name)}">{escape(path.name)}</a>, '
        f"{path.stat().st_size / 1e6:.0f} MB</li>"
        for path in zips
    )
    listing = f"<ul>\n{items}\n</ul>" if zips else "<p>No review round archived yet.</p>"
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>QPDAC review rounds</title></head>
<body>
<h1>QPDAC review rounds</h1>
<p>Each zip holds one review round: the reports, adversary reviews, prompts, run records and agent sessions of the compared tools, the export <code>qpdac.json</code> and a README. They are released under CC-BY 4.0; source code quoted in them keeps the licence of the tool it comes from.</p>
{listing}
<p><a href="../">Back to the comparison</a></p>
</body>
</html>
"""  # noqa: E501 (page text, one paragraph per line)


def serve(site: Path, host: str = "127.0.0.1", port: int = VIEW_PORT) -> None:
    """Serve ``site`` as files until interrupted.

    Raises:
        QpdaError: If ``site`` holds no published site.
    """
    if not (site / "index.html").is_file():
        msg = f"no published site in {site}: run make docs"
        raise QpdaError(msg)
    handler = partial(SimpleHTTPRequestHandler, directory=str(site))
    with ThreadingHTTPServer((host, port), handler) as server:
        logger.info("Serving {} at http://{}:{}/", site, host, port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


def import_history(root: Path) -> None:
    """Explicitly index local exports that predate numbered archives."""
    for group in load_registry(root).sets:
        source = root / "output" / group.id / "site"
        if not source.exists():
            continue
        history = root / "output/versions" / group.id
        manifest = source / ROUNDS_DIR / "versions.json"
        if not manifest.is_file():
            with set_workspace(root, group.id) as work:
                publish_versions(work, source, history)
        else:
            rows: list[Json] = json.loads(manifest.read_bytes())
            if any("release" not in item or "tools" not in item for item in rows):
                for item in rows:
                    with ZipFile(manifest.parent / str(item["zip"])) as archive:
                        item["tools"] = release_tools(archive)
                _write_releases(manifest.parent, history, rows)


def publish_sets(root: Path) -> Path:
    """Compose a local preview without ever updating saved results or ledgers."""
    groups = sorted(load_registry(root).sets, key=lambda group: not group.is_default)
    site = root / PUBLISHED_SITE
    site.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=site.parent) as tmp:
        staging = Path(tmp) / "site"
        write_viewer(staging, "preview")
        entries: list[Json] = []
        for group in groups:
            source = root / "output" / group.id / "site"
            if not source.exists() and not (site / "sets" / group.id).exists():
                continue
            if not (source / DATA_DIR / EXPORT_FILE).is_file():
                msg = f"Missing published results for {group.id}. Run qpdac build-site."
                raise QpdaError(msg)
            if not (source / ROUNDS_DIR / "versions.json").is_file():
                msg = f"Unindexed results for {group.id}. Run qpdac import-history."
                raise QpdaError(msg)
            target = staging / "sets" / group.id
            for name in (DATA_DIR, DOCS_DIR, ROUNDS_DIR):
                shutil.copytree(source / name, target / name)
            (target / "index.html").write_text(
                '<meta http-equiv="refresh" '
                f'content="0; url=../../#/overview?set={escape(group.id)}">',
                encoding="utf-8",
            )
            entries.append(entry(target, group.id, f"sets/{group.id}/", verify=False))
        write_json(staging / CATALOG, catalog("preview", entries))
        if site.exists():
            site.rename(Path(tmp) / "previous")
        staging.rename(site)
    return site
