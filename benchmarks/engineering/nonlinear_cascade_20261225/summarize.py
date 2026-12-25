"""Fresh-data comparison. Missing or invalid candidates count as misses."""
from collections import Counter
import json
import math
from pathlib import Path
from statistics import median
import sys
from analysis import hit
from panel import fresh, families
from replay import table, require


def paired(rows,ids,left,right):
    delta=[hit(rows[i,left])-hit(rows[i,right]) for i in ids]
    w,l=delta.count(1),delta.count(-1)
    n=w+l
    p=min(1.,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n)
    return dict(wins=w,losses=l,ties=len(ids)-n,p=p)


def summary(folder,plan):
    rows=table(folder/'scores.tsv')
    expect=[(s,f,a) for s,f,order in plan for a in order]
    require([(r['seed'],r['family'],r['arm']) for r in rows]==expect,'coverage')
    by_id={(r['seed'],r['arm']):r for r in rows}
    complete=all(r['status']=='success' and 0<float(r['cpu'])<=6 for r in rows)
    checks=list(map(json.loads,(folder/'witnesses.jsonl').read_text().splitlines()))
    require([p['id'] for p in checks]==[r['seed']+'/'+r['arm'] for r in rows if r['expression']!='.'],
            'witnesses')
    results=dict(complete=complete,identity=Counter(p['status'] for p in checks),groups={})
    for name in (*families,'original','extension','all'):
        ids=[s for s,f,_ in plan if name in (f,'all','original' if f in families[:6] else 'extension')]
        if not ids:
            continue
        group=dict(n=len(ids),arms={},paired={})
        for a in 'XSHC':
            rr=[by_id[i,a] for i in ids]
            mse=[float(r['wide']) if hit(r,math.inf) else math.inf for r in rr]
            group['arms'][a]=dict(strict=sum(map(hit,rr)),loose=sum(hit(r,1e-12) for r in rr),
                invalid=sum(not hit(r,math.inf) for r in rr),
                median_wide=median(mse) if math.isfinite(median(mse)) else None,
                paths=Counter(r['steps'] for r in rr),cpu=sum(float(r['cpu']) for r in rr))
        for pair in ('SH','SX','CH','CS'):
            group['paired'][pair]=paired(by_id,ids,*pair)
        results['groups'][name]=group
    if 'original' in results['groups']:
        pairs=results['groups']['original']['paired']
        a,b=sorted(('SH','SX'),key=lambda k:pairs[k]['p'])
        pairs[a]['holm']=min(1.,2*pairs[a]['p'])
        pairs[b]['holm']=max(pairs[a]['holm'],pairs[b]['p'])
    return results

if __name__=='__main__':
    print(json.dumps(summary(Path(sys.argv[1]),list(fresh())),indent=2,sort_keys=True,allow_nan=False))
