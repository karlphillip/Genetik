#!/usr/bin/env python3
"""Validate captured equations against training-only data before selection freeze."""
import ast
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / 'research/pmlb_external_discovery_20261206'
OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
       ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b}


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    names = [name for name in rows[0] if name != 'y']
    x = np.asarray([[float(row[name]) for name in names] for row in rows], dtype=np.float64)
    y = np.asarray([float(row['y']) for row in rows], dtype=np.float64)
    return x, y


def node_count(node):
    if isinstance(node, ast.Expression):
        return node_count(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return 1
    if isinstance(node, ast.Name) and node.id.startswith('x') and node.id[1:].isdigit():
        return 1
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        if isinstance(node.operand, ast.Constant) and type(node.operand.value) in (int, float):
            return 1
        return 1 + node_count(node.operand)
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return 1 + node_count(node.left) + node_count(node.right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id == 'sin' and len(node.args) == 1 and not node.keywords:
            return 1 + node_count(node.args[0])
    raise ValueError(f'unsupported expression syntax: {ast.dump(node)}')


def evaluate(node, x):
    if isinstance(node, ast.Expression):
        return evaluate(node.body, x)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return np.full(len(x), float(node.value))
    if isinstance(node, ast.Name) and node.id.startswith('x') and node.id[1:].isdigit():
        index = int(node.id[1:])
        if index >= x.shape[1]:
            raise ValueError(f'variable outside input arity: {node.id}')
        return x[:, index]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = evaluate(node.operand, x)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](evaluate(node.left, x), evaluate(node.right, x))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id == 'sin' and len(node.args) == 1 and not node.keywords:
            return np.sin(evaluate(node.args[0], x))
    raise ValueError(f'unsupported expression syntax: {ast.dump(node)}')


def verify(record):
    result = {'run_id': record['run_id'], 'task': record['task'],
              'framework': record['framework'], 'seed': record['seed'],
              'run_status': record['status'], 'equation': record.get('expression'),
              'export_valid': False, 'native_prediction_status': 'unavailable'}
    expression = record.get('expression')
    if not expression:
        result['verification_status'] = 'missing_export'
        return result
    try:
        tree = ast.parse(expression.replace('^', '**'), mode='eval')
        nodes = node_count(tree)
        x, y = read_csv(STUDY / 'inputs/splits' / f"{record['task']}-training.csv")
        with np.errstate(all='ignore'):
            pred = np.asarray(evaluate(tree, x), dtype=np.float64)
        if pred.shape != y.shape or not np.isfinite(pred).all():
            raise ValueError('equation did not return finite predictions for every training row')
        mse = float(np.mean((pred - y) ** 2))
        result.update({'export_valid': True, 'verification_status': 'parsed_finite',
                       'nodes': nodes, 'training_mse_independent': mse,
                       'native_training_loss': record.get('adapter', {}).get('training_loss',
                           record.get('adapter', {}).get('training_mse',
                               record.get('adapter', {}).get('native_training_loss')))})
        native = record.get('adapter', {}).get('public_predictions')
        if native is None:
            result['native_prediction_status'] = 'not_provided_by_adapter'
        else:
            native = np.asarray(native, dtype=np.float64)
            if native.shape != pred.shape:
                result['native_prediction_status'] = 'shape_mismatch'
            else:
                delta = np.abs(pred - native)
                allowance = 2e-7 + 2e-7 * np.abs(native)
                mismatches = np.flatnonzero(delta > allowance).astype(int).tolist()
                result['native_prediction_status'] = 'match' if not mismatches else 'mismatch'
                result['native_prediction_rows'] = len(native)
                result['native_prediction_mismatch_count'] = len(mismatches)
                result['native_prediction_mismatching_zero_based_rows'] = mismatches
                result['native_prediction_max_absolute_difference'] = float(delta.max(initial=0.0))
        result['training_score_delta_abs'] = (
            abs(mse - result['native_training_loss'])
            if result['native_training_loss'] is not None else None)
    except Exception as exc:
        result['verification_status'] = f'failed:{type(exc).__name__}:{exc}'
    return result


def main():
    records_path = STUDY / 'outputs/run-records.jsonl'
    records = [json.loads(line) for line in records_path.read_text().splitlines() if line]
    if len(records) != 27:
        raise SystemExit(f'expected 27 scheduled result records, found {len(records)}')
    results = [verify(record) for record in records]
    out = STUDY / 'outputs/training-verification.jsonl'
    out.write_text(''.join(json.dumps(r, sort_keys=True, allow_nan=False) + '\n' for r in results))
    print(json.dumps({'verification_rows': len(results),
                      'valid_exports': sum(r['export_valid'] for r in results),
                      'missing_exports': sum(r['verification_status'] == 'missing_export' for r in results),
                      'verification_sha256': __import__('hashlib').sha256(out.read_bytes()).hexdigest()},
                     sort_keys=True))


if __name__ == '__main__':
    main()
