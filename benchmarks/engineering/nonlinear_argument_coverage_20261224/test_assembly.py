#!/usr/bin/env python3
"""Deterministic integrity checks for the archived nonlinear assembly screen."""
import csv
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
R = ROOT / "results"


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


raw = rows(R / "assembly-raw.tsv")
batches = [x for x in raw if x["type"] == "BATCH"]
final = [x for x in raw if x["type"] == "FINAL"]
assert len(batches) == 80
assert len(final) == 12
assert all(int(x["proposals"]) == 46 for x in batches)
assert all(int(x["guided_trials"]) <= 8 for x in batches)
assert all(int(x["random_trials"]) <= 8 for x in batches)
assert all(x["guided_trials"] == x["random_trials"] for x in batches)
assert sum(int(x["proposals"]) for x in batches) == 3680

terms = rows(R / "assembly-terms.tsv")
sources = rows(R / "assembly-term-sources.tsv")
assert sum(int(x["raw_terms"]) for x in batches) == len(sources) == 218590
assert sum(int(x["unique_terms"]) for x in batches) == len(terms) == 20428
assert sum(int(x["exact_duplicates"]) for x in batches) == 198162
assert all(int(x["raw_terms"]) == int(x["unique_terms"]) + int(x["exact_duplicates"]) for x in batches)

time = (R / "assembly-time.txt").read_text()
assert "completed_batches=80" in time and "capped=0" in time
assert float(time.split("cpu_s=")[1].split("\t")[0]) <= 300
assert float(time.split("elapsed_s=")[1].split("\t")[0]) <= 600

verify = (R / "archived-b-verify.txt").read_text()
assert sum(line.startswith("VERIFY\t") and "\tpass\t" in line for line in verify.splitlines()) == 4

witness = [json.loads(x) for x in (R / "assembly-witnesses.jsonl").read_text().splitlines()]
assert len(witness) == 12
assert all(x["status"] == "disproved" for x in witness)
assert not any(x["status"] == "proved" for x in witness)

summary = (R / "assembly-summary.txt").read_text()
assert "SUMMARY log_radical B n 2" in summary
assert "SUMMARY exp_product3 random n 2" in summary

print("assembly records valid: 80 batches, 12 final outputs, 218,590 source occurrences, 20,428 unique terms, 12 witnessed counterexamples")
