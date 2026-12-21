#!/usr/bin/env python3
"""Summarize frozen public-API confirmation records without choosing models."""
import csv
import itertools
import math
import pathlib
import statistics

ROOT = pathlib.Path(__file__).resolve().parent
SOURCE = pathlib.Path(__import__("os").environ.get("GENETIK_QUAL_OUTPUT", str(ROOT / "results" / "fresh_confirmation_10cpu_v2.tsv")))
SUMMARY = ROOT / "results" / "fresh_confirmation_summary_v2.tsv"
PAIRED = ROOT / "results" / "fresh_confirmation_paired_v2.tsv"


def exact_mcnemar(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def exact_cp(wins, n, alpha=0.05):
    if n == 0:
        return (None, None)
    from scipy.stats import beta
    lower = 0.0 if wins == 0 else float(beta.ppf(alpha / 2, wins, n - wins + 1))
    upper = 1.0 if wins == n else float(beta.ppf(1 - alpha / 2, wins + 1, n - wins))
    return lower, upper


def parse_result(row):
    fields = row["result_row"].split("\t")
    if len(fields) != 34:
        raise ValueError(f"expected 34 driver fields, got {len(fields)}")
    names = ["workload", "arm", "budget", "dataset_seed", "search_seed", "search_cpu",
             "search_elapsed", "init_cpu", "process_peak_rss", "init_peak_rss",
             "training_loss_attempts", "fitting_invocations", "fitting_loss_attempts",
             "refinement_loss_attempts", "candidate_evaluations", "published_generations",
             "attempted_generations", "unpublished_loss_attempts", "unique_structures",
             "init_status", "init_work", "init_count", "train_mse", "test_mse",
             "train_recovered", "test_recovered", "nodes", "depth", "time_first_train",
             "initial_train_mse", "initial_test_mse", "stop_reason", "rng_hash", "expression"]
    x = dict(zip(names, fields))
    for key in ("budget", "search_cpu", "search_elapsed", "init_cpu", "process_peak_rss",
                "init_peak_rss", "train_mse", "test_mse", "initial_train_mse", "initial_test_mse"):
        x[key] = float(x[key])
    for key in ("dataset_seed", "search_seed", "training_loss_attempts", "fitting_invocations",
                "fitting_loss_attempts", "refinement_loss_attempts", "candidate_evaluations",
                "published_generations", "attempted_generations", "unpublished_loss_attempts",
                "unique_structures", "init_work", "init_count", "nodes", "depth"):
        x[key] = int(x[key])
    for key in ("train_recovered", "test_recovered"):
        x[key] = bool(int(x[key]))
    x["child_process_cpu"] = float(row["child_process_cpu_seconds"])
    x["outer_elapsed"] = float(row["outer_elapsed_seconds"])
    x["sampled_peak_rss"] = int(row["sampled_peak_rss_bytes"])
    return x


def median_iqr(xs):
    xs = sorted(xs)
    return statistics.median(xs), xs[max(0, math.floor(0.25 * (len(xs) - 1)))], \
        xs[min(len(xs) - 1, math.ceil(0.75 * (len(xs) - 1)))]


def main():
    with SOURCE.open(newline="", encoding="utf-8") as f:
        raw = list(csv.DictReader(f, delimiter="\t"))
    if any(row["error"] not in ("", "-") for row in raw):
        raise SystemExit("confirmation contains a failed invocation; preserve and inspect before summarizing")
    records = [parse_result(row) for row in raw]
    groups = {}
    for record in records:
        groups.setdefault((record["workload"], int(record["dataset_seed"])), {})[record["arm"]] = record
    if any(set(group) != {"A", "B", "C"} for group in groups.values()):
        raise SystemExit("incomplete paired dataset group")
    summary_rows = []
    paired_rows = []
    for workload in sorted({r["workload"] for r in records}):
        workload_groups = [(seed, arms) for (name, seed), arms in groups.items() if name == workload]
        for arm in "ABC":
            selected = [arms[arm] for _, arms in workload_groups]
            recovered = sum(r["train_recovered"] and r["test_recovered"] for r in selected)
            train = [r["train_mse"] for r in selected]
            test = [r["test_mse"] for r in selected]
            cpu = [r["child_process_cpu"] for r in selected]
            init_cpu = [r["init_cpu"] for r in selected]
            init_nonempty = sum(r["init_count"] > 0 for r in selected)
            init_status = {}
            for r in selected:
                init_status[r["init_status"]] = init_status.get(r["init_status"], 0) + 1
            training_recovery_count = sum(r["train_recovered"] for r in selected)
            test_recovery_count = sum(r["test_recovered"] for r in selected)
            from scipy.stats import beta
            def marginal_cp(count):
                n = len(selected)
                lo = 0.0 if count == 0 else float(beta.ppf(0.025, count, n-count+1))
                hi = 1.0 if count == n else float(beta.ppf(0.975, count+1, n-count))
                return lo, hi
            train_lo, train_hi = marginal_cp(training_recovery_count)
            test_lo, test_hi = marginal_cp(test_recovery_count)
            joint_count = recovered
            joint_lo, joint_hi = marginal_cp(joint_count)
            row = {"workload": workload, "arm": arm, "n": len(selected),
                   "training_recoveries": training_recovery_count,
                   "training_recovery_cp95_low": train_lo,
                   "training_recovery_cp95_high": train_hi,
                   "test_recoveries": test_recovery_count,
                   "test_recovery_cp95_low": test_lo,
                   "test_recovery_cp95_high": test_hi,
                   "joint_recoveries": recovered,
                   "joint_recovery_cp95_low": joint_lo,
                   "joint_recovery_cp95_high": joint_hi,
                   "train_mse_median": statistics.median(train), "train_mse_p25": median_iqr(train)[1],
                   "train_mse_p75": median_iqr(train)[2], "test_mse_median": statistics.median(test),
                   "test_mse_p25": median_iqr(test)[1], "test_mse_p75": median_iqr(test)[2],
                   "child_cpu_median": statistics.median(cpu), "child_cpu_p25": median_iqr(cpu)[1],
                   "child_cpu_p75": median_iqr(cpu)[2], "search_cpu_median": statistics.median(r["search_cpu"] for r in selected),
                   "init_cpu_median": statistics.median(init_cpu), "init_nonempty": init_nonempty,
                   "init_status_counts": ";".join(f"{k}:{v}" for k,v in sorted(init_status.items())),
                   "init_work_median": statistics.median(r["init_work"] for r in selected),
                   "init_count_median": statistics.median(r["init_count"] for r in selected),
                   "candidate_evals_median": statistics.median(r["candidate_evaluations"] for r in selected),
                   "fitting_attempts_median": statistics.median(r["fitting_loss_attempts"] for r in selected),
                   "refinement_attempts_median": statistics.median(r["refinement_loss_attempts"] for r in selected),
                   "nodes_median": statistics.median(r["nodes"] for r in selected),
                   "depth_median": statistics.median(r["depth"] for r in selected),
                   "sampled_rss_median_bytes": statistics.median(r["sampled_peak_rss"] for r in selected)}
            summary_rows.append(row)
        for left, right in (("C", "A"), ("C", "B"), ("B", "A")):
            pairs = [(arms[left], arms[right]) for _, arms in workload_groups]
            wins = sum(a["train_recovered"] and a["test_recovered"] and not (b["train_recovered"] and b["test_recovered"]) for a,b in pairs)
            losses = sum(b["train_recovered"] and b["test_recovered"] and not (a["train_recovered"] and a["test_recovered"]) for a,b in pairs)
            both = sum(a["train_recovered"] and a["test_recovered"] and b["train_recovered"] and b["test_recovered"] for a,b in pairs)
            neither = len(pairs) - wins - losses - both
            lo,hi=exact_cp(wins,wins+losses)
            paired_rows.append({"workload": workload,"comparison":f"{left}-{right}","n":len(pairs),
                "left_only_wins":wins,"right_only_wins":losses,"both":both,"neither":neither,
                "net":wins-losses,"mcnemar_exact_two_sided_p":exact_mcnemar(wins,losses),
                "left_win_probability_discordant_ci_low":lo,"left_win_probability_discordant_ci_high":hi,
                "median_test_mse_left":statistics.median(a["test_mse"] for a,b in pairs),
                "median_test_mse_right":statistics.median(b["test_mse"] for a,b in pairs),
                "median_child_cpu_left":statistics.median(a["child_process_cpu"] for a,b in pairs),
                "median_child_cpu_right":statistics.median(b["child_process_cpu"] for a,b in pairs)})
    def write(path, rows):
        with path.open("w", newline="", encoding="utf-8") as f:
            writer=csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
            writer.writeheader();writer.writerows(rows)
    write(SUMMARY,summary_rows)
    write(PAIRED,paired_rows)
    print("datasets",len(groups),"runs",len(records))
    for row in paired_rows:
        if row["comparison"]=="C-A":
            print(row["workload"],row["left_only_wins"],row["right_only_wins"],row["both"],row["neither"],row["net"],row["mcnemar_exact_two_sided_p"])


if __name__ == "__main__":
    main()
