#!/usr/bin/env python3
"""Execute the frozen schedule once, durably recording each attempted search."""
import argparse
import csv
import os
import hashlib
import pathlib
import subprocess
import sys
import time

DRIVER_FIELDS = [
    "workload","arm","process_cpu_s","elapsed_s","stop_reason","initializer_status",
    "combined_initializer_work","proposal_status","proposal_work","refit_status","refit_work",
    "estimated_workspace_bytes","initializer_cpu_s","proposal_cpu_s","support_refit_cpu_s",
    "public_search_cpu_s","final_refinement_cpu_s","evolution_loss_attempts",
    "total_loss_attempts","final_refinement_loss_attempts","candidate_evaluations",
    "published_generations","unique_structures_observed","evolution_incumbent_train_mse",
    "baseline_final_train_mse","proposal_train_mse","selected_train_mse","interpolation_mse",
    "wider_domain_mse","selected_nodes","selected_depth","fit_coefficient_count","selection",
    "generation0_rng_hash","raw_population_hash","prepared_population_hash",
    "generation_trace_hash","final_rng_hash","target_equation","generation0_best_expression",
    "evolution_incumbent_expression","baseline_final_expression","proposal_expression",
    "refitted_expression","selected_expression","raw_initial_expressions",
    "prepared_initial_expressions",
]
SCHEDULE_FIELDS = ["schedule_index","workload_index","workload","replicate","arm",
                   "dataset_seed","search_seed","budget_cpu_s"]
FIELDS = SCHEDULE_FIELDS + ["execution_status","execution_returncode","supervisor_elapsed_s",
                            "execution_error"] + DRIVER_FIELDS

def clean_error(s):
    return " ".join((s or "").replace("\t"," ").replace("\r"," ").replace("\n"," ").split())[-4000:]

def read_tsv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream,delimiter="\t"))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--driver",required=True,type=pathlib.Path)
    ap.add_argument("--schedule",required=True,type=pathlib.Path)
    ap.add_argument("--output",required=True,type=pathlib.Path)
    args=ap.parse_args()
    digest=hashlib.sha256(args.schedule.read_bytes()).hexdigest()
    if digest!="733799ebb383af02cbe28dd96944855f802a08356ccc3e2dcc966362e40d9b68":
        raise SystemExit(f"schedule SHA-256 mismatch: {digest}")
    schedule=read_tsv(args.schedule)
    if len(schedule)!=1120:
        raise SystemExit(f"expected 1,120 scheduled rows, got {len(schedule)}")
    expected=[]
    for i,r in enumerate(schedule):
        if float(r["budget_cpu_s"])!=10.0:
            raise SystemExit("schedule budget mismatch")
        expected.append((str(i),r["workload"],r["replicate"],r["arm"],r["dataset_seed"],r["search_seed"]))
    prior=[]
    if args.output.exists():
        with args.output.open(newline="") as stream:
            reader=csv.DictReader(stream,delimiter="\t")
            if reader.fieldnames!=FIELDS: raise SystemExit("existing output schema mismatch")
            prior=list(reader)
        if len(prior)>len(expected): raise SystemExit("output contains rows outside frozen schedule")
        for i,row in enumerate(prior):
            got=(row["schedule_index"],row["workload"],row["replicate"],row["arm"],row["dataset_seed"],row["search_seed"])
            if got!=expected[i]: raise SystemExit(f"non-prefix or mismatched prior row {i}")
    mode="a" if args.output.exists() else "x"
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open(mode,newline="",buffering=1) as stream:
        writer=csv.DictWriter(stream,fieldnames=FIELDS,delimiter="\t",lineterminator="\n")
        if mode=="x":
            writer.writeheader(); stream.flush(); os.fsync(stream.fileno())
        for i in range(len(prior),len(schedule)):
            row=schedule[i]
            cmd=[str(args.driver),row["workload_index"],row["arm"],row["budget_cpu_s"],
                 row["dataset_seed"],row["search_seed"]]
            t=time.monotonic()
            try:
                proc=subprocess.run(cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                    timeout=180,check=False)
                elapsed=time.monotonic()-t
                fields=proc.stdout.rstrip("\n").split("\t")
                if proc.returncode!=0:
                    raise RuntimeError(f"driver rc={proc.returncode}: {clean_error(proc.stderr)}")
                if len(fields)!=48 or fields[0]!="RUN" or fields[1]!=row["workload"] or fields[2]!=row["arm"]:
                    raise RuntimeError(f"malformed output ({len(fields)} fields): {clean_error(proc.stderr)}")
                record={k:row[k] for k in ("workload_index","workload","replicate","arm","dataset_seed","search_seed","budget_cpu_s")}
                record.update(schedule_index=str(i),execution_status="complete",execution_returncode="0",
                              supervisor_elapsed_s=f"{elapsed:.9f}",execution_error="")
                record.update(dict(zip(DRIVER_FIELDS,fields[1:])))
            except Exception as exc:
                elapsed=time.monotonic()-t
                record={k:row[k] for k in ("workload_index","workload","replicate","arm","dataset_seed","search_seed","budget_cpu_s")}
                record.update(schedule_index=str(i),execution_status="failed",execution_returncode="",
                              supervisor_elapsed_s=f"{elapsed:.9f}",execution_error=clean_error(str(exc)))
                record.update({k:"" for k in DRIVER_FIELDS})
            writer.writerow(record); stream.flush(); os.fsync(stream.fileno())
            if (i+1)%20==0 or record["execution_status"]!="complete":
                print(f"attempted {i+1}/1120 status={record['execution_status']} {row['workload']} {row['arm']}",
                      file=sys.stderr,flush=True)
    print(f"recorded {len(schedule)} schedule rows in {args.output}")

if __name__=="__main__":
    main()
