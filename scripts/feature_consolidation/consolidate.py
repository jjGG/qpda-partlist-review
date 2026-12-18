"""Create a provisional feature catalogue from MethodMark exports.

Run from the repository with uv run --frozen python scripts/feature_consolidation/consolidate.py.
The local draft in build/feature-draft.html links to the saved reports on this machine.
"""

import csv
import hashlib
import json
import re
from collections import defaultdict
from html import escape
from pathlib import Path
from typing import TypedDict

# These are suggested aliases based on the Dec 17 scans. Each key preserves the
# original set, tool and spelling. A new proposal stays separate unless its label
# normalizes to an existing one or someone explicitly groups it here.
HERE = Path(__file__).resolve().parent

GROUPS = {
    "data_import": "Data import",
    "qpda": "Proteomics",
    "ropensci_stats": "rOpenSci statistics",
}
ROOT = Path.cwd()
SITE = ROOT / "build/site"
OUT = ROOT / "build/feature-draft.html"


class Check(TypedDict):
    """Checked rows read from a verified export."""

    label: str
    report: str
    verdicts: dict[str, dict[str, str]]


def normalize(label: str) -> str:
    """Fold case and normalize common separators."""
    return re.sub(r"[\s_-]+", " ", label.casefold()).strip()


def read_proposals() -> tuple[list[dict[str, str]], int]:
    """Verify export checksums and keep the original report for each claim."""
    catalog = json.loads((SITE / "sets/current/catalog.json").read_text(encoding="utf-8"))
    sets = {entry["id"]: entry for entry in catalog["sets"]}
    rows: list[dict[str, str]] = []
    count = 0
    for group in GROUPS:
        entry = sets[group]
        source = (SITE / entry["folder"] / "data/qpdac.json").read_bytes()
        if hashlib.sha256(source).hexdigest() != entry["sha256"]:
            msg = f"Export checksum mismatch for {group}"
            raise ValueError(msg)
        for scan in json.loads(source)["feature_scans"]:
            if scan["set_id"] != group:
                msg = f"Wrong set for {scan['report']}"
                raise ValueError(msg)
            count += 1
            report = (ROOT / "output" / group / scan["report"]).resolve()
            if not report.is_file() or not report.is_relative_to(
                (ROOT / "output" / group).resolve()
            ):
                msg = f"Missing or misplaced report {report}"
                raise ValueError(msg)
            checks: list[Check] = scan.get("adversaries", [])
            check = checks[0] if checks else None
            checker = check["label"] if check else ""
            relationship = (
                "unchecked"
                if not checker
                else "same-model"
                if checker == scan["label"]
                else "cross-model"
            )
            checked = ""
            if check:
                parent = (ROOT / "output" / group).resolve()
                path = (parent / check["report"]).resolve()
                if not path.is_relative_to(parent) or not path.is_file():
                    msg = f"Missing or misplaced check {path}"
                    raise ValueError(msg)
                checked = path.as_uri()
            for i, row in enumerate(scan["tables"]["new_features"], 1):
                result: dict[str, str] = check["verdicts"][f"new_features:{i}"] if check else {}
                rows.append(
                    dict(
                        row,
                        group=group,
                        tool=scan["tool"],
                        reviewer=scan["label"],
                        checker=checker,
                        check=checked,
                        relationship=relationship,
                        verdict=result.get("verdict", "unchecked"),
                        reason=result.get("reason", ""),
                        correction=result.get("correction", ""),
                        citations=result.get("evidence", ""),
                        report=report.as_uri(),
                    )
                )
    return rows, count


def show_claim(row: dict[str, str]) -> str:
    """Show an individual proposal as text alongside its references."""
    reviewer = row["reviewer"]
    model = (
        "Qwen"
        if reviewer.startswith("pi-local-qwen-")
        else "DeepSeek"
        if reviewer.startswith("pi-local-deepseek-")
        else reviewer
    )
    links = " ".join(
        f'<a href="{escape(url)}" target="_blank" rel="noopener">Evidence {i}</a>'
        for i, url in enumerate(row["evidence"].split(), 1)
        if url.startswith("https://")
    )
    status = "<p>Unchecked</p>"
    if row["check"]:
        sources = " ".join(
            f'<a href="{escape(url)}" target="_blank" rel="noopener">Source {i}</a>'
            for i, url in enumerate(row["citations"].split(), 1)
            if url.startswith("https://")
        )
        status = (
            f"<aside><b>{escape(row['verdict'])}</b> · {escape(row['relationship'])} · "
            f"{escape(row['checker'])}<p>{escape(row['reason'])}</p>"
            f"{escape(row['correction'])}"
            f'<nav><a href="{escape(row["check"])}" target="_blank" rel="noopener">'
            f"Static check</a> {sources}</nav></aside>"
        )
    return (
        f'<section data-verdict="{escape(row["verdict"])}" '
        f'data-relationship="{escape(row["relationship"])}" '
        f'data-sets="{escape(row["group"])}" data-tools="{escape(row["tool"])}">'
        f'<div class="meta">{GROUPS[row["group"]]} · {escape(row["tool"])} · '
        f'<span title="{escape(reviewer)}">{escape(model)}</span></div>'
        f"<h3>{escape(row['label'])}</h3><p>{escape(row['scope'])}</p>"
        f"<code>{escape(row['call'])}</code>"
        f"<p><b>Nearest feature and difference</b> · {escape(row['difference'])}</p>"
        f'<nav><a href="{escape(row["report"])}" target="_blank" rel="noopener">'
        f"Saved report</a> {links}</nav>{status}</section>"
    )


