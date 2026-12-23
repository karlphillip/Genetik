#!/usr/bin/env python3
"""Summarize the frozen public-search screen without changing its scorer."""
import csv
import importlib.util
import math
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

if len(sys.argv) not in (4, 5):
    raise SystemExit("usage: analyze.py SCREEN.raw.tsv SCREEN.supervisor.tsv OUT_DIR [RESCORED.tsv]")
raw_path, supervisor_path, out_dir = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
out_dir.mkdir(parents=True, exist_ok=True)
checker_path = Path(__file__).parent / "reference/factor/reference/polynomial_identity.py"
spec = importlib.util.spec_from_file_location("quadratic_exact_checker", checker_path)
checker = importlib.util.module_from_spec(spec); spec.loader.exec_module(checker)

workloads = ["poly2", "lograd2", "poly3_sparse", "poly3_correlated", "nested3",
             "exp_product3", "rational3", "trig3", "feynman5", "sparsepoly8",
             "outclass3", "poly5_sparse", "poly3_cubic", "poly5_interactions"]
arms = ("B", "Q", "F")
idx = {"workload": 1, "arm": 2, "cpu": 3, "elapsed": 4, "stop": 5,
       "init_status": 6, "init_work": 7, "proposal_status": 8, "proposal_work": 9,
       "refit_status": 10, "refit_work": 11, "workspace": 12, "init_cpu": 13,
       "proposal_cpu": 14, "refit_cpu": 15, "search_cpu": 16, "final_refine_cpu": 17,
       "search_losses": 18, "all_losses": 19, "refine_losses": 20,
       "candidate_evaluations": 21, "generations": 22, "unique_structures": 23,
       "evolution_incumbent_train": 24, "baseline_train": 25, "proposal_train": 26,
       "train": 27, "interpolation": 28, "extrapolation": 29, "nodes": 30,
       "depth": 31, "fit_coefficients": 32, "choice": 33, "rng0": 34,
       "raw_hash": 35, "prepared_hash": 36, "trace_hash": 37, "rng_end": 38,
       "target": 39, "generation0": 40, "evolution_incumbent": 41,
       "evolution_expression": 42, "proposal": 43, "refit_expression": 44,
       "final_expression": 45, "raw_expressions": 46, "prepared_expressions": 47}

def num(row, key):
    try: return float(row[key])
    except (ValueError, IndexError): return math.inf

def expr(row, key):
    return row.get(key, "")

def disposition(target_text, candidate_text):
    dims = max((int(v[1:]) for v in re.findall(r"\bx\d+\b", target_text)), default=-1) + 1
    target = checker.parse_polynomial(target_text, dims)
    candidate = checker.parse_polynomial(candidate_text, dims)
    return checker.classify(target, candidate), target, candidate

def joint(row, threshold):
    return all(math.isfinite(num(row, key)) and num(row, key) <= threshold
               for key in ("train", "interpolation", "extrapolation"))

supervisor = {}
with supervisor_path.open(newline="", encoding="utf-8") as source:
    for r in csv.DictReader(source, delimiter="\t"):
        supervisor[(int(r["workload_index"]), int(r["replicate"]), r["arm"])] = r
rows = []
with raw_path.open(newline="", encoding="utf-8") as source:
    for item in csv.DictReader(source, delimiter="\t"):
        wi, rep, arm = int(item["workload_index"]), int(item["replicate"]), item["arm"]
        sup = supervisor[(wi, rep, arm)]
        payload = item["run_output"].split("\t") if item["run_output"] else []
        if payload and payload[0] != "RUN": raise ValueError("bad driver row")
        row = {"wi": wi, "rep": rep, "arm": arm, "workload": workloads[wi],
               "dataset_seed": item["dataset_seed"], "search_seed": item["search_seed"],
               "child_cpu": float(sup["child_process_cpu_seconds"]),
               "parent_elapsed": float(sup["parent_elapsed_seconds"]),
               "return_code": int(sup["return_code"]), "wall_timeout": int(sup["wall_timeout"]),
               "output_present": bool(payload)}
        row.update({key: (payload[position] if len(payload) > position else "")
                    for key, position in idx.items()})
        row["joint_1e-4"] = joint(row, 1e-4) if payload else False
        row["joint_1e-6"] = joint(row, 1e-6) if payload else False
        row["joint_1e-12"] = joint(row, 1e-12) if payload else False
        if payload:
            d, target, candidate = disposition(row["target"], row["final_expression"])
            row["exact_disposition"] = d
            safe = row["final_expression"].replace("log(1.0)", "0.0").replace("sqrt(1.0)", "1.0")
            safe_d, _, _ = disposition(row["target"], safe)
            row["safe_constant_identity"] = safe_d == "proved_exact_real_polynomial_equality"
        else:
            row["exact_disposition"] = "unresolved_missing_run"
            row["safe_constant_identity"] = False
        rows.append(row)

