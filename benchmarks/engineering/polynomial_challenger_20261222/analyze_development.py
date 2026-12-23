#!/usr/bin/env python3
"""Reproducible summaries for the five-arm public-API development screen."""
import csv
import math
import random
import statistics
import sys
from collections import Counter, defaultdict

ARMS = ("A", "B", "C", "P", "R")
THRESHOLDS = (1e-4, 1e-6, 1e-8, 1e-12)


def exact_binomial_two_sided(wins, losses):
    n = wins + losses
    if not n:
        return 1.0
    k = min(wins, losses)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n)


def recover(row, threshold):
    return (float(row["final_train_mse"]) <= threshold and
            float(row["interpolation_mse"]) <= threshold)


def percentile(values, p):
    values = sorted(values)
    return values[round((len(values) - 1) * p)]


def main(path):
    with open(path, newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    by = {}
    for row in rows:
        key = (row["workload"], row["dataset_seed"], row["arm"])
        if key in by:
            raise SystemExit(f"duplicate record {key}")
        by[key] = row
    datasets = sorted({key[:2] for key in by})
    expected = {(workload, seed, arm) for workload, seed in datasets for arm in ARMS}
    if set(by) != expected or not datasets:
        raise SystemExit(f"incomplete/unpaired screen: datasets={len(datasets)} rows={len(rows)}")
    print("AGGREGATE\tarm\tdatasets\truns\tjoint_1e-4\tjoint_1e-6\tjoint_1e-8\tjoint_1e-12\t"
          "cpu_sum\tcpu_median\tcpu_p90\tcpu_max\tinterp_median\textrap_median\tnodes_median\t"
          "runs_with_provided_proposal")
    for arm in ARMS:
        group = [row for key, row in by.items() if key[2] == arm]
        cpus = [float(row["process_cpu_s"]) for row in group]
        statuses = Counter(row["initializer_status"] for row in group)
        print("AGGREGATE", arm, len(datasets), len(group),
              *[sum(recover(row, t) for row in group) for t in THRESHOLDS],
              f"{sum(cpus):.6f}", f"{statistics.median(cpus):.6f}",
              f"{percentile(cpus, .9):.6f}", f"{max(cpus):.6f}",
              f"{statistics.median(float(row['interpolation_mse']) for row in group):.9g}",
              f"{statistics.median(float(row['extrapolation_mse']) for row in group):.9g}",
              f"{statistics.median(int(row['nodes']) for row in group):g}",
              sum(bool(row["provided_expressions"]) for row in group), sep="\t")
        print("STATUS", arm, ";".join(f"{key}:{value}" for key, value in sorted(statuses.items())), sep="\t")
    print("\nPAIR\tleft\tright\tthreshold\tleft_rec\tright_rec\twins\tlosses\tties\texact_p")
    for left, right in (("P", "A"), ("P", "B"), ("P", "C"), ("P", "R"),
                        ("R", "A"), ("R", "B"), ("C", "A"), ("C", "B")):
        for threshold in (1e-4, 1e-6):
            av = [recover(by[w, seed, left], threshold) for w, seed in datasets]
            bv = [recover(by[w, seed, right], threshold) for w, seed in datasets]
            wins = sum(a and not b for a, b in zip(av, bv))
            losses = sum(b and not a for a, b in zip(av, bv))
            print("PAIR", left, right, f"{threshold:g}", sum(av), sum(bv), wins, losses,
                  len(datasets) - wins - losses, f"{exact_binomial_two_sided(wins, losses):.9g}", sep="\t")
    print("\nWORKLOAD\tarm\tjoint_1e-4\tjoint_1e-6\tmedian_interp\tmedian_extra\tmedian_nodes\tmedian_cpu")
    workloads = sorted({key[0] for key in by})
    for workload in workloads:
        for arm in ARMS:
            group = [by[workload, seed, arm] for w, seed in datasets if w == workload]
            print("WORKLOAD", workload, arm,
                  *[sum(recover(row, t) for row in group) for t in THRESHOLDS[:2]],
                  f"{statistics.median(float(row['interpolation_mse']) for row in group):.8g}",
                  f"{statistics.median(float(row['extrapolation_mse']) for row in group):.8g}",
                  f"{statistics.median(int(row['nodes']) for row in group):g}",
                  f"{statistics.median(float(row['process_cpu_s']) for row in group):.6f}", sep="\t")
    print("\nRNG_ALIGNMENT\tcomparison\tcount\tmatching")
    # These are hashes recorded by the public-API driver at generation zero.
    for arm in ("P", "R"):
        matches = sum(by[w, seed, arm]["generation0_rng_hash"] == by[w, seed, "B"]["generation0_rng_hash"]
                      for w, seed in datasets)
        print("RNG_ALIGNMENT", f"{arm}_vs_B_generation0", len(datasets), matches, sep="\t")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: analyze_development.py development.tsv")
    main(sys.argv[1])
