#!/usr/bin/env python3
"""Run the frozen 14-workload, five-pair, four-arm Jetson screen serially."""
import argparse
import csv
import itertools
import pathlib
import subprocess
import sys

HEADER = [
    "workload", "arm", "dataset_seed", "search_seed", "process_cpu_s", "elapsed_s", "stop_reason",
    "initializer_status", "combined_initializer_work", "proposal_status", "proposal_work",
    "refit_status", "refit_work", "estimated_workspace_bytes", "initializer_cpu_s", "proposal_cpu_s",
    "support_refit_cpu_s", "public_search_cpu_s", "final_refinement_cpu_s", "evolution_loss_attempts",
    "total_loss_attempts", "final_refinement_loss_attempts", "candidate_evaluations", "published_generations",
    "unique_structures_observed", "evolution_incumbent_train_mse", "baseline_final_train_mse",
    "proposal_train_mse", "selected_train_mse", "interpolation_mse", "wider_domain_mse", "selected_nodes",
    "selected_depth", "fit_coefficient_count", "selection", "generation0_rng_hash", "raw_population_hash",
    "prepared_population_hash", "generation_trace_hash", "final_rng_hash", "target_equation",
    "generation0_best_expression", "evolution_incumbent_expression", "baseline_final_expression",
    "proposal_expression", "refitted_expression", "selected_expression", "raw_initial_expressions",
    "prepared_initial_expressions",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--driver", required=True, type=pathlib.Path)
    ap.add_argument("--input", required=True, type=pathlib.Path)
    ap.add_argument("--output", required=True, type=pathlib.Path)
    ap.add_argument("--budget", default="10", type=str)
    args = ap.parse_args()
    if args.output.exists():
        raise SystemExit(f"refusing to overwrite {args.output}")
    pairs = {}
    with args.input.open(newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row["arm"] != "B":
                continue
            key = row["workload"], row["dataset_seed"]
            if key in pairs:
                raise SystemExit(f"duplicate source pair: {key}")
            pairs[key] = row["search_seed"]
    if len(pairs) != 70 or len({k[0] for k in pairs}) != 14:
        raise SystemExit(f"expected 70 pairs across 14 workloads, found {len(pairs)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    arms = "BPQR"
    workload_order = ["poly2", "lograd2", "poly3_sparse", "poly3_correlated", "nested3",
                      "exp_product3", "rational3", "trig3", "feynman5", "sparsepoly8",
                      "outclass3", "poly5_sparse", "poly3_cubic", "poly5_interactions"]
    if set(workload_order) != {k[0] for k in pairs}:
        raise SystemExit("source workload set differs from pinned 14-family suite")
    records = 0
    with args.output.open("x", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(HEADER)
        for wi, workload in enumerate(workload_order):
            workload_pairs = sorted((k, v) for k, v in pairs.items() if k[0] == workload)
            if len(workload_pairs) != 5:
                raise SystemExit(f"{workload} has {len(workload_pairs)} pairs")
            for dataset_index, ((_, data_seed), search_seed) in enumerate(workload_pairs):
                start = (wi + dataset_index) % len(arms)
                schedule = arms[start:] + arms[:start]
                for arm in schedule:
                    cmd = [str(args.driver), str(wi), arm, args.budget, data_seed, search_seed]
                    proc = subprocess.run(cmd, check=False, text=True, stdout=subprocess.PIPE,
                                          stderr=subprocess.PIPE, timeout=60)
                    if proc.returncode != 0:
                        raise RuntimeError(f"failed {cmd}: rc={proc.returncode} stderr={proc.stderr[-2000:]}")
                    fields = proc.stdout.rstrip("\n").split("\t")
                    if len(fields) != 48 or fields[0] != "RUN" or fields[1] != workload or fields[2] != arm:
                        raise RuntimeError(f"malformed driver output for {cmd}: {len(fields)} fields")
                    writer.writerow([fields[1], fields[2], data_seed, search_seed, *fields[3:]])
                    f.flush()
                    records += 1
                    if records % 20 == 0:
                        print(f"completed {records}/280", file=sys.stderr, flush=True)
    print(f"wrote {records} paired search rows to {args.output}")

if __name__ == "__main__":
    main()
