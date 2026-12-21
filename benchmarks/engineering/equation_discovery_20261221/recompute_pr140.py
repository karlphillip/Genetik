#!/usr/bin/env python3
"""Independent recount of the published PR #140 V2 raw run rows."""
import csv, collections, pathlib
root=pathlib.Path(__file__).resolve().parent
raw=root.parent/'constructive_resource_qualification_20261221/results/fresh_confirmation_10cpu_v2.tsv'
thresholds=(1e-4,1e-6,1e-8,1e-12)
records=list(csv.DictReader(raw.open(),delimiter='\t'))
if len(records)!=510: raise SystemExit(f'expected 510 raw records, found {len(records)}')
parsed=[]
for outer in records:
    inner=next(csv.reader([outer['result_row']],delimiter='\t'))
    if len(inner)!=34: raise SystemExit(f"bad raw row {outer['workload']} {outer['arm']}: {len(inner)} fields")
    parsed.append((outer['workload'],outer['dataset_seed'],inner))
out=root/'results/pr140_threshold_recount.tsv'
out.parent.mkdir(parents=True,exist_ok=True)
with out.open('w',newline='') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n');w.writerow(['workload','arm','threshold','n','joint_train_interpolation','generation_zero_best_joint','incremental_vs_A'])
    for workload in sorted({p[0] for p in parsed}):
      byarm={a:{} for a in 'ABC'}
      for ww,ds,r in parsed:
       if ww!=workload: continue
       if r[1] not in byarm: continue
       byarm[r[1]][ds]=r
      if any(len(byarm[a])==0 for a in byarm): raise SystemExit(f'missing arm rows for {workload}')
      if not (set(byarm['A'])==set(byarm['B'])==set(byarm['C'])): raise SystemExit(f'unpaired datasets for {workload}')
      for threshold in thresholds:
       counts={a:sum(float(r[22])<=threshold and float(r[23])<=threshold for r in byarm[a].values()) for a in 'ABC'}
       initial={a:sum(float(r[29])<=threshold and float(r[30])<=threshold for r in byarm[a].values()) for a in 'ABC'}
       extra=sum((float(byarm['C'][ds][22])<=threshold and float(byarm['C'][ds][23])<=threshold) and not (float(byarm['A'][ds][22])<=threshold and float(byarm['A'][ds][23])<=threshold) for ds in byarm['A'])
       for a in 'ABC':w.writerow([workload,a,f'{threshold:.0e}',len(byarm[a]),counts[a],initial[a],extra if a=='C' else '-'])
       print(f'{workload:18s} {threshold:.0e} A/B/C={counts["A"]}/{counts["B"]}/{counts["C"]} C-generation0={initial["C"]} C-only={extra}')
