"""The published site: viewer, export, guides and the review rounds' zips.

The viewer sits at the root, the export in ``data/``, the guides in ``docs/`` and the review
rounds' zips in ``rounds/``.

The folder holds only files, so any plain file server serves it; ``qpdac view`` serves it
locally and ``qpdac deploy`` copies it to the web host.
"""

from __future__ import annotations

import shutil
from functools import partial
from html import escape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from loguru import logger

from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.export import write_export
from qpda_partlist_review.sets import load_registry
from qpda_partlist_review.snapshot import SNAPSHOT_DIR

WEB_ROOT = Path(__file__).parent / "viewer" / "web"
"""The built viewer, which ``make build-web`` copies here from ``viewer/``."""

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


def _write_site_zip(site: Path) -> None:
    """Archive the finished public tree outside it so the ZIP cannot include itself."""
    with TemporaryDirectory(dir=site.parent) as tmp:
        download = Path(tmp) / "qpdac-site.zip"
        with ZipFile(download, "w", ZIP_DEFLATED) as archive:
            for path in sorted(site.rglob("*")):
                if path.is_file():
                    archive.write(path, Path("site") / path.relative_to(site))
        download.replace(site / download.name)


def publish_site(root: Path, site: Path, *, include_zip: bool = True) -> Path:
    """Write the viewer, the export, the guides and the round zips into ``site``.

    The viewer goes to ``site``, the export to ``site/data``, the guides to ``site/docs`` and
    the round zips of ``build/snapshots/`` to ``site/rounds``.

    Args:
        root: Repository root.
        site: Folder to write; it must be empty or not exist.
        include_zip: Skip the download for intermediate rounds of a combined site.

    Returns:
        The site folder.

    Raises:
        QpdaError: If ``site`` is not empty, the viewer is not built, or the guides are not
            built.
    """
    if site.exists() and any(site.iterdir()):
        msg = f"publish into an empty folder: {site}"
        raise QpdaError(msg)
    if not (WEB_ROOT / "index.html").is_file():
        msg = f"no viewer in {WEB_ROOT}: run make build-web"
        raise QpdaError(msg)
    guides = root / GUIDES_SITE
    if not (guides / "index.html").is_file():
        msg = f"no guides in {guides}: run qpdac site, then the Zensical build"
        raise QpdaError(msg)
    shutil.copytree(WEB_ROOT, site, dirs_exist_ok=True)
    write_export(root, site / DATA_DIR)
    shutil.copytree(guides, site / DOCS_DIR)
    _copy_rounds(root / SNAPSHOT_DIR, site / ROUNDS_DIR)
    if include_zip:
        _write_site_zip(site)
    return site


def _copy_rounds(snapshots: Path, folder: Path) -> None:
    """Copy the round zips into ``folder`` with an index page listing them, newest first."""
    zips = sorted(snapshots.glob(ROUND_ZIPS), reverse=True)
    folder.mkdir()
    for path in zips:
        shutil.copy2(path, folder / path.name)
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


def publish_sets(root: Path) -> Path:
    """Assemble the viewer from separately built rounds. Preserve the last good site on failure."""
    groups = sorted(load_registry(root).sets, key=lambda group: not group.is_default)
    site = root / PUBLISHED_SITE
    site.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=site.parent) as tmp:
        staging = Path(tmp) / "site"
        shutil.copytree(WEB_ROOT, staging)
        ids: list[str] = []
        for group in groups:
            source = root / "output" / group.id / "site"
            if not source.exists() and not (site / "sets" / group.id).exists():
                continue
            if not (source / DATA_DIR / "qpdac.json").is_file():
                msg = f"Missing published results for {group.id}. Run qpdac build-site."
                raise QpdaError(msg)
            ids.append(group.id)
            target = staging / "sets" / group.id
            for name in (DATA_DIR, DOCS_DIR, ROUNDS_DIR):
                shutil.copytree(source / name, target / name)
            # The documentation and archive index link back to their parent.
            (target / "index.html").write_text(
                '<meta http-equiv="refresh" '
                f'content="0; url=../../#/overview?set={escape(group.id)}">',
                encoding="utf-8",
            )
        index = staging / "index.html"
        index.write_text(
            index.read_text(encoding="utf-8").replace(
                "<qpdac-app>", f'<qpdac-app data-sets="{escape(" ".join(ids))}">'
            ),
            encoding="utf-8",
        )
        _write_site_zip(staging)
        if site.exists():
            site.rename(Path(tmp) / "previous")
        staging.rename(site)
    return site
