#!/usr/bin/env python3
"""One-sided real-function counterexample checks after training selection."""
import csv, json, pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'equation_discovery_20261221'/'equation_witness'))
from witness import check
R=ROOT/'results'
traces=[R/'log_radical-2026127101-trace.txt',R/'log_radical-2026127102-trace.txt',R/'exp_product3-2026128101-trace.txt',R/'exp_product3-2026128102-trace.txt']
targets={}
for path in traces:
    runs=[x.split('\t') for x in path.read_text().splitlines() if x.startswith('RUN\t')]
    if len(runs)!=1: raise ValueError(f'RUN rows {path}')
    row=runs[0];targets[(row[1],row[4])]=row[5]
raw=list(csv.reader((R/'assembly-raw.tsv').open(),delimiter='\t'))
final=[r for r in raw[1:] if r[0]=='FINAL']
if len(final)!=12: raise ValueError('final row count')
results=[]
for row in final:
    _,family,seed,arm,origin,train,interp,extra,nodes,depth,selected,challenger_origin,challenger_train,challenger_interp,challenger_extra,challenger_nodes,challenger_depth,challenger=row
    if arm=='B': candidates=[('selected',selected)]
    else: candidates=[('selected',selected)]
    # The output schema preserves challenger separately. Deduplicate identical
    # returned text so each mathematical candidate gets one disposition.
    if challenger and challenger not in [x[1] for x in candidates]: candidates.append(('standalone_challenger',challenger))
    box=[[0.02,2.5]]*2 if family=='log_radical' else [[-1.44,1.44]]*3
    for role,expr in candidates:
        out=check({'id':f'{family}/{seed}/{arm}/{role}','target':targets[(family,seed)],'expression':expr,'box':box})
        results.append(out)
with (R/'assembly-witnesses.jsonl').open('w') as f:
    for x in results:f.write(json.dumps(x,sort_keys=True)+'\n')
from collections import Counter
print(Counter(x['status'] for x in results))
for x in results: print(x['id'],x['status'],x.get('point_hex',''),x.get('reason','') or '-')
