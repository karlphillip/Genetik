"""One Linux process per policy. Scoring only reads frozen training selections."""
import argparse
import csv
import hashlib
import itertools
import math
from pathlib import Path
import random
import resource
import subprocess
import time

ORDER=tuple(''.join(p) for p in itertools.permutations('BDPR'))


def schedule():
    # Balance the 24 orders separately in each 24-ID block. Shuffle within
    # a block so order, input mode and the product location are not aliases.
    rng=random.Random(822710)
    orders=[]
    for _ in range(5):
        shuffled=list(ORDER)
        rng.shuffle(shuffled)
        orders.extend(shuffled)
    for block in range(24):
        for slot in range(5):
            log=slot==block%5
            n=block if log else 4*block+slot-int(slot>block%5)
            seed=(52617001 if log else 52618001)+n
            k=2 if log else (n//3+n%3)%3
            product='-' if log else ''.join(str(v) for v in range(3) if v!=k)
            yield seed,'log_radical' if log else 'exp_product3',product,(seed+0x10000)%3,orders[n if log else 24+n]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def one(lines,tag):
    rows=[r[1:] for r in lines if r[0]==tag]
    require(len(rows)==1,tag)
    return rows[0]


def verify(records,arm,seed):
    a,i,stage,loss,text=one(records,'RESULT')
    require((a,int(i))==(arm,seed),'result binding')
    require(stage in ('none','primary','reserve','evolution'),'stage')
    if stage=='none':
        require(loss==text=='.','missing expression')
    else:
        require(math.isfinite(float(loss)) and float(loss)>=0 and text!='.','training MSE')
    search=one(records,'SEARCH')
    require(search[0]!='cancelled','unexpected cancellation')
    if arm=='B':
        require(stage in ('none','evolution') and text==search[-1],'comparator drift')
        return
    trigger,protected=one(records,'PROTECTED')
    fits=[r for r in records if r[0]=='FIT']
    require(all(len(r)==11 and r[1] in ('primary','reserve') and 1<=int(r[6])<=128 for r in fits),'fit allowance')
    require(all(sum(r[1]==s for r in fits)<=2 for s in ('primary','reserve')),'starts')
    if arm=='D' or trigger=='0':
        require(stage!='reserve' and all(r[1]!='reserve' for r in fits),'unexpected reserve')
    if stage!='reserve':
        require(text==protected,'protected output mismatch')


def records(path):
    return [s.split('\t') for s in path.read_text().splitlines()]


def limit():
    resource.setrlimit(resource.RLIMIT_CPU,(6,6))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def usage():
    obj=resource.getrusage(resource.RUSAGE_CHILDREN)
    return obj.ru_utime+obj.ru_stime


def run(binaries,out,allow_cpu,allow_wall):
    begin=time.monotonic()
    out.mkdir(parents=True,exist_ok=False)
    require(0<allow_cpu<=3000 and 0<allow_wall<=4100,'runner bounds')
    with (out/'calls.tsv').open('x') as ledger:
        print('seed','family','product','mode','arm','input_sha','status','cpu','elapsed',sep='\t',file=ledger)
        for seed,family,pair,mode,order in schedule():
            if usage()+time.process_time()+32>allow_cpu or time.monotonic()-begin+100>allow_wall:
                raise RuntimeError('insufficient reserve for a complete block')
            dest=out/str(seed)
            dest.mkdir()
            rows=subprocess.check_output([binaries/'fixtures','train',str(seed)],timeout=5)
            require(len(rows.splitlines())==128,'training size')
            digest=hashlib.sha256(rows).hexdigest()
            reference=None
            for arm in order:
                path=dest/(arm+'.tsv')
                with path.open('xb') as stdout,(dest/(arm+'.err')).open('xb') as stderr:
                    start=time.monotonic()
                    before=usage()
                    try:
                        child=subprocess.run([binaries/'public_probe',arm,str(seed)],input=rows,
                            stdout=stdout,stderr=stderr,timeout=22,preexec_fn=limit)
                        rc=child.returncode
                    except subprocess.TimeoutExpired:
                        rc=124
                    cpu=usage()-before
                    elapsed=time.monotonic()-start
                status='success' if rc==0 and cpu<=6 else 'over' if cpu>=5.99 else 'failed'
                print(seed,family,pair,mode,arm,digest,status,cpu,elapsed,sep='\t',file=ledger,flush=True)
                if rc: continue
                rec=records(path)
                verify(rec,arm,seed)
                if arm=='B': continue
                key=[r for r in rec if r[0] in ('SEARCH','ENGINE','PROTECTED') or
                     (r[0] in ('FIT','PAIR') and r[1]=='primary')]
                if reference is None: reference=key
                require(reference==key,f'protected path drift at {seed}')
    print('observed_cpu',time.process_time()+usage(),'elapsed',time.monotonic()-begin)


def score(binaries,out,destination):
    with (out/'calls.tsv').open() as f:
        calls=list(csv.DictReader(f,delimiter='\t'))
    expected=[(seed,arm,family,pair,mode) for seed,family,pair,mode,order in schedule() for arm in order]
    require([(int(r['seed']),r['arm'],r['family'],r['product'],int(r['mode'])) for r in calls]==expected,'incomplete schedule')
    with destination.open('x') as dest:
        print('seed','arm','status','cpu','stage','axis','corners','train','interpolation','wide','target','expression',sep='\t',file=dest)
        for r in calls:
            seed,arm=r['seed'],r['arm']
            cols=[seed,arm,r['status'],r['cpu']]
            if r['status']!='success':
                print(*cols,*(['.']*8),sep='\t',file=dest)
                continue
            rec=records(out/seed/(arm+'.tsv'))
            verify(rec,arm,int(seed))
            _,_,stage,loss,text=one(rec,'RESULT')
            if stage=='none':
                print(*cols,stage,*(['.']*7),sep='\t',file=dest)
                continue
            data=subprocess.check_output([binaries/'fixtures','score',seed],
                text=True,input=text+'\n',timeout=5).strip().split('\t')
            require(len(data)==6 and float(loss)==float(data[2]),f'training score drift {seed}/{arm}')
            print(*cols,stage,*data,text,sep='\t',file=dest)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['schedule','run','score'])
    cli.add_argument('--bin',type=Path)
    cli.add_argument('--out',type=Path)
    cli.add_argument('--scores',type=Path)
    cli.add_argument('--cpu',type=float)
    cli.add_argument('--wall',type=float)
    args=cli.parse_args()
    if args.action=='schedule':
        print('seed','family','product','mode','order',sep='\t')
        for r in schedule(): print(*r,sep='\t')
    elif args.action=='run':
        run(args.bin.resolve(),args.out,args.cpu,args.wall)
    else:
        score(args.bin.resolve(),args.out,args.scores)
