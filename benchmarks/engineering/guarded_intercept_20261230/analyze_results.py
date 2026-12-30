"""Verify paired runs, score identity outcomes, and attribute P gains to starts."""

import csv
import gzip
import hashlib
import json
import math
import resource
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import algebra
import witness

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
N_COMMIT = "b32cf3ec94bef77b3789f8ce1feb47e22462dcb8"
AUDIT_COMMIT = "75a1887baa50634879120dc8383cfa5177c00b47"


def show(revision, path):
    return subprocess.check_output(["git", "-C", str(REPO), "show", f"{revision}:{path}"])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def exact_p(wins, losses):
    n = wins + losses
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)


def output_fields(raw):
    lines = [line.split("\t") for line in raw.splitlines()]
    pools = [row for row in lines if row[0] == "pool"]
    trials = [row for row in lines if row[0] == "trial"]
    finals = [row for row in lines if row[0] == "final"]
    if len(pools) != 2 or len(finals) != 1:
        raise ValueError("worker output structure")
    final = finals[0]
    if len(final) >= 11:
        prefix_index = int(final[8])
        prefix_expr = "." if prefix_index < 0 else final[10]
    else:
        eligible = [(float(row[8]), index, row[12]) for index, row in enumerate(trials[:8])
                    if float(row[7]) <= 1e-12 and math.isfinite(float(row[8]))]
        if eligible:
            _, prefix_index, prefix_expr = min(eligible)
        else:
            prefix_index, prefix_expr = -1, "."
    final_index = int(final[4])
    final_expr = "." if final_index < 0 else final[5]
    return {"pools": pools, "trials": trials, "final": final,
            "final_index": final_index, "final_expression": final_expr,
            "prefix_index": prefix_index, "prefix_expression": prefix_expr}


def verify_training_record(record, frozen):
    if record["case"] != frozen["case"] or record["train_sha256"] != frozen["train_sha256"]:
        raise ValueError("training record is not bound to the frozen schedule")
    if record["order"] != (["N", "P"] if frozen["index"] % 2 == 0 else ["P", "N"]):
        raise ValueError("arm order differs from frozen alternation")
    parsed = {}
    for arm in ("N", "P"):
        run = record["runs"].get(arm)
        if not run or run.get("returncode") != 0 or run.get("failure"):
            raise ValueError(f"missing or failed {arm} worker at {record['case']}")
        rss = run.get("native_peak_rss_kib")
        if arm == "P" and (not isinstance(rss, int) or rss <= 0 or rss > 512 * 1024):
            raise ValueError(f"missing or out-of-bound native process RSS at {record['case']} {arm}")
        if arm == "N":
            highwater = run.get("parent_children_ru_maxrss_kib_so_far")
            if not isinstance(highwater, int) or highwater <= 0 or highwater > 512 * 1024:
                raise ValueError(f"missing or out-of-bound parent RSS high-water at {record['case']} {arm}")
        data = output_fields(run["raw"])
        if len(data["trials"]) not in (8, 9):
            raise ValueError(f"wrong start count for {arm} {record['case']}")
        attempts = 0
        for i, trial in enumerate(data["trials"]):
            if len(trial) != 15:
                raise ValueError("trial record width")
            cap = int(trial[13])
            used = int(trial[5])
            if not (1 <= used <= cap <= 128):
                raise ValueError("per-start fitting cap")
            attempts += used
            if i == 8 and int(trial[13]) != min(128, 1152 - sum(int(t[5]) for t in data["trials"][:8])):
                raise ValueError("conditional ninth cap")
        if attempts != int(data["final"][3]) or attempts > 1152:
            raise ValueError("aggregate attempt accounting")
        if data["final_index"] >= len(data["trials"]):
            raise ValueError("selected start index")
        if data["prefix_index"] >= 8:
            raise ValueError("prefix winner cannot be ninth")
        eligible = [(float(row[8]), i) for i, row in enumerate(data["trials"])
                    if float(row[7]) <= 1e-12 and math.isfinite(float(row[8]))]
        best = min(eligible)[1] if eligible else -1
        if best != data["final_index"]:
            raise ValueError("training-only final selection mismatch")
        pfx = [(float(row[8]), i) for i, row in enumerate(data["trials"][:8])
               if float(row[7]) <= 1e-12 and math.isfinite(float(row[8]))]
        prefix_best = min(pfx)[1] if pfx else -1
        if prefix_best != data["prefix_index"]:
            raise ValueError("training-only eight-start selection mismatch")
        if best >= 0 and data["final_expression"] != data["trials"][best][12]:
            raise ValueError("final expression does not match training winner")
        if prefix_best >= 0 and data["prefix_expression"] != data["trials"][prefix_best][12]:
            raise ValueError("prefix expression does not match training winner")
        parsed[arm] = data
    if parsed["N"]["pools"] != parsed["P"]["pools"]:
        raise ValueError(f"N/P start pool differs at {record['case']}")
    for i in range(8):
        n, p = parsed["N"]["trials"][i], parsed["P"]["trials"][i]
        if n[1] != p[1] or n[2:5] != p[2:5] or n[10] != p[10]:
            raise ValueError(f"N/P ordinary start changed at {record['case']} slot {i}")
    return parsed


