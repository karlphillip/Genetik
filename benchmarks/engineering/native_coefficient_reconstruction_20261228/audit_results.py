"""Recount the published records without a compiler, fitting or filesystem extraction."""
import ast
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

import native
from analyze import identity, proved, summarize
from proposals import proposals
from runner import PANEL, POLICIES, digest, encode, parse_fit, require, ORDER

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
    for name in ('freeze', 'summary', 'score', 'train'):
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


def audit(file):
    data = json.loads(gzip.decompress(file.read_bytes()))
    freeze = json.loads(data['freeze'])
    summary = json.loads(data['summary'])
    require(freeze['count'] == len(PANEL) and freeze['training'] == digest(data['training'].encode())
            == summary['training_sha256'], 'training ledger')
    require(digest(data['per_id'].encode()) == summary['scored_sha256'], 'assessment ledger')
    ds = list(map(json.loads, data['training'].splitlines()))
    rows = list(map(json.loads, data['per_id'].splitlines()))
    ac, odd, extra = Counter(), Counter(), []
    inputs = set()
    for case, d, row, text, request in zip(PANEL, ds, rows, data['receipts'], data['requests'], strict=True):
        rec = json.loads(text)
        require(d['id'] == case == row['id'] == rec['id'] and
                row['receipt'] == digest(text.encode()) == d['receipt'], 'ID/receipt binding')
        require(rec['binary'] == freeze['binary'] and
                encode({k: rec[k] for k in ('id', 'binary', 'training_sha256')}) == request.encode(),
                'wrong request')
        require(parse_fit(rec) == (d['status'], d['work'], d['expression']) and
                d['fit_cpu'] == rec['total_cpu'] and d['fit_child_cpu'] == rec['child_cpu'], 'fit result')
        inputs.add(rec['training_sha256'])
        base = d['expression']
        for arm, sources in ORDER.items():
            decision, result = d['arms'][arm], row['arms'][arm]
            trials = decision['candidates']
            expected = [(s, r, value) for s in sources for r, value in proposals(base, POLICIES[s])] if base else []
            require([(t['source'], t['radius'], t['expression']) for t in trials] == expected, 'trial list')
            require(decision['base'] == d['arms']['A']['base'], 'inconsistent baseline')
            if not base:
                require(result == dict(expression=None, assessment=None, identity={'status':'no_candidate'})
                        and decision['source'] == '-' and decision['selected'] is None, 'bad refusal')
                continue
            # Recount by stable minimum of the eligible list rather than reusing the selector.
            options = [dict(source='A', expression=base, **decision['base'])]
            options.extend(t for t in trials if t['status'] == 'admitted')
            best = min(options, key=lambda x: x['l2'])
            selected = decision['selected']
            require(best['expression'] == selected == result['expression']
                    and best['source'] == decision['source'], 'wrong winner')
            require(identity(row['target'], selected, row['family'], f'{case}/{arm}')
                    == result['identity'], 'witness replay')
            if proved(result):
                try:
                    if simple_tree(selected) == simple_tree(row['target']):
                        ac[arm] += 1
                    elif odd_sine_tree(selected) == simple_tree(row['target']):
                        odd[arm] += 1
                    else:
                        extra.append([case, arm])
                except ValueError:
                    try:
                        require(odd_sine_tree(selected) == simple_tree(row['target']), 'sign')
                        odd[arm] += 1
                    except ValueError:
                        extra.append([case, arm])
        selected = row['arms']['N']
        native_arm = d['arms']['N']
        require(selected['expression'] == native_arm['selected'], 'native selection')
        if base:
            require(identity(row['target'], native_arm['selected'], row['family'], f'{case}/N')
                    == selected['identity'], 'native proof replay')
        require(d['arms']['R']['candidates'] + d['arms']['D']['candidates']
                == d['arms']['U']['candidates'], 'different trial lists')
    require(len(inputs) == len(PANEL), 'duplicate training hash')
    reconstructed = summarize(rows, ds)
    require(dict(reconstructed, scored_sha256=summary['scored_sha256'],
                 training_sha256=summary['training_sha256']) == summary, 'reported summary')
    return dict(native_comparison=native.compare(ds, rows), ac_only_matches=dict(ac), additional_sine_sign_matches=dict(odd),
                needs_other_algebra=extra, fits=len(ds), max_fit_cpu=max(d['fit_child_cpu'] for d in ds),
                train=json.loads(data['train']), score=json.loads(data['score']),
                gates=summary['gates'], decision=summary['decision'])


if __name__ == '__main__':
    if len(sys.argv) == 3:
        pack(Path(sys.argv[1]), Path(sys.argv[2]))
    else:
        file = Path(sys.argv[1]) if len(sys.argv) == 2 else HERE/'records.json.gz'
        print(json.dumps(audit(file), indent=2, sort_keys=True))
