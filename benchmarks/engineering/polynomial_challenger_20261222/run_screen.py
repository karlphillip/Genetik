#!/usr/bin/env python3
"""Balanced, resumable public-API development screen."""
import argparse
import csv
import pathlib
import subprocess
import sys

ARMS = ("A", "B", "C", "P", "R")
WORKLOADS = (
    (0, "poly2"), (1, "lograd2"), (2, "poly3_sparse"),
    (3, "poly3_correlated"), (4, "nested3"), (5, "exp_product3"),
    (6, "rational3"), (7, "trig3"), (8, "feynman5"),
    (9, "sparsepoly8"), (10, "outclass3"), (11, "poly5_sparse"),
    (12, "poly3_cubic"), (13, "poly5_interactions"),
)
FIELDS = (
    "workload", "arm", "budget_cpu_s", "dataset_seed", "search_seed",
    "process_cpu_s", "elapsed_s", "initializer_status", "initializer_work",
    "proposal_features", "proposal_workspace_bytes", "proposal_work",
    "proposal_cpu_s", "raw_population_count", "final_refinement_attempts",
    "candidate_evaluations", "published_generations", "training_loss_attempts",
    "time_to_training_1e-4_s", "generation0_rng_hash", "final_train_mse",
    "interpolation_mse", "extrapolation_mse", "nodes", "depth",
    "final_rng_hash", "target_equation", "final_expression",
    "generation0_best", "initializer_detail", "provided_expressions",
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--budget", required=True, type=float, choices=(3.0, 10.0))
    parser.add_argument("--replicates", required=True, type=int)
    parser.add_argument("--dataset-base", required=True, type=int)
    parser.add_argument("--search-base", required=True, type=int)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    existing = set()
    if args.output.exists() and args.output.stat().st_size:
        with args.output.open(newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                existing.add((row["workload"], row["arm"], row["dataset_seed"],
                              row["search_seed"], row["budget_cpu_s"]))
    new_file = not args.output.exists() or not args.output.stat().st_size
    with args.output.open("a", newline="") as output:
        writer = csv.writer(output, delimiter="\t", lineterminator="\n")
        if new_file:
            writer.writerow(FIELDS)
            output.flush()
        for wi, workload in WORKLOADS:
            for rep in range(args.replicates):
                data_seed = args.dataset_base + wi * 100003 + rep * 1009
                search_seed = args.search_base + wi * 10007 + rep * 7919
                arms = ARMS[(wi + rep) % len(ARMS):] + ARMS[:(wi + rep) % len(ARMS)]
                for arm in arms:
                    key = (workload, arm, str(data_seed), str(search_seed), str(args.budget))
                    if key in existing:
                        continue
                    cmd = [str(args.driver), str(wi), arm, str(args.budget),
                           str(data_seed), str(search_seed)]
                    completed = subprocess.run(cmd, text=True, capture_output=True)
                    if completed.returncode:
                        failure = args.output.with_suffix(args.output.suffix + ".failures.tsv")
                        with failure.open("a") as f:
                            f.write("\t".join((workload, arm, str(data_seed), str(search_seed),
                                              str(completed.returncode),
                                              completed.stderr.replace("\t", " ").replace("\n", " "))) + "\n")
                        print(f"failed: {workload} {arm} dataset={data_seed}: {completed.stderr}",
                              file=sys.stderr)
                        return completed.returncode
                    lines = [line for line in completed.stdout.splitlines()
                             if line.startswith("RUN\t")]
                    if len(lines) != 1:
                        raise RuntimeError(f"expected one RUN row, got {len(lines)}")
                    fields = lines[0].split("\t")[1:]
                    if len(fields) != len(FIELDS):
                        raise RuntimeError(f"expected {len(FIELDS)} fields, got {len(fields)}")
                    writer.writerow(fields)
                    output.flush()
                    print(f"done {workload} {arm} dataset={data_seed} cpu={fields[5]}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
