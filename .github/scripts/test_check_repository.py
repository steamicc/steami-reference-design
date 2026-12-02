#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of the internal path search of check_repository.py.

Run from anywhere: python3 -m unittest discover -s .github/scripts
"""

import random
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_repository as check

ALTIUM = check.ROOT / "V1b-IndB1" / "Altium"


def labels(data):
    return [label for label, _, _ in check.find_internal_paths(data)]


class FindInternalPaths(unittest.TestCase):
    def test_backslash_drive_path(self):
        self.assertEqual(
            labels(b"|FILENAME=E:\\Projet X\\Sheet.SchDot|"), ["drive path"]
        )

    def test_doubled_backslash_drive_path(self):
        # STEP strings escape the backslash.
        self.assertEqual(labels(b"'C:\\\\Temp\\\\B2.stp'"), ["drive path"])

    def test_slash_drive_path(self):
        self.assertEqual(labels(b"'D:/Altium Board/Parts/x.step'"), ["drive path"])

    def test_utf16le_drive_path(self):
        data = b"\x01\x00" + "C:\\Lib\\RES.PcbLib".encode("utf-16-le") + b"\x00\x00"
        self.assertEqual(labels(data), ["drive path"])

    def test_utf16le_at_odd_offset(self):
        data = b"\x07" + "D:/Lib/RES.PcbLib".encode("utf-16-le")
        self.assertEqual(labels(data), ["drive path"])

    def test_user_folders(self):
        self.assertEqual(labels(b"/home/x/Users/john.doe/Downloads"), ["user folder"])
        self.assertEqual(labels(b"Users\\5146755\\Documents"), ["user folder"])
        self.assertEqual(labels(b"Users\\\\john\\\\Desktop"), ["user folder"])

    def test_user_folder_in_utf16le(self):
        data = "Users/john/Documents".encode("utf-16-le")
        self.assertEqual(labels(data), ["user folder"])

    def test_server_folder(self):
        self.assertEqual(labels(b"\\\\srv\\k_drive\\lib"), ["K_drive"])

    def test_neutral_values_pass(self):
        self.assertEqual(labels(b"|SOURCEFOOTPRINTLIBRARY=.\\\\.\\.\\RES.PcbLib|"), [])
        self.assertEqual(labels(b"'./sbdhjk/APTD1608LZGCK-G.step'"), [])
        self.assertEqual(labels(b"|TIME=12:30:00|TEXT=Ratio 1:2/3|"), [])
        self.assertEqual(labels(b"see https://www.steami.cc/docs/x"), [])

    def test_lone_drive_letters_pass(self):
        # Byte runs that EmbeddedFonts6/Data holds by chance.
        self.assertEqual(labels(b"\x93L:\\ \x00\x12N:\\\x8aS:\\\x01"), [])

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

    def test_altium_file_with_a_compressed_path_fails(self):
        step = b"FILE_NAME('C:/Users/john/Downloads/part.step');"
        hits = [
            label
            for content in check.stream_contents(zlib.compress(step))
            for label, _, _ in check.find_internal_paths(content)
        ]
        self.assertEqual(sorted(hits), ["drive path", "user folder"])


if __name__ == "__main__":
    unittest.main()
