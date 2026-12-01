#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Repository checks for the STeaMi reference design.

Fails when a tracked file:

1. contains a path to an internal server or a local drive (K_drive, C:\\, D:\\,
   E:\\Projet).
   Text files are always checked (git's rule: no NUL byte in the first 8000 bytes).
   Altium binaries keep their records in plain text, so they are checked too,
   except the known files listed in ALTIUM_KNOWN_PATHS. Other binaries (PDF, xls)
   are skipped: their compressed streams match these patterns by chance;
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
    "E:\\Projet": re.compile(rb"E:\\Projet"),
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

# Altium binaries published with the B1 design, which still hold the paths of the
# design office (K_drive library and server paths, "E:\Projet Smartembed" sheet
# template). Rewriting them would need Altium; their content is reviewed, and a new
# or modified Altium file must not add to this list without the same review.
ALTIUM_KNOWN_PATHS = {
    "V1b-IndB1/Altium/STeaMi-FP1-Batterie.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP10-Sortie_Audio.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP11-Port_JTAG.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP12-Capteur_interne.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP13-Port_Specifique.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP14-Microcontroleur_interface.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP15-Memoire_flash.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP2-Chargeur_de_batterie.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP3-Jauge_Batterie.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP4-Alimentation.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP5-Microphone.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP6-Microcontroleur.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP7-Port_extention.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP8-Display_et_LED_statuts.SchDoc",
    "V1b-IndB1/Altium/STeaMi-FP9-Bouton_de_controle.SchDoc",
    "V1b-IndB1/Altium/STeaMi-VerA.SchDoc",
    "V1b-IndB1/Altium/STeaMi-VerB1.PcbDoc",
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
    if name in ALTIUM_KNOWN_PATHS:
        if not any(pattern.search(data) for pattern in INTERNAL_PATHS.values()):
            errors.append(
                f"{name}: no internal path left, remove it from ALTIUM_KNOWN_PATHS"
            )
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
    unknown = sorted(n for n in ALTIUM_KNOWN_PATHS if not (ROOT / n).is_file())
    for name in unknown:
        errors.append(f"{name}: listed in ALTIUM_KNOWN_PATHS but not tracked any more")

    for error in errors:
        print(f"::error::{error}" if "GITHUB_ACTIONS" in os.environ else error)
    if errors:
        print(f"{len(errors)} problem(s) found")
        return 1
    print("Repository checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
