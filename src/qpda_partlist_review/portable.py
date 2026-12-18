"""Open release ZIPs directly with the matching viewer, using only the standard library."""

from __future__ import annotations

import json
import mimetypes
import re
from collections.abc import Callable
from contextlib import ExitStack
from functools import partial
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote, urlsplit
from zipfile import BadZipFile, ZipFile

from qpda_partlist_review.errors import QpdaError

if TYPE_CHECKING:
    from pathlib import Path

_FORMATS = {1: "format-1", 10: "web", 11: "web"}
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


def _evidence(routes: _ROUTES, base: str, archive: ZipFile) -> None:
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
        f'<a href="{base}">Comparison</a> · <a href="/">Local releases</a>'
        "<p>This list includes all archived reports, even those omitted from the scores.</p>"
        "<ul>" + "".join(sorted(reports)) + "</ul>"
    )
    routes[base + "reports/"] = _HTML, partial(_page, "All reports", body)


def _comparison(data: dict[str, Any], archive: ZipFile) -> str:
    """Scope the served copy to the set represented by the reports in the ZIP."""
    if data["format"] == 1:
        return "Proteomics downstream analysis"
    reviewed = _reviewed(archive)
    matches = [
        group
        for group in data["sets"]
        if reviewed <= {member["tool"] for member in group["members"]}
    ]
    if len(matches) == 1:
        data["sets"] = matches
        matches[0]["is_default"] = True
        return str(matches[0]["title"])
    return str(data["title"])


def _add_release(routes: _ROUTES, base: str, archive: ZipFile, filename: str) -> str:
    data = json.loads(_read(archive, "qpdac.json"))
    version = data["format"]
    if version not in _FORMATS:
        msg = f"Unsupported QPDAC export format {version}. Download a matching viewer."
        raise QpdaError(msg)
    title = _comparison(data, archive)
    viewer = files("qpda_partlist_review").joinpath("viewer")
    build = viewer.joinpath(_FORMATS[version])
    # The original and current builds share the same institutional logos.
    for bundle in (viewer.joinpath("web"), build):
        for asset in bundle.joinpath("assets").iterdir():
            mime = mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
            routes[base + "assets/" + asset.name] = mime, asset.read_bytes
    number = re.search(r"-release-(\d+)-", filename)
    release = f" · Release {number[1]}" if number else ""
    label = f"{title}{release} · {data['build']['generated']}"
    header = (
        '<nav style="padding:10px 0;border-bottom:1px solid #d8dde3">'
        f'<a href="/">Local releases</a> · <a href="reports/">All reports</a> · '
        f"{escape(label)}</nav>"
    )
    shell = build.joinpath("index.html").read_text(encoding="utf-8")
    shell = shell.replace("<body>", "<body>" + header).replace(
        "<qpdac-app>", "<qpdac-app data-local>"
    )
    routes[base] = _HTML, shell.encode
    routes[base + "data/qpdac.json"] = "application/json", json.dumps(data).encode
    _evidence(routes, base, archive)
    return label


def _handler(routes: _ROUTES) -> type[BaseHTTPRequestHandler]:
    class ViewerHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path = unquote(urlsplit(self.path).path)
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
    """Serve a local menu and the selected releases without installing or modifying them."""
    if not archives:
        msg = "Pass at least one QPDAC data ZIP, for example python3 qpdac-viewer.zip data.zip"
        raise QpdaError(msg)
    routes: _ROUTES = {}
    links: list[str] = []
    with ExitStack() as stack:
        for index, path in enumerate(archives, 1):
            base = f"/{index}/"
            try:
                archive = stack.enter_context(ZipFile(path))
                label = _add_release(routes, base, archive, path.name)
            except (BadZipFile, OSError, KeyError, ValueError, TypeError) as exc:
                msg = f"{path.name} is not a readable QPDAC data ZIP: {exc}"
                raise QpdaError(msg) from exc
            links.append(
                f'<li><a href="{base}">{escape(label)}</a><br>'
                f"<small>{escape(path.name)}</small></li>"
            )
        routes["/"] = _HTML, partial(_page, "Local releases", "<ul>" + "".join(links) + "</ul>")
        with ThreadingHTTPServer(("127.0.0.1", port), _handler(routes)) as server:
            print(f"Open http://127.0.0.1:{server.server_port}/ · Stop with Ctrl+C", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                return
