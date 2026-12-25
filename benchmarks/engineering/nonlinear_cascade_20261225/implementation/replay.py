"""Reproduce the archived input bytes and score fixed, independent Z and I fits."""
import csv
import hashlib
import json
import math
from pathlib import Path
import resource
import subprocess
import sys
import time
import witness

def require(test, name):
    if not test:
        raise ValueError(name)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def table(path):
    with path.open() as f:
        return list(csv.DictReader(f, delimiter='\t'))

def schedule(panel):
    for line in Path(__file__).with_name('ARCHIVE.sha256').read_text().splitlines():
        sha,name=line.split()
        require(digest((panel/name).read_bytes())==sha,name)
    calls=table(panel/'calls.tsv')
    hashes={c['seed']:c['input_sha'] for c in calls}
    ids={str(i) for i in range(61740000,61740108)}
    require(set(hashes)==ids and len(calls)==540 and {(r['seed'],r['arm']) for r in calls}==
            {(s,a) for s in ids for a in 'DPHJX'},'archive binding')
    require(all(c['input_sha']==hashes[c['seed']] and c['status']=='success'
                and 0<float(c['cpu'])<=6 for c in calls),'archive schedule')
    return hashes

def cpu():
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime+u.ru_stime

def bound():
    resource.setrlimit(resource.RLIMIT_CPU,(6,6))

def run(panel,bins,out):
    inputs=schedule(panel)
    out.mkdir(exist_ok=False,parents=True)
    t0=time.monotonic()
    with (out/'choices.jsonl').open('x') as dest:
        for i,s in enumerate(sorted(inputs)):
            require(cpu()+time.process_time()<165 and time.monotonic()-t0<270,'budget')
            data=subprocess.check_output([bins/'fixtures','train',s],timeout=3)
            require(digest(data)==inputs[s],'training hash '+s)
            for a in ('IZ' if i%2 else 'ZI'):
                before=cpu()
                raw=subprocess.check_output([bins/'expanded',a],input=data,timeout=10,preexec_fn=bound)
                cost=cpu()-before
                require(cost<=6,'cap')
                print(json.dumps(dict(seed=s,arm=a,input_sha=inputs[s],cpu=cost,
                                      output=raw.decode().splitlines())),file=dest,flush=True)
    print('including fixture creation',cpu()+time.process_time(),time.monotonic()-t0)

def parse(lines,a):
    rows=[line.split('\t') for line in lines]
    require(len(rows)>=2 and rows[-2][0]=='WORK' and rows[-1][:2]==['RESULT',a],'binding')
    n,pairs,shapes,fits,work=map(int,rows[-2][1:])
    require(n<=768 and pairs==n*(n-1)//2 and shapes<=pairs and fits==len(rows)-2
            and fits<=4 and sum(int(r[2]) for r in rows[:-2])==work,'work')
    require(all(r[0]=='FIT' and 1<=int(r[2])<=128 for r in rows[:-2]),'budget')
    stage,loss,text=rows[-1][2:]
    if stage=='none':
        require(loss==text=='.','missing')
    else:
        require(stage in ('fit','initial') and 0<=float(loss)<math.inf and
                any(text==r[4 if stage=='fit' else 3] for r in rows[:-2]),'winner')
    return stage,loss,text

def evaluate(bins,s,text):
    return subprocess.check_output([bins/'fixtures','score',s],input=text+'\n',
                  text=True,timeout=5).strip().split('\t')

def proof(s,a,target,text):
    box=[[.02,2.5]]*2 if int(s)<61740018 else [[-1.44,1.44]]*3
    return witness.check(dict(id=s+'/'+a,expression=text,target=target,box=box))

def score(panel,bins,out):
    hashes=schedule(panel)
    jobs=list(map(json.loads,(out/'choices.jsonl').read_text().splitlines()))
    require(len(jobs)==216 and {(j['seed'],j['arm']) for j in jobs}==
            {(s,a) for s in hashes for a in 'ZI'},'incomplete')
    with (out/'scores.tsv').open('x') as f, (out/'witnesses.jsonl').open('x') as w:
        print('seed','arm','status','cpu','stage','axis','corners','train','interpolation',
              'wide','target','expression',sep='\t',file=f)
        for j in jobs:
            s,a=j['seed'],j['arm']
            require(j['input_sha']==hashes[s] and 0<j['cpu']<=6,'job')
            stage,loss,text=parse(j['output'],a)
            data=['.']*6
            if stage!='none':
                data=evaluate(bins,s,text)
                require(len(data)==6 and float(loss)==float(data[2]),'training drift')
                print(json.dumps(proof(s,a,data[-1],text)),file=w)
            print(s,a,'success',j['cpu'],stage,*data,text,sep='\t',file=f)

if __name__=='__main__':
    {'fit':run,'score':score}[sys.argv[1]](*map(Path,sys.argv[2:]))
