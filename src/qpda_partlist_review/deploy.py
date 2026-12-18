"""Promote immutable viewer and result releases through separate atomic pointers."""

from __future__ import annotations

import fcntl
import hashlib
import re
import shutil
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from uuid import uuid4
from zipfile import ZipFile

from qpda_partlist_review.bundle import checksums, sha256
from qpda_partlist_review.catalog import (
    entry,
    read_object,
    tree_digest,
    versions,
    write_json,
)
from qpda_partlist_review.directory import (
    CATALOG,
    CATALOG_FORMAT,
    WEB_FORMATS,
    catalog,
    check_id,
    require,
)
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.fields import items, mappings, text

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    from qpda_partlist_review.export import Json


@contextmanager
def _activation(site: Path, pointer: Path, base: str) -> Generator[None]:
    """Both publishers compare and swap under the same short lock."""
    with (site / ".activate").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        head = pointer.readlink().name if pointer.is_symlink() else "none"
        require(head == base, f"Stale release base {base}. Current is {head}")
        yield


def _public_files(folder: Path) -> None:
    """Make only the new public files readable by the unprivileged static server."""
    folder.chmod(0o755)
    for path in folder.rglob("*"):
        if not path.is_symlink():
            path.chmod(0o755 if path.is_dir() else 0o644)


def _switch(pointer: Path, target: str) -> None:
    link = pointer.with_name(f".next-{uuid4().hex}")
    link.symlink_to(target)
    link.replace(pointer)


def _compatible(index: Json, viewer: Json) -> None:
    require(index["format"] == viewer["catalog"], "Unsupported catalog format")
    supported = items(viewer, "formats", "viewer")
    for row, _ in mappings(index, "sets", "catalog"):
        check_id(text(row, "id", "catalog"))
        require(row["format"] in supported, f"Unsupported export format {row['format']}")


def _unpack(artifact: Path, target: Path, commit: str, digest: str) -> Json:
    require(bool(re.fullmatch("[0-9a-f]{40}", commit)), "Invalid viewer commit")
    with artifact.open("rb") as stream:
        require(
            hashlib.file_digest(stream, "sha256").hexdigest() == digest,
            "Viewer artifact checksum mismatch",
        )
        with ZipFile(stream) as archive:
            for name in archive.namelist():
                require(
                    bool(
                        re.fullmatch(
                            r"index\.html|viewer\.json|qpdac-viewer\.zip|assets/[\w-]+[.][\w]+",
                            name,
                        )
                    ),
                    f"Unexpected viewer file {name}",
                )
                path = target / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(archive.read(name))
    manifest = read_object(target / "viewer.json")
    files = checksums(target)
    del files["viewer.json"]
    require(
        manifest["commit"] == commit and manifest["files"] == files,
        "Viewer commit or payload mismatch",
    )
    require(
        {"index.html", "qpdac-viewer.zip"} <= files.keys() and (target / "assets").is_dir(),
        "Incomplete viewer",
    )
    return manifest


def install_viewer(site: Path, artifact: Path, commit: str, digest: str, base: str) -> None:
    """Verify an externally pinned artifact and install it without accessing review inputs."""
    ui = site / "ui"
    ui.mkdir(exist_ok=True)
    ui.chmod(0o755)
    assets = site / "assets"
    assets.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ui) as tmp:
        staged = Path(tmp) / "viewer"
        staged.mkdir()
        manifest = _unpack(artifact, staged, commit, digest)
        _public_files(staged)
        release = ui / commit
        with _activation(site, ui / "current", base):
            _compatible(read_object(site / CATALOG), manifest)
            if release.exists():
                require(checksums(release) == checksums(staged), "Conflicting viewer revision")
            else:
                staged.rename(release)
            for asset in (release / "assets").iterdir():
                link = assets / asset.name
                if link.exists():
                    require(sha256(link) == sha256(asset), "Conflicting hashed asset")
                else:
                    link.hardlink_to(asset)
            for name in ("index.html", "qpdac-viewer.zip", "viewer.json"):
                _switch(site / name, f"ui/current/{name}")
            _switch(ui / "current", commit)


def _entries(index: Json) -> dict[str, Json]:
    return {text(row, "id", where): row for row, where in mappings(index, "sets", "catalog")}


