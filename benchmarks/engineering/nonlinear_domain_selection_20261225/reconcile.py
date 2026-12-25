"""Read-only archival diagnostic. Target-dependent flags are for post-selection analysis only."""
import argparse
import ast
import csv
import hashlib
import importlib.util
import json
import math
import tarfile
import tempfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def module(src, name, sha):
    path = src / (name+'.py')
    check(hashlib.sha256(path.read_bytes()).hexdigest() == sha, name)
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def helpers(src):
    global algebra, witness
    algebra = module(src, 'diagnose', '4be4c1f3c900e7f352a9372205bb48f5c70c283de4833950c2ec44136a8d61ae')
    witness = module(src, 'witness', 'd7bdeded484a331e262bf3af3d7aefdcb98768dbf5488f99e75562a59751eeb6')


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


@lru_cache(maxsize=65536)
def term(expr):
    """Recognize only the strict argument forms, before any candidate fitting."""
    op = expr.partition('(')[0]
    if op not in ('exp', 'sin', 'log', 'sqrt'):
        return ''
    n = ast.parse(expr, mode='eval').body
    try:
        p = algebra.polynomial(n.args[0])
    except ValueError:
        return ''
    if op in ('log', 'sqrt'):
        key = ('x0',) if op == 'log' else ('x1',)
        if set(p) == {key, ()} and p[key] > 0 and p[()] + p[key]*algebra.Q(.02) > 0:
            return op
    elif set(p) == ({('x0','x1')} if op == 'exp' else {('x2',)}):
        return op
    return ''


def key(r):
    return int(r['generation']), int(r['rank'])



def trace_counts(path):
    counts = Counter()
    seen = set()
    with path.open() as stream:
        for line in stream:
            if not line.startswith('PROPOSAL\t'):
                continue
            fields = line.rstrip().split('\t')
            idx = (int(fields[1]), int(fields[2]))
            check(idx not in seen, idx)
            seen.add(idx)
            counts[idx[0]] += 1
            if 'x0' not in fields[9] or 'x1' not in fields[9]:
                continue
            for n in ast.walk(ast.parse(fields[9],mode='eval')):
                if not isinstance(n, ast.BinOp):
                    continue
                try:
                    terms = algebra.polynomial(n)
                except ValueError:
                    continue
                if set(terms) == {('x0','x1')}:
                    counts['proposals'] += 1
                    break
    check(all(counts[g] == 46 for g in range(1,21)) and len(seen) == 920, path)
    return counts['proposals']


def node_count(expr):
    count = 0
    for n in ast.walk(ast.parse(expr, mode='eval')):
        if isinstance(n, (ast.Constant, ast.Call, ast.BinOp)):
            count += 1
        elif isinstance(n, ast.Name) and n.id.startswith('x'):
            count += 1
    return count


def order(r):
    return float(r['training_mse']), node_count(r['expression']), r['expression'], *key(r)


def inspect(root, seed, family, winner):
    needed = {'log','sqrt'} if family == 'log_radical' else {'exp','sin'}
    p = root / str(seed)
    retained = defaultdict(set)
    for r in read(p/'pairs'/f'terms-{seed}.tsv'):
        retained[int(r['generation'])].add(term(r['expression']))
    slots = read(p/'pairs'/'full'/f'pair-slots-{seed}.tsv')
    index = {key(r): r for r in slots}
    check(len(index) == len(slots) == 160 and set(index) ==
          {(g, k) for g in range(1,21) for k in range(1,9)}, seed)
    check(all(int(r['seed']) == seed for r in slots), seed)
    pair = {k for k, r in index.items() if {term(r['left']), term(r['right'])} == needed}
    usable = {k for k in pair if index[k]['status'] == 'ok'}
    fits = read(p/'gradient'/'fit-history.tsv')
    starts = set(map(key, fits))
    check(len(starts) == len(fits) and key(winner) in starts, seed)
    for fit in fits:
        r = index[key(fit)]
        check(r['status'] == 'ok' and abs(float(fit['start_mse'])-float(r['training_mse'])) <= 2e-12, seed)
    check(any(f['expression'] == winner['expression'] and key(f) == key(winner) for f in fits), seed)
    try:
        algebra.shape(winner['expression'], family)
        classified = True
    except ValueError:
        classified = False
    ordered = sorted((r for r in slots if r['status']=='ok'), key=order)
    first_match = next((i for i,r in enumerate(ordered,1) if key(r) in usable),0)
    positions = [i for i, r in enumerate(ordered, 1) if key(r) in starts]
    check(len(positions) == 2, seed)
    return dict(seed=seed, family=family, second_fit_position=positions[1],
                product_proposals=trace_counts(p/'trace.tsv'),
                exp_generations=sum('exp' in v for v in retained.values()),
                sin_generations=sum('sin' in v for v in retained.values()),
                first_slot_position=first_match,
                cooccurrence_generations=sum(needed <= v for v in retained.values()),
                matching_slots=len(pair), usable_slots=len(usable),
                matching_starts=len(starts & usable), matching_winning_start=int(key(winner) in usable),
                supported_winner=int(classified), valid_probes=int(winner['domain']['valid']),
                raw_hit=int(winner['hits']['1e-24']), qualified=int(winner['qualified_1e24']))


