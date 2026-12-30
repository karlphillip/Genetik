"""Audit regressions. Use only a temporary copy of a closed output log."""

import gzip
import json
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from audit import bits, worker


class Records(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name) / "audit"
        self.path = self.out / "native"
        self.path.mkdir(parents=True)
        self.body = b"one"
        self.raw = b'{"cpu":0.001}\n'
        self.meta = {
            "panel": "audit",
            "mode": "native",
            "calls": 1,
            "exit": 0,
            "sha": sha256(self.body).hexdigest(),
            "inner_cpu": 0.001,
            "cpu": 0.01,
            "elapsed": 0.02,
            "log": sha256(self.raw).hexdigest(),
        }

    def read(self):
        (self.path / "out.jsonl.gz").write_bytes(gzip.compress(self.raw))
        (self.path / "meta.json").write_text(json.dumps(self.meta))
        return worker(self.out, "native", self.body, [17])

    def test_control(self):
        self.assertEqual(self.read()[0][17]["cpu"], 0.001)
        self.assertNotEqual(bits(-0.0), bits(0.0))

    def test_input_change(self):
        self.body += b"!"
        with self.assertRaisesRegex(ValueError, "binding"):
            self.read()

    def test_audit_corruption(self):
        self.raw = b"{}\n"
        with self.assertRaisesRegex(ValueError, "binding"):
            self.read()

    def test_extra_bound_row(self):
        self.raw *= 2
        self.meta["log"] = sha256(self.raw).hexdigest()
        with self.assertRaisesRegex(ValueError, "costs"):
            self.read()

    def test_incomplete(self):
        self.meta["exit"] = 1
        with self.assertRaisesRegex(ValueError, "identity"):
            self.read()

    def test_ceiling(self):
        self.meta["cpu"] = 181
        with self.assertRaisesRegex(ValueError, "costs"):
            self.read()


if __name__ == "__main__":
    unittest.main()
