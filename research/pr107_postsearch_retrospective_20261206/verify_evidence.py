#!/usr/bin/env python3
"""Read-only verifier for the PR #107 retrospective evidence package."""
import csv
import hashlib
import json
import re
import subprocess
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


def git_blob_sha(commit, relative):
    content = subprocess.run(
        ['git', 'show', f'{commit}:{relative}'], cwd=ROOT, check=True,
        stdout=subprocess.PIPE).stdout
    return hashlib.sha256(content).hexdigest()


# The v3 header matches pinned #104 bytes. PR #105 changed it and PR #107
# preserved those bytes; verify the historical revisions rather than allowing drift.
v1 = check_manifest(ARCHIVE / 'results/evidence-manifest.json', ARCHIVE)
v3_records = json.loads((ARCHIVE / 'results/v3/evidence-manifest.json').read_text())['files']
v3_header = 'genetik/SymbolicRegression.hpp'
for relative, expected in v3_records.items():
    file = ROOT / relative
    if not file.is_file():
        raise ValueError(f'missing v3 manifest file: {relative}')
    if relative == v3_header:
        if git_blob_sha('b3c828ff63e77f578d274ed57b72b3dcf236119b', relative) != expected:
            raise ValueError('v3 header does not match the pinned PR #104 merge bytes')
        pr105 = git_blob_sha('c1332905371cf28a375cd45fb65a851fba34e580', relative)
        pr107 = git_blob_sha('1ae82a48ce5a20b02edeb68fabd5a9c4a540caa0', relative)
        if sha(file) != pr105 or pr107 != pr105:
            raise ValueError('PR #105/#107 header attribution verification failed')
    elif sha(file) != expected:
        raise ValueError(f'unexpected v3 manifest mismatch: {relative}')
v3 = len(v3_records)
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
pool_rows = [line.split('\t', 3) for line in (OUT / 'frozen-pools.tsv').read_text().splitlines()]
if len(pool_rows) != 160 or any(len(row) != 4 for row in pool_rows):
    raise ValueError('frozen pool table is incomplete or malformed')
number = re.compile(r'(?<![A-Za-z0-9_.])[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?')
if any(float(token) == 8.0 for row in pool_rows for token in number.findall(row[3])):
    raise ValueError('saved pools contain the discrete +8 literal')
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
                  'saved_pool_rows_without_positive_eight': len(pool_rows),
                  'selection_sha256': selection_freeze['sha256'],
                  'evidence_files': len(manifest)}, sort_keys=True))
