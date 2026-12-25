"""Fresh paired protocol. The self-test only uses separate disposable IDs."""
from collections import Counter
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time

from audit import check, hit, sha
from replay import bound, columns, usage
import witness

families=('log_radical','exp_product','sin_product','cos_product','exp_sum','nested',
          'cos_difference','triple_exp','trig_times','sine_difference','exp_sine','mixed_argument')


def plan():
    ids=list(range(144))
    random.Random(25361).shuffle(ids)
    return [(str(82160000+i),families[i//12],'AS' if i%2 else 'SA') for i in ids]


def call(bins,ref,arm,seed,rows):
    command=[bins/'probe'] if arm=='A' else [ref,'S',seed]
    start=usage()
    output=subprocess.check_output(command,input=rows,timeout=16,preexec_fn=bound)
    cpu=usage()-start
    check(0<cpu<=6,'process CPU')
    if arm=='A':
        meta=dict(zip(columns,output.decode().strip().split('\t'),strict=True))
        check(int(meta['features'])<=768 and int(meta['pairs'])<=599352 and
              int(meta['qr'])<=32 and int(meta['starts'])<=12 and int(meta['attempts'])<=1536,'work')
        accepted=meta['status']=='accepted'
        check(accepted==(meta['expression']!='.'),'reason')
        if accepted:
            check(0<=float(meta['ratio'])<=1e-12,'training threshold')
    else:
        line=output.decode().splitlines()[-1].split('\t')
        check(line[:3]==['FINAL','S',seed] and len(line)==6,'S binding')
        meta=dict(expression=line[5],stage=line[3],status='accepted' if line[5]!='.' else 'absent')
    return dict(cpu=cpu,output_sha=sha(output),raw=output.decode(),meta=meta)


def fit(bins,ref,out,schedule):
    out.mkdir(exist_ok=False,parents=True)
    start=time.monotonic()
    baseline_cpu=usage()+time.process_time()
    with (out/'runs.jsonl').open('x') as stream:
        for seed,family,order in schedule:
            check(usage()+time.process_time()-baseline_cpu+16<600 and time.monotonic()-start+40<900,'panel budget')
            data=subprocess.check_output([bins/'fixtures','train',seed],timeout=4)
            check(len(data.splitlines())==128,'training shape')
            for arm in order:
                row=call(bins,ref,arm,seed,data)
                print(json.dumps(dict(seed=seed,family=family,arm=arm,input_sha=sha(data),**row)),
                      file=stream,flush=True)
    print('panel CPU, wall',usage()+time.process_time()-baseline_cpu,time.monotonic()-start)


def score(bins,out,schedule):
    jobs=list(map(json.loads,(out/'runs.jsonl').read_text().splitlines()))
    check([(j['seed'],j['family'],j['arm']) for j in jobs]==
          [(s,f,a) for s,f,o in schedule for a in o],'incomplete panel')
    groups={}
    with (out/'scores.jsonl').open('x') as dest:
        for idx,(s,f,order) in enumerate(schedule):
            data=subprocess.check_output([bins/'fixtures','train',s],timeout=4)
            pair={}
            for j in jobs[2*idx:2*idx+2]:
                a=j['arm']
                check(sha(data)==j['input_sha'] and sha(j['raw'].encode())==j['output_sha']
                      and 0<j['cpu']<=6,'input/output binding')
                meta=j['meta']
                if a=='A':
                    check(dict(zip(columns,j['raw'].strip().split('\t'),strict=True))==meta,'API fields')
                else:
                    check(j['raw'].splitlines()[-1].split('\t')[-1]==meta['expression'],'S expression')
                text=meta['expression']
                row=dict(seed=s,arm=a,family=f,cpu=j['cpu'],status=meta['status'],
                         expression=text,strict=False,loose=False,invalid=False)
                if text!='.':
                    vals=subprocess.check_output([bins/'fixtures','score',s],text=True,
                        input=text+'\n',timeout=5).strip().split('\t')
                    row.update(dict(zip(('axis','corners','train','interpolation','wide','target'),
                                        vals,strict=True)))
                    if a=='A':
                        check(math.isclose(float(meta['mse']),float(row['train']),rel_tol=1e-12),
                              'ordinary evaluator')
                    box=[[.02,2.5]]*2 if f=='log_radical' else [[-1.44,1.44]]*3
                    row.update(strict=hit(row),loose=hit(row,1e-12),invalid=not hit(row,math.inf),
                               proof=witness.check(dict(id=s+'/'+a,expression=text,target=row['target'],box=box)))
                pair[a]=row
                print(json.dumps(row,allow_nan=False),file=dest)
            for name in ('all',f,'prior' if f in families[:9] else 'new'):
                g=groups.setdefault(name,Counter())
                g['n']+=1
                for a,r in pair.items():
                    g[a+'_cpu']+=r['cpu']
                    g[a+'_'+r['status']]+=1
                    for k in ('strict','loose','invalid'):
                        g[a+'_'+k]+=r[k]
                    if 'proof' in r:
                        g[a+'_'+r['proof']['status']]+=1
                g['lost_strict']+=pair['S']['strict'] and not pair['A']['strict']
                g['accepted_miss_loose']+=pair['A']['status']=='accepted' and not pair['A']['loose']
                g['accepted_different']+=pair['A']['status']=='accepted' and pair['A']['expression']!=pair['S']['expression']
    (out/'summary.json').write_text(json.dumps(groups,indent=2,sort_keys=True)+'\n')
    print(groups['all'])


def smoke(bins,ref):
    for i in range(150,162):
        cmd=[bins/'fixtures','score',str(i)]
        law=subprocess.check_output(cmd,text=True,input='x0\n').strip().split('\t')[-1]
        scores=subprocess.check_output(cmd,text=True,input=law+'\n').split('\t')
        check(list(map(float,scores[:5]))==[1,1,0,0,0],'fixture '+str(i))
    cases=[('153','cos_product','AS'),('161','mixed_argument','SA')]
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/'smoke'
        fit(bins,ref,folder,cases)
        score(bins,folder,cases)
        g=json.loads((folder/'summary.json').read_text())['all']
        check(g['A_accepted']==1 and g['A_residual']==1 and g['lost_strict']==0,'smoke')
    print('SMOKE_PASSED')


if __name__=='__main__':
    action=sys.argv[1]
    bins,ref=map(Path,sys.argv[2:4])
    if action=='smoke':
        smoke(bins,ref)
    elif action=='fit':
        fit(bins,ref,Path(sys.argv[4]),plan())
    elif action=='score':
        score(bins,Path(sys.argv[4]),plan())
    else:
        raise SystemExit('smoke|fit|score BIN S_EXECUTABLE [OUT]')
