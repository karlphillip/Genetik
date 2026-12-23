#!/usr/bin/env python3
"""Independent consistency checks for the retained direct-fit records."""
import csv
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "reference/factor/reference"))
from polynomial_identity import parse_polynomial


def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def main(root):
    result = root / "results"
    raw = read(result / "confirmation-qualification.tsv")
    expected_methods = {"Q", "F", "F_factor"}
    grid = {(int(r["case"]), r["method"]): r for r in raw}
    assert len(raw) == len(grid) == 720
    assert set(grid) == {(i, m) for i in range(240) for m in expected_methods}

    extrap = read(result / "disjoint-extrapolation.tsv")
    identity = read(result / "identity-challenges.tsv")
    assert len(extrap) == len(identity) == 720
    assert {(int(r["case"]), r["method"]) for r in extrap} == set(grid)
    assert {(int(r["case"]), r["method"]) for r in identity} == set(grid)

    exact = Counter()
    accepted = Counter()
    positive_accepted = Counter()
    support = Counter()
    joint = Counter()
    disjoint = Counter()
    invalid = Counter()
    for (case, method), row in grid.items():
        dims = int(row["dimensions"])
        target = parse_polynomial(row["target_expression"], dims)
        candidate = parse_polynomial(row["candidate_expression"], dims) if row["candidate_expression"] else None
        if case < 160 and candidate is not None and target == candidate:
            exact[method] += 1
        if row["status"] == "success":
            accepted[method] += 1
            positive_accepted[method] += int(case < 160)
        if case < 160:
            assert row["status"] == "success" and candidate is not None
            assert target is not None and target.keys() == candidate.keys()
            support[method] += 1
            assert float(row["max_normalized_mse"]) <= 1e-12
            joint[method] += 1
            e = next(x for x in extrap if int(x["case"]) == case and x["method"] == method)
            assert e["candidate_present"] == "1" and e["invalid_predictions"] == "0"
            assert float(e["normalized_mse"]) <= 1e-12
            d = next(x for x in identity if int(x["case"]) == case and x["method"] == method)
            assert d["candidate_present"] == "1" and d["invalid"] == "0"
        else:
            e = next(x for x in extrap if int(x["case"]) == case and x["method"] == method)
            invalid[method] += int(e["invalid_predictions"])
            assert e["candidate_present"] == ("1" if candidate else "0")
        assert int(row["work_units"]) <= 100_000_000
        assert int(row["estimated_workspace_bytes"]) <= 64 * 1024 * 1024
        assert math.isfinite(float(row["fit_cpu_seconds"]))

    assert all(positive_accepted[m] == support[m] == joint[m] == 160 for m in expected_methods)
    assert all(exact[m] == 132 for m in expected_methods)
    assert accepted["Q"] == 205 and accepted["F"] == accepted["F_factor"] == 160
    assert all(invalid[m] == 0 for m in expected_methods)
    for case in range(160):
        assert grid[case, "Q"]["candidate_expression"] == grid[case, "F"]["candidate_expression"]
        assert grid[case, "F"]["candidate_expression"] == grid[case, "F_factor"]["candidate_expression"]
    print("verified raw matrix, training-only output bindings, exact polynomial counts, disjoint extrapolation,")
    print("resource ceilings, and deterministic positive expression equality")
    for method in ("Q", "F", "F_factor"):
        print(f"{method}: exact={exact[method]}/160 positive; accepted={accepted[method]}/240")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: verify_evidence.py TASK_DIRECTORY")
    main(Path(sys.argv[1]))
