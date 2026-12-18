"""Open release ZIPs directly with the matching viewer, using only the standard library."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import re
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote, urlsplit
from zipfile import BadZipFile, ZipFile

from qpda_partlist_review.directory import CATALOG, WEB_FORMATS, catalog, check_id, inventory_digest
from qpda_partlist_review.errors import QpdaError

if TYPE_CHECKING:
    from pathlib import Path

_HTML = "text/html; charset=utf-8"
_TEXT = "text/plain; charset=utf-8"
_ROUTES = dict[str, tuple[str, Callable[[], bytes]]]
_EVIDENCE = re.compile(
    r"reviews/[\w.-]+/features/[\w-]+/[a-f0-9]{20}/[\w.-]+/adversary/[\w.-]+/[a-f0-9]{20}/"
    r"(?:adversary\.md|structural\.json|prompt\.md|session\.jsonl|run\.json)|"
    r"reviews/[\w.-]+/(?:features/[\w-]+/[a-f0-9]{20}/[\w.-]+/|(?:[\w.-]+/){2}(?:adversary/[\w.-]+/)?)"
    r"(?:report\.md|features\.md|adversary\.md|prompt\.md|session\.jsonl|run\.json)"
)
_MAX_FILE = 64 * 1024 * 1024


def _read(archive: ZipFile, name: str) -> bytes:
    """Limit individual reads and never extract a supplied path to disk."""
    if archive.getinfo(name).file_size > _MAX_FILE:
        msg = f"Archive entry too large: {name}"
        raise QpdaError(msg)
    return archive.read(name)


def _reviewed(archive: ZipFile) -> set[str]:
    return {
        name.split("/")[1]
        for name in archive.namelist()
        if name.endswith(("/report.md", "/features.md"))
    }


def release_tools(archive: ZipFile) -> list[str]:
    """Name only tools with archived primary reports, using the titles from that release."""
    data = json.loads(_read(archive, "qpdac.json"))
    reviewed = _reviewed(archive)
    return [tool["title"] for tool in data.get("tools", []) if tool["id"] in reviewed]


def _page(title: str, body: str) -> bytes:
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title>
<style>body{{font:16px/1.55 system-ui;color:#172333;margin:3em auto;padding:0 1em;max-width:68rem}}
a{{color:#1f4f82}}li{{padding:1em 0;border-top:1px solid #ddd}}ul{{padding:0;list-style:none}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere}}small{{color:#536477}}</style>
<h1>{escape(title)}</h1>{body}</html>""".encode()


def _report(archive: ZipFile, name: str) -> bytes:
    links = [
        f'<a href="../{label}">{label}</a>'
        for file, label in (
            ("prompt.md", "prompt.txt"),
            ("session.jsonl", "session.jsonl"),
            ("run.json", "run.json"),
        )
        if name.rsplit("/", 1)[0] + "/" + file in archive.namelist()
    ]
    report = escape(_read(archive, name).decode())
    return _page(name, " · ".join(links) + f"<pre>{report}</pre>")


def _evidence(routes: _ROUTES, base: str, archive: ZipFile, target: str) -> None:
    reports: list[str] = []
    for name in archive.namelist():
        if not _EVIDENCE.fullmatch(name):
            continue
        path = base + "docs/" + name
        if name.endswith(("report.md", "adversary.md", "features.md")):
            url = path.removesuffix(".md") + "/"
            routes[url] = _HTML, partial(_report, archive, name)
            reports.append(f'<li><a href="{url}">{escape(name)}</a></li>')
        else:
            mime = "application/json" if name.endswith("structural.json") else _TEXT
            routes[path.replace("prompt.md", "prompt.txt")] = mime, partial(_read, archive, name)
    body = (
        f'<a href="{target}">Comparison</a> · <a href="/releases/">Local releases</a>'
        "<p>This list includes all archived reports, even those omitted from the scores.</p>"
        "<ul>" + "".join(sorted(reports)) + "</ul>"
    )
    routes[base + "reports/"] = _HTML, partial(_page, "All reports", body)


@dataclass(frozen=True)
class _Release:
    """One comparison with its registry position and immutable archive mount."""

    name: str
    base: str
    order: tuple[bool, int]
    generated: str
    number: int
    entry: dict[str, object]


def _comparison(data: dict[str, Any], archive: ZipFile, filename: str) -> dict[str, Any] | None:
    """Exports include the whole registry. Only advertise the set backed by this ZIP."""
    if data["format"] == 1:
        return None
    reviewed = _reviewed(archive)
    matches: list[dict[str, Any]] = [
        group
        for group in data["sets"]
        if reviewed <= {member["tool"] for member in group["members"]}
    ]
    if len(matches) > 1:
        # A partial review can contain only tools shared by several comparisons.
        matches = [group for group in matches if filename.startswith(f"{group['id']}-")]
    return matches[0] if len(matches) == 1 else None


def _viewer(
    routes: _ROUTES, base: str, *, standalone: bool = False, legacy_label: str = ""
) -> None:
    viewer = files("qpda_partlist_review").joinpath("viewer")
    web = viewer.joinpath("web")
    build = viewer.joinpath("format-1") if legacy_label else web
    # The original and current builds share the same institutional logos.
    for bundle in (web, build) if legacy_label else (web,):
        for asset in bundle.joinpath("assets").iterdir():
            mime = mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
            routes[base + "assets/" + asset.name] = mime, asset.read_bytes
    shell = build.joinpath("index.html").read_text(encoding="utf-8")
    attributes = "data-local" if standalone else "data-local data-viewer"
    header = ""
    if legacy_label:
        header = (
            '<nav style="padding:10px 0;border-bottom:1px solid #d8dde3">'
            '<a href="/">Home</a> · <a href="/releases/">Local releases</a> · '
            f'<a href="reports/">All reports</a> · {escape(legacy_label)}</nav>'
        )
    shell = shell.replace("<body>", "<body>" + header).replace(
        "<qpdac-app>", f"<qpdac-app {attributes}>"
    )
    routes[base] = _HTML, shell.encode


