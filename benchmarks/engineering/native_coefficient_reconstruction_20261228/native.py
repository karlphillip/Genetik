"""Adapter and exact within-host trial comparison for the C++ prototype."""
import ast
import json
import hashlib
import math
import struct
import subprocess
from collections import Counter


def tree(text):
    """Preserve grouping and signed binary64 literals, ignoring print formatting."""
    def visit(t):
        if isinstance(t, ast.Constant):
            return ('number', struct.pack('>d', float(t.value)))
        if isinstance(t, ast.UnaryOp) and isinstance(t.op, ast.USub) and isinstance(t.operand, ast.Constant):
            return ('number', struct.pack('>d', -float(t.operand.value)))
        if isinstance(t, ast.BinOp):
            return (type(t.op).__name__, visit(t.left), visit(t.right))
        if isinstance(t, ast.Call) and len(t.args)==1 and not t.keywords:
            return (t.func.id, visit(t.args[0]))
        if isinstance(t, ast.Name):
            return ('name', t.id)
        raise ValueError('unsupported comparison syntax')
    return visit(ast.parse(text, mode='eval').body) if text else None


def execute(binary, rows, expr):
    from runner import bound, require, child_cpu
    if not expr:
        return dict(source='-', selected=None, candidates=[], work={}), 0., 0.
    start = child_cpu()
    p = subprocess.run([binary.with_name('driver'), expr], input=rows, capture_output=True,
                       preexec_fn=bound, timeout=10)
    used = child_cpu()-start
    require(p.returncode == 0 and not p.stderr and 0 < used <= 6, 'native driver '+repr(p.stderr))
    header, *trials = p.stdout.decode('ascii').splitlines()
    source, text, mse, l2, count, admitted, row_count, probes, loss_rows, scratch, elapsed = header.split('\t')
    require(int(count)==len(trials)<=8 and math.isfinite(float(elapsed)) and float(elapsed)>=0,
            'malformed native output')
    candidates = []
    for line in trials:
        src, radius, verdict, value, norm, ratio, error = line.split('\t')
        candidates.append(dict(source=src, radius=float(radius), status=verdict, expression=value,
                               l2=float(norm), relative=float(ratio), mse=float(error)))
    require(int(admitted)==sum(c['status']=='admitted' for c in candidates), 'admission count')
    work = dict(rows=int(row_count), probes=int(probes), loss_rows=int(loss_rows), scratch=int(scratch))
    return dict(source=source, selected=text, candidates=candidates, work=work,
                mse=float(mse), l2=float(l2)), used, float(elapsed)


def differences(u, n):
    diff = []
    if u['source'] != n['source'] or tree(u['selected']) != tree(n['selected']):
        diff.append('winner')
    if len(u['candidates']) != len(n['candidates']):
        diff.append('count')
    for a, b in zip(u['candidates'], n['candidates']):
        if tree(a['expression']) != tree(b['expression']):
            diff.append('tree')
        for k in ('source', 'radius', 'status', 'l2', 'relative', 'mse'):
            if a[k] != b[k]:
                diff.append(k)
    if u['selected']:
        eligible = [u['base']] + [t for t in u['candidates'] if t['status']=='admitted']
        best = min(eligible, key=lambda x:x['l2'])
        if best['l2'] != n.get('l2') or best['mse'] != n.get('mse'):
            diff.append('selected_score')
    return sorted(set(diff))


def compare(ds, rows=None):
    counts, ids, errors = Counter(), [], {}
    for d in ds:
        u, n = d['arms']['U'], d['arms']['N']
        if u['selected']:
            counts['returned'] += 1
        counts['native_trials'] += len(n['candidates'])
        counts['reference_trials'] += len(u['candidates'])
        diff = differences(u,n)
        if diff:
            errors[d['id']] = diff
    if rows is not None:
        for r in rows:
            a, b = r['arms']['U'], r['arms']['N']
            if a['assessment'] != b['assessment'] or a['identity']['status'] != b['identity']['status']:
                ids.append(r['id'])
    return dict(cases=len(ds), counts=dict(counts), mismatches=errors, assessment_mismatches=ids)


def archived(binary, records):
    import gzip
    from runner import digest, invoke, output, require, check_budget
    require(hashlib.sha256(records.read_bytes()).hexdigest() ==
            "941e9cf1a87e20fe362d20b9d1db72887cc4414582130673a9cc23ff0c84fbcc", "wrong archive")
    data = json.loads(gzip.decompress(records.read_bytes()))
    require(digest(data['training'].encode())==json.loads(data['freeze'])['training'], 'training hash')
    ds = list(map(json.loads, data['training'].splitlines()))
    for i, d, raw in zip(range(106000000,106000240), ds, data['receipts'], strict=True):
        check_budget()
        require(d['id']==i and digest(raw.encode())==d['receipt'], 'archived binding')
        rows = output(invoke(binary, 'train', i))
        require(digest(rows)==json.loads(raw)['training_sha256'], 'archived input')
        d['arms']['N'] = execute(binary, rows, d['expression'])[0]
    return compare(ds)


if __name__ == '__main__':
    from pathlib import Path
    import sys
    result = archived(*map(Path,sys.argv[1:]))
    print(json.dumps(result, sort_keys=True))
    sys.exit(bool(result['mismatches']))
