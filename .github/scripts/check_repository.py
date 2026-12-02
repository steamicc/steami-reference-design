#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Repository checks for the STeaMi reference design.

Fails when a tracked file:

1. contains a path to an internal server or a local drive (K_drive, C:\\, D:\\,
   E:\\).
   Text files are always checked (git's rule: no NUL byte in the first 8000 bytes).
   Altium binaries keep their records in plain text, so they are checked too.
   Other binaries (PDF, xls) are skipped: their compressed streams match these
   patterns by chance;
2. is larger than 50 MB;
3. looks like an extraction made while reading the files (bom.csv, a lowercase
   .txt outside a "Pick and Place" folder, a p*.png page render);

and when a relative link of README.md points to nothing.

Run from anywhere: python3 .github/scripts/check_repository.py
"""

import fnmatch
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]

INTERNAL_PATHS = {
    "K_drive": re.compile(rb"K_drive", re.IGNORECASE),
    "C:\\": re.compile(rb"C:\\"),
    "D:\\": re.compile(rb"D:\\"),
    "E:\\": re.compile(rb"E:\\"),
}

ALTIUM_SUFFIXES = {
    ".schdoc",
    ".pcbdoc",
    ".schlib",
    ".pcblib",
    ".intlib",
    ".prjpcb",
    ".outjob",
}

MAX_SIZE = 50 * 1024 * 1024

# This script names the patterns it looks for.
SELF = PurePosixPath(Path(__file__).resolve().relative_to(ROOT)).as_posix()


def tracked_files():
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"],
        check=True,
        capture_output=True,
    ).stdout
    return [name for name in out.decode("utf-8").split("\0") if name]


def is_text(data):
    return b"\0" not in data[:8000]


def check_internal_paths(name, data, errors):
    altium = PurePosixPath(name).suffix.lower() in ALTIUM_SUFFIXES
    if name == SELF or (not is_text(data) and not altium):
        return
    for label, pattern in INTERNAL_PATHS.items():
        match = pattern.search(data)
        if match:
            line = data.count(b"\n", 0, match.start()) + 1
            where = (
                f"{name}:{line}"
                if is_text(data)
                else f"{name} (offset {match.start()})"
            )
            errors.append(f"{where}: internal path ({label})")


def check_extraction(name, errors):
    path = PurePosixPath(name)
    if path.name.lower() == "bom.csv":
        errors.append(f"{name}: looks like an extraction (bom.csv), not a design file")
    elif path.suffix == ".txt" and "Pick and Place" not in path.parts:
        errors.append(
            f"{name}: lowercase .txt outside a 'Pick and Place' folder (extraction?)"
        )
    elif fnmatch.fnmatchcase(path.name.lower(), "p*.png"):
        errors.append(f"{name}: looks like a page render (p*.png), not a design file")


def check_readme_links(errors):
    readme = ROOT / "README.md"
    link = re.compile(
        r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)|(?:src|href)=\"([^\"]+)\""
    )
    for number, line in enumerate(readme.read_text(encoding="utf-8").splitlines(), 1):
        for match in link.finditer(line):
            target = match.group(1) or match.group(2)
            parts = urlsplit(target)
            if parts.scheme or target.startswith(("#", "//")):
                continue
            path = (ROOT / unquote(parts.path)).resolve()
            if not path.is_relative_to(ROOT) or not path.exists():
                errors.append(f"README.md:{number}: link to a missing path: {target}")


def main():
    errors = []
    for name in tracked_files():
        path = ROOT / name
        if not path.is_file():
            continue
        size = path.stat().st_size
        if size > MAX_SIZE:
            errors.append(f"{name}: {size / 1024 / 1024:.1f} MB, over the 50 MB limit")
        check_internal_paths(name, path.read_bytes(), errors)
        check_extraction(name, errors)
    check_readme_links(errors)

    for error in errors:
        print(f"::error::{error}" if "GITHUB_ACTIONS" in os.environ else error)
    if errors:
        print(f"{len(errors)} problem(s) found")
        return 1
    print("Repository checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
