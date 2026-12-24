#!/usr/bin/env python3
"""Check batch coverage, winner selection, caps, and trace-matched CPU results."""
import csv
import math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"


def rows(name):
    with (RESULTS / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def order(row):
    return (float(row["training_mse"]), int(row["nodes"]), row["expression"])


def main():
    import sys
    result_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else RESULTS
    def load(name):
        with (result_dir / name).open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f, delimiter="\t"))
    pairs = load("frozen-pairs.tsv")
    batch = load("batch-results.tsv")
    steps = load("d-steps.tsv")
    final = load("final-results.tsv")
    assert len(pairs) == 80 and len({(r["seed"], r["generation"]) for r in pairs}) == 80
    arms = ("A", "B", "C", "D", "D_cpu")
    grouped = defaultdict(list)
    for r in batch:
        grouped[r["arm"]].append(r)
        assert math.isfinite(float(r["training_mse"])) and float(r["training_mse"]) >= 0
        assert int(r["attempts"]) <= 128
    assert set(grouped) == set(arms) and all(len(grouped[a]) == 80 for a in arms)
    by_batch = {(r["seed"], r["generation"], r["arm"]): r for r in batch}
    by_trace = defaultdict(list)
    for r in steps:
        by_trace[r["seed"], r["generation"]].append(r)
    for key in {(r["seed"], r["generation"]) for r in pairs}:
        c = by_batch[key[0], key[1], "C"]
        dsteps = by_trace[key]
        eligible = [r for r in dsteps if float(r["cpu_s"]) <= float(c["cpu_s"])]
        d_cpu = by_batch[key[0], key[1], "D_cpu"]
        if eligible:
            latest = max(eligible, key=lambda r: int(r["trial"]))
            assert d_cpu["expression"] == latest["best_expression"]
            assert int(d_cpu["attempts"]) == int(latest["trial"])
            assert float(d_cpu["cpu_s"]) == float(latest["cpu_s"])
        else:
            assert d_cpu["stop"] == "frozen_pair_only_no_trace_within_C_budget"
    final_groups = defaultdict(list)
    for r in batch:
        final_groups[r["seed"], r["arm"]].append(r)
    assert len(final) == 20
    for winner in final:
        choices = final_groups[winner["seed"], winner["arm"]]
        expected = min(choices, key=order)
        assert winner["generation"] == expected["generation"]
        assert winner["expression"] == expected["expression"]
        assert math.isclose(float(winner["training_mse"]), float(expected["training_mse"]),
                            rel_tol=1e-12, abs_tol=1e-16)
        for field in ("training_mse", "interpolation_mse", "extrapolation_mse"):
            value = float(winner[field])
            assert math.isfinite(value) and value >= 0
    for seed in ("2026127101", "2026127102", "2026128101", "2026128102"):
        c_cpu = sum(float(r["cpu_s"]) for r in grouped["C"] if r["seed"] == seed)
        d_cpu = sum(float(r["cpu_s"]) for r in grouped["D_cpu"] if r["seed"] == seed)
        assert d_cpu <= c_cpu + 1e-12, (seed, d_cpu, c_cpu)
    print("validated_batches=80 arms=5 final_winners=20 matched_cpu_trace=pass")


if __name__ == "__main__":
    main()
