#!/usr/bin/env python3
"""Apply the retained Fraction-based polynomial checker to replay output."""
import csv
import importlib.util
import re
import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: exact_polynomial_check.py REPLAY.tsv")
checker_path = Path(__file__).parent / "reference" / "polynomial_identity.py"
spec = importlib.util.spec_from_file_location("quadratic_reference_identity", checker_path)
checker = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(checker)

with open(sys.argv[1], newline="", encoding="utf-8") as source:
    rows = csv.DictReader(source, delimiter="\t")
    print("workload\tdataset_seed\tdisposition\ttarget_terms\tcandidate_terms\tnodes\ttrain_mse\tinterpolation_mse")
    for row in rows:
        workload = row["workload"]
        if not workload.startswith("poly") and workload != "sparsepoly8":
            continue
        dimensions = max((int(v[1:]) for v in re.findall(r"\bx\d+\b", row["target_equation"])), default=-1) + 1
        target = checker.parse_polynomial(row["target_equation"], dimensions)
        candidate = checker.parse_polynomial(row["final_expression"], dimensions)
        disposition = checker.classify(target, candidate)
        print("\t".join((workload, row["dataset_seed"], disposition,
                         str(len(target or {})), str(len(candidate or {})), row["nodes"],
                         row["train_mse"], row["interpolation_mse"])))
