"""Adversarial checks on real training-only development traces."""

import copy
import gzip
import json
import os
import unittest
from pathlib import Path

from account import check_route
from analyze import arms_match


class AdaptiveTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(Path(os.environ["DEV_OUTPUT"]) / "runs.jsonl.gz") as f:
            cls.trace = next(x for x in map(json.loads, f) if x["case"] == 66105)

    def test_partial(self):
        r = self.trace
        runs = r["runs"]
        draw = int(r["seed"])
        self.assertEqual(check_route(runs["T"], runs["G"], draw, "G")["cap"], 0)
        record = check_route(runs["T"], runs["J"], draw, "J")
        self.assertGreater(record["cap"], 0)
        self.assertLess(record["cap"], 128)
        self.assertLessEqual(record["used"], record["cap"])

    def test_overcharge(self):
        r = self.trace
        runs = copy.deepcopy(r["runs"])
        draw = int(r["seed"])
        parts = runs["J"]["raw"].splitlines()
        trial = parts[-2].split("\t")
        trial[5] = str(int(trial[13]) + 1)
        parts[-2] = "\t".join(trial)
        runs["J"]["raw"] = "\n".join(parts) + "\n"
        with self.assertRaisesRegex(ValueError, "grant"):
            check_route(runs["T"], runs["J"], draw, "J")
        with self.assertRaisesRegex(RuntimeError, "retry limit"):
            arms_match(runs, draw)

    def test_full_start_disguised_as_partial(self):
        r = self.trace
        runs = copy.deepcopy(r["runs"])
        draw = int(r["seed"])
        parts = runs["J"]["raw"].splitlines()
        parts[-2] = runs["F"]["raw"].splitlines()[-2]
        runs["J"]["raw"] = "\n".join(parts) + "\n"
        with self.assertRaisesRegex(ValueError, "grant"):
            check_route(runs["T"], runs["J"], draw, "J")
        with self.assertRaisesRegex(RuntimeError, "retry limit"):
            arms_match(runs, draw)

    def test_missing_ninth(self):
        r = self.trace
        runs = copy.deepcopy(r["runs"])
        draw = int(r["seed"])
        runs["J"] = runs["T"]
        with self.assertRaisesRegex(ValueError, "missing retry"):
            check_route(runs["T"], runs["J"], draw, "J")
        with self.assertRaisesRegex(RuntimeError, "guard deviated"):
            arms_match(runs, draw)
