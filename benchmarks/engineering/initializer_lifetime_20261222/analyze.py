#!/usr/bin/env python3
"""Summarize paired constructor and public API lifetime diagnostics."""
import csv
import json
import pathlib
import statistics
import sys
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parent / "results"
CHECKER = pathlib.Path(__file__).resolve().parents[1] / "equation_discovery_20261221" / "equation_witness"


def read_run(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream, delimiter="\t"))
    return next(row for row in rows if row and row[0] == "RUN"), [
        row for row in rows if row and row[0] == "STAGE"
    ]


def recover(row, threshold):
    return float(row[18]) <= threshold and float(row[19]) <= threshold


def main():
    executions = list(csv.DictReader((ROOT / "executions.tsv").open(), delimiter="\t"))
    observations = {}
    for execution in executions:
        row, stages = read_run(ROOT / "raw" / execution["raw_output"])
        observations[(execution["variant"], row[1], row[3], row[4])] = (
            execution,
            row,
            stages,
        )

    fields = [
        "workload", "budget_cpu_s", "variant", "n", "initializer_statuses",
        "recovery_1e-4", "recovery_1e-6", "recovery_1e-8", "recovery_1e-12",
        "median_process_cpu_s", "median_elapsed_s", "median_initializer_cpu_s",
        "median_training_mse", "median_interpolation_mse", "median_extrapolation_mse",
        "median_identity_mse", "median_nodes", "median_depth", "median_candidates",
        "median_loss_attempts", "median_final_refinement_attempts",
        "median_constructed_expressions",
    ]
    summary = []
    for workload in sorted({key[1] for key in observations}):
        for budget in ("3", "10"):
            for variant in ("ordinary_refinement", "released_constructor", "lifetime_candidate"):
                values = [value for key, value in observations.items()
                          if key[:3] == (variant, workload, budget)]
                if not values:
                    continue
                executions_for_arm = [value[0] for value in values]
                runs = [value[1] for value in values]
                median = lambda index: statistics.median(float(row[index]) for row in runs)
                summary.append([
                    workload, budget, variant, len(runs),
                    str(dict(Counter(row[7] for row in runs))),
                    *(sum(recover(row, threshold) for row in runs)
                      for threshold in (1e-4, 1e-6, 1e-8, 1e-12)),
                    statistics.median(float(row["process_cpu_s"]) for row in executions_for_arm),
                    statistics.median(float(row["elapsed_s"]) for row in executions_for_arm),
                    median(11), median(18), median(19), median(20), median(21),
                    median(23), median(24), median(15), median(14), median(17), median(9),
                ])

    with (ROOT / "public-summary.tsv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(summary)

    constructor_rows = list(csv.DictReader((ROOT / "constructor-runs.tsv").open(), delimiter="\t"))
    constructor_summary = []
    for workload in sorted({row["workload"] for row in constructor_rows}):
        for variant in ("released", "lifetime"):
            values = [row for row in constructor_rows
                      if row["workload"] == workload and row["variant"] == variant]
            raw = []
            for value in values:
                text = (ROOT / "constructor-raw" / value["raw_output"]).read_text().strip()
                raw.append(dict(item.split("=", 1) for item in text.split() if "=" in item))
            constructor_summary.append([
                workload, variant, len(raw),
                str(dict(Counter(row["status"] for row in raw))),
                statistics.median(float(row["cpu_seconds"]) for row in raw),
                statistics.median(float(row["workspace_estimate"]) for row in raw),
                statistics.median(float(row["tracked_peak_delta_bytes"]) for row in raw),
                statistics.median(float(row["process_max_rss_kib"]) for row in raw),
                statistics.median(float(row["features"]) for row in raw),
                statistics.median(float(row["pair_samples"]) for row in raw),
            ])
    with (ROOT / "constructor-summary.tsv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow([
            "workload", "variant", "n", "statuses", "median_cpu_s", "median_workspace_bytes",
            "median_tracked_peak_bytes", "median_peak_rss_kib", "median_features", "median_pair_samples",
        ])
        writer.writerows(constructor_summary)

    sys.path.insert(0, str(CHECKER))
    import witness

    workload_dimensions = {
        "linear": 2, "polynomial3": 3, "rational": 2, "trig_interaction": 2,
        "nested3": 3, "log_radical": 2, "exp_product3": 3, "feynman5": 5,
    }
    witness_rows = []
    for (variant, workload, budget, seed), (_, row, _) in sorted(observations.items()):
        dimension = workload_dimensions[workload]
        box = [[-1.44, 1.44] for _ in range(dimension)]
        if workload == "rational":
            box[1] = [-1.08, 1.08]
        elif workload == "log_radical":
            box = [[0.02, 2.5], [0.02, 2.5]]
        result = witness.check({
            "id": f"{variant}-{workload}-{budget}-{seed}",
            "target": row[5],
            "expression": row[27],
            "box": box,
        })
        witness_rows.append({"workload": workload, "variant": variant,
                             "budget_cpu_s": budget, "dataset_seed": seed,
                             "box": box, **result})
    with (ROOT / "witness-dispositions.jsonl").open("w", encoding="utf-8") as stream:
        for result in witness_rows:
            stream.write(json.dumps(result, sort_keys=True, allow_nan=False) + "\n")
    print("interval witness dispositions:", dict(Counter(row["status"] for row in witness_rows)))

    for workload in sorted({key[1] for key in observations}):
        for budget in ("3", "10"):
            for comparison in (("released_constructor", "lifetime_candidate"),):
                before, after = comparison
                wins = losses = ties = 0
                recoveries_added = recoveries_lost = 0
                for seed in sorted({key[3] for key in observations if key[1:3] == (workload, budget)}):
                    a = observations[(before, workload, budget, seed)][1]
                    b = observations[(after, workload, budget, seed)][1]
                    if float(b[19]) < float(a[19]):
                        wins += 1
                    elif float(b[19]) > float(a[19]):
                        losses += 1
                    else:
                        ties += 1
                    recoveries_added += recover(b, 1e-4) and not recover(a, 1e-4)
                    recoveries_lost += recover(a, 1e-4) and not recover(b, 1e-4)
                print(f"{workload}\t{budget}s\tlifetime vs released\tMSE {wins}/{losses}/{ties}"
                      f"\trecovery +{recoveries_added}/-{recoveries_lost}")


if __name__ == "__main__":
    main()
