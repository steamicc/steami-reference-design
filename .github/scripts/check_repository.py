#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Repository checks for the STeaMi reference design.

Fails when a tracked file:

1. contains a path to an internal server, a local drive or a user folder
   (INTERNAL_PATHS: K_drive, E:\\Projet, a drive letter followed by a folder name,
   with "\\", "\\\\" or "/", a server path \\\\server\\share, and
   Users/<name>/Downloads, Documents or Desktop),
   written in ASCII, Latin-1, UTF-8 or UTF-16LE (as Altium stores some strings),
   accented folder names included.
   Text files are always checked (git's rule: no NUL byte in the first 8000 bytes).
   Altium binaries are compound (OLE) files: every stream is checked, a
   zlib-compressed stream (the STEP models embedded in a PCB) once decompressed
   along with any data after it, and then the whole file, whose free sectors and
   sector ends may keep old records. Other binaries (PDF, xls) are skipped: their
   compressed streams could match by chance.
   A drive path must open a value (after "=", "|", a quote, a bracket, a space, a
   tab or at a line or string start) and go on with a folder name and a separator,
   or with a word that closes the value; elsewhere, an upper-case drive letter must
   be followed by a folder name, a separator and a name. A server path must open a
   value too. Folder names must be mostly ASCII letters and digits, or, in an
   opened drive path, letters only ("D:\\Été\\"): the lone "L:\\" or "S:\\" and the
   like that font, image or compressed streams hold by chance do not match.
   Known limit: a source-code string that escapes its backslashes after an
   opening (for example "\\\\tfoo\\\\bar\\\\") reads as a server path; no tracked
   file holds one today, so such a file would need its own exception;
2. is larger than 50 MB;
3. looks like an extraction made while reading the files (bom.csv, a lowercase
   .txt outside a "Pick and Place" folder, a p*.png page render);

and when a relative link of README.md points to nothing.

Run from anywhere: python3 .github/scripts/check_repository.py
"""

import codecs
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
# A character of a file or folder name: printable ASCII but the characters that
# Windows forbids in a name, or a letter of any alphabet (accented letters).
_NAME = r"(?:[\x20\x21\x23-\x29\x2b-\x2e\x30-\x39\x3b\x3d\x40-\x5b\x5d-\x7b\x7d\x7e]|[^\W\d_])"
# What opens a value (a line or string start is turned into "\n") and what closes
# it (a string end, NUL or end of the data, is turned into "\x00").
_OPEN = r"(?<=[=|'\"(\s])"
_CLOSE = r"(?=[|'\")\x00\r\n])"
INTERNAL_PATHS = {
    "K_drive": re.compile(r"K_drive", re.IGNORECASE),
    "project folder": re.compile(r"(?<![A-Za-z0-9])E:" + _SEP + r"Projet"),
    "drive path": re.compile(
        r"(?<![A-Za-z0-9])[A-Z]:"
        + _SEP
        + _NAME
        + r"{3,255}"
        + _SEP
        + r"(?="
        + _NAME
        + ")"
    ),
    "drive folder": re.compile(
        _OPEN
        + r"[A-Za-z]:"
        + _SEP
        + r"(?:"
        + _NAME
        + r"{1,255}"
        + _SEP
        + r"|[^\W\d_]"
        + _NAME
        + r"{2,254}"
        + _CLOSE
        + r")"
    ),
    # A server name is not an escaped character code (PDF text: \\u00E9l\\u00E9ment).
    "server path": re.compile(
        _OPEN
        + r"\\\\(?:\\\\)?(?![Uu][0-9A-Fa-f]{4}|x[0-9A-Fa-f]{2})"
        + r"[A-Za-z0-9][A-Za-z0-9.-]{0,62}\\{1,2}"
        + _NAME
        + r"{1,80}"
        + r"(?:\\|"
        + _CLOSE
        + r")"
    ),
    "user folder": re.compile(
        r"Users" + _SEP + _NAME + r"{1,64}" + _SEP + r"(?:Downloads|Documents|Desktop)",
        re.IGNORECASE,
    ),
}

# Where a pattern can start: K_drive, Users and a separator, or a drive letter, a
# colon and a separator, in one-byte encodings and in UTF-16LE. Each start is then
# decoded with its context and the patterns are matched from there.
_STARTS = (
    (
        re.compile(rb"(?i:k_drive|users[\\/])|[A-Za-z]:[\\/]|\\\\"),
        1,
    ),
    (
        re.compile(
            rb"(?i:k\x00_\x00d\x00r\x00i\x00v\x00e\x00|u\x00s\x00e\x00r\x00s\x00[\\/]\x00)"
            rb"|[A-Za-z]\x00:\x00[\\/]\x00|\\\x00\\\x00"
        ),
        2,
    ),
)
_WINDOW = 512


def _latin1_fallback(error):
    """Decode a byte that is not UTF-8 as Latin-1 (single-byte Windows text)."""
    byte = error.object[error.start : error.start + 1]
    return byte.decode("latin-1"), error.start + 1


codecs.register_error("check_repository.latin-1", _latin1_fallback)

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


def _decode(data, start, width):
    """Return the character before data[start], then the text that starts there.

    The text stops at the first character that cannot be part of a path; a string
    end (NUL or the end of the data) is kept as "\x00", and the start of a line or
    string as "\n" before it.
    """
    end = start + _WINDOW * width
    if width == 1:
        text = data[start:end].decode("utf-8", "check_repository.latin-1")
        before = data[start - 1 : start].decode("latin-1") if start else ""
    else:
        text = data[start : end - (end - start) % 2].decode("utf-16-le", "replace")
        before = data[start - 2 : start].decode("utf-16-le", "replace") if start else ""
    # A string starts after a NUL (and in UTF-16LE after anything else).
    if not before or before == "\x00" or (width == 2 and not before.isprintable()):
        before = "\n"
    elif not before.isprintable() and before not in "\t\n\r":
        # Tabs and line ends stay: they open a value like a space does.
        before = "\x01"
    for index, char in enumerate(text):
        if not (char.isprintable() or char in "\t\n\r") or char == "\ufffd":
            closed = char == "\x00" or width == 2
            return before + text[:index] + ("\x00" if closed else "\x01")
    return before + text + ("\x00" if end >= len(data) else "\x01")


def _plausible(label, path):
    """Tell whether a drive or server path is made of names, not of random bytes.

    In a folder name, the ASCII letters and digits must outnumber the other
    characters (accented letters), except, in an opened drive path ("drive
    folder"), a name made of letters only with an ASCII one ("D:\\Été\\"). The
    first folder of an unopened drive path ("drive path") has at least three ASCII
    letters and digits, and a folder that closes a value at least three ASCII
    letters. Binary data (fonts, images, compressed bytes) holds a drive letter, a
    colon and a separator by chance, but rarely followed by such names.
    """
    if not label.startswith(("drive", "server")):
        return True
    names = [name for name in re.split(r"[\\/]+", path[2:]) if name]
    for name in names:
        ascii_alnum = sum(char.isascii() and char.isalnum() for char in name)
        if ascii_alnum > sum(not char.isascii() for char in name):
            continue
        if label == "drive folder" and name.isalpha() and ascii_alnum:
            continue
        return False
    if label == "drive path":
        return sum(char.isascii() and char.isalnum() for char in names[0]) >= 3
    if path[-1] not in "\\/":
        # A folder that closes the value: a word of at least three letters.
        return sum(char.isascii() and char.isalpha() for char in names[-1]) >= 3
    return True


def find_internal_paths(data):
    """Return (label, offset, text) for each internal path found in data."""
    found = []
    for starts, width in _STARTS:
        for start in starts.finditer(data):
            text = _decode(data, start.start(), width)
            for label, pattern in INTERNAL_PATHS.items():
                match = pattern.match(text, 1)
                if match and _plausible(label, match.group()):
                    found.append((label, start.start(), match.group()))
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
    """Yield what to search in a stream: its bytes, or its zlib-inflated bytes and
    the data that follows the compressed data, if any."""
    if content[:1] == b"\x78":
        try:
            inflater = zlib.decompressobj()
            inflated = inflater.decompress(content, MAX_INFLATED)
            if inflater.eof:
                yield inflated
                if inflater.unused_data:
                    yield inflater.unused_data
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
        streams = []
    count = len(errors)
    for stream, content in streams:
        for searched in stream_contents(content):
            for label, offset, text in find_internal_paths(searched)[:1]:
                errors.append(
                    f"{name} (stream {stream}, offset {offset}): "
                    f"internal path ({label}): {text[:60]}"
                )
    if len(errors) > count:
        return
    # The whole file: free sectors and the end of the last sector of a stream may
    # keep old records that no stream shows any more (and a file that is not a
    # compound file is searched as it is).
    for label, offset, text in find_internal_paths(data)[:1]:
        errors.append(
            f"{name} (file, offset {offset}): internal path ({label}): {text[:60]}"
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
