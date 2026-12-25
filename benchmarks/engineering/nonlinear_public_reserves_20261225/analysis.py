"""Recompute paired endpoints from independently scored, frozen outputs."""
import csv
import json
import math
import random
import sys
from runner import require, schedule


def finite(r):
    return r['status']=='success' and r['stage'] not in ('.','none') and all(
        math.isfinite(float(r[s])) and float(r[s])>=0 for s in ('train','interpolation','wide'))


def valid(r):
    return finite(r) and r['axis']=='1' and r['corners']=='1'


def hit(r,tol=1e-24):
    return valid(r) and max(float(r[s]) for s in ('train','interpolation','wide'))<=tol


def percentile(x, p):
    q=sorted(x)
    z=(len(q)-1)*p
    lo=int(z); hi=min(lo+1,len(q)-1)
    return q[lo]+(z-lo)*(q[hi]-q[lo])


def analyze(rows, bootstrap_seed=20261225, bootstrap_replicates=20000):
    by={(int(r['seed']),r['arm']):r for r in rows}
    keys={(s,a) for s,*_ in schedule() for a in 'BDPR'}
    require(len(rows)==len(keys) and set(by)==keys,'coverage')
    for r in rows:
        cpu=float(r['cpu'])
        require(math.isfinite(cpu) and cpu>=0 and (cpu<=6 or r['status']!='success'),'CPU')
    ex=[s for s,f,*_ in schedule() if f=='exp_product3']
    stats={}
    for fam in ('exp_product3','log_radical'):
        ids=[s for s,f,*_ in schedule() if f==fam]
        stats[fam]={}
        for a in 'BDPR':
            group=[by[i,a] for i in ids]
            stats[fam][a]=dict(n=len(group),hits=sum(map(hit,group)),loose=sum(hit(r,1e-12) for r in group),
                invalid_or_missing=sum(not valid(r) for r in group),
                nonfinite_wide=sum(r['wide']!='.' and not math.isfinite(float(r['wide'])) for r in group),
                cpu=sum(float(r['cpu']) for r in group))
    pairs={}
    boot_rng=random.Random(bootstrap_seed)
    for a in 'BDR':
        w=sum(hit(by[i,'P']) and not hit(by[i,a]) for i in ex)
        l=sum(hit(by[i,a]) and not hit(by[i,'P']) for i in ex)
        n=w+l
        p=min(1.,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n)
        delta=[int(hit(by[i,'P']))-int(hit(by[i,a])) for i in ex]
        boot=[]
        for _ in range(bootstrap_replicates):
            boot.append(sum(delta[boot_rng.randrange(len(delta))] for _ in delta)/len(delta))
        pairs[a]=dict(wins=w,losses=l,ties=len(ex)-n,p=p,
            mean_paired_hit_gain=sum(delta)/len(delta),
            paired_bootstrap_95=[percentile(boot,.025),percentile(boot,.975)])
    prev=0.
    for factor,entry in zip((3,2,1),sorted(pairs.values(),key=lambda z:z['p'])):
        prev=max(prev,min(1.,factor*entry['p']))
        entry['holm']=prev
    cpu_ratio=sum(stats[f]['P']['cpu'] for f in stats)/sum(stats[f]['D']['cpu'] for f in stats)
    guard=stats['log_radical']
    checks=dict(complete=all(r['status']=='success' and r['stage'] not in ('none','.') for r in rows),
        preserve_loose_D=all(not hit(by[s,'D'],1e-12) or hit(by[s,'P'],1e-12) for s,*_ in schedule()),
        valid_vs_D=all(not valid(by[s,'D']) or valid(by[s,'P']) for s,*_ in schedule()),
        guardrail=guard['P']['hits']>=max(guard[a]['hits'] for a in 'BDR'),
        paired=all(v['wins']>v['losses'] and v['holm']<.05 for v in pairs.values()),
        gain=pairs['D']['wins']-pairs['D']['losses']>=8,cost=cpu_ratio<=1.15)
    return dict(by_family=stats,primary_product_vs=pairs,cpu_ratio_P_D=cpu_ratio,
                bootstrap=dict(unit='dataset',replicates=bootstrap_replicates,seed=bootstrap_seed,
                               interval='percentile 2.5% and 97.5%'),checks=checks,
                numerical_gate=all(checks.values()))


if __name__=='__main__':
    with open(sys.argv[1]) as f:
        print(json.dumps(analyze(list(csv.DictReader(f,delimiter='\t'))),sort_keys=True,indent=2,allow_nan=False))