def main() -> None:
    """Group proposals without editing either the sources or the accepted terms."""
    rows, scans = read_proposals()
    aliases: dict[tuple[str, str, str], tuple[str, str]] = {}
    candidates = json.loads((HERE / "aliases.json").read_text(encoding="utf-8"))
    for title, note, keys in candidates:
        for group_id, tool_id, label in keys:
            key = (group_id, tool_id, label)
            if key in aliases:
                msg = f"Conflicting mappings for {key}"
                raise ValueError(msg)
            aliases[key] = (title, note)

    clusters: dict[str, list[dict[str, str]]] = defaultdict(list)
    headings: dict[str, tuple[str, str]] = {}
    for row in rows:
        key = (row["group"], row["tool"], row["label"])
        name, note = aliases.get(key, (row["label"].replace("_", " "), ""))
        code = normalize(name)
        clusters[code].append(row)
        headings.setdefault(code, (name, note))

    with (ROOT / "config/features.tsv").open(encoding="utf-8") as f:
        library = list(csv.DictReader(f, delimiter="\t"))
    index = {x["id"]: x for x in library}
    pool: list[tuple[int, str, str]] = []
    tools = sorted({row["tool"] for row in rows})
    multi = sum(len(items) > 1 for items in clusters.values())
    for code, items in clusters.items():
        name, note = headings[code]
        sets = sorted({x["group"] for x in items})
        packages = sorted({x["tool"] for x in items})
        refs = {
            token
            for row in items
            for token in re.findall(r"[a-z][a-z0-9_]+", row["difference"].lower())
            if token in index
        }
        if "sample_size_for_power" in index and any(
            "sample size" in normalize(row["label"]) for row in items
        ):
            refs.add("sample_size_for_power")
        refs.update(
            f["id"] for f in library if normalize(f["label"]) == code or normalize(f["id"]) == code
        )
        cited = "".join(
            f"<li><b>{escape(r)}</b> · {escape(index[r]['description'])}</li>" for r in sorted(refs)
        )
        context = (
            f"<aside><b>Compare with the existing catalogue</b><ul>{cited}</ul></aside>"
            if cited
            else ""
        )
        if note:
            context = f"<aside>{escape(note)}</aside>" + context
        kind = "group" if len(items) > 1 else "single"
        badge = "Compare" if kind == "group" else "Single"
        identifier = "candidate-" + hashlib.sha256(code.encode()).hexdigest()[:12]
        html = (
            f'<details class="candidate" id="{identifier}" '
            f'data-kind="{kind}" data-count="{len(items)}">'
            f'<summary><span class="title">{escape(name)}'
            f"<small>{escape(', '.join(packages))} · "
            f"{escape(' / '.join(GROUPS[s] for s in sets))}</small></span>"
            f'<span class="tag {kind}">{badge}</span><strong>{len(items)}</strong></summary>'
            f'{context}<div class="claims">{"".join(show_claim(x) for x in items)}</div></details>'
        )
        pool.append((-len(items), code, html))
    options = "".join(f'<option value="{k}">{v}</option>' for k, v in GROUPS.items())
    tool_options = "".join(f"<option>{escape(t)}</option>" for t in tools)
    summary = (
        f"{scans} scans · {len(rows)} proposals · {len(clusters)} draft groups"
        f" · {multi} with multiple proposals · {len(clusters) - multi} single proposals"
    )
    page = (
        PAGE.replace("@@SUMMARY@@", summary)
        .replace("@@SETS@@", options)
        .replace("@@TOOLS@@", tool_options)
    )
    page = page.replace("@@ROWS@@", "\n".join(item[2] for item in sorted(pool)))
    OUT.write_text(page, encoding="utf-8")
    print(summary)
    print(OUT)


PAGE = (HERE / "template.html").read_text(encoding="utf-8")

if __name__ == "__main__":
    main()
