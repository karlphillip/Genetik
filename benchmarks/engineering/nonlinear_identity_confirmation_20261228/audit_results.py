"""Recount the published records without a compiler, fitting or filesystem extraction."""
import ast
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

from analyze import identity, proved, stats, summarize
from canonical import form
from control.control import CASES, diagnostics, unperturbed
from proposals import proposals
from runner import PANEL, POLICIES, digest, encode, parse_fit, require, select

HERE = Path(__file__).resolve().parent/'evidence'


def pack(root, dest):
    # Keep every request and raw fit including timing. training.jsonl already
    # stores each exact decision.json byte string as one LF-terminated row.
    ledger = (root/'training.jsonl').read_bytes()
    decisions = list(map(json.loads, ledger.splitlines()))
    requests, receipts = [], []
    for decision in decisions:
        path = root/str(decision['id'])
        require((path/'decision.json').read_bytes() == encode(decision), 'decision mismatch')
        requests.append((path/'request.json').read_text())
        receipts.append((path/'fit.json').read_text())
    payload = dict(requests=requests, receipts=receipts, training=ledger.decode(),
                   per_id=(root/'per_id.jsonl').read_text())
    for name in ('freeze', 'summary', 'score', 'train', 'control'):
        if (root/(name+'.json')).exists():
            payload[name] = (root/(name+'.json')).read_text()
    with dest.open('xb') as file:
        file.write(gzip.compress(encode(payload), mtime=0))


def simple_tree(expression):
    """Second sufficient check using only AC ordering of addition/multiplication."""
    def tree(term):
        if isinstance(term, ast.Constant):
            return ('number', float(term.value).as_integer_ratio())
        if isinstance(term, ast.Name):
            return ('variable', term.id)
        if isinstance(term, ast.Call) and len(term.args) == 1 and not term.keywords:
            return ('function', term.func.id, tree(term.args[0]))
        if isinstance(term, ast.BinOp) and isinstance(term.op, (ast.Add, ast.Mult)):
            op = type(term.op).__name__
            operands = []
            for side in (term.left, term.right):
                child = tree(side)
                operands.extend(child[1] if child[0] == op else [child])
            return op, tuple(sorted(operands))
        raise ValueError('not an AC-only proof')
    return tree(ast.parse(expression, mode='eval').body)


def odd_sine_tree(text):
    """Only permit -a*sin(x * -b) = a*sin(x * b), then redo the AC check."""
    def negative(node):
        return (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub)
                and isinstance(node.operand, ast.Constant))

    node = ast.parse(text, mode='eval')
    for term in ast.walk(node):
        if not (isinstance(term, ast.BinOp) and isinstance(term.op, ast.Mult)
                and negative(term.left) and isinstance(term.right, ast.Call)
                and isinstance(term.right.func, ast.Name) and term.right.func.id == 'sin'
                and len(term.right.args) == 1):
            continue
        argument = term.right.args[0]
        if (isinstance(argument, ast.BinOp) and isinstance(argument.op, ast.Mult)
                and negative(argument.right)):
            term.left, argument.right = term.left.operand, argument.right.operand
    return simple_tree(ast.unparse(node))


