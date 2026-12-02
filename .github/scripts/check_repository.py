#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Repository checks for the STeaMi reference design.

Fails when a tracked file:

1. contains a path to an internal server, a local drive or a user folder
   (INTERNAL_PATHS: K_drive, a drive letter followed by a folder name, with "\\",
   "\\\\" or "/", and Users/<name>/Downloads, Documents or Desktop), written in
   ASCII, UTF-8 or UTF-16LE (as Altium stores some strings).
   Text files are always checked (git's rule: no NUL byte in the first 8000 bytes).
   Altium binaries are compound (OLE) files: every stream is checked, and a
   zlib-compressed stream (the STEP models embedded in a PCB) is checked once
   decompressed. Other binaries (PDF, xls) are skipped: their compressed streams
   could match by chance.
   The patterns are searched only inside runs of printable characters, and a drive
   letter must be followed by a whole folder name and a second separator: the lone
   "L:\\" or "S:\\" that font or image streams hold by chance do not match;
2. is larger than 50 MB;
3. looks like an extraction made while reading the files (bom.csv, a lowercase
   .txt outside a "Pick and Place" folder, a p*.png page render);

and when a relative link of README.md points to nothing.

Run from anywhere: python3 .github/scripts/check_repository.py
"""

import fnmatch
import os
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]

_SEP = r"(?:\\{1,2}|/)"
INTERNAL_PATHS = {
    "K_drive": re.compile(r"K_drive", re.IGNORECASE),
    "drive path": re.compile(
        r"(?<![A-Za-z0-9])[A-Za-z]:" + _SEP + r"[^\\/:*?\"<>|\x00-\x1f]{2,}" + _SEP
    ),
    "user folder": re.compile(
        r"Users"
        + _SEP
        + r"[^\\/:*?\"<>|\x00-\x1f]{1,64}"
        + _SEP
        + r"(?:Downloads|Documents|Desktop)",
        re.IGNORECASE,
    ),
}

# Runs of printable characters (tab, CR and LF included, as STEP files break long
# strings), in one-byte encodings (ASCII, UTF-8, Latin-1) and in UTF-16LE.
_RUNS = (
    (re.compile(rb"[\t\n\r\x20-\x7e]{6,}"), "ascii"),
    (re.compile(rb"(?:[\t\n\r\x20-\x7e]\x00){6,}"), "utf-16-le"),
)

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
MAX_INFLATED = 200 * 1024 * 1024

# This script and its tests name the patterns they look for.
SELF = {
    PurePosixPath(Path(path).resolve().relative_to(ROOT)).as_posix()
    for path in (__file__, Path(__file__).with_name("test_check_repository.py"))
}


def tracked_files():
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"],
        check=True,
        capture_output=True,
    ).stdout
    return [name for name in out.decode("utf-8").split("\0") if name]


def is_text(data):
    return b"\0" not in data[:8000]


def find_internal_paths(data):
    """Return (label, offset, text) for each internal path found in data."""
    found = []
    for runs, encoding in _RUNS:
        for run in runs.finditer(data):
            text = run.group().decode(encoding)
            for label, pattern in INTERNAL_PATHS.items():
                for match in pattern.finditer(text):
                    width = 2 if encoding == "utf-16-le" else 1
                    found.append(
                        (label, run.start() + width * match.start(), match.group())
                    )
    return sorted(found, key=lambda hit: hit[1])


# Compound file (OLE, MS-CFB) reader: just what is needed to read every stream.
_CFB_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_CFB_END = 0xFFFFFFFE


def ole_streams(data):
    """Yield (path, bytes) for every stream of a compound file."""
    if not data.startswith(_CFB_MAGIC) or len(data) < 512:
        raise ValueError("not a compound file")
    sector_size = 1 << struct.unpack_from("<H", data, 0x1E)[0]
    mini_size = 1 << struct.unpack_from("<H", data, 0x20)[0]
    first_dir, _, cutoff, first_minifat = struct.unpack_from("<IIII", data, 0x30)
    first_difat, difat_count = struct.unpack_from("<II", data, 0x44)

    def sector(number):
        start = (number + 1) * sector_size
        if start + sector_size > len(data):
            raise ValueError(f"sector {number} out of the file")
        return data[start : start + sector_size]

    def chain(table, start):
        seen = set()
        while start != _CFB_END:
            if start in seen or start >= len(table):
                raise ValueError("broken sector chain")
            seen.add(start)
            yield start
            start = table[start]

    per_sector = sector_size // 4
    fat_sectors = list(struct.unpack_from("<109I", data, 0x4C))
    difat = first_difat
    for _ in range(difat_count):
        entries = struct.unpack(f"<{per_sector}I", sector(difat))
        fat_sectors += entries[:-1]
        difat = entries[-1]
    fat = []
    for number in fat_sectors:
        if number < 0xFFFFFFFA:
            fat += struct.unpack(f"<{per_sector}I", sector(number))

    def read(start, size):
        return b"".join(sector(n) for n in chain(fat, start))[:size]

    directory = b"".join(sector(n) for n in chain(fat, first_dir))
    entries = []
    for offset in range(0, len(directory) - 127, 128):
        name_size, kind = struct.unpack_from("<HB", directory, offset + 0x40)
        name = directory[offset : offset + max(name_size - 2, 0)].decode("utf-16-le")
        left, right, child = struct.unpack_from("<III", directory, offset + 0x44)
        start, size = struct.unpack_from("<IQ", directory, offset + 0x74)
        if sector_size == 512:
            size &= 0xFFFFFFFF
        entries.append((name, kind, left, right, child, start, size))

    root = entries[0]
    mini_stream = read(root[5], root[6])
    minifat = []
    if first_minifat != _CFB_END:
        for number in chain(fat, first_minifat):
            minifat += struct.unpack(f"<{per_sector}I", sector(number))

    def read_mini(start, size):
        parts = []
        for n in chain(minifat, start):
            parts.append(mini_stream[n * mini_size : (n + 1) * mini_size])
        return b"".join(parts)[:size]

    def walk(index, prefix, seen):
        stack = [index]
        while stack:
            index = stack.pop()
            if index >= len(entries) or index in seen:
                continue
            seen.add(index)
            name, kind, left, right, child, start, size = entries[index]
            stack += [left, right]
            if kind == 1:
                yield from walk(child, f"{prefix}{name}/", seen)
            elif kind == 2:
                content = read_mini(start, size) if size < cutoff else read(start, size)
                yield f"{prefix}{name}", content

    yield from walk(root[4], "", {0})


def stream_contents(content):
    """Yield what to search in a stream: its bytes, or its zlib-inflated bytes."""
    if content[:1] == b"\x78":
        try:
            inflater = zlib.decompressobj()
            inflated = inflater.decompress(content, MAX_INFLATED)
            if inflater.eof:
                yield inflated
                return
        except zlib.error:
            pass
    yield content


def check_internal_paths(name, data, errors):
    altium = PurePosixPath(name).suffix.lower() in ALTIUM_SUFFIXES
    if name in SELF:
        return
    if is_text(data):
        for label, offset, text in find_internal_paths(data)[:1]:
            line = data.count(b"\n", 0, offset) + 1
            errors.append(f"{name}:{line}: internal path ({label}): {text[:60]}")
        return
    if not altium:
        return
    try:
        streams = list(ole_streams(data))
    except ValueError:
        streams = [("", data)]
    for stream, content in streams:
        for searched in stream_contents(content):
            for label, offset, text in find_internal_paths(searched)[:1]:
                where = f"stream {stream}, " if stream else ""
                errors.append(
                    f"{name} ({where}offset {offset}): internal path ({label}): "
                    f"{text[:60]}"
                )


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
