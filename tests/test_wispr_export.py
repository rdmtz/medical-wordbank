"""Contract tests for the Wispr dictionary-pack exporter.

These lock the promises the product makes to Wispr Flow: single column, no
header, <=1000 rows/file, <=3 MB/file, UTF-8, RFC 4180 quoting, and part
numbering. Runs with plain ``python3 -m unittest`` -- no third-party deps.
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medical_wordbank import wispr_export as wx  # noqa: E402


class SanitizeAndDedupe(unittest.TestCase):
    def test_strips_and_drops_empty(self):
        self.assertEqual(wx.sanitize_term("  metoprolol  "), "metoprolol")
        self.assertIsNone(wx.sanitize_term("   "))
        self.assertIsNone(wx.sanitize_term(""))
        self.assertIsNone(wx.sanitize_term(None))

    def test_collapses_internal_whitespace_and_newlines(self):
        # A stray newline/tab from a source file must not break the CSV row.
        self.assertEqual(wx.sanitize_term("chronic\nkidney   disease"), "chronic kidney disease")
        self.assertEqual(wx.sanitize_term("type 2\tdiabetes"), "type 2 diabetes")

    def test_preserves_medical_characters(self):
        for t in ["mmHg", "β-blocker", "α-fetoprotein", "HbA1c", "T2-weighted", "Na+/K+-ATPase"]:
            self.assertEqual(wx.sanitize_term(t), t)

    def test_dedupe_preserves_order(self):
        self.assertEqual(wx.dedupe(["a", "b", "a", "c", "b"]), ["a", "b", "c"])

    def test_dedupe_case_insensitive_keeps_first(self):
        self.assertEqual(
            wx.dedupe(["Aspirin", "aspirin", "ASPIRIN"], case_insensitive=True),
            ["Aspirin"],
        )
        # default is case-sensitive: distinct casings survive
        self.assertEqual(len(wx.dedupe(["Aspirin", "aspirin"])), 2)


class NormalizeAndLengthCap(unittest.TestCase):
    def test_60_char_boundary(self):
        exactly_60 = "a" * 60
        len_61 = "a" * 61
        kept, dropped = wx.normalize_terms([exactly_60, len_61, "metoprolol"])
        self.assertIn(exactly_60, kept)
        self.assertIn("metoprolol", kept)
        self.assertEqual(dropped, [len_61])

    def test_over_length_terms_never_reach_files(self):
        long_phrase = "type 2 diabetes mellitus with diabetic chronic kidney disease stage 4"
        self.assertGreater(len(long_phrase), wx.MAX_TERM_CHARS)
        with tempfile.TemporaryDirectory() as d:
            paths = wx.write_wispr_packs([long_phrase, "nephropathy"], "Diseases", d)
            written = [t for p in paths for t in wx.read_pack(p)]
            self.assertEqual(written, ["nephropathy"])

    def test_pack_dedupe_is_case_insensitive_by_default(self):
        # Wispr de-dupes case-insensitively (keep first); packs should match so
        # we don't burn the 1,000-row budget on casing duplicates.
        kept, _ = wx.normalize_terms(["Aspirin", "aspirin", "ASPIRIN"])
        self.assertEqual(kept, ["Aspirin"])


class Chunking(unittest.TestCase):
    def test_exactly_1000_is_one_file(self):
        batches = wx.chunk([f"term{i}" for i in range(1000)])
        self.assertEqual(len(batches), 1)
        self.assertEqual(len(batches[0]), 1000)

    def test_1001_splits_into_1000_plus_1(self):
        batches = wx.chunk([f"term{i}" for i in range(1001)])
        self.assertEqual([len(b) for b in batches], [1000, 1])

    def test_2500_splits_1000_1000_500(self):
        batches = wx.chunk([f"term{i}" for i in range(2500)])
        self.assertEqual([len(b) for b in batches], [1000, 1000, 500])

    def test_byte_cap_can_bind_before_row_cap(self):
        # Long terms so the 3 MB cap trips before 1000 rows. Use a tiny cap to
        # keep the test fast while exercising the exact same code path.
        big = ["x" * 500 for _ in range(100)]
        batches = wx.chunk(big, max_bytes=10_000)  # ~503 bytes/line -> ~19/file
        self.assertGreater(len(batches), 1)
        for b in batches:
            total = sum(wx._csv_line_bytes(t) for t in b)
            self.assertLessEqual(total, 10_000)

    def test_empty_input_yields_no_batches(self):
        self.assertEqual(wx.chunk([]), [])


class FileOutput(unittest.TestCase):
    def _write(self, terms, base="Medications", **kw):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        return wx.write_wispr_packs(terms, base, self.tmp.name, **kw)

    def test_single_column_no_header_one_term_per_line(self):
        paths = self._write(["metoprolol", "lisinopril", "atorvastatin"])
        self.assertEqual(len(paths), 1)
        text = paths[0].read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertEqual(lines, ["metoprolol", "lisinopril", "atorvastatin"])
        # no header: first line is a real term
        self.assertEqual(lines[0], "metoprolol")

    def test_single_file_unnumbered_multi_file_numbered(self):
        one = self._write([f"t{i}" for i in range(10)])
        self.assertEqual([p.name for p in one], ["Medications.csv"])

        many = self._write([f"t{i}" for i in range(1500)])
        self.assertEqual([p.name for p in many], ["Medications 1.csv", "Medications 2.csv"])

    def test_always_number_forces_suffix_on_single_file(self):
        paths = self._write(["a", "b"], always_number=True)
        self.assertEqual([p.name for p in paths], ["Medications 1.csv"])

    def test_rfc4180_quoting_comma_and_quote(self):
        # Combination product names / trade formatting can carry commas/quotes.
        paths = self._write(['Aspirin, Caffeine', 'the "widowmaker" lesion'])
        raw = paths[0].read_text(encoding="utf-8").splitlines()
        self.assertEqual(raw[0], '"Aspirin, Caffeine"')
        self.assertEqual(raw[1], '"the ""widowmaker"" lesion"')
        # but they must round-trip back to the exact original strings
        self.assertEqual(wx.read_pack(paths[0]), ["Aspirin, Caffeine", 'the "widowmaker" lesion'])

    def test_utf8_roundtrip_greek_and_accents(self):
        terms = ["β-blocker", "α-fetoprotein", "Sjögren", "naïve T-cell", "µg"]
        paths = self._write(terms)
        self.assertEqual(wx.read_pack(paths[0]), terms)
        # bytes really are utf-8 (β is 2 bytes) and there is no BOM
        data = paths[0].read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
        self.assertIn("β".encode("utf-8"), data)

    def test_full_flow_sanitizes_and_dedupes_before_writing(self):
        terms = ["  metoprolol ", "metoprolol", "", "lisinopril\n", None]
        paths = self._write(terms)
        self.assertEqual(wx.read_pack(paths[0]), ["metoprolol", "lisinopril"])

    def test_every_written_file_is_within_both_caps(self):
        paths = self._write([f"medication-name-{i}" for i in range(3210)])
        self.assertEqual(len(paths), 4)  # 1000,1000,1000,210
        for p in paths:
            self.assertLessEqual(len(wx.read_pack(p)), wx.MAX_ROWS)
            self.assertLessEqual(p.stat().st_size, wx.MAX_BYTES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
