#!/usr/bin/env python3
import csv,json,re,resource,subprocess,time
from pathlib import Path
D=Path(__file__).resolve().parent; ROOT=D.parents[3]; RES=D/'results'; R=D/'refit-chunks/all-refits.tsv'
rows=list(csv.DictReader(R.open(),delimiter='\t'))
# Exact independent scoring after all arms and selected candidates are frozen.
feed=[]; meta=[]
for r in rows:
 feed.append(f"{r['seed']}\t{r['expression']}\n"); meta.append((r['seed'],r['mode'],r['arm'],'candidate'))
runlaws={}
for p in sorted((D/'traces').glob('*.trace.tsv')):
 for line in p.read_text().splitlines():
  if line.startswith('RUN\t'):
   v=line.split('\t'); runlaws[int(v[4])]=v[5]
# Family-specific wrong-law controls are diagnostics only and use no search selection.
for seed,target in sorted(runlaws.items()):
 if seed<2026128000:
  m=re.fullmatch(r'([0-9.eE+-]+)\*log\(x0 \+ 1\.1\) \+ ([0-9.eE+-]+)\*sqrt\(x1 \+ 1\.2\) \+ ([0-9.eE+-]+)',target)
  if not m: raise RuntimeError(f'log target parse: {target}')
  a,b,c=m.groups(); wrong=f'{a}*log(x0 + 1.1) + {b}*(x1 + 1.2) + {c}'
 else:
  m=re.fullmatch(r'([0-9.eE+-]+)\*exp\(([0-9.eE+-]+)\*x0\*x1\) \+ ([0-9.eE+-]+)\*sin\(([0-9.eE+-]+)\*x2\)',target)
  if not m: raise RuntimeError(f'exp target parse: {target}')
  a,b,c,d=m.groups();wrong=f'{a}*(1 + {b}*x0*x1) + {c}*sin({d}*x2)'
 feed.append(f'{seed}\t{wrong}\n');meta.append((seed,'post-selection','negative-control','wrong-family-law'))
base=resource.getrusage(resource.RUSAGE_CHILDREN);t=time.monotonic()
p=subprocess.run([str(ROOT/'build/probe_fresh'),'--score'],input=''.join(feed),text=True,capture_output=True,check=True)
r=resource.getrusage(resource.RUSAGE_CHILDREN);cpu=r.ru_utime+r.ru_stime-base.ru_utime-base.ru_stime
out=[]
for m,line in zip(meta,p.stdout.splitlines()):
 v=line.split('\t')
 if len(v)!=6 or int(v[0])!=int(m[0]):raise RuntimeError('assessment score binding')
 out.append((*m,float(v[1]),float(v[2]),float(v[3]),float(v[4]),int(v[5])))
with (RES/'outside-assessment.tsv').open('w') as f:
 f.write('seed\tmode\tarm\tkind\ttraining_mse\tinterpolation_mse\twider_mse\toutside_box_mse\toutside_rows\n')
 for x in out:f.write('\t'.join(map(str,x))+'\n')
# Interval witnesses: target law vs primary cap-matched winner, plus A/S1/random controls
# and the family-specific wrong equations. Real-function witnesses only; never proof.
selected=[x for x in rows if x['mode']=='cpu' and x['arm'] in ('A','S1','SdivScale','SrandDivScale')]
wits=[]
for x in selected:
 seed=int(x['seed']); target=runlaws[seed]; box=[[.02,2.5],[.02,2.5]] if seed<2026128000 else [[-1.44,1.44]]*3
 wits.append({'id':f"{seed}:{x['mode']}:{x['arm']}",'target':target,'expression':x['expression'],'box':box})
for seed,target in sorted(runlaws.items()):
 # use same control text recorded by reproducing the regex above
 score=next(x for x in out if x[0]==seed and x[3]=='wrong-family-law')
 # retrieve expression again from feed metadata to avoid altering scorer records
 expr=feed[meta.index((seed,'post-selection','negative-control','wrong-family-law'))].split('\t',1)[1].strip()
 box=[[.02,2.5],[.02,2.5]] if seed<2026128000 else [[-1.44,1.44]]*3
 wits.append({'id':f'{seed}:wrong-control','target':target,'expression':expr,'box':box})
with (RES/'witness-inputs.jsonl').open('w') as f:
 for w in wits:f.write(json.dumps(w,separators=(',',':'))+'\n')
wb=resource.getrusage(resource.RUSAGE_CHILDREN); wt=time.monotonic()
ww=subprocess.run(['python3',str(D/'witness.py'),str(RES/'witness-inputs.jsonl')],text=True,capture_output=True,check=True)
wa=resource.getrusage(resource.RUSAGE_CHILDREN); witness_cpu=(wa.ru_utime+wa.ru_stime)-(wb.ru_utime+wb.ru_stime); witness_elapsed=time.monotonic()-wt
(RES/'witness-results.jsonl').write_text(ww.stdout)
statuses={}
for line in ww.stdout.splitlines():
 q=json.loads(line);statuses[q['status']]=statuses.get(q['status'],0)+1
print(f'ASSESS score_cpu_s={cpu:.9f} score_elapsed_s={time.monotonic()-t:.9f} witness_cpu_s={witness_cpu:.9f} witness_elapsed_s={witness_elapsed:.9f} records={len(out)} witnesses={len(wits)} statuses={statuses}')
(RES/'assessment-cost.txt').write_text(f'scoring_cpu_seconds={cpu:.9f}\nscoring_elapsed_seconds={time.monotonic()-t:.9f}\nwitness_cpu_seconds={witness_cpu:.9f}\nwitness_elapsed_seconds={witness_elapsed:.9f}\nscored_records={len(out)}\nwitness_records={len(wits)}\nstatuses={statuses}\n')
