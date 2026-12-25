"""One child per arm. Store frozen training decisions before running any scorer."""
import itertools
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import time
from replay import bound, cpu, digest, evaluate, parse, require, schedule, table
import witness

families=('log_radical','exp_product','sin_product','cos_product','exp_sum','nested',
          'cos_difference','triple_exp','trig_times')


def fresh():
    rng=random.Random(310584)
    ids=list(range(162))
    rng.shuffle(ids)
    orders=[]
    for _ in range(7):
        block=list(itertools.permutations('XSHC'))
        rng.shuffle(block)
        orders.extend(''.join(p) for p in block)
    for n,order in zip(ids,orders):
        yield str(71850000+n),families[n//18],order


def verify(lines,arm,seed):
    rows=[s.split('\t') for s in lines]
    final=rows.pop()
    require(final[:3]==['FINAL',arm,seed],'run identity')
    loss=float('inf')
    source,text='none','.'
    steps={}
    order={'H':'H','S':'XZI','C':'XZIH','X':'X'}[arm]
    for tag in order:
        if loss<=1e-28:
            break
        require(rows.pop(0)==['BEGIN',tag],'order')
        data=[]
        while rows[0][0]!='END':
            data.append(rows.pop(0))
        _,key,seconds,new,candidate=rows.pop(0)
        require(key==tag and 0<=float(seconds)<=6,'stage cost')
        if tag in 'ZI':
            _,initial,chosen=parse(['\t'.join(r) for r in data],tag)
            require((initial,chosen)==(new,candidate),'expanded binding')
        if tag=='H':
            searches=[r for r in data if r[0]=='SEARCH']
            require(len(searches)==1 and searches[0][2]=='20' and searches[0][1]!='cancelled','search')
            require(data[-1][:3]==['RESULT','H',seed] and data[-1][-2:]==[new,candidate],'H binding')
        if tag in 'XH':
            fits=[r for r in data if r[0]=='FIT']
            require(all(r[1] in ('primary','reserve') and 1<=int(r[6])<=128 for r in fits)
                    and all(sum(r[1]==s for r in fits)<=2 for s in ('primary','reserve')),'starts')
            if tag=='X':
                require(all(r[0] in ('FIT','PAIR') for r in data),'unexpected X search')
                require(candidate=='.' or any(r[0]=='PAIR' and r[-1]==candidate for r in data),'X binding')
        steps[tag]=([r for r in data if r[0]!='CPU'],new,candidate)
        if candidate=='.':
            require(new=='.','missing loss')
        else:
            require(0<=float(new)<math.inf,'stage score')
            if float(new)<loss:
                loss,source,text=float(new),tag,candidate
    require(not rows and final[3]==source and final[5]==text and
            (final[4]=='.' if source=='none' else float(final[4])==loss),'winner')
    return steps,final


def execute(bins,folder,plan,limits,hashes=None):
    begin=time.monotonic()
    folder.mkdir(exist_ok=False,parents=True)
    with (folder/'runs.jsonl').open('x') as stream:
        for seed,family,order in plan:
            require(cpu()+time.process_time()+6*len(order)+3<limits[0] and
                    time.monotonic()-begin+20*len(order)+5<limits[1],'remaining allowance')
            data=subprocess.check_output([bins/'fixtures','train',seed],timeout=4)
            require(len(data.splitlines())==128,'training size')
            if hashes is not None:
                require(digest(data)==hashes[seed],'archive training drift')
            reference={}
            for arm in order:
                before=cpu()
                start=time.monotonic()
                try:
                    r=subprocess.run([bins/'expanded',arm,seed],input=data,capture_output=True,
                                     timeout=19,preexec_fn=bound)
                    rc,raw,err=r.returncode,r.stdout,r.stderr
                except subprocess.TimeoutExpired as e:
                    rc,raw,err=124,e.stdout or b'',e.stderr or b''
                cost=cpu()-before
                ok=rc==0 and 0<cost<=6
                record=dict(seed=seed,family=family,arm=arm,input_sha=digest(data),output_sha=digest(raw),
                            cpu=cost,elapsed=time.monotonic()-start,ok=ok,code=rc,
                            err=err.decode(errors='replace'),output=raw.decode().splitlines())
                print(json.dumps(record),file=stream,flush=True)
                if ok:
                    stages,_=verify(record['output'],arm,seed)
                    for tag,item in stages.items():
                        require(reference.setdefault(tag,item)==item,'shared path drift')
    print('fit CPU, elapsed',cpu()+time.process_time(),time.monotonic()-begin)


def score(bins,folder,plan):
    rows=list(map(json.loads,(folder/'runs.jsonl').read_text().splitlines()))
    require([(r['seed'],r['family'],r['arm']) for r in rows]==
            [(s,f,a) for s,f,order in plan for a in order],'incomplete panel')
    with (folder/'scores.tsv').open('x') as dest,(folder/'witnesses.jsonl').open('x') as w:
        print('seed','family','arm','cpu','status','steps','winner','axis','corners','train',
              'interpolation','wide','target','expression',sep='\t',file=dest)
        hashes={}
        for r in rows:
            s,a=r['seed'],r['arm']
            if s not in hashes:
                hashes[s]=digest(subprocess.check_output([bins/'fixtures','train',s],timeout=4))
            require(hashes[s]==r['input_sha'],'training drift')
            base=[s,r['family'],a,r['cpu']]
            if not r['ok']:
                print(*base,'failed',*['.']*9,sep='\t',file=dest)
                continue
            require(r['code']==0 and 0<r['cpu']<=6 and
                    digest(('\n'.join(r['output'])+'\n').encode())==r['output_sha'],'output drift')
            steps,final=verify(r['output'],a,s)
            expr=final[-1]
            data=['.']*6
            if expr!='.':
                data=evaluate(bins,s,expr)
                require(len(data)==6 and float(data[2])==float(final[4]),'rescore')
                box=[[.02,2.5]]*2 if r['family']=='log_radical' else [[-1.44,1.44]]*3
                p=witness.check(dict(id=s+'/'+a,expression=expr,target=data[-1],box=box))
                print(json.dumps(p),file=w)
            print(*base,'success',''.join(steps),final[3],*data,expr,sep='\t',file=dest)


if __name__=='__main__':
    action,mode=sys.argv[1:3]
    bins,folder=map(Path,sys.argv[3:5])
    hashes=None
    if mode=='archive':
        panel=Path(sys.argv[5])
        hashes=schedule(panel)
        meta={r['seed']:r['family'] for r in table(panel/'calls.tsv')}
        plan=[(s,meta[s],'S') for s in sorted(hashes)]
        limits=(180,300)
    else:
        require(mode=='fresh','mode')
        plan=list(fresh())
        limits=(2400,3300)
    if action=='fit':
        execute(bins,folder,plan,limits,hashes)
    elif action=='score':
        score(bins,folder,plan)
    else:
        raise SystemExit('fit|score archive|fresh BIN OUT [ARCHIVED_PANEL]')
