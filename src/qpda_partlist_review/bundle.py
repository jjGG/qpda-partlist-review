"""Build the static MethodMark artifact using only packaged resources and the standard library."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from qpda_partlist_review.directory import CATALOG_FORMAT, WEB_FORMATS
from qpda_partlist_review.errors import QpdaError

WEB_ROOT = Path(__file__).parent / "viewer" / "web"

_LAUNCHER = """\
import sys
from pathlib import Path
from qpda_partlist_review.errors import QpdaError
from qpda_partlist_review.portable import serve_archives

try:
    serve_archives(tuple(Path(name) for name in sys.argv[1:]))
except (OSError, QpdaError) as error:
    sys.exit(str(error))
"""


def _viewer_zip(site: Path) -> None:
    """Build a reproducible Python ZIP application without bundling comparison data."""
    package = WEB_ROOT.parent.parent
    sources = [
        package / name for name in ("__init__.py", "directory.py", "errors.py", "portable.py")
    ]
    sources.extend(path for path in sorted(WEB_ROOT.parent.rglob("*")) if path.is_file())
    with ZipFile(site / "qpdac-viewer.zip", "w") as archive:
        archive.writestr(ZipInfo("__main__.py"), _LAUNCHER, compress_type=ZIP_DEFLATED)
        for path in sources:
            entry = ZipInfo(path.relative_to(package.parent).as_posix())
            archive.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED)


def sha256(path: Path) -> str:
    """Hash a file without loading an entire evidence archive into memory."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_viewer(site: Path, revision: str = "") -> None:
    """Write standalone assets, optionally configuring the entry point for a catalog."""
    if not (WEB_ROOT / "index.html").is_file():
        msg = f"no viewer in {WEB_ROOT}: run make build-web"
        raise QpdaError(msg)
    shutil.copytree(WEB_ROOT, site, dirs_exist_ok=True)
    _viewer_zip(site)
    if revision:
        index = site / "index.html"
        page = index.read_text(encoding="utf-8").replace(
            "<qpdac-app>", f'<qpdac-app data-viewer="{revision}">'
        )
        index.write_text(page, encoding="utf-8")


def checksums(folder: Path) -> dict[str, str]:
    """Inventory every payload file by relative path."""
    return {
        p.relative_to(folder).as_posix(): sha256(p)
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def build_viewer(artifact: Path, revision: str) -> str:
    """Package a viewer for a single commit and return its external trust anchor."""
    if not re.fullmatch("[0-9a-f]{40}", revision):
        msg = "Expected a full Git commit SHA"
        raise QpdaError(msg)
    artifact.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        site = Path(tmp)
        write_viewer(site, revision)
        files = checksums(site)
        manifest = {
            "commit": revision,
            "catalog": CATALOG_FORMAT,
            "formats": WEB_FORMATS,
            "files": files,
        }
        with ZipFile(artifact, "w") as archive:
            archive.writestr(ZipInfo("viewer.json"), json.dumps(manifest, sort_keys=True))
            for name in files:
                archive.writestr(
                    ZipInfo(name), (site / name).read_bytes(), compress_type=ZIP_DEFLATED
                )
    return sha256(artifact)
