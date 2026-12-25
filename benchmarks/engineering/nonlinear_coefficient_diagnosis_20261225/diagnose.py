"""Offline diagnostic on selected winners. No fitting or candidate selection."""
import argparse
import ast
import csv
import hashlib
import io
import json
import math
import tarfile
from collections import Counter
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
from pathlib import Path
from statistics import median

ARCHIVE = 'ecf4e3491de540712295c951fac9df4ea9cf5c636f7352baeaa3ea82fae50355'
SEEDS = {s: 'log_radical' if s < 2026129500 else 'exp_product3'
         for s in (*range(2026129402, 2026129441), *range(2026129501, 2026129541))}
POOLS = ('full', 'top32')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def dec(q):
    return D(q.numerator) / D(q.denominator)


def product(p, q):
    out = Counter()
    for a, x in p.items():
        for b, y in q.items():
            out[tuple(sorted(a+b))] += x*y
    return {k: v for k, v in out.items() if v}


def polynomial(node):
    """Expand sums and products over exact rationals. Never cancel variable divisors."""
    if isinstance(node, ast.Constant) and type(node.value) in (float, int):
        return {(): Q(float(node.value))} if node.value else {}
    if isinstance(node, ast.Name) and node.id in ('x0', 'x1', 'x2'):
        return {(node.id,): Q(1)}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return product({(): Q(-1)}, polynomial(node.operand))
    require(isinstance(node, ast.BinOp), 'non-polynomial argument')
    a, b = polynomial(node.left), polynomial(node.right)
    if isinstance(node.op, ast.Mult):
        return product(a, b)
    if isinstance(node.op, ast.Div):
        require(set(b) == {()}, 'nonconstant or zero denominator')
        return product(a, {(): 1 / b[()]})
    require(isinstance(node.op, (ast.Add, ast.Sub)), 'unsupported operator')
    sign = -1 if isinstance(node.op, ast.Sub) else 1
    for k, v in b.items():
        a[k] = a.get(k, 0) + sign*v
    return {k: v for k, v in a.items() if v}


def scalar(node):
    p = polynomial(node)
    require(not (set(p) - {()}), 'nonconstant amplitude')
    return p.get((), Q(0))


def terms(node):
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        yield from terms(node.left)
        yield from terms(node.right)
    else:
        yield node


def shape(expr, family):
    """Return canonical parameters for a restricted family on its wider real box."""
    with localcontext() as ctx:
        ctx.prec = 70
        bias, calls = D(0), {}
        for node in terms(ast.parse(expr, mode='eval').body):
            if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult)
                    and isinstance(node.right, ast.Call)):
                bias += dec(scalar(node))
                continue
            call = node.right
            require(isinstance(call.func, ast.Name) and len(call.args) == 1
                    and not call.keywords, 'unsupported call')
            op = call.func.id
            amplitude = scalar(node.left)
            require(amplitude and op not in calls, 'zero or duplicate call')
            calls[op] = (dec(amplitude), polynomial(call.args[0]))
        if family == 'log_radical':
            require(set(calls) == {'log', 'sqrt'}, 'other call set')
            result = {}
            for op, var in [('log', 'x0'), ('sqrt', 'x1')]:
                a, arg = calls[op]
                slope = arg.get((var,), Q(0))
                require(set(arg) <= {(), (var,)} and slope > 0, 'not positive-slope affine')
                shift = arg.get((), Q(0)) / slope
                require(shift + Q(.02) > 0, 'argument touches domain boundary')
                if op == 'log':
                    bias += a * dec(slope).ln()
                else:
                    a *= dec(slope).sqrt()
                result[op+'_weight'] = a
                result[op+'_shift'] = dec(shift)
            return dict(result, bias=bias)
        require(family == 'exp_product3' and set(calls) == {'exp', 'sin'}, 'other call set')
        a, u = calls['exp']
        c, v = calls['sin']
        require(set(u) == {('x0', 'x1')} and set(v) == {('x2',)}, 'other argument support')
        freq = v[('x2',)]
        return dict(exp_weight=a, exp_rate=dec(u[('x0', 'x1')]),
                    sin_weight=c if freq > 0 else -c, sin_rate=dec(abs(freq)), bias=bias)


def zero_divisions(expr):
    # A concrete invalid point. Absence of such a divisor alone proves nothing.
    for node in ast.walk(ast.parse(expr, mode='eval')):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            try:
                p = polynomial(node.right)
            except ValueError:
                continue
            if not p.get((), 0):
                return True
    return False