def score_outcome(expr, score, target, case, arm, variant, witnesses):
    if expr == ".":
        if score["status"] != "refused":
            raise ValueError("refusal has score")
        return {"returned": 0, "strict": 0, "proof": 0, "disposition": "refused",
                "finite": None, "nodes": None, "depth": None, "mse": [None] * 4}
    if score["status"] != "scored" or score["expression"] != expr:
        raise ValueError("candidate/assessment mismatch")
    mse = score["mse"]
    valid = len(mse) == 4 and all(v is not None and math.isfinite(v) and v >= 0 for v in mse)
    strict = int(valid and max(mse[:3]) <= 1e-24)
    proof = int(algebra.identity(expr, target))
    check = witness.check({"id": f"{case}_{arm}_{variant}", "target": target,
                           "expression": expr, "box": [[-0.9, 0.9]] * 3})
    if proof and check["status"] == "disproved":
        raise ValueError("restricted proof contradicts interval witness")
    witnesses[f"{case}_{arm}_{variant}"] = check
    return {"returned": 1, "strict": strict, "proof": proof, "finite": int(valid),
            "disposition": "proved" if proof else check["status"],
            "nodes": score["nodes"], "depth": score["depth"], "mse": mse}


def root_offset(target):
    try:
        return sum(coefficient for monomial, coefficient in algebra.canonical(target)
                   if monomial == ())
    except Exception:
        return None


