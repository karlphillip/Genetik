"""Read-only, post-selection audit. Never use target information to propose a fit."""
from collections import Counter
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

from prepare import checked
from canonical import diagnostic


def require(cond, note):
    if not cond:
        raise ValueError(note)


def records(root, cascade):
    archive = checked(root/'results/choices.jsonl',
                      '872b3e9b28da190593795bd392a61b8e2d6fe9f7821640d48aaf877474b52e3a')
    targets = checked(cascade/'scores.tsv',
                      'b4d45c8dc668591dbc9775d9ecb11ceaa144817f66a63702aa7d5aed76f1381e')
    old = {r['seed']:r for r in csv.DictReader(io.StringIO(targets),delimiter='\t') if r['arm']=='S'}
    a = [json.loads(s) for s in archive.splitlines()]
    fresh = root/'results/jetson-20261225/fresh'
    calls = checked(fresh/'runs.jsonl',
                    '96a83dcff141fa417db4e9cd9a345a415cea87ca22f879b17c681457fb6e9ea0')
    scores = checked(fresh/'scores.jsonl',
                     '122a3127f83b3ebb2ca6433d54df90b94acc4de5bd15a426fb446837ef331073')
    b = [r for r in map(json.loads,calls.splitlines()) if r['arm']=='A']
    new = {r['seed']:r for r in map(json.loads,scores.splitlines()) if r['arm']=='A'}
    for panel, jobs, table, first, n in [('archive',a,old,71850000,162),
                                          ('qualification',b,new,82160000,144)]:
        require(sorted(int(r['seed']) for r in jobs)==list(range(first,first+n)), 'schedule')
        require(set(table)=={r['seed'] for r in jobs},'scores')
        for job in jobs:
            s = job['seed']
            meta = job.get('meta',job)
            if meta['status'] != 'accepted':
                continue
            row = table[s]
            require(meta['expression']==row['expression'],'selected expression '+s)
            yield dict(panel=panel,seed=s,family=row['family'],target=row['target'],
                       expression=meta['expression'],input_sha=job['input_sha'])


def load_witness(root):
    path=root/'witness.py'
    checked(path,'d7bdeded484a331e262bf3af3d7aefdcb98768dbf5488f99e75562a59751eeb6')
    spec=importlib.util.spec_from_file_location('reference_witness',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inspect(rows, exe, witness, certificates):
    inputs = ''.join(r['seed']+'\t'+r['expression']+'\n' for r in rows).encode()
    output = io.BytesIO(subprocess.check_output([exe], input=inputs, timeout=60))
    for r in rows:
        s, law, reference, mismatch, regroup, *counts = output.readline().decode().strip().split('\t')
        require((s,law)==(r['seed'],r['target']),'generator mismatch '+s)
        training = b''.join(output.readline() for _ in range(128))
        require(hashlib.sha256(training).hexdigest()==r['input_sha'],'training rows '+s)
        changes = {key:int(value) for key,value in (x.split(':') for x in counts)}
        require(len(changes)==(6 if r['family']=='log_radical' else 8),'neighbors')
        require(int(reference)==0, 'target parse vs law '+s)
        box = [[.02,2.5]]*2 if r['family']=='log_radical' else [[-1.44,1.44]]*3
        base = dict(id=s,target=law,expression=r['expression'],box=box)
        require(witness.check(base)['status']=='disproved','interval replay '+s)
        for key,count in changes.items():
            if count:
                continue
            slot,text = output.readline().decode().strip().split('\t')
            require(slot==key and text!=law,'alternative binding')
            test = dict(id=s+'/'+slot, target=law, expression=text, box=box)
            proof = witness.check(test)
            require(proof['status']=='disproved','unverified alternative '+s)
            certificates.append(dict(**test, proof=proof))
        result = diagnostic(r['expression'],law)
        result.update(seed=s, family=r['family'], panel=r['panel'],
                      fitted_changed_rows=int(mismatch), product_regroup_changed_rows=int(regroup),
                      neighbor_changed_rows=changes)
        yield result
    require(not output.read(),'unconsumed output')


def summarize(rows):
    aligned = [r for r in rows if r['core_shape']]
    steps = [r['max_steps'] for r in aligned]
    product = [r['product_regroup_changed_rows'] for r in rows if r['product_regroup_changed_rows']>=0]
    neighbors = [v for r in rows for v in r['neighbor_changed_rows'].values()]
    return dict(accepted=len(rows), core_shape=len(aligned), extra_offset=sum(r['extra_offset'] for r in rows),
                core_key_equal=sum(r['core_key_equal'] for r in rows),
                full_key_equal=sum(r['full_key_equal'] for r in rows),
                within_steps={str(t):sum(x<=t for x in steps) for t in (1,8,64,1024,65536)},
                median_max_steps=median(steps) if steps else None,
                median_max_abs=median(r['max_abs_error'] for r in aligned) if aligned else None,
                exact_training_bits=sum(r['fitted_changed_rows']==0 for r in rows),
                product_cases=len(product), product_changed_cases=sum(v>0 for v in product),
                product_changed_rows=sum(product),
                neighbors=len(neighbors), indistinguishable_neighbors=neighbors.count(0),
                ambiguous_cases=sum(0 in r['neighbor_changed_rows'].values() for r in rows),
                min_changes=min(neighbors), median_changes=median(neighbors))


def main(root,cascade,exe,dest):
    certificates=[]
    rows = list(inspect(list(records(root,cascade)),exe,load_witness(root),certificates))
    require(Counter(r['panel'] for r in rows)=={'archive':113,'qualification':93},'acceptance count')
    result={'all':summarize(rows)}
    for k in ('family','panel'):
        for label in sorted({r[k] for r in rows}):
            result[label]=summarize([r for r in rows if r[k]==label])
    dest.mkdir()
    with (dest/'alternatives.jsonl').open('x') as out:
        for record in certificates:
            print(json.dumps(record,sort_keys=True,allow_nan=False),file=out)
    with (dest/'cases.jsonl').open('x') as out:
        for r in rows:
            print(json.dumps(r,sort_keys=True,allow_nan=False),file=out)
    (dest/'summary.json').write_text(json.dumps(result,sort_keys=True,allow_nan=False,indent=2)+'\n')
    print(json.dumps(result['all'],indent=2))

if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
