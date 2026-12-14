"""Build and inspect the package without installing from PyPI."""

from __future__ import annotations

import configparser
import subprocess
import tempfile
import zipfile
from pathlib import Path

_ENTRY_POINTS = {
    "qpdac": "qpda_partlist_review.cli:main",
    "qpdacdock": "qpda_partlist_review.dock:main",
}


def _verify_wheel(wheel: Path) -> None:
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        required = {
            "qpda_partlist_review/__init__.py",
            "qpda_partlist_review/api.py",
            "qpda_partlist_review/cli.py",
            "qpda_partlist_review/dock.py",
            "qpda_partlist_review/qpdacdock",
            "qpda_partlist_review/py.typed",
            "qpda_partlist_review/viewer/web/index.html",
        }
        if missing := required - names:
            raise RuntimeError(f"Wheel is missing package files: {sorted(missing)}")

        entry_point_files = [name for name in names if name.endswith(".dist-info/entry_points.txt")]
        if len(entry_point_files) != 1:
            raise RuntimeError(f"Expected one entry_points.txt, found {entry_point_files}")

        parser = configparser.ConfigParser()
        parser.read_string(archive.read(entry_point_files[0]).decode())
        actual = dict(parser["console_scripts"])
        if actual != _ENTRY_POINTS:
            raise RuntimeError(f"Unexpected console entry points: {actual!r}")


def main() -> None:
    """Build an sdist and wheel, then inspect the wheel's public contract."""
    with tempfile.TemporaryDirectory(prefix="qpda-package-") as temp_dir:
        output_dir = Path(temp_dir)
        subprocess.run(["uv", "build", "--out-dir", str(output_dir)], check=True)
        wheels = list(output_dir.glob("*.whl"))
        if len(wheels) != 1:
            raise RuntimeError(f"Expected one wheel, found {wheels}")
        _verify_wheel(wheels[0])
        print(f"Package smoke passed: {wheels[0].name}")


if __name__ == "__main__":
    main()