if len(sys.argv) == 5:
    score_map = {}
    with Path(sys.argv[4]).open(newline="", encoding="utf-8") as source:
        for r in csv.DictReader(source, delimiter="\t"):
            score_map[(int(r["workload_index"]),int(r["replicate"]),r["arm"])] = r
    for r in rows:
        if not r["output_present"]: continue
        score = score_map[(r["wi"],r["rep"],r["arm"])]
        if score["final_expression"] != r["final_expression"]:
            raise ValueError("offline rescore expression differs from stored final expression")
        r["train"] = score["train_mse"]
        r["interpolation"] = score["interpolation_mse"]
        r["extrapolation"] = score["wider_mse"]
        r["joint_1e-4"] = joint(r,1e-4)
        r["joint_1e-6"] = joint(r,1e-6)
        r["joint_1e-12"] = joint(r,1e-12)

# Raw output for existing Fraction checker: the original checker code is not changed.
with (out_dir / "checker-input.csv").open("w", newline="", encoding="utf-8") as f:
    out = csv.writer(f, delimiter="\t", lineterminator="\n")
    out.writerow(["workload", "dataset_seed", "target_equation", "final_expression", "nodes", "train_mse", "interpolation_mse"])
    for r in rows:
        if r["output_present"]:
            out.writerow([r["workload"], r["dataset_seed"], r["target"], r["final_expression"],
                          r["nodes"], r["train"], r["interpolation"]])
with (out_dir / "score-input.tsv").open("w", newline="", encoding="utf-8") as f:
    out = csv.writer(f, delimiter="\t", lineterminator="\n")
    out.writerow(["workload_index", "replicate", "arm", "dataset_seed", "raw_expressions",
                  "prepared_expressions", "generation0_best", "evolution_incumbent",
                  "result_expression", "proposal_expression", "refit_expression", "final_expression"])
    for r in rows:
        if r["output_present"]:
            out.writerow([r["wi"], r["rep"], r["arm"], r["dataset_seed"], r["raw_expressions"],
                          r["prepared_expressions"], r["generation0"], r["evolution_incumbent"],
                          r["evolution_expression"], r["proposal"], r["refit_expression"], r["final_expression"]])

run_header = ["workload", "replicate", "arm", "dataset_seed", "search_seed", "return_code",
              "child_process_cpu_seconds", "parent_elapsed_seconds", "output_present", "stop",
              "initializer_status", "initializer_work", "proposal_status", "proposal_work",
              "refit_status", "refit_work", "proposal_cpu_seconds", "search_cpu_seconds",
              "final_refinement_cpu_seconds", "loss_attempts_total", "candidate_evaluations",
              "published_generations", "unique_structures", "training_mse", "interpolation_mse",
              "wider_mse", "joint_1e-4", "joint_1e-6", "joint_1e-12", "nodes", "depth",
              "choice", "exact_disposition", "safe_constant_identity", "final_expression", "target"]
with (out_dir / "per_run.tsv").open("w", newline="", encoding="utf-8") as f:
    out=csv.writer(f,delimiter="\t",lineterminator="\n"); out.writerow(run_header)
    for r in rows:
        out.writerow([r.get(k, "") for k in ("workload","rep","arm","dataset_seed","search_seed","return_code",
            "child_cpu","parent_elapsed","output_present","stop","init_status","init_work","proposal_status",
            "proposal_work","refit_status","refit_work","proposal_cpu","search_cpu","final_refine_cpu",
            "all_losses","candidate_evaluations","generations","unique_structures","train","interpolation",
            "extrapolation","joint_1e-4","joint_1e-6","joint_1e-12","nodes","depth","choice",
            "exact_disposition","safe_constant_identity","final_expression","target")])

