"""Replay only previously measured inputs. Compare compiled APIs on the same host."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import subprocess
import sys

fields = 'status stage pairs starts attempts qr rejected features mse ratio expression'.split()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def read(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f'wrong input hash for {path.name}')
    return [json.loads(row) for row in data.splitlines()]

def main(bins, reference, output):
    archive = read(reference/'results/choices.jsonl',
                   '872b3e9b28da190593795bd392a61b8e2d6fe9f7821640d48aaf877474b52e3a')
    fresh = read(reference/'results/jetson-20261225/fresh/runs.jsonl',
                 '96a83dcff141fa417db4e9cd9a345a415cea87ca22f879b17c681457fb6e9ea0')
    panels = {'archive': archive, 'qualification': [r for r in fresh if r['arm']=='A']}
    summary = {}
    with output.open('x') as out:
        for panel, start, count in [('archive',71850000,162),('qualification',82160000,144)]:
            jobs = panels[panel]
            if sorted(int(r['seed']) for r in jobs) != list(range(start,start+count)):
                raise ValueError('schedule')
            counts = Counter()
            for row in jobs:
                seed = row['seed']
                data = subprocess.check_output([bins/'fixtures','train',seed], timeout=5)
                if digest(data) != row['input_sha']:
                    raise ValueError('input '+seed)
                before, after = [subprocess.check_output([bins/exe],input=data,timeout=15)
                                 for exe in ('original','probe')]
                got = dict(zip(fields,after.decode().strip().split('\t'),strict=True))
                prior = row.get('meta',row)
                diff = [k for k in fields if got[k] != prior[k]]
                counts['calls'] += 1
                counts[got['status']] += 1
                counts['local_mismatch'] += before != after
                counts['published_mismatch'] += bool(diff)
                counts['decision_mismatch'] += 'status' in diff
                counts['expression_mismatch'] += 'expression' in diff
                record = dict(seed=seed, status=got['status'], original=digest(before),
                              proposal=digest(after), published_diff=diff)
                if before != after or diff:
                    record.update(old=before.decode(),new=after.decode())
                print(json.dumps(record),file=out,flush=True)
            summary[panel]=counts
    print(json.dumps(summary,indent=2,sort_keys=True))
    if any(v['local_mismatch'] or v['decision_mismatch'] or v['expression_mismatch']
           for v in summary.values()):
        raise SystemExit('investigate differences before advancing')

if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