def read_archive(path):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == ARCHIVE, 'archive digest')
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        def read(name):
            member = archive.getmember('./analysis/' + name)
            require(member.isfile(), name)
            return archive.extractfile(member).read().decode().splitlines()

        def index(rows):
            out = {r['id']: r for r in rows}
            require(len(out) == len(rows) == 1187, 'missing or duplicate IDs')
            return out

        rows = index(list(csv.DictReader(read('scored.tsv'), delimiter='\t')))
        inputs = index(list(map(json.loads, read('inputs.jsonl'))))
        witnesses = index(list(map(json.loads, read('witnesses.jsonl'))))
        require(rows.keys() == inputs.keys() == witnesses.keys(), 'witness IDs')
        for k, r in rows.items():
            require(all(r[f] == inputs[k][f] for f in ('target', 'expression')), k)
            require(k.split('/')[0] == r['seed'] and int(r['outside_rows']) == 256, k)
            w = witnesses[k]
            if w['status'] == 'disproved':
                a, b = map(int, w['target_bounds'])
                c, d = map(int, w['candidate_bounds'])
                require(a <= b and c <= d and (b < c or d < a), k)
            else:
                require(w['status'] == 'unresolved', k)
        return rows, witnesses, json.loads('\n'.join(read('summary.json')))


def analyze(r, status):
    seed = int(r['seed'])
    family = SEEDS[seed]
    scores = [float(r[k+'_mse']) for k in ('training', 'interpolation', 'wider')]
    require(all(v >= 0 for v in scores) and scores[2] == float(r['outside_mse']), r['id'])
    record = dict(id=r['id'], family=family, hit=int(max(scores[:2]) <= 1e-12),
                  worst_mse=max(scores), witness=status, form='unclassified',
                  issue='', max_abs_error='', max_error_parameter='', bias='', max_ulp_units='NA')
    target = shape(r['target'], family)
    if family == 'exp_product3' and zero_divisions(r['expression']):
        record.update(form='zero_division', issue='zero denominator at origin')
        return record
    try:
        candidate = shape(r['expression'], family)
    except ValueError as exc:
        record['issue'] = str(exc)
        return record
    delta = {k: abs(candidate[k]-v) for k, v in target.items()}
    ulps = [delta[k]/D.from_float(math.ulp(float(v))) for k, v in target.items() if v]
    record.update(form='family_with_free_bias', max_abs_error=float(max(delta.values())),
                  max_error_parameter=max(delta, key=delta.get), bias=float(candidate['bias']),
                  max_ulp_units=float(max(ulps)))
    return record


def summarize(records, stats):
    result = {}
    for family in ('log_radical', 'exp_product3'):
        for pool in POOLS:
            group = [r for r in records if r['family'] == family and r['id'].split('/')[1] == pool]
            hits = [r for r in group if r['hit']]
            shaped = [r for r in hits if r['form'] == 'family_with_free_bias']
            fit = stats['primary_fit_work'][family+'/'+pool+'/cpu-primary']
            stops = Counter()
            for name, count in fit['stop_reasons'].items():
                stops[name.split('=')[-1]] += count
            require(sum(stops.values()) == fit['totals']['fits'], 'fit totals')
            result[family+'/'+pool] = dict(
                observed=len(group), hits=len(hits), forms_among_hits=Counter(r['form'] for r in hits),
                forms_among_misses=Counter(r['form'] for r in group if not r['hit']),
                largest_parameter=Counter(r['max_error_parameter'] for r in shaped),
                median_abs_bias=median(abs(r['bias']) for r in shaped) if shaped else None,
                nonzero_bias_among_classified_hits=sum(r['bias'] != 0 for r in shaped),
                all_three={f'1e-{k}': sum(r['worst_mse'] <= 10**-k for r in group)
                           for k in [12, 18, 20, 24, 28]},
                max_parameter_error_min_median_max=[f(r['max_abs_error'] for r in shaped)
                                                    for f in (min, median, max)] if shaped else [],
                median_max_nonzero_target_ulp_units=median(r['max_ulp_units'] for r in shaped) if shaped else None,
                all_attempted_fit_stops=stops)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    rows, witnesses, stats = read_archive(args.archive)
    records = []
    for seed in SEEDS:
        for pool in POOLS:
            k = f'{seed}/{pool}/cpu-primary/SdivScale'
            fixed = 'fixed' if pool == 'full' else 'fixed-primary'
            require(rows[k]['expression'] == rows[f'{seed}/{pool}/{fixed}/SdivScale']['expression'], k)
            require(rows[k]['target'] == rows[f'{seed}/wrong']['target'], k)
            records.append(analyze(rows[k], witnesses[k]['status']))
    result = summarize(records, stats)
    pairs = list(zip(records[::2], records[1::2]))
    result['observed_full_minus_top32'] = dict(
        wins=sum(a['hit'] > b['hit'] for a, b in pairs),
        losses=sum(a['hit'] < b['hit'] for a, b in pairs),
        ties=sum(a['hit'] == b['hit'] for a, b in pairs))
    result['witness_records'] = Counter(w['status'] for w in witnesses.values())
    result['primary_witnesses'] = Counter(r['witness'] for r in records)
    args.out.mkdir(parents=True, exist_ok=False)
    with (args.out/'primary.tsv').open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0], delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)
    (args.out/'summary.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
