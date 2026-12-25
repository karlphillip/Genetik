"""Measure fit decisions first, then independently score the frozen selections."""
import json
import math
from pathlib import Path
import resource
import subprocess
import sys
import time
from collections import Counter
import witness
from audit import check,hit,sha,table

columns='status stage pairs starts attempts qr rejected features mse ratio expression'.split()

def usage():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime+r.ru_stime

def bound():
    resource.setrlimit(resource.RLIMIT_CPU,(6,6))


def fit(panel,bins,out):
    inputs={r['seed']:r['input_sha'] for r in map(json.loads,(panel/'runs.jsonl').read_text().splitlines())
            if r['arm']=='S'}
    check(set(inputs)=={str(i) for i in range(71850000,71850162)},'schedule')
    out.mkdir(exist_ok=False,parents=True)
    t0=time.monotonic()
    baseline_cpu=usage()+time.process_time()
    with (out/'choices.jsonl').open('x') as f:
        for i,key in sorted(inputs.items()):
            check(usage()+time.process_time()-baseline_cpu<289 and time.monotonic()-t0<430,'replay budget')
            data=subprocess.check_output([bins/'fixtures','train',i],timeout=4)
            check(sha(data)==key,'archive binding')
            start=usage()
            raw=subprocess.check_output([bins/'probe'],input=data,timeout=12,preexec_fn=bound)
            cost=usage()-start
            check(0<cost<=6,'cost')
            vals=raw.decode().strip().split('\t')
            row=dict(zip(columns,vals,strict=True))
            check(int(row['features'])<=768 and int(row['starts'])<=12 and int(row['attempts'])<=1536
                  and int(row['pairs'])<=599352 and int(row['qr'])<=32,'bounds')
            check((row['expression']!='.')==(row['status']=='accepted'),'result')
            print(json.dumps(dict(seed=i,input_sha=key,cpu=cost,**row)),file=f,flush=True)
    print('fit with fixture CPU and wall',usage()+time.process_time()-baseline_cpu,time.monotonic()-t0)


def score(panel,bins,out):
    baseline={r['seed']:r for r in table(panel/'scores.tsv') if r['arm']=='S'}
    jobs=list(map(json.loads,(out/'choices.jsonl').read_text().splitlines()))
    check([j['seed'] for j in jobs]==sorted(baseline),'fit coverage')
    groups={}
    with (out/'scores.tsv').open('x') as f,(out/'proofs.jsonl').open('x') as w:
        print('seed','family','status','prior_hit','hit','loose','axis','corners','train',
              'interpolation','wide','literal_match',sep='\t',file=f)
        for j in jobs:
            s=j['seed']
            old=baseline[s]
            family=old['family']
            accepted=j['status']=='accepted'
            strict=loose=invalid=False
            row=['.']*5
            verdict='absent'
            if accepted:
                data=subprocess.check_output([bins/'fixtures','score',s],text=True,
                     input=j['expression']+'\n',timeout=6).strip().split('\t')
                check(data[-1]==old['target'] and len(data)==6,'target')
                row=data[:5]
                metrics=dict(zip(('axis','corners','train','interpolation','wide'),row))
                check(math.isclose(float(row[2]),float(j['mse']),rel_tol=1e-12,abs_tol=0),'public MSE')
                strict=hit(metrics)
                loose=hit(metrics,1e-12)
                invalid=not hit(metrics,math.inf)
                p=witness.check(dict(id=s,expression=j['expression'],target=data[-1],
                    box=[[.02,2.5]]*2 if family=='log_radical' else [[-1.44,1.44]]*3))
                print(json.dumps(p),file=w)
                verdict=p['status']
            same=j['expression']==old['expression']
            print(s,family,j['status'],int(hit(old)),int(strict),int(loose),*row,int(same),sep='\t',file=f)
            for key in ('all','primary' if int(s)<71850108 else 'transfer',family):
                c=groups.setdefault(key,Counter())
                c['n']+=1
                c[j['status']]+=1
                c[verdict]+=1
                c['strict']+=strict
                c['loose']+=loose
                c['added']+=strict and not hit(old)
                c['lost']+=hit(old) and not strict
                c['invalid']+=invalid
                c['literal_match']+=same
                c['cpu']+=j['cpu']
                c['qr_checks']+=int(j['qr'])
                c['qr_rejected']+=int(j['rejected'])
    print(json.dumps(groups,indent=2,sort_keys=True))

if __name__=='__main__':
    {'fit':fit,'score':score}[sys.argv[1]](*map(Path,sys.argv[2:]))
