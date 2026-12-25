"""Rebind all archived calls and independently rescore exported expressions."""
import csv
from collections import Counter
import hashlib
import math
import json
from pathlib import Path
import subprocess
import sys
import witness

def check(ok, what):
    if not ok:
        raise ValueError(what)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def table(filename):
    with filename.open() as f:
        return list(csv.DictReader(f,delimiter='\t'))

def hit(r,t=1e-24):
    return r['axis']==r['corners']=='1' and all(0<=float(r[k])<=t for k in ('train','interpolation','wide'))

def main(panel,binary):
    runs=list(map(json.loads,(panel/'runs.jsonl').read_text().splitlines()))
    scores=table(panel/'scores.tsv')
    proofs=list(map(json.loads,(panel/'witnesses.jsonl').read_text().splitlines()))
    ids={str(i) for i in range(71850000,71850162)}
    check(len(runs)==648 and {(r['seed'],r['arm']) for r in runs}=={(s,a) for s in ids for a in 'XSHC'},'schedule')
    inputs={}
    by_id={}
    drift=[]
    stats={}
    for job,r,proof in zip(runs,scores,proofs,strict=True):
        s,a=r['seed'],r['arm']
        if s not in inputs:
            inputs[s]=sha(subprocess.check_output([binary,'train',s],timeout=4))
        check(inputs[s]==job['input_sha'],'training drift')
        check(job['ok'] and job['code']==0 and job['arm']==a and
              job['seed']==s and job['family']==r['family'] and 0<job['cpu']==float(r['cpu'])<=6,'binding')
        raw=job['output']
        check(sha(('\n'.join(raw)+'\n').encode())==job['output_sha'],'output')
        check(raw[-1].split('\t')==['FINAL',a,s,r['winner'],r['train'],r['expression']],'choice')
        data=subprocess.check_output([binary,'score',s],input=r['expression']+'\n',text=True,timeout=4).strip().split('\t')
        check(data[-1]==r['target'],'target')
        fields=('axis','corners','train','interpolation','wide')
        local=dict(zip(fields,data[:5]))
        for k in fields:
            if float(local[k])!=float(r[k]):
                drift.append([s,a,k,r[k],local[k]])
        check(all(hit(local,t)==hit(r,t) for t in (1e-24,1e-12)), 'status '+s+a)
        box=[[.02,2.5]]*2 if int(s)<71850018 else [[-1.44,1.44]]*3
        check(witness.check(dict(id=s+'/'+a,expression=r['expression'],target=r['target'],box=box))==proof,'witness')
        by_id[s,a]=r
        for group in ('all','primary' if int(s)<71850108 else 'transfer',r['family']):
            c=stats.setdefault(group,{}).setdefault(a,Counter())
            c['strict']+=hit(r)
            c['loose']+=hit(r,1e-12)
            c['n']+=1
            c['cpu']+=job['cpu']
            c['invalid']+=r['axis']!='1' or r['corners']!='1' or r['wide']=='inf'
    for k,g in stats.items():
        subset=sorted(s for s in ids if k in ('all',by_id[s,'S']['family'],'primary' if int(s)<71850108 else 'transfer'))
        for p,q in ['SH','SX','CS']:
            delta=[int(hit(by_id[s,p]))-hit(by_id[s,q]) for s in subset]
            g[p+q]=[delta.count(i) for i in (1,-1,0)]
    tests={}
    for pair in ('SH','SX'):
        wins,losses,_=stats['primary'][pair]
        n=wins+losses
        tests[pair]={'p':min(1.,2*sum(math.comb(n,i) for i in range(min(wins,losses)+1))/2**n)}
    a,b=sorted(tests,key=lambda p:tests[p]['p'])
    tests[a]['holm']=min(1.,2*tests[a]['p'])
    tests[b]['holm']=max(tests[a]['holm'],tests[b]['p'])
    print(json.dumps(dict(tests=tests,drift=drift,inputs=len(inputs),outputs=len(runs),proofs=Counter(p['status'] for p in proofs),
                          groups=stats),sort_keys=True,indent=2))

if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