def audit(name, schedule):
    data = json.loads(gzip.decompress((HERE/(name+'.json.gz')).read_bytes()))
    freeze = json.loads(data['freeze'])
    summary = json.loads(data['summary'])
    require(freeze['count'] == len(schedule) and freeze['training'] == digest(data['training'].encode())
            == summary['training_sha256'], 'training ledger')
    require(digest(data['per_id'].encode()) == summary['scored_sha256'], 'assessment ledger')
    ds = list(map(json.loads, data['training'].splitlines()))
    rows = list(map(json.loads, data['per_id'].splitlines()))
    ac, odd, grid = Counter(), Counter(), Counter()
    grid_admissions, winner, combined = [], Counter(), []
    seeds, inputs, compare = set(), set(), []
    for case, d, row, text, request in zip(schedule, ds, rows, data['receipts'], data['requests'], strict=True):
        rec = json.loads(text)
        require(d['id'] == case == row['id'] == rec['id'] and
                row['receipt'] == digest(text.encode()) == d['receipt'], 'ID/receipt binding')
        require(rec['binary'] == freeze['binary'] and
                encode({k: rec[k] for k in ('id', 'binary', 'training_sha256')}) == request.encode(),
                'wrong request')
        require(parse_fit(rec) == (d['status'], d['work'], d['expression']) and
                d['fit_cpu'] == rec['total_cpu'] and d['fit_child_cpu'] == rec['child_cpu'], 'fit result')
        inputs.add(rec['training_sha256'])
        seeds.update(row['seeds'])
        base = d['expression']
        if name == 'control':
            wrong = unperturbed(row['target'], 3 if row['family']=='log_radical' else 4)
        # Reconstruct each training choice, retaining the original on ties.
        for arm in 'AZRD':
            choice, result = d['arms'][arm], row['arms'][arm]
            trials = choice['candidates']
            expected = list(proposals(base, POLICIES[arm])) if base and arm != 'A' else []
            require([(t['radius'], t['expression']) for t in trials] == expected, 'trial list')
            selected = select(base, d['base'], trials)
            require(selected == choice['selected'] == result['expression'], 'chosen candidate')
            if not selected:
                require(result['identity'] == {'status': 'no_candidate'} and
                        result['assessment'] is None, 'bad refusal')
                continue
            require(identity(row['target'], selected, row['family'], f'{case}/{arm}')
                    == result['identity'], 'witness replay')
            if proved(result):
                try:
                    equal = simple_tree(row['target']) == simple_tree(selected)
                except ValueError:
                    equal = False
                if equal:
                    ac[arm] += 1
                else:
                    require(odd_sine_tree(selected) == simple_tree(row['target']),
                            'independent identity cross-check failed')
                    odd[arm] += 1
            if name == 'control' and arm == 'R':
                for trial in trials:
                    if form(trial['expression']) == wrong:
                        grid[trial['status']] += 1
                        if trial['status'] == 'admitted':
                            grid_admissions.append(case)
        # Exploratory only. No target, regime, family or split scores are used
        # to pick between A, R and D. All candidates were scored in the frozen run.
        chosen = 'A'
        if base:
            best = d['base']['l2']
            for arm in 'RD':
                for trial in d['arms'][arm]['candidates']:
                    if trial['status'] == 'admitted' and trial['l2'] < best:
                        best, chosen = trial['l2'], arm
                        require(trial['l2'] < d['base']['l2'], 'not an improvement')
            require(select(base, d['base'], d['arms']['R']['candidates']+d['arms']['D']['candidates'])
                    == d['arms'][chosen]['selected'], 'pooled training choice')
            winner[chosen] += 1
        combined.append(dict(arms={'pooled': row['arms'][chosen]}))
        compare.append(dict(id=case, arm=chosen))
    require(len(inputs) == len(schedule) and len(seeds) == 3*len(schedule), 'duplicate input/seed')
    reconstructed = summarize(rows, ds, schedule)
    require(dict(reconstructed, scored_sha256=summary['scored_sha256'],
                 training_sha256=summary['training_sha256']) == summary, 'reported summary')
    if name == 'control':
        require(diagnostics(rows, summary) == json.loads(data['control']), 'control report')
    return (dict(ac_only_matches=dict(ac), additional_sine_sign_matches=dict(odd),
                 wrong_grid_proposals=dict(grid),
                 wrong_grid_admitted=grid_admissions, post_hoc_winners=dict(winner),
                 post_hoc_stats=stats(combined, 'pooled'), post_hoc_choices=compare,
                 max_fit_child_cpu=max(d['fit_child_cpu'] for d in ds),
                 fit_status=summary['fit_status'], train=json.loads(data['train']),
                 score=json.loads(data['score'])), inputs, seeds)


if __name__ == '__main__':
    if len(sys.argv) > 1:
        for path, label in zip(sys.argv[1:], ('primary', 'control'), strict=True):
            pack(Path(path), HERE/(label+'.json.gz'))
    first, a, b = audit('primary', PANEL)
    second, c, d = audit('control', CASES)
    require(a.isdisjoint(c) and b.isdisjoint(d), 'overlap')
    print(json.dumps(dict(primary=first, control=second), indent=2, sort_keys=True))