def main(root, dest):
    selected = lines(root/'per-run-analysis.jsonl')
    manifest = read(root/'candidate-manifest.tsv')
    domains = read(root/'domain-check.tsv')
    scores = (root/'native-scores.tsv').read_text().splitlines()
    initial = lines(root/'witness-inputs.jsonl')
    saved = lines(root/'witnesses.jsonl')
    check(len({m['candidate_id'] for m in manifest}) == 360, 'manifest')
    expected = set(range(31417001,31417037)) | set(range(31418001,31418037))
    check(len(selected) == 72 and {r['seed'] for r in selected} == expected, 'schedule')
    by_id = {r[a]['candidate_id']:r[a] for r in selected for a in ('base','gradient','both')}
    check(len(by_id) == 216, 'primary IDs')
    outcomes, statuses = [], Counter()
    shifted = 0
    old_outside = 0
    for m, d, scores_row, row, old in zip(manifest, domains, scores, initial, saved, strict=True):
        cid = m['candidate_id']
        s, train, interp, wide, outside, count = scores_row.split('\t')
        check(cid == row['id'] == old['id'] and s == m['seed'] == d['seed'] == cid.split('/')[0], cid)
        check(row['expression'] == m['expression'] and row['target'] == m['target'], cid)
        check(float(wide) == float(outside) and int(count) == 256, cid)
        if m['kind'] == 'full_pool_refit':
            r = by_id[cid]
            check(r['expression'] == m['expression'] and key(m) == key(r), cid)
            values = list(map(float, (train, interp, wide)))
            check(values == [r['scores'][x] for x in ('train','interpolation','wide')], cid)
            check(all(x >= 0 for x in values), cid)
            check(r["hits"]["1e-24"] == (max(values) <= 1e-24), cid)
            check(r["domain"]["valid"] == (d["valid"] == "1"), cid)
            check(r['qualified_1e24'] == (max(values) <= 1e-24 and d['valid'] == '1'), cid)
        box = [[.02,2.5]]*2 if m['family']=='log_radical' else [[-1.44,1.44]]*3
        if old['status']=='disproved' and m['kind']=='full_pool_refit':
            old_outside += int(any(not lo <= float.fromhex(x) <= hi for x,(lo,hi) in
                               zip(old['point_hex'],box,strict=True)))
        if m['kind']=='wrong_law_control' and m['family']=='log_radical':
            params = algebra.shape(m['target'],'log_radical')
            affine = algebra.polynomial(ast.parse(m['expression'], mode='eval').body)
            a,b,c = (algebra.Q(float(params[k])) for k in ('log_weight','sqrt_weight','bias'))
            check(affine == {('x0',):a,('x1',):b,():c+a*algebra.Q(1.1)+b*algebra.Q(1.2)},cid)
            shifted += 1
        replay = witness.check(dict(row, box=box))
        if replay['status'] == 'disproved':
            check(all(lo <= float.fromhex(x) <= hi for x, (lo, hi) in
                      zip(replay['point_hex'], box, strict=True)), cid)
        statuses[m['kind']+'/'+replay['status']] += 1
        outcomes.append(replay)
    diagnostics = [inspect(root, r['seed'], r['family'], r['gradient']) for r in selected]
    summary = dict(assessment_box_witnesses=statuses, archived_refit_points_outside_assessment=old_outside,
                   shifted_log_radical_controls=shifted)
    for fam in ('log_radical','exp_product3'):
        group = [r for r in diagnostics if r['family'] == fam]
        summary[fam] = {k:sum(r[k] > 0 for r in group) for k in list(group[0])[2:]}
    a, b = [sum(r[x]['qualified_1e24'] for r in selected) for x in ('gradient','base')]
    w = sum(r['gradient']['qualified_1e24'] and not r['base']['qualified_1e24'] for r in selected)
    l = b-a+w
    summary['primary'] = dict(base=b, gradient=a, wins=w, losses=l, ties=len(selected)-w-l,
                              exact_p=min(1.,2*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l)))
    dest.mkdir(parents=True, exist_ok=False)
    with (dest/'stages.tsv').open('x') as stream:
        writer=csv.DictWriter(stream, fieldnames=diagnostics[0], delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(diagnostics)
    (dest/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    (dest/'assessment-box-witnesses.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in outcomes))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    cli.add_argument('tolerance_source', type=Path)
    cli.add_argument('out', type=Path)
    args = cli.parse_args()
    helpers(args.tolerance_source)
    check(hashlib.sha256(args.archive.read_bytes()).hexdigest() ==
          '9e6d2c0952c618757c16fc790f7ffe05ec741914381fa13f8b32734b34c82933', 'archive hash')
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(args.archive) as source:
            source.extractall(tmp, members=(m for m in source if m.isfile()), filter='data')
        main(Path(tmp)/'fresh-screen-20261225',args.out)