def _archive_digest(path: Path) -> str:
    """Hash the compressed input without expanding the evidence or requiring Python 3.11."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(partial(stream.read, 1024 * 1024), b""):
            digest.update(chunk)
    return inventory_digest({path.name: digest.hexdigest()})


def _add_release(
    routes: _ROUTES, base: str, archive: ZipFile, path: Path, links: list[str]
) -> _Release | None:
    raw = _read(archive, "qpdac.json")
    data = json.loads(raw)
    version = data["format"]
    if version != 1 and version not in WEB_FORMATS:
        msg = f"Unsupported QPDAC export format {version}. Download a matching viewer."
        raise QpdaError(msg)
    group = _comparison(data, archive, path.name)
    title = "Proteomics downstream analysis" if version == 1 else (group or data)["title"]
    generated = data["build"]["generated"]
    match = re.search(r"-release-([1-9]\d*)-", path.name)
    number = int(match[1]) if match else 0
    release = f" · Release {number}" if number else ""
    label = f"{title}{release} · {generated}"
    name = group["id"] if group else ""
    target = base if version == 1 else base + "#/overview"
    if group:
        check_id(name)
        target += f"?set={name}"
    links.append(
        f'<li><a href="{target}">{escape(label)}</a><br><small>{escape(path.name)}</small></li>'
    )
    routes[base + "data/qpdac.json"] = "application/json", partial(_read, archive, "qpdac.json")
    _evidence(routes, base, archive, target)
    if not group:
        _viewer(routes, base, standalone=True, legacy_label=label if version == 1 else "")
        return None
    order = (not group.get("is_default", False), data["sets"].index(group))
    entry: dict[str, object] = {
        "id": name,
        "title": title,
        "format": version,
        "release": number or None,
        "folder": f"sets/{name}/",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "digest": _archive_digest(path),
    }
    return _Release(name, base, order, generated, number, entry)


def _directory(routes: _ROUTES, releases: list[_Release]) -> dict[str, str]:
    """Mount the latest releases on Home. A numbered URL pins just its own comparison."""
    latest = {r.name: r for r in sorted(releases, key=lambda r: (r.generated, r.number))}
    ordered = sorted(latest.values(), key=lambda r: (r.order, r.name))
    mounts: dict[str, str] = {}

    def mount(base: str, selected: list[_Release]) -> None:
        _viewer(routes, base)
        index = catalog("preview", [r.entry for r in selected])
        routes[base + CATALOG] = "application/json", json.dumps(index).encode
        for item in selected:
            mounts[f"{base}sets/{item.name}/"] = item.base

    mount("/", ordered)
    for release in releases:
        mount(release.base, [release if r.name == release.name else r for r in ordered])
    return mounts


def _handler(routes: _ROUTES, mounts: dict[str, str]) -> type[BaseHTTPRequestHandler]:
    class ViewerHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path = unquote(urlsplit(self.path).path)
            prefix = re.match(r"/(?:\d+/)?sets/[\w-]+/", path)
            if prefix and prefix[0] in mounts:
                path = mounts[prefix[0]] + path[prefix.end() :]
            if re.fullmatch(r"/\d+/docs/(?:[\w-]+/)?", path):
                self.send_response(302)
                self.send_header(
                    "Location", "https://github.com/wolski/qpda-partlist-review/tree/main/docs"
                )
                self.end_headers()
                return
            if path not in routes:
                self.send_error(404)
                return
            mime, read = routes[path]
            content = read()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

    return ViewerHandler


def serve_archives(archives: tuple[Path, ...], port: int = 8102) -> None:
    """Serve MethodMark Home and the selected releases without installing or modifying them."""
    if not archives:
        msg = "Pass at least one QPDAC data ZIP, for example python3 qpdac-viewer.zip data.zip"
        raise QpdaError(msg)
    routes: _ROUTES = {}
    links: list[str] = []
    releases: list[_Release] = []
    with ExitStack() as stack:
        for index, path in enumerate(archives, 1):
            base = f"/{index}/"
            try:
                archive = stack.enter_context(ZipFile(path))
                release = _add_release(routes, base, archive, path, links)
                if release:
                    releases.append(release)
            except (BadZipFile, OSError, KeyError, ValueError, TypeError) as exc:
                msg = f"{path.name} is not a readable QPDAC data ZIP: {exc}"
                raise QpdaError(msg) from exc
        body = '<a href="/">Home</a><ul>' + "".join(links) + "</ul>"
        routes["/releases/"] = _HTML, partial(_page, "Local releases", body)
        mounts: dict[str, str] = {}
        if releases:
            mounts = _directory(routes, releases)
        else:
            routes["/"] = routes["/releases/"]
        with ThreadingHTTPServer(("127.0.0.1", port), _handler(routes, mounts)) as server:
            print(f"Open http://127.0.0.1:{server.server_port}/ · Stop with Ctrl+C", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                return
