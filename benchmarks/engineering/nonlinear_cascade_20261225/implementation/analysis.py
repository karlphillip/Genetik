"""Rescore the archived panel, standalone and two component arms before retrospective routing."""
from collections import Counter
import json
import math
from pathlib import Path
import sys
import subprocess
from panel import verify
from replay import proof, require, schedule, table, digest, parse


def train(row):
    return float(row['train'])


def hit(row,limit=1e-24):
    return row['axis']==row['corners']=='1' and all(0<=float(row[k])<=limit
                            for k in ('train','interpolation','wide'))


def route(scores,seed,policy,threshold):
    # This function gets training losses only, never any assessment fields.
    best=None
    path=''
    for arm in policy:
        path+=arm
        if best is None or scores[seed,arm]<scores[seed,best]:
            best=arm
        if scores[seed,best]<=threshold:
            break
    return path,best


def report(panel,bins,out):
    inputs=schedule(panel)
    keys=sorted(inputs)
    calls=table(panel/'calls.tsv')
    families={r['seed']:r['family'] for r in calls}
    rows={}
    certs={}
    for folder in (panel,out,out/'standalone'):
        archive=folder==panel
        for r in table(folder/'scores.tsv'):
            idx=r['seed'],r['arm']
            require(idx not in rows and r['status']=='success' and 0<float(r['cpu'])<=6,'binding')
            rows[idx]=r
        for line in (folder/('scores.jsonl' if archive else 'witnesses.jsonl')).read_text().splitlines():
            p=json.loads(line)
            require(p['id'] not in certs,'duplicate proof')
            certs[p['id']]=p
    arms='DPHJXZIS'
    require(set(rows)=={(s,a) for s in keys for a in arms} and len(certs)==len(rows),'coverage')
    for r in calls:
        require(rows[r['seed'],r['arm']]['cpu']==r['cpu'],'archive cost binding')
    work={}
    drift=[]
    for f in [out/'choices.jsonl',out/'standalone/runs.jsonl']:
        for job in map(json.loads,f.read_text().splitlines()):
            s,a=job['seed'],job['arm']
            lines=job['output']
            require((s,a) not in work and job['input_sha']==inputs[s] and
                    job['cpu']==float(rows[s,a]['cpu']),'fit binding')
            if a=='S':
                require(digest(('\n'.join(lines)+'\n').encode())==job['output_sha'],'output hash')
                stages,final=verify(lines,a,s)
                for tag,(_,loss,expr) in stages.items():
                    r=rows[s,tag]
                    if expr!=r['expression'] or float(loss)!=train(r):
                        require(tag=='X','local fit drift')
                        data=subprocess.check_output([bins/'fixtures','score',s],text=True,
                                                     input=expr+'\n',timeout=5).split('\t')
                        local=dict(zip(('axis','corners','train','interpolation','wide'),data))
                        require(float(loss)==train(local) and all(hit(local,t)==hit(r,t) for t in (1e-12,1e-24))
                                and (train(local)<=1e-28)==(train(r)<=1e-28),'X endpoint drift')
                        drift.append(dict(seed=s,jetson=train(r),local=train(local)))
                loss,expr=final[-2:]
            else:
                _,loss,expr=parse(lines,a)
            require(expr==rows[s,a]['expression'] and float(loss)==train(rows[s,a]),'selected expression')
            work[s,a]=True
    require(len(work)==3*len(keys),'missing component')
    for s in keys:
        command=[bins/'fixtures','score',s]
        results=subprocess.check_output(command,text=True,timeout=5,
            input=''.join(rows[s,a]['expression']+'\n' for a in arms)).splitlines()
        for a,line in zip(arms,results,strict=True):
            r=rows[s,a]
            data=line.split('\t')
            require(data[-1]==r['target'] and list(map(float,data[:-1]))==
                    [float(r[c]) for c in ('axis','corners','train','interpolation','wide')],'rescore '+s+a)
            require(proof(s,a,r['target'],r['expression'])==certs[s+'/'+a],'proof '+s+a)
    losses={k:train(r) for k,r in rows.items()}
    result={'X_training_drift':drift,'checked':len(rows),'identities':Counter(r['status'] for r in certs.values()),'policies':{}}
    with (out/'routes.tsv').open('x') as dest:
        print('seed','family',*arms,'path','selected','strict','loose',sep='\t',file=dest)
        for policy in [*arms,'XH','XJ','SH']:
            for threshold in ([1e-28] if len(policy)==1 else [0.,1e-28,1e-26,1e-24,1e-18,1e-12]):
                counts=Counter()
                fam=Counter()
                cpu=Counter()
                for s in keys:
                    path,winner=route(losses,s,policy,threshold)
                    for tag in path:
                        cpu['jetson' if tag in 'DPHJX' else 'x86']+=float(rows[s,tag]['cpu'])
                    counts['fallbacks']+=int(len(path)>1)
                    chosen=rows[s,winner]
                    strict=hit(chosen)
                    fam[families[s]]+=strict
                    counts['strict']+=strict
                    counts['loose']+=hit(chosen,1e-12)
                    counts['invalid']+=chosen['axis']!='1' or chosen['corners']!='1' or not math.isfinite(float(chosen['wide']))
                    for ref in 'HX':
                        diff=int(strict)-int(hit(rows[s,ref]))
                        counts['vs_'+ref+('_win' if diff>0 else '_loss' if diff<0 else '_tie')]+=1
                    if policy=='SH' and threshold==1e-28:
                        print(s,families[s],*(int(hit(rows[s,a])) for a in arms),path,winner,
                              int(strict),int(hit(chosen,1e-12)),sep='\t',file=dest)
                key=policy if len(policy)==1 else policy+'@'+str(threshold)
                result['policies'][key]=dict(counts=counts,strict_by_family=fam,component_cpu=cpu)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))


if __name__=='__main__':
    report(*map(Path,sys.argv[1:]))