def _activate_results(site: Path, staging: Path, entries: list[Json], base: str) -> str:
    generation = staging.name
    index = catalog(generation, entries)
    sets = site / "sets"
    listing = staging / "listing"
    write_json(listing / "catalog.json", index)
    for name, row in _entries(index).items():
        check_id(name)
        (listing / name).symlink_to("../../" + text(row, "folder", "catalog"))
    _public_files(staging)
    with _activation(site, sets / "current", base):
        viewer: Json = (
            {"catalog": CATALOG_FORMAT, "formats": list(WEB_FORMATS)}
            if base == "none"
            else read_object(site / "viewer.json")
        )
        _compatible(index, viewer)
        for payload in (staging / "results").iterdir():
            payload.rename(site / "results" / payload.name)
        listing.rename(sets / generation)
        for name in _entries(index):
            _switch(sets / name, f"current/{name}")
        _switch(sets / "current", generation)
    return generation


def _stage(staging: Path, name: str) -> Path:
    check_id(name)
    return staging / "results" / f"{staging.name}-{name}"


def _describe(folder: Path, name: str) -> Json:
    return entry(folder, name, f"results/{folder.name}/", verify=True)


def seed_results(site: Path, legacy: Path) -> str:
    """Import the public site exactly once into a distinct, empty destination."""
    page = (legacy / "index.html").read_text(encoding="utf-8")
    match = re.search(r'data-sets="([^"]+)"', page)
    names = match[1].split() if match else []
    require(
        set(names) == {p.name for p in (legacy / "sets").iterdir()}
        and len(names) == len(set(names)),
        "Legacy index disagrees with published sets",
    )
    site.mkdir()
    site.chmod(0o755)
    # Cached legacy HTML must still be able to finish loading after the mount changes.
    shutil.copytree(legacy / "assets", site / "assets")
    (site / "sets").mkdir()
    (site / "results").mkdir()
    _public_files(site)
    with TemporaryDirectory(dir=site) as tmp:
        staging = Path(tmp) / f"@{uuid4().hex}"
        entries: list[Json] = []
        for name in names:
            target = _stage(staging, name)
            shutil.copytree(legacy / "sets" / name, target)
            entries.append(_describe(target, name))
        return _activate_results(site, staging, entries, "none")


def _payload(site: Path, row: Json) -> Path:
    folder = site / text(row, "folder", "catalog")
    require(
        folder.resolve().is_relative_to((site / "results").resolve())
        and tree_digest(folder) == row["digest"],
        "Result payload checksum mismatch",
    )
    return folder


def _history(previous: Path, history: Path) -> None:
    """Recreate a private working ledger solely from already published versions."""
    history.mkdir()
    with (history / "releases.txt").open("w", encoding="utf-8") as ledger:
        for item in versions(previous):
            name = text(item, "zip", "versions")
            shutil.copyfile(previous / "rounds" / name, history / name)
            ledger.write(name + "\n")


def _restore(site: Path, name: str, generation: str, target: Path, previous: Path) -> None:
    require(bool(re.fullmatch("@[0-9a-f]{32}", generation)), "Invalid generation")
    old = _entries(read_object(site / "sets" / generation / "catalog.json"))[name]
    source = _payload(site, old)
    for part in ("data", "docs"):
        shutil.copytree(source / part, target / part)
    shutil.copytree(previous / "rounds", target / "rounds")
    rows = versions(target)
    for row in rows:
        row["current"] = row["release"] == old["release"]
    write_json(target / "rounds/versions.json", rows[::-1])


def publish_result(
    site: Path, name: str, base: str, build: Callable[[Path, Path], None] | str
) -> str:
    """Publish one completed result or restore one generation while retaining later downloads."""
    check_id(name)
    index = read_object(site / CATALOG)
    require(index["generation"] == base, "Stale release base")
    entries = _entries(index)
    with TemporaryDirectory(dir=site) as tmp:
        staging = Path(tmp) / f"@{uuid4().hex}"
        target = _stage(staging, name)
        target.mkdir(parents=True)
        previous = _payload(site, entries[name]) if name in entries else None
        history = Path(tmp) / "history"
        if isinstance(build, str):
            if previous is None:
                msg = f"Cannot restore unpublished comparison {name}"
                raise QpdaError(msg)
            _restore(site, name, build, target, previous)
        else:
            if previous:
                _history(previous, history)
            build(target, history)
        (target / "index.html").write_text(
            f'<meta http-equiv="refresh" content="0; url=../../#/overview?set={name}">',
            encoding="utf-8",
        )
        entries[name] = _describe(target, name)
        if previous:
            old = versions(previous)
            new = versions(target)
            require(
                [(v["zip"], v["sha256"]) for v in old]
                == [(v["zip"], v["sha256"]) for v in new[: len(old)]],
                "Cannot replace a published release",
            )
        return _activate_results(site, staging, list(entries.values()), base)
