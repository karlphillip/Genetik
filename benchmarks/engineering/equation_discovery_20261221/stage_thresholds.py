#!/usr/bin/env python3
"""Retrospective stage attribution for each numerical threshold."""
import collections, csv, pathlib
root=pathlib.Path(__file__).resolve().parent
runs=list(csv.DictReader((root/'results/runs.tsv').open(),delimiter='\t'))
stages=list(csv.DictReader((root/'results/stages.tsv').open(),delimiter='\t'))
by=collections.defaultdict(list)
for stage in stages: by[stage['run_id']].append(stage)
order={'raw_constructed':0,'raw_initial':1,'constructed_initial_fit':2,'construction_selected':3,'generation_zero_prepared':4,'generation_zero_best':5,'evolution_best':6,'final_returned':7}
with (root/'results/stage_thresholds.tsv').open('w',newline='') as f:
    out=csv.writer(f,delimiter='\t',lineterminator='\n')
    out.writerow(['workload','arm','budget_s','dataset_seed','threshold','first_retained_stage','candidate_count_meeting_joint_threshold','returned_joint_threshold'])
    for run in runs:
        run_id=f"{run['workload']}-{run['arm']}-{run['dataset_seed']}-{int(float(run['cpu_budget_s']))}"
        candidates=[s for s in by[run_id] if s['stage']!='negative_control_wrong_trig']
        for threshold in (1e-4,1e-6,1e-8,1e-12):
            good=[s for s in candidates if float(s['training_mse'])<=threshold and float(s['interpolation_mse'])<=threshold]
            first=min(good,key=lambda s:(order.get(s['stage'],99),int(s['generation']),int(s['rank']))) if good else None
            recovered=float(run['training_mse'])<=threshold and float(run['interpolation_mse'])<=threshold
            out.writerow([run['workload'],run['arm'],run['cpu_budget_s'],run['dataset_seed'],f'{threshold:.0e}',first['stage'] if first else 'none',len(good),int(recovered)])
