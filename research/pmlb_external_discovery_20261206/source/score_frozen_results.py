#!/usr/bin/env python3
"""Post-selection held-out scoring and symbolic/domain assessment."""
import ast
import csv
import hashlib
import json
import math
import signal
from pathlib import Path

import numpy as np
import sympy as sp

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / 'research/pmlb_external_discovery_20261206'
TASKS = ('feynman_I_12_1', 'feynman_I_13_12', 'feynman_I_12_11')
FRAMEWORKS = ('Genetik', 'PySR', 'PyOperon')
OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
       ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    with Path(path).open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    columns = [k for k in rows[0] if k != 'y']
    x = np.asarray([[float(row[k]) for k in columns] for row in rows], dtype=np.float64)
    y = np.asarray([float(row['y']) for row in rows], dtype=np.float64)
    return x, y


def literal_node(node):
    return isinstance(node, ast.Constant) and type(node.value) in (int, float)


def count_nodes(node):
    if isinstance(node, ast.Expression):
        return count_nodes(node.body)
    if literal_node(node) or (isinstance(node, ast.Name) and node.id.startswith('x') and node.id[1:].isdigit()):
        return 1
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        if literal_node(node.operand):
            return 1
        return 1 + count_nodes(node.operand)
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return 1 + count_nodes(node.left) + count_nodes(node.right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'sin' and len(node.args) == 1 and not node.keywords:
        return 1 + count_nodes(node.args[0])
    raise ValueError(f'unsupported expression syntax: {ast.dump(node)}')


def evaluate(node, x):
    if isinstance(node, ast.Expression):
        return evaluate(node.body, x)
    if literal_node(node):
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
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'sin' and len(node.args) == 1 and not node.keywords:
        return np.sin(evaluate(node.args[0], x))
    raise ValueError(f'unsupported expression syntax: {ast.dump(node)}')


def sym_expr(node, symbols):
    if isinstance(node, ast.Expression):
        return sym_expr(node.body, symbols)
    if literal_node(node):
        return sp.Rational(str(node.value))
    if isinstance(node, ast.Name) and node.id.startswith('x') and node.id[1:].isdigit():
        return symbols[int(node.id[1:])]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = sym_expr(node.operand, symbols)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        a, b = sym_expr(node.left, symbols), sym_expr(node.right, symbols)
        return {ast.Add: lambda: a + b, ast.Sub: lambda: a - b,
                ast.Mult: lambda: a * b, ast.Div: lambda: a / b}[type(node.op)]()
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'sin' and len(node.args) == 1 and not node.keywords:
        return sp.sin(sym_expr(node.args[0], symbols))
    raise ValueError(f'unsupported symbolic syntax: {ast.dump(node)}')


SOURCE_BOUNDS = {
    'feynman_I_12_1': ((1.0, 5.0),) * 2,
    'feynman_I_13_12': ((1.0, 5.0),) * 5,
    'feynman_I_12_11': ((1.0, 5.0),) * 5,
}


def interval(node, task):
    """Conservative interval range on the PMLB source-variable box."""
    if isinstance(node, ast.Expression):
        return interval(node.body, task)
    if literal_node(node):
        v = float(node.value)
        return (v, v, False)
    if isinstance(node, ast.Name) and node.id.startswith('x') and node.id[1:].isdigit():
        index = int(node.id[1:])
        lo, hi = SOURCE_BOUNDS[task][index]
        return (lo, hi, False)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        lo, hi, bad = interval(node.operand, task)
        return (-hi, -lo, bad) if isinstance(node.op, ast.USub) else (lo, hi, bad)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'sin':
        _, _, bad = interval(node.args[0], task)
        return (-1.0, 1.0, bad)
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        alo, ahi, abad = interval(node.left, task)
        blo, bhi, bbad = interval(node.right, task)
        bad = abad or bbad
        if isinstance(node.op, ast.Add):
            out = (alo + blo, ahi + bhi)
        elif isinstance(node.op, ast.Sub):
            out = (alo - bhi, ahi - blo)
        elif isinstance(node.op, ast.Mult):
            vals = (alo * blo, alo * bhi, ahi * blo, ahi * bhi)
            out = (min(vals), max(vals))
        else:
            if blo <= 0 <= bhi:
                return (-math.inf, math.inf, True)
            vals = (alo / blo, alo / bhi, ahi / blo, ahi / bhi)
            out = (min(vals), max(vals))
        return (math.nextafter(out[0], -math.inf), math.nextafter(out[1], math.inf), bad)
    raise ValueError(f'unsupported interval syntax: {ast.dump(node)}')


TARGETS = {
    'feynman_I_12_1': lambda x: x[0] * x[1],
    'feynman_I_13_12': lambda x: x[4] * x[0] * x[1] * (1 / x[3] - 1 / x[2]),
    'feynman_I_12_11': lambda x: x[0] * (x[1] + x[2] * x[3] * sp.sin(x[4])),
}
ARITY = {'feynman_I_12_1': 2, 'feynman_I_13_12': 5, 'feynman_I_12_11': 5}


def symbolic_status(task, tree):
    symbols = sp.symbols('x0:5')
    target = TARGETS[task](symbols)
    try:
        candidate = sym_expr(tree, symbols)
        try:
            reduced = sp.trigsimp(sp.cancel(sp.together(candidate - target)))
            if reduced == 0 or reduced.equals(0) is True:
                return 'proved'
        except Exception:
            pass
        # A single well-conditioned rational point with a high-precision
        # nonzero residual is a concrete witness against exact equivalence.
        for k in range(1, 12):
            values = [sp.Rational(13 + ((k * 17 + j * 11) % 37), 10) for j in range(5)]
            if any(not (1 <= v <= 5) for v in values):
                continue
            diff = sp.N((candidate - target).subs(dict(zip(symbols, values))), 80)
            if diff.is_finite and abs(diff) > sp.Float('1e-50'):
                return 'disproved'
        return 'undecidable'
    except Exception:
        return 'undecidable'


def score(task, framework, seed, record, verification, heldout, training):
    result = {'task': task, 'framework': framework, 'seed': seed,
              'run_id': record['run_id'], 'run_status': record['status'],
              'equation': verification.get('equation'),
              'export_valid': verification['export_valid'],
              'nodes': verification.get('nodes'),
              'cpu_seconds': record.get('cpu_seconds'),
              'wall_seconds': record.get('wall_seconds'),
              'candidate_evaluations': record.get('adapter', {}).get('candidate_evaluations'),
              'training_loss_attempts': record.get('adapter', {}).get('training_loss_attempts'),
              'fitting_loss_attempts': record.get('adapter', {}).get('fitting_loss_attempts'),
              'native_evaluation_counter': record.get('adapter', {}).get('native_evaluation_counter'),
              'native_counter_unit': record.get('adapter', {}).get('native_counter_unit'),
              'native_prediction_status': verification.get('native_prediction_status'),
              'native_prediction_mismatch_count': verification.get('native_prediction_mismatch_count')}
    if not verification['export_valid']:
        result.update({'heldout_rmse': None, 'heldout_normalized_rmse': None,
                       'numerical_recovery': False, 'symbolic_equivalence': 'not_assessed',
                       'source_divisor_validity': 'not_assessed'})
        return result
    tree = ast.parse(verification['equation'].replace('^', '**'), mode='eval')
    try:
        with np.errstate(all='ignore', over='ignore', divide='ignore', invalid='ignore'):
            pred = np.asarray(evaluate(tree, heldout[0]), dtype=np.float64)
        if pred.shape != heldout[1].shape or not np.isfinite(pred).all():
            raise ValueError('non-finite or wrong-shaped held-out predictions')
        rmse = float(np.sqrt(np.mean((pred - heldout[1]) ** 2)))
        denom = max(1.0, float(np.sqrt(np.mean(training[1] ** 2))))
        nrmse = rmse / denom
        result.update({'heldout_rmse': rmse, 'heldout_normalized_rmse': nrmse,
                       'numerical_recovery': nrmse <= 1e-6,
                       'heldout_scoring_status': 'scored'})
    except Exception as exc:
        result.update({'heldout_rmse': None, 'heldout_normalized_rmse': None,
                       'numerical_recovery': False,
                       'heldout_scoring_status': f'failed:{type(exc).__name__}:{exc}'})
    lo, hi, uncertain = interval(tree, task)
    result['source_divisor_validity'] = 'uncertain' if uncertain else 'valid'
    result['symbolic_equivalence'] = symbolic_status(task, tree)
    return result


def main():
    freeze_path = STUDY / 'outputs/selection-freeze.json'
    freeze = json.loads(freeze_path.read_text())
    run_path = STUDY / 'outputs/run-records.jsonl'
    verify_path = STUDY / 'outputs/training-verification.jsonl'
    winner_path = STUDY / 'outputs/selected-winners.jsonl'
    if freeze['heldout_files_read'] is not False:
        raise SystemExit('selection freeze does not attest held-out isolation')
    for path, key in ((run_path, 'run_records_sha256'),
                      (verify_path, 'training_verification_sha256'),
                      (winner_path, 'selected_winners_sha256')):
        if sha(path) != freeze[key]:
            raise SystemExit(f'selection freeze mismatch: {path.name}')
    for rel, expected in freeze['training_csv_sha256'].items():
        if sha(STUDY / rel) != expected:
            raise SystemExit(f'training data changed: {rel}')
    records = [json.loads(s) for s in run_path.read_text().splitlines() if s]
    verifies = [json.loads(s) for s in verify_path.read_text().splitlines() if s]
    winners = [json.loads(s) for s in winner_path.read_text().splitlines() if s]
    if len(records) != 27 or len(verifies) != 27 or len(winners) != 9:
        raise SystemExit('frozen campaign artifacts have unexpected row counts')
    ver_by_id = {v['run_id']: v for v in verifies}
    heldouts = {t: read_csv(STUDY / 'inputs/splits' / f'{t}-heldout.csv') for t in TASKS}
    trainings = {t: read_csv(STUDY / 'inputs/splits' / f'{t}-training.csv') for t in TASKS}
    scored = [score(r['task'], r['framework'], r['seed'], r,
                    ver_by_id[r['run_id']], heldouts[r['task']], trainings[r['task']])
              for r in records]
    winners_scored = []
    for win in winners:
        match = next(x for x in scored if x['task'] == win['task'] and
                     x['framework'] == win['framework'] and x['seed'] == win['winner_seed'])
        winners_scored.append({**win, **{k: match.get(k) for k in (
            'heldout_rmse', 'heldout_normalized_rmse', 'numerical_recovery',
            'heldout_scoring_status', 'symbolic_equivalence', 'source_divisor_validity',
            'native_prediction_status', 'native_prediction_mismatch_count',
            'candidate_evaluations', 'training_loss_attempts', 'fitting_loss_attempts',
            'native_evaluation_counter', 'native_counter_unit')}})
    out = STUDY / 'outputs/heldout-scores.jsonl'
    out.write_text(''.join(json.dumps(x, sort_keys=True, allow_nan=False) + '\n' for x in scored))
    winner_out = STUDY / 'outputs/winner-scorecard.jsonl'
    winner_out.write_text(''.join(json.dumps(x, sort_keys=True, allow_nan=False) + '\n' for x in winners_scored))
    assessment = {
        'stage': 'held-out scoring after training-only selection freeze',
        'selection_freeze_sha256': sha(freeze_path),
        'heldout_csv_sha256': {f'inputs/splits/{t}-heldout.csv': sha(
            STUDY / 'inputs/splits' / f'{t}-heldout.csv') for t in TASKS},
        'heldout_rows_per_task': {t: len(heldouts[t][1]) for t in TASKS},
        'scores_sha256': sha(out), 'winner_scorecard_sha256': sha(winner_out),
        'target_slots_scored': len(scored), 'winner_rows': len(winners_scored),
    }
    (STUDY / 'outputs/assessment-freeze.json').write_text(
        json.dumps(assessment, indent=2, sort_keys=True) + '\n')
    print(json.dumps(assessment, sort_keys=True))


if __name__ == '__main__':
    main()
