"""Rescore all frozen expressions and check whether the archived gains survive."""
from collections import Counter
import json
import math
from pathlib import Path
import subprocess
import sys
import witness
from replay import check, choice, inputs, table


def read(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def keyed(rows, key, expected):
    d = {key(r): r for r in rows}
    check(len(d)==len(rows) and set(d)==set(expected), 'duplicate or missing record')
    return d


def hit(scores, threshold):
    return scores[:2]==[1,1] and all(math.isfinite(v) and 0<=v<=threshold for v in scores[2:])


def replay(root, binaries, out):
    hashes = inputs(root)
    ids = sorted(hashes)
    keys = [(s,a) for s in ids for a in 'BDPR']
    raw = root/'results'
    old = keyed(table(raw/'public-120-scores.tsv'),lambda r:(r['seed'],r['arm']),keys)
    details = keyed(read(raw/'postprocessed/per-run-details.jsonl'),
                    lambda r:(str(r['seed']),r['arm']),keys)
    proofs = keyed(read(raw/'postprocessed/interval-witnesses.jsonl'),lambda r:r['id'],
                   [s+'/'+a for s,a in keys])
    stages = read(raw/'postprocessed/stage-checks.jsonl')
    engine = keyed([r for r in stages if r['stage']=='engine_return'],
                   lambda r:(str(r['seed']),r['arm']), keys)
    check(not any(r['strict_hit'] for r in engine.values()), 'engine hit')
    jobs, shadow = [keyed(read(out/name),lambda r:r['seed'],ids)
                    for name in ['choices.jsonl','shadow.jsonl']]
    stat = keyed(table(out/'scores.tsv'),lambda r:r['seed'],ids)
    wx = keyed(read(out/'witnesses.jsonl'),lambda r:r['id'],ids)
    ops = subprocess.check_output([binaries/'dictionary','draws'], text=True,
                                  input='\n'.join(ids)+'\n').splitlines()
    draws = {(i,p):op for i,p,op in (s.split('\t') for s in ops)}
    tally = Counter()
    groups = {}
    paired = []
    for i in ids:
        fam = details[i,'D']['family']
        log = fam=='log_radical'
        box = [[.02,2.5]]*2 if log else [[-1.44,1.44]]*3
        group = groups.setdefault(fam, Counter())
        group['n']+=1
        for job in [jobs[i],shadow[i]]:
            check(job['input_sha']==hashes[i] and 0<=job['process_cpu']<=6, 'job metadata')
        expr = {a:old[i,a]['expression'] for a in 'BDPR'}
        for a in 'BDPR':
            check(details[i,a]['expression']==expr[a] and old[i,a]['status']=='success'
                  and 0<float(old[i,a]['cpu'])<=6,'old record')
        check(len({details[i,a]['engine_return_expression'] for a in 'DPR'})==1, 'engine')
        stage, loss, expr['X'], starts, attempts = choice(jobs[i]['output'])
        check((expr['X'],stage,starts,attempts)==(stat[i]['expression'],stat[i]['stage'],
              int(stat[i]['fits']),int(stat[i]['attempts'])), 'dictionary score binding')
        h = [line.split('\t') for line in shadow[i]['output']]
        check(h[0][0]=='PROTECTED' and h[-1][:3]==['RESULT','H','0'], 'shadow record')
        trigger = float(old[i,'D']['train'])>1e-12
        check(h[0][1]==str(int(trigger)) and float(h[0][2])==float(old[i,'D']['train'])
              and details[i,'P']['trigger']==trigger==details[i,'R']['trigger'], 'trigger drift')
        group['triggers'] += trigger
        fits = [r for r in h if r[0]=='FIT']
        check(len(fits)==2*trigger and all(r[1]=='reserve' and 1<=int(r[6])<=128 for r in fits),
              'shadow reserve')
        group['H_starts']+=len(fits)
        group['H_attempts']+=sum(int(r[6]) for r in fits)
        for a in 'PR':
            runs = [r for r in details[i,a]['fits'] if r[1]=='reserve']
            check(len(runs)==len(fits), 'start mismatch')
            group[a+'_attempts']+=sum(int(r[6]) for r in runs)
        expr['H']=h[-1][-1]
        if h[-1][3]=='reserve':
            check(trigger and float(h[-1][4])<float(h[0][2]) and
                  any(r[:2]==['PAIR','reserve'] and r[-1]==expr['H'] for r in h), 'reserve')
        else:
            check(expr['H']==expr['D'], 'incumbent')
        data = subprocess.check_output([binaries/'fixtures','score',i], text=True,
                        input=''.join(e+'\n' for e in expr.values()),timeout=5).splitlines()
        scores = {}
        for (arm,e), line in zip(expr.items(),data,strict=True):
            fields = line.split('\t')
            check(len(fields)==6 and fields[-1]==old[i,'D']['target'], 'generator')
            scores[arm]=v=list(map(float,fields[:5]))
            if arm!='H':
                src = old[i,arm] if arm!='X' else stat[i]
                check(src['target']==fields[-1], 'target drift')
                archived = [float(src[c]) for c in ('axis','corners','train','interpolation','wide')]
                tally['score_rows_changed_'+('old' if arm!='X' else 'X')]+=v!=archived
                for threshold in (1e-24,1e-12):
                    check(hit(v,threshold)==hit(archived,threshold),'endpoint drift')
            if arm in 'XH':
                check(float(loss if arm=='X' else h[-1][4])==v[2], 'training score')
            proof = witness.check(dict(id=i+'/'+arm,expression=e,target=fields[-1],box=box))
            if arm in 'BDPR':
                check(proof==proofs[i+'/'+arm], 'archived witness')
            elif arm=='X':
                check({**proof,'id':i}==wx[i], 'X witness')
            group[arm+'_'+proof['status']]+=1
            group[arm+'_strict']+=hit(v,1e-24)
            group[arm+'_loose']+=hit(v,1e-12)
        strict = {a:int(hit(v,1e-24)) for a,v in scores.items()}
        op = '-' if log else draws[i,details[i,'D']['product']]
        if strict['P']>strict['D']:
            check(details[i,'P']['first_strict_stage']=='reserve', 'gain stage')
            group['P_gains_over_D']+=1
            group['P_gains_also_X']+=strict['X']
            group['P_gains_also_H']+=strict['H']
        if strict['P']>strict['R']:
            group['P_over_R_when_'+op]+=1
        if trigger:
            group['X_wins_P_trigger']+=strict['X']>strict['P']
        for left,right in ['XP','HP','HX','PD','PR']:
            diff=strict[left]-strict[right]
            group[left+right+('_win' if diff>0 else '_loss' if diff<0 else '_tie')]+=1
        paired.append([i,fam,int(trigger),op,*strict.values(),*scores['H'],expr['H']])
    with (out/'paired.tsv').open('x') as f:
        print('seed','family','trigger','control_op',*'BDPRXH','H_axis','H_corners','H_train',
              'H_interp','H_wide','H_expression',sep='\t',file=f)
        for row in paired:
            print(*row,sep='\t',file=f)
    result = dict(rescore=tally,groups=groups)
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))


if __name__=='__main__':
    replay(*map(Path,sys.argv[1:]))
