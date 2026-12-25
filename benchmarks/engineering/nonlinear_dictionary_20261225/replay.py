"""Fit X to the 120 archived training sets only. Score frozen choices separately."""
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


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f, delimiter='\t'))


def inputs(root):
    calls = table(root / 'results/raw/public-120/calls.tsv')
    expected = {str(n) for n in [*range(52617001, 52617025), *range(52618001, 52618097)]}
    check(len(calls) == 480 and {(c['seed'], c['arm']) for c in calls} ==
          {(s, a) for s in expected for a in 'BDPR'}, 'schedule')
    hashes = {c['seed']: c['input_sha'] for c in calls}
    check(all(hashes[c['seed']] == c['input_sha'] for c in calls), 'input drift')
    return hashes


def cpu():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime


def bounded():
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))


def fit(root, binaries, out):
    hashes = inputs(root)
    out.mkdir(exist_ok=False, parents=True)
    jobs = []
    begin = time.monotonic()
    for seed, digest in sorted(hashes.items()):
        check(cpu() + time.process_time() < 53 and time.monotonic() - begin < 108, 'replay limit')
        data = subprocess.check_output([binaries/'fixtures', 'train', seed], timeout=2)
        check(hashlib.sha256(data).hexdigest() == digest, f'training bytes {seed}')
        start = cpu()
        result = subprocess.check_output([binaries/'dictionary', 'X'], input=data,
                                         preexec_fn=bounded, timeout=9)
        cost = cpu() - start
        check(cost <= 6, 'over cap')
        jobs.append(dict(seed=seed, input_sha=digest, process_cpu=cost,
                         output=result.decode().splitlines()))
    (out/'choices.jsonl').write_text(''.join(json.dumps(j)+'\n' for j in jobs))
    print('fit including fixture regeneration', time.process_time()+cpu(), time.monotonic()-begin)


def choice(lines):
    def one(name):
        records = [r for r in rows if r[0] == name]
        check(len(records) == 1, name)
        return records[0][1:]
    rows = [s.split('\t') for s in lines]
    check(not any(r[0] in ('ENGINE', 'SEARCH') for r in rows), 'unexpected GA')
    arm, zero, stage, loss, text = one('RESULT')
    check((arm, zero) == ('X', '0') and stage in ('primary', 'reserve', 'none'), 'binding')
    trigger, primary = one('PROTECTED')
    check(trigger in ('0', '1') and (stage == 'reserve' or primary == text), 'protected')
    fits = [r for r in rows if r[0] == 'FIT']
    check(all(r[1] in ('primary', 'reserve') and r[2] == '0' and 1 <= int(r[6]) <= 128
              for r in fits), 'fit limit')
    for s, limit in [('primary', 2), ('reserve', 2*int(trigger))]:
        check(sum(r[1] == s for r in fits) <= limit, 'starts')
    if stage == 'none':
        check(loss == text == '.', 'missing result')
    else:
        check(any(r[0:2] == ['PAIR', stage] and r[-1] == text for r in rows), 'pair')
    return stage, loss, text, len(fits), sum(int(r[6]) for r in fits)


def score(root, binaries, out):
    hashes = inputs(root)
    jobs = [json.loads(s) for s in (out/'choices.jsonl').read_text().splitlines()]
    check([j['seed'] for j in jobs] == sorted(hashes), 'missing choice')
    with (out/'scores.tsv').open('x') as f, (out/'witnesses.jsonl').open('x') as w:
        print('seed','stage','fits','attempts','axis','corners','train','interpolation','wide',
              'target','expression','identity',sep='\t',file=f)
        for job in jobs:
            seed = job['seed']
            check(job['input_sha'] == hashes[seed] and 0 <= job['process_cpu'] <= 6, seed)
            stage, loss, text, fits, attempts = choice(job['output'])
            if stage == 'none':
                print(seed,stage,fits,attempts,*(['.']*7),'absent',sep='\t',file=f)
                continue
            row = subprocess.check_output([binaries/'fixtures','score',seed],
                    input=text+'\n', text=True, timeout=3).strip().split('\t')
            check(len(row)==6 and float(row[2])==float(loss) and math.isfinite(float(loss)), seed)
            box = [[.02,2.5]]*2 if int(seed)<52618000 else [[-1.44,1.44]]*3
            proof = witness.check(dict(id=seed,expression=text,target=row[-1],box=box))
            print(json.dumps(proof),file=w)
            print(seed,stage,fits,attempts,*row,text,proof['status'],sep='\t',file=f)


if __name__ == '__main__':
    action, archive, binaries, out = sys.argv[1:]
    {'fit': fit, 'score': score}[action](Path(archive),Path(binaries),Path(out))
