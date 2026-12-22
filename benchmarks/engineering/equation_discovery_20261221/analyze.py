#!/usr/bin/env python3
import csv, collections, pathlib, statistics
from scoring import THRESHOLDS, joint_recovery, paired_mse
root=pathlib.Path(__file__).resolve().parent
runs=list(csv.DictReader((root/'results/runs.tsv').open(),delimiter='\t'))
stages=list(csv.DictReader((root/'results/stages.tsv').open(),delimiter='\t'))
by_run=collections.defaultdict(list)
for s in stages: by_run[s['run_id']].append(s)
summary=[]; attribution=[]
for workload in sorted({r['workload'] for r in runs}):
 for budget in ('3','10'):
  paired=collections.defaultdict(dict)
  for r in runs:
   if r['workload']==workload and r['cpu_budget_s']==budget: paired[r['dataset_seed']][r['arm']]=r
  print(f'\n{workload} / {budget}s')
  for arm in 'ABCD':
   rr=[v[arm] for v in paired.values() if arm in v]
   if not rr: continue
   rec=[sum(joint_recovery(float(x['training_mse']),float(x['interpolation_mse']),t) for x in rr) for t in THRESHOLDS]
   statuses=collections.Counter(x['initializer_status'] for x in rr)
   counts=lambda key:[float(x[key]) for x in rr]
   structures=[]; exact=[]
   for x in rr:
    rid=f"{workload}-{arm}-{x['dataset_seed']}-{int(float(budget))}"
    ev=[s for s in by_run[rid] if s['stage']!='negative_control_wrong_trig']
    structures.append(len({s['expression_structure_key'] for s in ev if s['expression_structure_key']}))
    exact.append(len({s['expression'] for s in ev if s['expression']}))
   med=lambda values:statistics.median(values) if values else 0
   print(f" {arm}: n={len(rr)} joint={rec}; total CPU={med(counts('process_cpu_s')):.3f}s search CPU={med(counts('search_cpu_s')):.3f}s init={med(counts('initializer_cpu_s')):.3f}s interpMSE={med(counts('interpolation_mse')):.3g} trainMSE={med(counts('training_mse')):.3g} extrapMSE={med(counts('extrapolation_mse')):.3g} nodes/depth={med(counts('nodes'))}/{med(counts('depth'))} unique structures={med(structures)} init={dict(statuses)}")
   summary.append([workload,budget,arm,len(rr),*rec,med(counts('process_cpu_s')),med(counts('search_cpu_s')),med(counts('elapsed_s')),med(counts('initializer_cpu_s')),med(counts('training_mse')),med(counts('interpolation_mse')),med(counts('extrapolation_mse')),med(counts('identity_challenge_mse')),med(counts('normalized_interpolation_rmse')),med(counts('nodes')),med(counts('depth')),med(counts('candidate_evaluations')),med(counts('loss_attempts')),med(counts('published_generations')),med(counts('final_refinement_attempts')),med(counts('constructed_count')),med(structures),med(exact),str(dict(statuses))])
  for other in 'BCD':
   counts_mse=collections.Counter()
   add=drop=0
   for pair in paired.values():
    if 'A' not in pair or other not in pair: continue
    a=float(pair['A']['interpolation_mse']);b=float(pair[other]['interpolation_mse'])
    result=paired_mse(a if pair['A']['expression'] else None, b if pair[other]['expression'] else None)
    counts_mse[result]+=1
    ar=joint_recovery(float(pair['A']['training_mse']),a,1e-4);br=joint_recovery(float(pair[other]['training_mse']),b,1e-4)
    add+=br and not ar;drop+=ar and not br
   breakdown='/'.join(str(counts_mse[k]) for k in ('win','loss','tie','missing','invalid'))
   print(f' paired {other} vs A: interpolation-MSE wins/losses/ties/missing/invalid={breakdown}; joint-1e-4 additions/losses={add}/{drop}')
  # Candidate/returned threshold provenance is retrospective assessment only.
  order={'raw_constructed':0,'raw_initial':1,'constructed_initial_fit':2,'construction_selected':3,'generation_zero_prepared':4,'generation_zero_best':5,'evolution_best':6,'final_returned':7}
  for pair in paired.values():
   for arm,r in pair.items():
    rid=f"{workload}-{arm}-{r['dataset_seed']}-{int(float(budget))}"
    ev=[s for s in by_run[rid] if s['stage']!='negative_control_wrong_trig']
    qualifying=[s for s in ev if joint_recovery(float(s['training_mse']),float(s['interpolation_mse']),1e-4)]
    earliest=min(qualifying,key=lambda s:(order.get(s['stage'],99),int(s['generation']),int(s['rank']))) if qualifying else None
    returned=joint_recovery(float(r['training_mse']),float(r['interpolation_mse']),1e-4)
    gen0=[s for s in ev if s['stage'] in ('generation_zero_prepared','generation_zero_best')]
    evolved=[s for s in ev if s['stage']=='evolution_best']
    gen0ok=any(joint_recovery(float(s['training_mse']),float(s['interpolation_mse']),1e-4) for s in gen0)
    evo_new=any(joint_recovery(float(s['training_mse']),float(s['interpolation_mse']),1e-4) for s in evolved) and not gen0ok
    g0=next((s for s in ev if s['stage']=='generation_zero_best'),None)
    fin=next((s for s in ev if s['stage'] in ('final_returned','construction_selected')),None)
    same=bool(g0 and fin and g0['expression_structure_key']==fin['expression_structure_key'])
    attribution.append([workload,budget,arm,r['dataset_seed'],earliest['stage'] if earliest else 'none',len(qualifying),int(returned),int(evo_new),int(same),int(bool(qualifying) and not returned),int(float(r['nodes']))])
  crows=[]
  for dataset_seed,pair in paired.items():
   r=pair.get('A')
   if r:
    crows.extend(s for s in by_run[f"{workload}-A-{dataset_seed}-{int(float(budget))}"] if s['stage']=='negative_control_wrong_trig')
  if crows:
   cr=[s for s in crows if joint_recovery(float(s['training_mse']),float(s['interpolation_mse']),1e-4)]
   print(f" wrong trig control: {len(cr)}/{len(crows)} unique dataset pairs joint-1e-4; median heldout MSE={statistics.median(float(s['interpolation_mse']) for s in crows):.3g}")
with (root/'results/summary.tsv').open('w',newline='') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n');w.writerow(['workload','budget_s','arm','n','joint_1e-4','joint_1e-6','joint_1e-8','joint_1e-12','median_process_cpu_s','median_search_cpu_s','median_elapsed_s','median_initializer_cpu_s','median_training_mse','median_interpolation_mse','median_extrapolation_mse','median_identity_mse','median_normalized_interp_rmse','median_nodes','median_depth','median_candidate_evals','median_loss_attempts','median_generations','median_refinement_attempts','median_constructed_count','median_unique_structures','median_unique_expressions','initializer_status_counts']);w.writerows(summary)
with (root/'results/stage_attribution.tsv').open('w',newline='') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n');w.writerow(['workload','budget_s','arm','dataset_seed','first_joint_1e-4_stage','qualifying_retained_stages','returned_joint_1e-4','evolution_first_recovery','same_gen0_structure_returned','retained_success_lost','final_nodes']);w.writerows(attribution)
