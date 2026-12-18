#!/usr/bin/env python3
"""Summarize paired portfolio records with dataset-cluster uncertainty."""
import argparse
import csv
import itertools
import random
import statistics
from collections import defaultdict

def load(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))

def signflip_p(values):
    n = len(values)
    if n > 22:
        raise ValueError("exact sign flip is bounded to 22 independent datasets")
    # Two searches per dataset make cluster deltas half-integers. Count every
    # sign assignment exactly with a small sum-distribution dynamic program.
    units = [round(2 * value) for value in values]
    observed = abs(sum(units))
    counts = {0: 1}
    for value in units:
        next_counts = {}
        for subtotal, multiplicity in counts.items():
            next_counts[subtotal + value] = next_counts.get(subtotal + value, 0) + multiplicity
            next_counts[subtotal - value] = next_counts.get(subtotal - value, 0) + multiplicity
        counts = next_counts
    return sum(count for subtotal, count in counts.items()
               if abs(subtotal) >= observed) / (1 << n)

def bootstrap(values, seed=4317, reps=20000):
    r = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[r.randrange(n)] for _ in range(n)) / n for _ in range(reps))
    return means[int(.025 * reps)], means[min(reps - 1, int(.975 * reps))]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("records")
    p.add_argument("--compare", default="A")
    args = p.parse_args()
    rows = load(__import__('pathlib').Path(args.records))
    by = {(r["workload"], r["dataset_seed"], r["group_seed"], r["config"]): r for r in rows}
    workloads = sorted({r["workload"] for r in rows}, key=int)
    configs = sorted({r["config"] for r in rows})
    print("workload\tconfig\tn\trecoveries\trecovery_rate\tmedian_test_mse\tmedian_cpu\tmedian_nodes\tvs_base_search_w/l/t\tcluster_mean_delta\tcluster_ci95\tcluster_exact_p")
    for w in workloads:
        ds = sorted({r["dataset_seed"] for r in rows if r["workload"] == w})
        for config in configs:
            rr = [r for r in rows if r["workload"] == w and r["config"] == config]
            if not rr: continue
            recs = sum(int(r["recovery"]) for r in rr)
            test = [float(r["selected_test_mse"]) for r in rr]
            cpu = [float(r["cpu_seconds"]) for r in rr]
            nodes = [int(r["nodes"]) for r in rr]
            win = loss = tie = 0
            diffs = []
            for d in ds:
                left = [r for r in rr if r["dataset_seed"] == d]
                right = [by[(w, d, x["group_seed"], args.compare)] for x in left
                         if (w, d, x["group_seed"], args.compare) in by]
                if not right: continue
                left_rec = sum(int(r["recovery"]) for r in left)
                right_rec = sum(int(r["recovery"]) for r in right)
                delta = (left_rec - right_rec) / len(left)
                diffs.append(delta)
                for x in left:
                    y = by.get((w, d, x["group_seed"], args.compare))
                    if y is None: continue
                    dx = int(x["recovery"]) - int(y["recovery"])
                    win += dx > 0
                    loss += dx < 0
                    tie += dx == 0
            ci = bootstrap(diffs) if len(diffs) >= 2 else (float('nan'), float('nan'))
            pv = signflip_p(diffs) if 0 < len(diffs) <= 22 else float('nan')
            print(f"{w}\t{config}\t{len(rr)}\t{recs}\t{recs/len(rr):.4f}\t{statistics.median(test):.9g}\t{statistics.median(cpu):.6f}\t{statistics.median(nodes):.1f}\t{win}/{loss}/{tie}\t{statistics.mean(diffs) if diffs else float('nan'):.5f}\t{ci[0]:.5f},{ci[1]:.5f}\t{pv:.6g}")

if __name__ == "__main__": main()