def paired(a, b, predicate):
    da = {(r["wi"], r["rep"]): predicate(r) for r in rows if r["arm"] == a}
    db = {(r["wi"], r["rep"]): predicate(r) for r in rows if r["arm"] == b}
    wins = losses = ties = 0
    for k in da.keys() & db.keys():
        if da[k] and not db[k]: wins += 1
        elif db[k] and not da[k]: losses += 1
        else: ties += 1
    return wins, losses, ties

with (out_dir / "summary.tsv").open("w", newline="", encoding="utf-8") as f:
    out=csv.writer(f,delimiter="\t",lineterminator="\n")
    out.writerow(["workload","arm","scheduled","valid_output","cpu_median","cpu_total","elapsed_median",
                  "recovery_per_process_cpu_second","joint_1e-4","joint_1e-6","joint_1e-12",
                  "exact_polynomial","safe_constant_exact_additional","declines","selected_proposals",
                  "median_train","median_interpolation","median_wider","median_nodes","max_nodes"])
    for name in workloads:
        for arm in arms:
            subset=[r for r in rows if r["workload"]==name and r["arm"]==arm]
            cpu=[r["child_cpu"] for r in subset if math.isfinite(r["child_cpu"])]
            valid=[r for r in subset if r["output_present"]]
            exact=sum(r["exact_disposition"]=="proved_exact_real_polynomial_equality" for r in valid)
            safe=sum(r["safe_constant_identity"] and r["exact_disposition"]!="proved_exact_real_polynomial_equality" for r in valid)
            def med(key):
                values=[num(r,key) for r in valid if math.isfinite(num(r,key))]
                return statistics.median(values) if values else ""
            joint4=sum(r["joint_1e-4"] for r in subset); joint6=sum(r["joint_1e-6"] for r in subset); joint12=sum(r["joint_1e-12"] for r in subset)
            total_cpu=sum(cpu)
            out.writerow([name,arm,len(subset),len(valid),statistics.median(cpu) if cpu else "",total_cpu,
                statistics.median([r["parent_elapsed"] for r in subset]) if subset else "",
                joint4/total_cpu if total_cpu else "",joint4,joint6,joint12,exact,safe,
                sum(r.get("proposal_status","") not in ("", "not_requested", "success") for r in subset),
                sum(r.get("choice","")=="fit" or r.get("choice","")=="refit" for r in subset),
                med("train"),med("interpolation"),med("extrapolation"),med("nodes"),
                max((int(r["nodes"]) for r in valid if r["nodes"].isdigit()),default="")])

with (out_dir / "paired.tsv").open("w", newline="", encoding="utf-8") as f:
    out=csv.writer(f,delimiter="\t",lineterminator="\n"); out.writerow(["workload","metric","first","second","wins","losses","ties"])
    for name in workloads:
        for left,right in (("Q","B"),("F","B"),("F","Q")):
            for label, fn in [("joint_1e-4",lambda x:x["joint_1e-4"]),
                              ("joint_1e-6",lambda x:x["joint_1e-6"]),
                              ("joint_1e-12",lambda x:x["joint_1e-12"]),
                              ("exact_real_polynomial",lambda x:x["exact_disposition"]=="proved_exact_real_polynomial_equality")]:
                sub=[r for r in rows if r["workload"]==name]
                # Use keys and records restricted to this workload.
                da={(r["wi"],r["rep"]):fn(r) for r in sub if r["arm"]==left}
                db={(r["wi"],r["rep"]):fn(r) for r in sub if r["arm"]==right}
                w=l=t=0
                for k in da.keys()&db.keys():
                    if da[k] and not db[k]:w+=1
                    elif db[k] and not da[k]:l+=1
                    else:t+=1
                out.writerow([name,label,left,right,w,l,t])

print(f"rows={len(rows)} exact_checker_input={out_dir/'checker-input.csv'}")
