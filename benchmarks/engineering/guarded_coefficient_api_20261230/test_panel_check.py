import gzip
import json
import unittest
from pathlib import Path

from panel_check import validate_metadata, validate_trace


class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).parent / "records" / "sanitize" / "confirmation"
        cls.rows = [
            json.loads(line)
            for line in gzip.decompress(
                (root / "records.jsonl.gz").read_bytes()
            ).splitlines()
        ]
        cls.ids = [case for case, _ in cls.rows]
        cls.meta_path = root / "meta.json"

    def test_schedule(self):
        meta = json.loads(self.meta_path.read_bytes())
        validate_metadata(meta, self.ids, "sanitize")
        meta["chunks"].pop()
        with self.assertRaises(ValueError):
            validate_metadata(meta, self.ids, "sanitize")

    def test_accounting(self):
        for key in ["cpu", "elapsed"]:
            meta = json.loads(self.meta_path.read_bytes())
            meta[key] = 1201
            with self.assertRaises(ValueError):
                validate_metadata(meta, self.ids, "sanitize")

    def test_release_cannot_substitute(self):
        with self.assertRaises(ValueError):
            validate_metadata(
                json.loads(self.meta_path.read_bytes()), self.ids, "release"
            )

    def test_veto_and_partial_work(self):
        case, row = next((k, r) for k, r in self.rows if r[0] == "neighborCollision")

        def mode(seq):
            return {
                "candidates": seq[0],
                "checks": seq[1],
                "rows": seq[2],
                "iterations": seq[3],
                "hits": [None] * seq[4],
            }

        expected = {
            "G": [row[1], "veto"],
            "exact": row[2],
            "layouts": row[3],
            "pruned": row[4],
            "validation": row[5],
            "checks": row[6],
            "trials": row[7],
            "collisions": [0] * row[8],
            "ind": mode(row[9]),
            "tied": mode(row[10]),
        }
        validate_trace(case, row, expected)
        for index, value in [
            (0, "refined"),
            (1, "0"),
            (8, 0),
            (12, 26),
            (13, row[13] - 1),
            (14, 1),
        ]:
            tampered = list(row)
            tampered[index] = value
            with self.assertRaises(ValueError):
                validate_trace(case, tampered, expected)


if __name__ == "__main__":
    unittest.main()
