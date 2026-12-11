import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InvoiceCLI(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run([sys.executable, ROOT / "invoice_check.py", *args],
                              capture_output=True, timeout=5)

    def test_documented_examples(self):
        for name, code in [("clean", 0), ("mixed", 1)]:
            with self.subTest(name=name):
                source = ROOT / "examples" / f"{name}.csv"
                before = hashlib.sha256(source.read_bytes()).digest()
                expected = source.with_suffix(".expected.jsonl").read_bytes()
                for _ in range(2):
                    result = self.invoke(source)
                    self.assertEqual((result.returncode, result.stdout, result.stderr),
                                     (code, expected, b""))
                self.assertEqual(hashlib.sha256(source.read_bytes()).digest(), before)

    def test_usage(self):
        for args in [(), ("a", "b")]:
            result = self.invoke(*args)
            self.assertEqual((result.returncode, result.stdout), (2, b""))
            self.assertTrue(result.stderr.strip())

    def test_late_fatal_suppresses_findings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "invoice.csv"
            for tail in [b'\n', b'A,B\n', b'A,B,"unterminated', b'A,\xff,5\n']:
                with self.subTest(tail=tail):
                    path.write_bytes(b"invoice_id,customer,amount\nA,,bad\n" + tail)
                    result = self.invoke(path)
                    self.assertEqual((result.returncode, result.stdout), (2, b""))
                    self.assertTrue(result.stderr.strip())

    def test_logical_rows_and_reordered_headers(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "invoice.csv"
            path.write_text('amount,customer,invoice_id\n.5,"Two\nLines", id \n10.,X,id\n',
                            encoding="utf-8-sig")
            result = self.invoke(path)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout,
                             b'{"row": 3, "field": "invoice_id", "reason": "DUPLICATE_ID"}\n')
