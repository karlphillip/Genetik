"""Descriptive screening counts and two fixed paired tests."""
from collections import Counter
import json
from math import comb, isfinite
from pathlib import Path
from statistics import median
import sys

from fresh import ARMS, FAMILIES, schedule
from replay import check, table


def valid(r):
    return (r['status']=='success' and r['stage']!='none' and
            r['axis']==r['corners']=='1' and
            all(isfinite(float(r[c])) and float(r[c])>=0 for c in ('train','interpolation','wide')))


def hit(r,t=1e-24):
    return valid(r) and max(float(r[c]) for c in ('train','interpolation','wide'))<=t


def paired(rows,ids,l,r):
    delta=[hit(rows[i,l])-hit(rows[i,r]) for i in ids]
    w,loss=delta.count(1),delta.count(-1)
    n=w+loss
    p=min(1.,2*sum(comb(n,k) for k in range(min(w,loss)+1))/2**n)
    return dict(wins=w,losses=loss,ties=len(ids)-n,p=p)


def report(scores):
    records=table(scores)
    by_id={(int(r['seed']),r['arm']):r for r in records}
    expected={(i,a) for i,*_ in schedule() for a in ARMS}
    check(len(records)==len(expected) and set(by_id)==expected,'incomplete scorecard')
    complete=all(r['status']=='success' and 0<float(r['cpu'])<=6 for r in records)
    proof=[json.loads(line) for line in scores.with_suffix('.jsonl').read_text().splitlines()]
    names={f"{i}/{a}" for (i,a),r in by_id.items() if r['status']=='success' and r['stage']!='none'}
    check(len(proof)==len(names) and {r['id'] for r in proof}==names,'incomplete witnesses')
    out=dict(complete=complete,witnesses=Counter(r['status'] for r in proof),groups={})
    for family in (*FAMILIES,'new_products','all'):
        ids=[i for i,f,*_ in schedule() if family in ('all',f)
             or (family=='new_products' and f in ('sin_product','cos_product'))]
        group=dict(n=len(ids),arms={},paired={})
        for a in ARMS:
            rr=[by_id[i,a] for i in ids]
            mse=[float(r['wide']) if valid(r) else float('inf') for r in rr]
            group['arms'][a]=dict(strict=sum(map(hit,rr)),loose=sum(hit(r,1e-12) for r in rr),
                invalid=sum(not valid(r) for r in rr),
                median_wide=median(mse) if mse and isfinite(median(mse)) else None,
                cpu=sum(float(r['cpu']) for r in rr))
        for a in 'PDJX':
            group['paired']['H'+a]=paired(by_id,ids,'H',a)
        group['paired']['XP']=paired(by_id,ids,'X','P')
        out['groups'][family]=group
    tests=out['groups']['new_products']['paired']
    first,second=sorted(('HP','HJ'),key=lambda k:tests[k]['p'])
    tests[first]['holm']=min(1.,2*tests[first]['p'])
    tests[second]['holm']=max(tests[first]['holm'],tests[second]['p'])
    return out


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
