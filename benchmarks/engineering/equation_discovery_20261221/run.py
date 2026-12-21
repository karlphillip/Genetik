#!/usr/bin/env python3
import csv
import resource
import pathlib
import subprocess
import sys
import time

root = pathlib.Path(__file__).resolve().parent
binary = pathlib.Path(sys.argv[1] if len(sys.argv)>1 else "/tmp/genetik-equation-discovery")
runs_path = pathlib.Path(sys.argv[2] if len(sys.argv)>2 else root/"results/runs.tsv")
stages_path = pathlib.Path(sys.argv[3] if len(sys.argv)>3 else root/"results/stages.tsv")
runs_path.parent.mkdir(parents=True, exist_ok=True)
run_header=["workload","arm","cpu_budget_s","dataset_seed","target_equation","target_structure_key","initializer_status","initializer_detail","constructed_count","initializer_work","initializer_cpu_s","process_cpu_s","elapsed_s","loss_attempts","candidate_evaluations","published_generations","final_refinement_attempts","training_mse","interpolation_mse","extrapolation_mse","identity_challenge_mse","normalized_interpolation_rmse","nodes","depth","stop_reason","expression_structure_key","expression","search_cpu_s","search_elapsed_s"]
stage_header=["run_id","stage","rank","generation","constructed_slot","training_mse","interpolation_mse","extrapolation_mse","identity_challenge_mse","normalized_interpolation_rmse","nodes","depth","expression_structure_key","expression"]
workloads=["linear","polynomial3","rational","trig_interaction","nested3","log_radical","exp_product3","feynman5"]
with runs_path.open("w",newline="") as rf, stages_path.open("w",newline="") as sf:
    rw=csv.writer(rf,delimiter="\t",lineterminator="\n"); sw=csv.writer(sf,delimiter="\t",lineterminator="\n")
    rw.writerow(run_header);sw.writerow(stage_header)
    for wi,w in enumerate(workloads):
      for ds in [2026122101+wi*1000,2026122102+wi*1000]:
        for budget in [3,10]:
          arms=["A","B","C","D"]
          shift=(wi+ds+int(budget))%len(arms);arms=arms[shift:]+arms[:shift]
          for arm in arms:
            started=time.monotonic()
            child_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
            child_before=child_usage.ru_utime+child_usage.ru_stime
            p=subprocess.run([str(binary),str(wi),arm,str(budget),str(ds)],capture_output=True,text=True,timeout=40)
            if p.returncode:
              raise RuntimeError(f"{w} {arm} {budget}s seed={ds} exit={p.returncode}: {p.stderr[-2000:]}\n{p.stdout[-2000:]}")
            lines=p.stdout.splitlines(); run_rows=[x.split("\t") for x in lines if x.startswith("RUN\t")]; stage_rows=[x.split("\t") for x in lines if x.startswith("STAGE\t")]
            if len(run_rows)!=1: raise RuntimeError(f"expected one RUN row: {p.stdout[-2000:]}")
            r=run_rows[0][1:]
            if len(r)!=len(run_header)-2: raise RuntimeError(f"bad RUN schema {len(r)} expected {len(run_header)-2}: {r}")
            for s in stage_rows:
              fields=s[1:]
              if len(fields)!=14: raise RuntimeError(f"bad STAGE schema {len(fields)}: {fields}")
              # Driver supplies run_id, stage, rank, generation, constructed,
              # train, interpolation, extrapolation, identity, normalized, nodes, depth, expression.
              sw.writerow(fields)
            search_cpu=r[11];search_elapsed=r[12]
            elapsed=time.monotonic()-started
            child_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
            child_after=child_usage.ru_utime+child_usage.ru_stime
            r[11]=f"{child_after-child_before:.9f}";r[12]=f"{elapsed:.9f}"
            r.extend([search_cpu,search_elapsed])
            rw.writerow(r)
            print(f"{w:18s} {arm} {budget:2d}s seed={ds} process_cpu={r[11]} init_cpu={r[10]} elapsed={r[12]} stage_rows={len(stage_rows)}",flush=True)
print(f"wrote {runs_path} and {stages_path}")
