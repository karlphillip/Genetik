#!/usr/bin/env python3
"""Read-only verifier for the PR #107 retrospective evidence package."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'research/pr107_postsearch_retrospective_20261206'
ARCHIVE = ROOT / 'research/accuracy_constrained_selection_20261205'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_manifest(path, root, allowed_drift=()):
    records = json.loads(path.read_text())['files']
    changed = []
    for relative, expected in records.items():
        file = root / relative
        if not file.is_file():
            raise ValueError(f'missing manifest file: {relative}')
        if sha(file) != expected:
            changed.append(relative)
    if sorted(changed) != sorted(allowed_drift):
        raise ValueError(f'unexpected manifest mismatch: {changed}')
    return len(records)


# The PR #104 original and corrected assessor archives are untouched. The v3
# source hash drift is solely the expected PR #107 update to SymbolicRegression.hpp.
v1 = check_manifest(ARCHIVE / 'results/evidence-manifest.json', ARCHIVE)
v3 = check_manifest(ARCHIVE / 'results/v3/evidence-manifest.json', ROOT,
                    ('genetik/SymbolicRegression.hpp',))
v4 = check_manifest(ARCHIVE / 'results/v4/evidence-manifest.json', ROOT)
freeze = json.loads((OUT / 'PRETARGET_FREEZE.json').read_text())
for name, expected in freeze['inputs']['training_csv_hashes'].items():
    if sha(ARCHIVE / 'inputs' / name) != expected:
        raise ValueError(f'training input hash mismatch: {name}')
for name, expected in freeze['inputs']['heldout_csv_hashes'].items():
    if sha(ARCHIVE / 'inputs' / name) != expected:
        raise ValueError(f'heldout input hash mismatch: {name}')
for pool in freeze['inputs']['pools']:
    if sha(ROOT / pool['snapshot']) != pool['sha256']:
        raise ValueError(f"snapshot hash mismatch: {pool['run_id']}")

baseline = list(csv.DictReader((OUT / 'baseline-reconciliation.tsv').open(), delimiter='\t'))
if len(baseline) != 160 or any(row['match'] != 'match' for row in baseline):
    raise ValueError('baseline reconciliation is incomplete or failed')
selection_freeze = json.loads((OUT / 'selection-freeze.json').read_text())
selection_path = OUT / 'target-selections.tsv'
if sha(selection_path) != selection_freeze['sha256']:
    raise ValueError('frozen target selection hash mismatch')
selections = list(csv.DictReader(selection_path.open(), delimiter='\t'))
if len(selections) != 8 or any(r['incumbent_equation'] != r['selected_equation'] for r in selections):
    raise ValueError('selection rows changed or are incomplete')
scores = json.loads((OUT / 'heldout-scores.json').read_text())
if len(scores['rows']) != 8 or scores['counts'] != {
    'unchanged': 8, 'improved_error': 0, 'worsened_error': 0,
    'recovery_retained': 8, 'recovery_lost': 0, 'resource_stops': 0,
    'pair_limits': 1, 'failures': 0
}:
    raise ValueError('held-out results summary mismatch')

manifest = json.loads((OUT / 'evidence-manifest.json').read_text())['files']
for relative, expected in manifest.items():
    file = ROOT / relative
    if not file.is_file() or sha(file) != expected:
        raise ValueError(f'evidence file hash mismatch: {relative}')
print(json.dumps({'status': 'verified', 'archive_v1_files': v1,
                  'archive_v3_files': v3, 'archive_v4_files': v4,
                  'baseline_candidates': len(baseline), 'target_pools': len(selections),
                  'selection_sha256': selection_freeze['sha256'],
                  'evidence_files': len(manifest)}, sort_keys=True))
