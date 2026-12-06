#!/usr/bin/env python3
"""Freeze one training-selected equation per task/framework before held-out access."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / 'research/pmlb_external_discovery_20261206'
TASKS = ('feynman_I_12_1', 'feynman_I_13_12', 'feynman_I_12_11')
FRAMEWORKS = ('Genetik', 'PySR', 'PyOperon')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def row_count(path):
    with Path(path).open(newline='', encoding='utf-8') as f:
        return sum(1 for _ in csv.reader(f)) - 1


def main():
    records_path = STUDY / 'outputs/run-records.jsonl'
    verification_path = STUDY / 'outputs/training-verification.jsonl'
    records = [json.loads(line) for line in records_path.read_text().splitlines() if line]
    verifications = [json.loads(line) for line in verification_path.read_text().splitlines() if line]
    if len(records) != 27 or len(verifications) != 27:
        raise SystemExit('training selection requires the full scheduled 27 records')
    by_id = {row['run_id']: row for row in verifications}
    winners = []
    for task in TASKS:
        for framework in FRAMEWORKS:
            candidates = []
            expected_ids = {f'{task}-{framework}-seed-{seed}' for seed in (202612061, 202612062, 202612063)}
            group = [r for r in records if r['task'] == task and r['framework'] == framework]
            if {r['run_id'] for r in group} != expected_ids or len(group) != 3:
                raise SystemExit(f'incomplete scheduled seed group: {task}/{framework}')
            for record in group:
                ver = by_id[record['run_id']]
                if ver['export_valid']:
                    candidates.append((ver['training_mse_independent'], ver['nodes'],
                                       ver['equation'], record['seed'], record, ver))
            if candidates:
                mse, nodes, expression, seed, record, ver = min(candidates,
                    key=lambda r: (r[0], r[1], r[2], r[3]))
                winners.append({
                    'task': task, 'framework': framework, 'winner_seed': seed,
                    'equation': expression, 'nodes': nodes,
                    'training_mse_independent': mse,
                    'training_normalized_rmse_independent': mse ** 0.5,
                    'valid_export': True,
                    'native_prediction_status': ver['native_prediction_status'],
                    'run_status': record['status'],
                    'cpu_seconds': record['cpu_seconds'],
                    'wall_seconds': record['wall_seconds'],
                    'seed_slots': [
                        {'seed': r['seed'], 'status': r['status'],
                         'equation_captured': r['equation_captured'],
                         'export_valid': by_id[r['run_id']]['export_valid'],
                         'training_mse_independent': by_id[r['run_id']].get('training_mse_independent')}
                        for r in sorted(group, key=lambda x: x['seed'])
                    ],
                    'selection_rule': 'minimum independently recomputed training MSE; then fewer nodes; then lexical equation; then lower seed',
                })
            else:
                winners.append({'task': task, 'framework': framework,
                                'winner_seed': None, 'equation': None,
                                'valid_export': False, 'training_mse_independent': None,
                                'selection_rule': 'no valid exported equation among the three scheduled seeds',
                                'seed_slots': [
                                    {'seed': r['seed'], 'status': r['status'],
                                     'equation_captured': r['equation_captured'],
                                     'export_valid': by_id[r['run_id']]['export_valid']}
                                    for r in sorted(group, key=lambda x: x['seed'])
                                ]})
    winner_path = STUDY / 'outputs/selected-winners.jsonl'
    winner_path.write_text(''.join(json.dumps(row, sort_keys=True, allow_nan=False) + '\n'
                                   for row in winners))
    freeze = {
        'stage': 'training-only model selections frozen before independent held-out scoring',
        'target_slots': 27, 'task_framework_selections': len(winners),
        'run_records_sha256': sha(records_path),
        'training_verification_sha256': sha(verification_path),
        'selected_winners_sha256': sha(winner_path),
        'training_csv_sha256': {
            f'inputs/splits/{task}-training.csv': sha(
                STUDY / f'inputs/splits/{task}-training.csv') for task in TASKS},
        'training_row_counts': {
            f'inputs/splits/{task}-training.csv': row_count(
                STUDY / f'inputs/splits/{task}-training.csv') for task in TASKS},
        'heldout_files_read': False,
    }
    freeze_path = STUDY / 'outputs/selection-freeze.json'
    freeze_path.write_text(json.dumps(freeze, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'status': 'selections_frozen', 'target_slots': 27,
                      'selected_winners': len(winners), 'heldout_files_read': False,
                      'selection_sha256': sha(freeze_path)}, sort_keys=True))


if __name__ == '__main__':
    main()
