#!/usr/bin/env python3
"""Independent held-out scoring of frozen PR #107 retrospective selections."""
import csv
import hashlib
import json
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / 'research/accuracy_constrained_selection_20261205'
OUT = ROOT / 'research/pr107_postsearch_retrospective_20261206'
sys.path.insert(0, str(STUDY / 'source/v4'))
import assess_select_v4 as assessor

selections_path = OUT / 'target-selections.tsv'
freeze = json.loads((OUT / 'selection-freeze.json').read_text())
if hashlib.sha256(selections_path.read_bytes()).hexdigest() != freeze['sha256']:
    raise SystemExit('frozen selection hash mismatch')
with selections_path.open() as stream:
    selections = list(csv.DictReader(stream, delimiter='\t'))
if len(selections) != 8:
    raise SystemExit('expected eight frozen selections')
archive_rows = {}
with (STUDY / 'results/scorecard.csv').open() as stream:
    for row in csv.DictReader(stream):
        if row['selector'] == 'ordinary_lowest_training_loss':
            archive_rows[row['run_id']] = row
results=[]
for row in selections:
    run = row['run_id']; task=run[0]
    train=str(STUDY / f'inputs/task-{task}-training.csv')
    held=str(STUDY / f'inputs/task-{task}-heldout.csv')
    base=assessor.score(row['incumbent_equation'], train, held)
    selected=assessor.score(row['selected_equation'], train, held)
    archived=archive_rows[run]
    if abs(base['normalized_rmse']-float(archived['normalized_rmse'])) > 1e-12:
        raise SystemExit(f'{run}: public independent baseline score disagrees with archive')
    changed=selected['normalized_rmse']-base['normalized_rmse']
    results.append({
        'run_id':run,'task':task,'status':row['status'],'selected_unchanged':row['selected_equation']==row['incumbent_equation'],
        'incumbent_equation':row['incumbent_equation'],'selected_equation':row['selected_equation'],
        'incumbent_nodes':int(archived['nodes']),'selected_nodes':int(archived['nodes']),
        'incumbent_training_mse_public_api':float(row['incumbent_mse']),'selected_training_mse_public_api':float(row['selected_training_mse']),
        'incumbent_normalized_rmse':base['normalized_rmse'],'selected_normalized_rmse':selected['normalized_rmse'],
        'paired_normalized_rmse_change':changed,'incumbent_recovered':base['recovered'],'selected_recovered':selected['recovered'],
        'recovery':'retained' if base['recovered'] and selected['recovered'] else 'lost' if base['recovered'] and not selected['recovered'] else 'gained' if not base['recovered'] and selected['recovered'] else 'not_recovered',
        'source_divisor_status':selected['domain']['status'],'source_divisor_count':selected['domain']['divisor_count'],
        'work_units':int(row['work_units']),'cpu_seconds':float(row['cpu_seconds']),'api_status':row['status'],
        'resource_stop':row['work_limit']=='1','pair_limit_reached':row['status']=='pair_limit',
        'retained_terms_used_by_selected_equation':[] if row['selected_equation']==row['incumbent_equation'] else None,
        'heldout_rows':selected['heldout_rows']
    })
summary={
 'retrospective':True,'frozen_selection_sha256':freeze['sha256'],'rows':results,
 'counts':{'unchanged':sum(r['selected_unchanged'] for r in results),'improved_error':sum(r['paired_normalized_rmse_change']<0 for r in results),'worsened_error':sum(r['paired_normalized_rmse_change']>0 for r in results),'recovery_retained':sum(r['recovery']=='retained' for r in results),'recovery_lost':sum(r['recovery']=='lost' for r in results),'resource_stops':sum(r['resource_stop'] for r in results),'pair_limits':sum(r['pair_limit_reached'] for r in results),'failures':sum(r['api_status']=='failure' for r in results)},
 'total_cpu_seconds':sum(r['cpu_seconds'] for r in results),'total_work_units':sum(r['work_units'] for r in results)
}
(OUT/'heldout-scores.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
fields=['run_id','task','api_status','selected_unchanged','incumbent_nodes','selected_nodes','incumbent_normalized_rmse','selected_normalized_rmse','paired_normalized_rmse_change','recovery','source_divisor_status','source_divisor_count','work_units','cpu_seconds','resource_stop','pair_limit_reached']
with (OUT/'scorecard.csv').open('w',newline='') as stream:
 w=csv.DictWriter(stream,fieldnames=fields,lineterminator='\n');w.writeheader();w.writerows({k:r[k] for k in fields} for r in results)
print(json.dumps({'counts':summary['counts'],'total_cpu_seconds':summary['total_cpu_seconds'],'total_work_units':summary['total_work_units'],'rows':len(results)},sort_keys=True))
