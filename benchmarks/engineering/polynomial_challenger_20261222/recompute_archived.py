#!/usr/bin/env python3
"""Independent recomputation of the archived five-arm compact experiment."""
import csv
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "results"
PATH = ROOT / "archived_confirmation_metrics.tsv"
ARMS = "ABCDE"
THRESHOLDS = (1e-4, 1e-6, 1e-8, 1e-12)
POLY = {"poly2", "poly3_sparse", "poly3_correlated", "poly5_sparse", "sparsepoly8"}


def mcnemar(wins: int, losses: int) -> float:
    n = wins + losses
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)


def recovered(row, threshold):
    return float(row["final_train_mse"]) <= threshold and float(row["interpolation_mse"]) <= threshold


def main():
    with PATH.open(newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    by = {}
    for row in rows:
        key = (row["workload"], row["dataset_seed"], row["arm"])
        if key in by:
            raise SystemExit(f"duplicate run key: {key}")
        by[key] = row
    workloads = sorted({row["workload"] for row in rows})
    datasets = sorted({(row["workload"], row["dataset_seed"]) for row in rows})
    if len(rows) != 1200 or len(by) != 1200 or len(datasets) != 240:
        raise SystemExit("expected 1,200 records and 240 independent dataset groups")
    for workload, seed in datasets:
        if {(a, (workload, seed, a) in by) for a in ARMS} != {(a, True) for a in ARMS}:
            raise SystemExit(f"incomplete paired group: {workload}/{seed}")

    print("scope\tworkload\tarm\truns\trec_1e-4\trec_1e-6\trec_1e-8\trec_1e-12\t"
          "cpu_total_s\tcpu_median_s\tcpu_max_s\tcpu_over_10s\tmedian_train_mse\t"
          "median_interpolation_mse\tmedian_extrapolation_mse\tmedian_nodes\tmedian_losses\tinit_statuses")
    for workload in ["ALL"] + workloads:
        selected = rows if workload == "ALL" else [r for r in rows if r["workload"] == workload]
        for arm in ARMS:
            group = [r for r in selected if r["arm"] == arm]
            cpus = [float(r["process_cpu_s"]) for r in group]
            losses = [int(r["training_loss_attempts"]) + int(r["final_refinement_loss_attempts"]) for r in group]
            statuses = Counter(r["initializer_status"] for r in group)
            print("ALL" if workload == "ALL" else "FAMILY", workload, arm, len(group),
                  *[sum(recovered(r, threshold) for r in group) for threshold in THRESHOLDS],
                  f"{sum(cpus):.9f}", f"{statistics.median(cpus):.9f}", f"{max(cpus):.9f}",
                  sum(cpu > 10 for cpu in cpus),
                  f"{statistics.median(float(r['final_train_mse']) for r in group):.9g}",
                  f"{statistics.median(float(r['interpolation_mse']) for r in group):.9g}",
                  f"{statistics.median(float(r['extrapolation_mse']) for r in group):.9g}",
                  f"{statistics.median(int(r['nodes']) for r in group):g}",
                  f"{statistics.median(losses):g}",
                  ";".join(f"{key}:{value}" for key, value in sorted(statuses.items())), sep="\t")

    print("\nPAIR\tA\tB\tthreshold\tn\trecoverA\trecoverB\twinsA\tlossesA\tties\tmcnemar_exact_two_sided")
    for threshold in THRESHOLDS:
        for lhs, rhs in (("C", "A"), ("C", "B"), ("C", "D"), ("C", "E"),
                         ("D", "A"), ("D", "B"), ("D", "C"), ("D", "E")):
            va = [recovered(by[w, seed, lhs], threshold) for w, seed in datasets]
            vb = [recovered(by[w, seed, rhs], threshold) for w, seed in datasets]
            wins = sum(a and not b for a, b in zip(va, vb))
            losses = sum(b and not a for a, b in zip(va, vb))
            print("ALL", lhs, rhs, f"{threshold:g}", len(datasets), sum(va), sum(vb), wins,
                  losses, len(datasets) - wins - losses, f"{mcnemar(wins, losses):.12g}", sep="\t")

    print("\nFAMILY_PAIR\tfamily\tA\tB\trecoverA_1e-4\trecoverB_1e-4\tA_wins\tA_losses\tA_ties\t"
          "exact_mcnemar\tmedian_interp_A\tmedian_interp_B\tmedian_ratio_A_over_B\tmedian_nodes_A\tmedian_nodes_B")
    family_sets = [("ALL", workloads), ("POLYNOMIAL", sorted(POLY)),
                   ("NONPOLYNOMIAL", sorted(set(workloads) - POLY))]
    family_sets.extend((workload, [workload]) for workload in workloads)
    for family, members in family_sets:
        pairs = [(w, seed) for w, seed in datasets if w in members]
        for lhs, rhs in (("C", "A"), ("C", "B"), ("C", "D"), ("C", "E"),
                         ("D", "A"), ("D", "B"), ("D", "C"), ("D", "E")):
            av = [recovered(by[w, seed, lhs], 1e-4) for w, seed in pairs]
            bv = [recovered(by[w, seed, rhs], 1e-4) for w, seed in pairs]
            wins = sum(x and not y for x, y in zip(av, bv))
            losses = sum(y and not x for x, y in zip(av, bv))
            interp_a = [float(by[w, seed, lhs]["interpolation_mse"]) for w, seed in pairs]
            interp_b = [float(by[w, seed, rhs]["interpolation_mse"]) for w, seed in pairs]
            ratios = [a / b if b else (1 if a == 0 else math.inf) for a, b in zip(interp_a, interp_b)]
            print(family, lhs, rhs, sum(av), sum(bv), wins, losses, len(pairs) - wins - losses,
                  f"{mcnemar(wins, losses):.12g}", f"{statistics.median(interp_a):.12g}",
                  f"{statistics.median(interp_b):.12g}", f"{statistics.median(ratios):.12g}",
                  f"{statistics.median(int(by[w, seed, lhs]['nodes']) for w, seed in pairs):g}",
                  f"{statistics.median(int(by[w, seed, rhs]['nodes']) for w, seed in pairs):g}", sep="\t")

    # Same stratified dataset-paired bootstrap and RNG seed as the archived analysis.
    print("\nBOOTSTRAP\tC_minus_comparator\tmean_risk_difference\tlow95\thigh95")
    rng = random.Random(20261222)
    for rhs in "ABDE":
        strata = []
        for workload in workloads:
            seeds = [seed for w, seed in datasets if w == workload]
            strata.append([int(recovered(by[workload, seed, "C"], 1e-4)) -
                           int(recovered(by[workload, seed, rhs], 1e-4)) for seed in seeds])
        diffs = []
        for _ in range(20000):
            total = sum(sum(values[rng.randrange(len(values))] for _ in values)
                        for values in strata)
            diffs.append(total / len(datasets))
        diffs.sort()
        observed = sum(int(recovered(by[w, seed, "C"], 1e-4)) -
                       int(recovered(by[w, seed, rhs], 1e-4)) for w, seed in datasets) / len(datasets)
        print("BOOTSTRAP", rhs, f"{observed:.6f}", f"{diffs[500]:.6f}", f"{diffs[19499]:.6f}", sep="\t")

    # The predeclared multiplicity family was C vs A/B/E. Report D as an exploratory comparator.
    raw = [(mcnemar(*[sum(recovered(by[w, s, "C"], 1e-4) and not recovered(by[w, s, a], 1e-4)
                           for w, s in datasets),
                       sum(recovered(by[w, s, a], 1e-4) and not recovered(by[w, s, "C"], 1e-4)
                           for w, s in datasets)]), a) for a in "ABE"]
    adjusted = {}
    running = 0.0
    for rank, (p, comparator) in enumerate(sorted(raw)):
        running = max(running, min(1.0, p * (len(raw) - rank)))
        adjusted[comparator] = running
    print("\nHOLM_C_PRIMARY\tcomparator\traw_p\tholm_adjusted_p")
    for p, comparator in sorted(raw, key=lambda item: "ABE".index(item[1])):
        print("HOLM_C_PRIMARY", comparator, f"{p:.12g}", f"{adjusted[comparator]:.12g}", sep="\t")

    primary = [r for r in rows if r["arm"] == "C"]
    print("\nCOST\tarm\truns\tcpu_sum_s\trecoveries\trecoveries_per_process_cpu_second")
    for arm in ARMS:
        group = [r for r in rows if r["arm"] == arm]
        cpu = sum(float(r["process_cpu_s"]) for r in group)
        rec = sum(recovered(r, 1e-4) for r in group)
        print("COST", arm, len(group), f"{cpu:.9f}", rec, f"{rec/cpu:.9f}", sep="\t")


if __name__ == "__main__":
    main()
