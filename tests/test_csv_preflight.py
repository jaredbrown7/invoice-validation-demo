import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples/catalog"
RULE = {"field": "sku", "type": "required"}
CONFIG = json.dumps({"rules": [RULE]}).encode()


class PreflightTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.config = Path(folder.name) / "rules"
        self.data = Path(folder.name) / "data"

    def invoke(self, *paths):
        return subprocess.run([sys.executable, str(ROOT / "csv_preflight.py"), *paths],
                              capture_output=True, timeout=15, check=False)

    def check(self, data=b"sku\na\n", config=CONFIG, code=0):
        self.config.write_bytes(config)
        self.data.write_bytes(data)
        result = self.invoke(self.config, self.data)
        self.assertEqual(result.returncode, code, result.stderr)
        if code != 1:
            self.assertEqual(result.stdout, b"")
        self.assertEqual(bool(result.stderr), code == 2)
        return result.stdout

    def test_examples_order_repeatability_and_input_integrity(self):
        for name, code in [("clean", 0), ("mixed", 1)]:
            paths = [EXAMPLES / "rules.json", EXAMPLES / (name + ".csv")]
            hashes = [hashlib.sha256(p.read_bytes()).digest() for p in paths]
            for _ in range(2):
                result = self.invoke(*paths)
                self.assertEqual(result.returncode, code)
                self.assertEqual(result.stdout, (EXAMPLES / (name + ".expected.jsonl")).read_bytes())
            self.assertEqual(hashes, [hashlib.sha256(p.read_bytes()).digest() for p in paths])

    def test_limits(self):
        self.check(config=CONFIG.ljust(65536))
        self.check(config=CONFIG.ljust(65537), code=2)
        row = b"x" * 32768
        self.check(b"sku\n" + row)
        self.check(b"sku\n" + row + b" ", code=2)
        self.check(b"sku\n" + b"x\n" * 10000)
        self.check(b"sku\n" + b"x\n" * 10001, code=2)
        header = ",".join(["sku"] + [str(i) for i in range(29)]).encode()
        self.check(header)
        self.check(header + b",extra", code=2)
        prefix = b"sku\n" + (row + b"\n") * 255
        full = prefix + b"x" * (8388608 - len(prefix))
        self.check(full)
        self.check(full + b"x", code=2)

    def test_config_limits(self):
        for count in (1, 10, 11):
            rules = [dict(RULE, field=str(i)) for i in range(count)]
            self.check(",".join(str(i) for i in range(count)).encode(),
                       json.dumps({"rules": rules}).encode(), 2 if count > 10 else 0)
        for count in (0, 1, 100, 101):
            rule = dict(RULE, type="allowed_values", values=list(map(str, range(count))))
            self.check(b"sku", json.dumps({"rules": [rule]}).encode(),
                       0 if 1 <= count <= 100 else 2)

    def test_fatal_and_usage(self):
        for data in (b"", b"other", b"sku,sku", b"sku, ", b"sku\n\n",
                     b'sku\n""\nx,y', b'sku\n""\n"unterminated', b"sku\n\xff"):
            self.check(data, code=2)
        for config in (b'{"rules":[]}', b'{"rules":[],"rules":[]}', b'{"rules":[NaN]}',
                       b"[" * 2000 + b"]" * 2000, b"\xff",
                       json.dumps({"rules": [RULE, RULE]}).encode()):
            self.check(config=config, code=2)
        for paths in ([], [self.config], [self.config, self.data, self.data]):
            result = self.invoke(*paths)
            self.assertEqual((result.returncode, result.stdout), (2, b""))
            self.assertTrue(result.stderr)

    def test_bom_multiline_and_blank_rules(self):
        bom = b"\xef\xbb\xbf"
        rules = (EXAMPLES / "rules.json").read_bytes()
        data = b'sku,price,status\n"a\nb", , \n"a\nb",,\n"a\nb",,'
        lines = self.check(bom + data, bom + rules, 1).splitlines()
        self.assertEqual([json.loads(line) for line in lines],
                         [dict(row=n, field="sku", reason="DUPLICATE_VALUE") for n in (3, 4)])

    def test_special_files_and_symlinks(self):
        self.check()
        link = self.data.with_name("link")
        link.symlink_to(self.data)
        self.assertEqual(self.invoke(self.config, link).returncode, 0)
        self.data.unlink()
        for path in (link, link.parent):
            self.assertEqual(self.invoke(self.config, path).returncode, 2)
        os.mkfifo(self.data)
        self.assertEqual(self.invoke(self.config, link).returncode, 2)
