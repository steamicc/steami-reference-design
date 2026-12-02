#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of the internal path search of check_repository.py.

Run from anywhere: python3 -m unittest discover -s .github/scripts
"""

import random
import subprocess
import sys
import unittest
import zlib
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_repository as check

ALTIUM = check.ROOT / "V1b-IndB1" / "Altium"
# The last commit of main before the internal paths were removed (issue #23).
BEFORE_CLEANUP = "63a16658af5933d55a609450a3435bf731d79f11"


def labels(data):
    return [label for label, _, _ in check.find_internal_paths(data)]


class FindInternalPaths(unittest.TestCase):
    def test_backslash_drive_path(self):
        self.assertIn("drive path", labels(b"|FILENAME=E:\\Projet X\\Sheet.SchDot|"))

    def test_doubled_backslash_drive_path(self):
        # STEP strings escape the backslash.
        self.assertIn("drive path", labels(b"'C:\\\\Temp\\\\B2.stp'"))

    def test_slash_drive_path(self):
        self.assertIn("drive path", labels(b"'D:/Altium Board/Parts/x.step'"))

    def test_utf16le_drive_path(self):
        data = b"\x01\x00" + "C:\\Lib\\RES.PcbLib".encode("utf-16-le") + b"\x00\x00"
        self.assertIn("drive path", labels(data))

    def test_utf16le_at_odd_offset(self):
        data = b"\x07" + "D:/Lib/RES.PcbLib".encode("utf-16-le")
        self.assertIn("drive path", labels(data))

    def test_user_folders(self):
        self.assertEqual(labels(b"/home/x/Users/john.doe/Downloads"), ["user folder"])
        self.assertEqual(labels(b"Users\\5146755\\Documents"), ["user folder"])
        self.assertEqual(labels(b"Users\\\\john\\\\Desktop"), ["user folder"])

    def test_user_folder_in_utf16le(self):
        data = "Users/john/Documents".encode("utf-16-le")
        self.assertEqual(labels(data), ["user folder"])

    def test_accented_drive_path(self):
        value = "X|FILE=D:\\Données\\x\\a.lib|"
        for encoding in ("latin-1", "utf-8", "utf-16-le"):
            with self.subTest(encoding=encoding):
                self.assertIn("drive path", labels(value.encode(encoding)))

    def test_accented_first_letter(self):
        value = "|MODELDATAFILE0=E:\\Électronique\\Lib\\RES.PcbLib|"
        for encoding in ("latin-1", "utf-8", "utf-16-le"):
            with self.subTest(encoding=encoding):
                self.assertIn("drive folder", labels(value.encode(encoding)))

    def test_accented_user_folder(self):
        value = "see Users/Jérôme/Downloads/x.step"
        for encoding in ("latin-1", "utf-8", "utf-16-le"):
            with self.subTest(encoding=encoding):
                self.assertEqual(labels(value.encode(encoding)), ["user folder"])

    def test_project_folder_without_separator_after(self):
        found = labels(b"|value=E:\\Projet Smartembed|")
        self.assertIn("project folder", found)
        self.assertIn("drive folder", found)

    def test_drive_folder_that_closes_a_value(self):
        self.assertEqual(labels(b"|PATH=K:\\Serveur|"), ["drive folder"])
        self.assertEqual(labels(b"PATH='K:/Serveur'"), ["drive folder"])
        self.assertEqual(labels("K:\\Serveur".encode("utf-16-le")), ["drive folder"])

    def test_one_letter_folder(self):
        self.assertEqual(labels(b"'C:\\a\\b.lib'"), ["drive folder"])
        self.assertEqual(labels(b"|FILE=C:\\a\\b.lib|"), ["drive folder"])

    def test_drive_folder_at_a_line_start(self):
        self.assertEqual(labels(b"abc\nK:\\Serveur\n"), ["drive folder"])

    def test_one_letter_folder_at_a_line_start(self):
        self.assertEqual(labels(b"abc\nC:\\a\\b.lib\n"), ["drive folder"])

    def test_drive_folder_after_a_tab(self):
        self.assertEqual(labels(b"abc\tK:\\Serveur\n"), ["drive folder"])

    def test_drive_folder_at_a_crlf_line_start(self):
        self.assertEqual(labels(b"abc\r\nK:\\Serveur\r\n"), ["drive folder"])

    def test_server_folder(self):
        found = labels(b"\\\\srv\\k_drive\\lib")
        self.assertEqual(found, ["server path", "K_drive"])

    def test_server_path(self):
        value = "|FILE=\\\\serveur\\partage\\x.SchDot|"
        for encoding in ("latin-1", "utf-16-le"):
            with self.subTest(encoding=encoding):
                self.assertEqual(labels(value.encode(encoding)), ["server path"])

    def test_server_path_at_a_line_start(self):
        self.assertEqual(labels(b"abc\n\\\\192.168.1.10\\Lib\n"), ["server path"])

    def test_escaped_server_path(self):
        # STEP strings escape the backslash.
        self.assertEqual(labels(b"'\\\\\\\\srv\\\\share\\\\x.step'"), ["server path"])

    def test_short_accented_folder(self):
        value = "|FILE=D:\\Été\\x.lib|"
        for encoding in ("latin-1", "utf-8", "utf-16-le"):
            with self.subTest(encoding=encoding):
                self.assertEqual(labels(value.encode(encoding)), ["drive folder"])

    def test_neutral_values_pass(self):
        self.assertEqual(labels(b"|SOURCEFOOTPRINTLIBRARY=.\\\\.\\.\\RES.PcbLib|"), [])
        self.assertEqual(labels(b"'./sbdhjk/APTD1608LZGCK-G.step'"), [])
        self.assertEqual(labels(b"|TIME=12:30:00|TEXT=Ratio 1:2/3|"), [])
        self.assertEqual(labels(b"see https://www.steami.cc/docs/x"), [])
        self.assertEqual(labels(b"'.\\\\lib\\\\x.step' \\\\.\\pipe\\x"), [])
        # Escaped character codes in PDF text.
        self.assertEqual(labels(b"(\\\\u00C9l\\\\u00E9ment 1 Bit\\\\"), [])

    def test_lone_drive_letters_pass(self):
        # Byte runs that EmbeddedFonts6/Data holds by chance.
        self.assertEqual(labels(b"\x93L:\\ \x00\x12N:\\\x8aS:\\\x01"), [])
        # Accented letters do not make a name of random bytes.
        self.assertEqual(labels("\x93q:\\åpZ/\x01u:\\ÄIF\\\x02".encode("latin-1")), [])

    def test_random_bytes_pass(self):
        data = random.Random(0).randbytes(20_000_000)
        self.assertEqual(check.find_internal_paths(data), [])


class AltiumStreams(unittest.TestCase):
    def test_compressed_stream_is_searched(self):
        step = b"FILE_NAME('C:/Users/john/Downloads/part.step');"
        found = list(check.stream_contents(zlib.compress(step)))
        self.assertIn(step, found)

    def test_reader_lists_the_sheet_streams(self):
        data = (ALTIUM / "STeaMi-FP1-Batterie.SchDoc").read_bytes()
        streams = dict(check.ole_streams(data))
        self.assertIn("FileHeader", streams)
        self.assertIn(b"HEADER=Protel for Windows", streams["FileHeader"][:200])

    def test_reader_reads_big_and_mini_streams(self):
        data = (ALTIUM / "STeaMi-VerB1.PcbDoc").read_bytes()
        streams = dict(check.ole_streams(data))
        models = [n for n in streams if n.startswith("Models/") and n[7:].isdigit()]
        self.assertEqual(len(models), 103)
        for name in models:
            # Every embedded model is a zlib-compressed STEP file, in the FAT
            # (most) or in the mini stream (the small ones).
            self.assertTrue(zlib.decompress(streams[name]).startswith(b"ISO-10303-21;"))
        self.assertTrue(any(len(streams[n]) < 4096 for n in models))

    def test_data_after_a_compressed_stream_is_searched(self):
        content = (
            zlib.compress(b"ISO-10303-21; hello") + b"|FILENAME=C:\\Secret\\x.lib|"
        )
        hits = [
            label
            for searched in check.stream_contents(content)
            for label, _, _ in check.find_internal_paths(searched)
        ]
        self.assertIn("drive path", hits)


def errors_of(name, data):
    errors = []
    check.check_internal_paths(name, data, errors)
    return errors


class CheckInternalPaths(unittest.TestCase):
    """The whole check of a file: reader, streams, raw bytes and messages."""

    SHEET = (ALTIUM / "STeaMi-FP1-Batterie.SchDoc").read_bytes()

    def test_clean_sheet_passes(self):
        self.assertEqual(errors_of("x.SchDoc", self.SHEET), [])

    def test_path_in_a_stream_names_the_stream(self):
        key = b"TEMPLATEFILENAME="
        start = self.SHEET.index(key) + len(key)
        path = b"E:\\Projet X\\"
        data = self.SHEET[:start] + path + self.SHEET[start + len(path) :]
        self.assertEqual(len(data), len(self.SHEET))
        errors = errors_of("x.SchDoc", data)
        self.assertEqual(len(errors), 1)
        self.assertIn("(stream FileHeader, offset", errors[0])
        self.assertIn("E:\\Projet", errors[0])

    def test_path_outside_the_streams_fails(self):
        # Free sectors keep the old records: here, one more sector at the end.
        sector = b"|FILENAME=D:\\Lib\\RES.PcbLib|".ljust(512, b"\x00")
        errors = errors_of("x.SchDoc", self.SHEET + sector)
        self.assertEqual(len(errors), 1)
        self.assertIn(f"(file, offset {len(self.SHEET) + 10})", errors[0])

    def test_altium_file_that_is_not_a_compound_file(self):
        data = b"\x00" * 16 + b"|FILENAME=D:\\Lib\\x.SchDot|"
        errors = errors_of("x.PcbLib", data)
        self.assertEqual(len(errors), 1)
        self.assertIn("(file, offset 26)", errors[0])

    def test_text_file_gives_the_line(self):
        errors = errors_of("notes.md", b"one\ntwo C:\\Temp\\x\n")
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("notes.md:2: internal path"))

    def test_other_binaries_are_skipped(self):
        self.assertEqual(errors_of("x.pdf", b"\x00|FILENAME=D:\\Lib\\x.SchDot|"), [])

    def test_the_script_and_its_tests_are_skipped(self):
        for name in sorted(check.SELF):
            self.assertEqual(errors_of(name, b"C:\\Temp\\x\n"), [])
        self.assertNotEqual(errors_of("other.py", b"C:\\Temp\\x\n"), [])

    def test_files_before_the_cleanup_fail(self):
        # Needs the history (the CI checks out every commit).
        git = ["git", "-C", str(check.ROOT)]
        tree = subprocess.run(
            git + ["ls-tree", "-r", "-z", "--name-only", BEFORE_CLEANUP],
            capture_output=True,
            check=False,
        )
        if tree.returncode:
            self.skipTest(f"commit {BEFORE_CLEANUP[:7]} not in this clone")
        names = [
            name
            for name in tree.stdout.decode("utf-8").split("\0")
            if PurePosixPath(name).suffix.lower() in check.ALTIUM_SUFFIXES
            and not name.endswith(".PrjPCB")
        ]
        self.assertEqual(len(names), 17)
        for name in names:
            with self.subTest(name=name):
                data = subprocess.run(
                    git + ["cat-file", "blob", f"{BEFORE_CLEANUP}:{name}"],
                    capture_output=True,
                    check=True,
                ).stdout
                self.assertNotEqual(errors_of(name, data), [])


if __name__ == "__main__":
    unittest.main()
