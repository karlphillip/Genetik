#!/usr/bin/env python3
"""Read-only integrity and independent score verifier for this study."""
import csv,gzip,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def fail(message):raise SystemExit('verification failed: '+message)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
 # Check committed file hashes before reading any scientific evidence.
 manifest=ROOT/'EVIDENCE-SHA256SUMS'
 if not manifest.is_file():fail('missing EVIDENCE-SHA256SUMS')
 for line in manifest.read_text().splitlines():
  if not line.strip():continue
  expected,name=line.split('  ',1);path=ROOT/name
  if not path.is_file():fail(f'manifest path missing: {name}')
  if sha(path)!=expected:fail(f'checksum mismatch: {name}')
 sys.path.insert(0,str(ROOT/'source'))
 from assessor import assess
 plan=json.loads((ROOT/'plan/study-plan.json').read_text())
 protocol=json.loads((ROOT/'frozen/program.json').read_text())
 psha=(ROOT/'frozen/PROGRAM.sha256').read_text().split()[0]
 if sha(ROOT/'frozen/program.json')!=psha:fail('bounded program digest mismatch')
 if plan['base_sha']!=protocol['source_commit']:fail('base SHA mismatch')
 binary=gzip.decompress((ROOT/'binaries/search_adapter.gz').read_bytes())
 if hashlib.sha256(binary).hexdigest()!=plan['build']['binary_sha256']:fail('archived binary digest mismatch')
 runs=ROOT/'frozen/runs'; frozen=json.loads((runs/'freeze-winners/stdout.bin').read_text())
 if frozen.get('status')!='frozen':fail('winner freeze absent')
 fby={x['run_id']:x for x in frozen['runs']}
 score_docs={t:json.loads((runs/f'score-{t}/stdout.bin').read_text()) for t in ('A','B')}
 rows=[]
 for task in ('A','B'):
  training=ROOT/'inputs'/f'task-{task}-training.csv';held=(ROOT/'inputs'/f'task-{task}-heldout.csv').read_bytes()
  archived={x['run_id']:x for x in score_docs[task]['rows']}
  for seed in plan['seeds'][task]:
   for arm in ('ordinary','seeded'):
    rid=f'{task}-{seed}-{arm}'
    if rid not in fby or rid not in archived:fail('missing expected frozen row '+rid)
    entry=fby[rid];out=entry.get('output');rec=json.loads((runs/rid/'receipt.json').read_text())
    if entry.get('process_status')!='completed' or rec.get('status')!='completed':fail('incomplete process '+rid)
    if not out or not out.get('equation') or out.get('adapter_exit_code')!=0:fail('missing model '+rid)
    if out.get('stop')!='cancelled' or out.get('candidate_evaluations',0)<=120:fail('planned time stop or candidate count mismatch '+rid)
    score=assess(out['equation'],training,held,out.get('public_model_predictions'))
    row=archived[rid]
    if abs(score['normalized_rmse']-row.get('normalized_rmse',math.inf))>1e-15:fail('winner score mismatch '+rid)
    if score['training_prediction_check']['status']!='matched':fail('native prediction mismatch '+rid)
    if arm=='seeded':
     if not out.get('initializer_offered') or not out.get('admitted'):fail('seed missing or rejected '+rid)
     seed_score=assess(out['initializer_equation'],training,held)
     if abs(seed_score['normalized_rmse']-row['initializer_assessment']['normalized_rmse'])>1e-15:fail('offered seed score mismatch '+rid)
    elif out.get('initializer_offered') or out.get('initializer_work_units')!=0:fail('ordinary arm has initializer '+rid)
    rows.append((task,seed,arm,score['normalized_rmse'],score['recovered']))
 if len(rows)!=16 or len(fby)!=16:fail('expected exactly 16 frozen target outputs')
 decisions=[]
 for task in ('A','B'):
  for seed in plan['seeds'][task]:
   o=next(r for r in rows if r[:3]==(task,seed,'ordinary'))
   s=next(r for r in rows if r[:3]==(task,seed,'seeded'))
   delta=s[3]-o[3];label='tie' if abs(delta)<=1e-12 else ('seeded_better' if delta<0 else 'seeded_worse')
   pa=next(p for p in json.loads((runs/'aggregation/stdout.bin').read_text())['pairs'] if p['task']==task and p['seed']==seed)
   if pa.get('outcome')!=label:fail('paired label mismatch '+task+'/'+str(seed))
   decisions.append(label)
 qualifier=ROOT/'rehearsal/qualification-program-v5/frozen/runs'
 for arm in ('ordinary','seeded'):
  out=json.loads((qualifier/f'qualification-{arm}/stdout.bin').read_text())
  if out['candidate_evaluations']<=120 or not out.get('equation'):fail('synthetic timed qualification did not export/search beyond 120')
  if arm=='seeded' and not (out['initializer_offered'] and out['admitted']):fail('synthetic seed qualification failed')
 with (ROOT/'results/scorecard.csv').open(newline='') as f:csvrows=list(csv.DictReader(f))
 if len(csvrows)!=16:fail('scorecard row count')
 for x in csvrows:
  found=next((r for r in rows if r[:3]==(x['task'],int(x['seed']),x['arm'])),None)
  if not found or abs(float(x['final_normalized_rmse'])-found[3])>1e-15:fail('rendered scorecard mismatch '+x['run_id'])
 result={'status':'verified','planned_target_rows':16,'frozen_rows':len(fby),'scored_rows':len(rows),'paired_decisions':len(decisions),'checksum_files':sum(bool(x.strip()) for x in manifest.read_text().splitlines()),'writes_performed':False}
 print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