def main():
    if len(sys.argv) != 4:
        raise SystemExit("training.jsonl scores.jsonl output directory required")
    started_wall = time.monotonic()
    started_cpu = time.process_time() + resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
    training_file, scores_file, output_dir = map(Path, sys.argv[1:])
    output_dir.mkdir(parents=True, exist_ok=False)
    schedule = json.loads((HERE / "schedule.json").read_text())["training_only_schedule"]
    archived = [
        json.loads(line)
        for line in gzip.decompress(
            show(N_COMMIT, "benchmarks/engineering/full_ninth_20261229/evidence/runs.jsonl.gz")
        ).splitlines()
    ]
    n_by_case = {int(item["case"]): item for item in archived}
    audit = json.loads(
        show(AUDIT_COMMIT, "benchmarks/engineering/coefficient_ambiguity_20261229/data/keys.json")
    )
    keys = {int(item["case"]): item for item in audit
            if item["source"] == "N" and item["panel"] == "ninth"}
    records = [json.loads(line) for line in training_file.read_text().splitlines()]
    scored = [json.loads(line) for line in scores_file.read_text().splitlines()]
    if len(records) != len(scored) or len(records) != 241:
        raise ValueError("training/scoring coverage")
    if [r["case"] for r in records] != [s["case"] for s in scored]:
        raise ValueError("training/scoring identity mismatch")
    witnesses = {}
    cases = []
    for index, (record, score_row, frozen) in enumerate(zip(records, scored, schedule, strict=True)):
        frozen = {**frozen, "index": index}
        parsed = verify_training_record(record, frozen)
        case = int(record["case"])
        target = n_by_case[case]["target"]
        key = keys[case]
        if score_row["sha256"]["train"] != record["train_sha256"]:
            raise ValueError(f"scoring input is not bound to training case {case}")
        old_raw = n_by_case[case]["runs"]["N"]["raw"]
        old_lines = [line.split("\t") for line in old_raw.splitlines()]
        old_pools = [line for line in old_lines if line[0] == "pool"]
        old_trials = [line for line in old_lines if line[0] == "trial"]
        old_final = next(line for line in old_lines if line[0] == "final")
        current_n = parsed["N"]
        group = record["group"]
        offset = root_offset(target)
        genuine = offset is not None and offset != 0
        row = {"case": case, "group": group, "name": record["name"], "grid": record["grid"],
               "target_offset": str(offset), "genuine_offset": int(genuine),
               "train_sha256": record["train_sha256"]}
        for arm in ("N", "P"):
            arm_scores = score_row["scores"][arm]
            expressions = {"final": parsed[arm]["final_expression"],
                           "eight_start": parsed[arm]["prefix_expression"]}
            for variant, expression in expressions.items():
                outcome = score_outcome(expression, arm_scores[variant], target, case,
                                        arm, variant, witnesses)
                row[f"{arm}_{variant}_returned"] = outcome["returned"]
                row[f"{arm}_{variant}_strict"] = outcome["strict"]
                row[f"{arm}_{variant}_proof"] = outcome["proof"]
                row[f"{arm}_{variant}_finite"] = outcome["finite"]
                row[f"{arm}_{variant}_disposition"] = outcome["disposition"]
                row[f"{arm}_{variant}_nodes"] = outcome["nodes"]
                row[f"{arm}_{variant}_depth"] = outcome["depth"]
                row[f"{arm}_{variant}_mse"] = outcome["mse"]
                row[f"{arm}_{variant}_expression"] = expression
            row[f"{arm}_winner_start"] = parsed[arm]["final_index"]
            row[f"{arm}_ninth_ran"] = int(len(parsed[arm]["trials"]) == 9)
            row[f"{arm}_attempts"] = int(parsed[arm]["final"][3])
            row[f"{arm}_cpu_seconds"] = record["runs"][arm]["cpu_seconds"]
            row[f"{arm}_elapsed_seconds"] = record["runs"][arm]["elapsed_seconds"]
            row[f"{arm}_peak_rss_kib"] = record["runs"][arm]["native_peak_rss_kib"]
            row[f"{arm}_parent_children_rss_highwater_kib"] = record["runs"][arm].get(
                "parent_children_ru_maxrss_kib_so_far")
            row[f"{arm}_p_profile_rows"] = sum(
                int(line.split("\t")[10]) for line in record["runs"][arm]["raw"].splitlines()
                if line.startswith("pwork\t")
            ) if arm == "P" else 0
            row[f"{arm}_p_profile_operations"] = sum(
                int(line.split("\t")[11]) for line in record["runs"][arm]["raw"].splitlines()
                if line.startswith("pwork\t")
            ) if arm == "P" else 0
            row[f"{arm}_exact_trial_fits"] = sum(
                int(algebra.identity(trial[12], target))
                for trial in parsed[arm]["trials"]
            )
        archived_base = key.get("base")
        row["archived_N_expression"] = archived_base["expression"] if archived_base else old_final[5]
        row["archived_N_proof"] = int(bool(archived_base) and
                                       algebra.identity(archived_base["expression"], target))
        row["archived_N_strict"] = int(bool(archived_base) and
                                        max(archived_base["mse"][:3]) <= 1e-24)
        row["archived_N_exact_mse_match"] = (
            int(row["N_final_mse"] == archived_base["mse"]) if archived_base else None)
        row["x86_N_pool_match"] = int(old_pools == current_n["pools"])
        row["x86_N_start_identity_match"] = int(
            len(old_trials) >= 8 and len(current_n["trials"]) >= 8 and
            all(old_trials[i][1:5] == current_n["trials"][i][1:5] and
                old_trials[i][10] == current_n["trials"][i][10] for i in range(8))
        )
        row["x86_N_winner_index_match"] = int(int(old_final[4]) == current_n["final_index"])
        row["x86_N_expression_text_match"] = int(old_final[5] == current_n["final_expression"])
        row["x86_N_return_match"] = int((old_final[5] != ".") == (current_n["final_expression"] != "."))
        row["x86_N_archive_baseline_expression_match"] = int(
            (archived_base["expression"] if archived_base else ".") == current_n["final_expression"]
        )
        cases.append(row)

    def tally(items, arm, variant="final"):
        node_counts = [x[f"{arm}_{variant}_nodes"] for x in items
                       if x[f"{arm}_{variant}_nodes"] is not None]
        return {"n": len(items), "returns": sum(x[f"{arm}_{variant}_returned"] for x in items),
                "strict": sum(x[f"{arm}_{variant}_strict"] for x in items),
                "nonfinite_returned": sum(x[f"{arm}_{variant}_returned"] and
                                           x[f"{arm}_{variant}_finite"] == 0 for x in items),
                "restricted_proofs": sum(x[f"{arm}_{variant}_proof"] for x in items),
                "dispositions": dict(Counter(x[f"{arm}_{variant}_disposition"] for x in items)),
                "median_nodes": statistics.median(node_counts) if node_counts else None}

    def paired(items, metric, variant="final"):
        diffs = [x[f"P_{variant}_{metric}"] - x[f"N_{variant}_{metric}"] for x in items]
        wins, losses = diffs.count(1), diffs.count(-1)
        return {"wins": wins, "losses": losses, "ties": diffs.count(0),
                "net": wins - losses, "two_sided_exact_sign_p": exact_p(wins, losses),
                "discordant_ids_P_only": [x["case"] for x in items
                                           if x[f"P_{variant}_{metric}"] == 1 and x[f"N_{variant}_{metric}"] == 0],
                "discordant_ids_N_only": [x["case"] for x in items
                                           if x[f"P_{variant}_{metric}"] == 0 and x[f"N_{variant}_{metric}"] == 1]}

    groups = {name: [x for x in cases if x["group"] == name]
              for name in ("ordinary", "stress", "regression", "legacy")}
    genuine_ordinary = [x for x in groups["ordinary"] if x["genuine_offset"]]
    zero_ordinary = [x for x in groups["ordinary"] if not x["genuine_offset"]]
    summary = {
        "case_count": len(cases),
        "by_group": {name: {"N": tally(items, "N"), "P": tally(items, "P"),
                            "N_eight_start": tally(items, "N", "eight_start"),
                            "P_eight_start": tally(items, "P", "eight_start"),
                            "proof_pair": paired(items, "proof"),
                            "strict_pair": paired(items, "strict"),
                            "eight_start_proof_pair": paired(items, "proof", "eight_start"),
                            "eight_start_strict_pair": paired(items, "strict", "eight_start"),
                            "genuine_offset_cases": sum(x["genuine_offset"] for x in items),
                            "genuine_offset_strict_pair": paired([x for x in items if x["genuine_offset"]], "strict"),
                            "zero_offset_strict_pair": paired([x for x in items if not x["genuine_offset"]], "strict")}
                     for name, items in groups.items()},
        "ordinary_offset_subgroups": {
            "genuine_nonzero_root_offset": {"n": len(genuine_ordinary),
                "N": tally(genuine_ordinary, "N"), "P": tally(genuine_ordinary, "P"),
                "strict_pair": paired(genuine_ordinary, "strict"),
                "proof_pair": paired(genuine_ordinary, "proof")},
            "zero_root_offset": {"n": len(zero_ordinary),
                "N": tally(zero_ordinary, "N"), "P": tally(zero_ordinary, "P"),
                "strict_pair": paired(zero_ordinary, "strict"),
                "proof_pair": paired(zero_ordinary, "proof")}},
        "overall": {"N": tally(cases, "N"), "P": tally(cases, "P"),
                    "N_eight_start": tally(cases, "N", "eight_start"),
                    "P_eight_start": tally(cases, "P", "eight_start"),
                    "proof_pair": paired(cases, "proof"), "strict_pair": paired(cases, "strict"),
                    "eight_start_proof_pair": paired(cases, "proof", "eight_start"),
                    "eight_start_strict_pair": paired(cases, "strict", "eight_start")},
        "process_cpu_seconds": {arm: sum(x[f"{arm}_cpu_seconds"] for x in cases) for arm in ("N", "P")},
        "process_elapsed_seconds": {arm: sum(x[f"{arm}_elapsed_seconds"] for x in cases) for arm in ("N", "P")},
        "process_peak_rss_kib": {
            "N": {"per_search_native": "unavailable; original N worker has no RSS record",
                  "parent_children_highwater_kib": max(x["N_parent_children_rss_highwater_kib"] for x in cases)},
            "P": {"per_search_native_median": statistics.median(x["P_peak_rss_kib"] for x in cases),
                  "per_search_native_maximum": max(x["P_peak_rss_kib"] for x in cases),
                  "parent_children_highwater_kib": max(x["P_parent_children_rss_highwater_kib"] for x in cases)}},
        "cpu_ratio_P_over_N": sum(x["P_cpu_seconds"] for x in cases) / sum(x["N_cpu_seconds"] for x in cases),
        "conditional_ninth": {arm: sum(x[f"{arm}_ninth_ran"] for x in cases) for arm in ("N", "P")},
        "ninth_winners": {arm: sum(x[f"{arm}_winner_start"] == 8 for x in cases) for arm in ("N", "P")},
        "exact_fit_candidates": {arm: sum(x[f"{arm}_exact_trial_fits"] for x in cases) for arm in ("N", "P")},
        "P_profile_work": {"rows": sum(x["P_p_profile_rows"] for x in cases),
                           "operations": sum(x["P_p_profile_operations"] for x in cases)},
        "archived_N_checks": {"returns": sum(x["archived_N_expression"] != "." for x in cases),
                              "proofs": sum(x["archived_N_proof"] for x in cases),
                              "strict": sum(x["archived_N_strict"] for x in cases),
                              "exact_scored_MSE_matches": sum(x["archived_N_exact_mse_match"] == 1 for x in cases),
                              "scored_MSE_comparisons": sum(x["archived_N_exact_mse_match"] is not None for x in cases)},
        "x86_N_arm64_replay": {key: sum(x[key] for x in cases) for key in (
            "x86_N_pool_match", "x86_N_start_identity_match", "x86_N_winner_index_match",
            "x86_N_expression_text_match", "x86_N_return_match",
            "x86_N_archive_baseline_expression_match")},
        "x86_N_discrepancy_ids": {key: [x["case"] for x in cases if not x[key]] for key in (
            "x86_N_pool_match", "x86_N_start_identity_match", "x86_N_winner_index_match",
            "x86_N_expression_text_match", "x86_N_return_match",
            "x86_N_archive_baseline_expression_match")},
        "input_sources": {"N": N_COMMIT, "audit": AUDIT_COMMIT,
                          "schedule_sha256": digest((HERE / "schedule.json").read_bytes())},
        "analysis_resources": {"elapsed_seconds": time.monotonic() - started_wall,
                               "process_tree_cpu_seconds": time.process_time() + resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime - started_cpu,
                               "python_children_peak_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss},
    }
    with (output_dir / "per_case.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(cases[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(cases)
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    with (output_dir / "witnesses.jsonl").open("w") as stream:
        for key in sorted(witnesses):
            stream.write(json.dumps({"key": key, **witnesses[key]}, sort_keys=True,
                                    separators=(",", ":")) + "\n")
    print(json.dumps({"overall": summary["overall"], "cpu_ratio": summary["cpu_ratio_P_over_N"],
                      "groups": {g: {a: (v["restricted_proofs"], v["strict"]) for a, v in
                                     (("N", summary["by_group"][g]["N"]),
                                      ("P", summary["by_group"][g]["P"]))}
                                 for g in groups}}, sort_keys=True))


if __name__ == "__main__":
    main()
