"""Reconcile the previous selection and score tables with regenerated control draws."""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


def require(ok, label):
    if not ok:
        raise ValueError(label)


def rows(path, sha):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == sha, path)
    with path.open() as f:
        return list(csv.DictReader(f, delimiter='\t'))


def audit(results, draws):
    table=rows(results/'final-analysis/per-run.tsv',
        'ca6b96b447ea9c002beda706a47b0d78c2d5d4cc0139adab471b0d52be79f056')
    manifest=rows(results/'raw/fresh-120/selected-corrected.tsv',
        '691dada86398aa292501d242a5693f0f19f4d8d95b4a4257238de85e63248525')
    by={(int(r['seed']),r['arm']):r for r in table}
    seeds=set(range(42517001,42517025)) | set(range(42518001,42518097))
    require(len(by)==len(table)==360 and len(manifest)==120, 'record count')
    require({int(m['seed']) for m in manifest}==seeds, 'ID mismatch')
    with draws.open() as f:
        raw=list(csv.reader(f, delimiter='\t'))
    op={int(k):v for k,v in raw}
    require(len(raw)==96 and set(op)==set(range(42518001,42518097)), 'draw coverage')
    counts=Counter()
    outcomes=Counter()
    nonfinite={}
    cpu=Counter()
    for m in manifest:
        seed=int(m['seed'])
        primary=float(m['d_training_mse'])
        trigger=primary>1e-12
        require(int(m['reserve_triggered'])==trigger, seed)
        family='log_radical' if seed<42518000 else 'exp_product3'
        require(family==m['family'],seed)
        hits={}
        for arm in 'DPR':
            r=by[seed,arm]
            require(r['family']==family and r['witness']=='disproved',seed)
            require(int(r['boundary_valid'])==1 and int(r['reserve_triggered'])==trigger,seed)
            charged=float(r['policy_attributed_cpu_s'])
            require(0<charged<=6 and r['policy_over_6s']=='0',seed)
            cpu[arm]+=charged
            train=float(r['training_mse'])
            if arm=='D':
                require(primary==train,seed)
            else:
                name=arm.lower()
                trial=m[name+'_training_mse']
                take=trigger and bool(trial) and float(trial)<primary
                require(train==(float(trial) if take else primary),seed)
                require(m[name+'_decision']==r['selected_start']==('reserve' if take else 'primary'),seed)
                if not take:
                    require(m[name+'_expression']==m['d_expression'],seed)
            losses=[train,float(r['interpolation_mse']),float(r['wide_mse'])]
            require(all(math.isfinite(x) and x>=0 for x in losses[:2]) and losses[2]>=0,seed)
            if math.isinf(losses[2]):
                require(float(r['outside_mse'])==math.inf,seed)
                nonfinite.setdefault(seed,[]).append(arm)
                require(m['d_expression']==m['p_expression']==m['r_expression'], seed)
            for k in ('1e-24','1e-12'):
                hit=max(losses)<=float(k)
                require(hit==int(r['hit_'+k]),seed)
                counts[family+'/'+arm+'/'+k]+=hit
            hits[arm]=int(r['hit_1e-24'])
        if seed in op:
            outcomes[op[seed]+'/'+''.join(str(hits[a]) for a in 'DPR')]+=1
    paired={}
    for b in 'DR':
        w=sum(n for k,n in outcomes.items() if k[-2]=='1' and k[-3+'DPR'.index(b)]=='0')
        l=sum(n for k,n in outcomes.items() if k[-2]=='0' and k[-3+'DPR'.index(b)]=='1')
        p=min(1.,2*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l))
        paired[b]=dict(wins=w,losses=l,ties=96-w-l,p=p)
    a,b=sorted(paired.values(),key=lambda x:x['p'])
    a['holm']=min(1.,2*a['p'])
    b['holm']=max(a['holm'],b['p'])
    return dict(nonfinite_wide=nonfinite,hits=counts,exponential_by_replayed_operator_DPR=outcomes,
                product_vs=paired,attributed_cpu_s=cpu)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('results',type=Path)
    cli.add_argument('draws',type=Path)
    print(json.dumps(audit(**vars(cli.parse_args())),indent=2,sort_keys=True,allow_nan=False))
