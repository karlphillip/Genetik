#!/usr/bin/env python3
"""Create anonymous, shared deterministic PMLB train/held-out splits."""
import csv
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / 'research/pmlb_external_discovery_20261206'
PMLB_COMMIT = '7c1f4bdc00136dc2e55c87fa6b8ba6e8af6d1a68'
SPLIT_SEED = 2026120606
DATASETS = ('feynman_I_12_1', 'feynman_I_13_12', 'feynman_I_12_11')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    records = {'pmlb_repository': 'https://github.com/EpistasisLab/pmlb',
               'pmlb_commit': PMLB_COMMIT, 'split_seed': SPLIT_SEED,
               'selection': 'Rank source row indices by SHA-256 of dataset name, split seed, and index; first 512 train, next 2048 held-out; preserve source order within each split.',
               'tasks': []}
    for task in DATASETS:
        source = STUDY / 'inputs/source' / f'{task}.tsv.gz'
        with gzip.open(source, 'rt', newline='', encoding='utf-8') as stream:
            rows = list(csv.reader(stream, delimiter='\t'))
        original_header, data = rows[0], rows[1:]
        if len(data) < 2560 or original_header[-1] != 'target':
            raise SystemExit(f'unexpected or undersized upstream dataset: {task}')
        ranked = sorted(range(len(data)), key=lambda i: hashlib.sha256(
            f'{task}\0{SPLIT_SEED}\0{i}'.encode()).digest())
        train_indices = sorted(ranked[:512])
        heldout_indices = sorted(ranked[512:2560])
        anonymous_header = [f'x{i}' for i in range(len(original_header) - 1)] + ['y']
        hashes = {}
        for split, indices in (('training', train_indices), ('heldout', heldout_indices)):
            out = STUDY / f'inputs/splits/{task}-{split}.csv'
            with out.open('w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f, lineterminator='\n')
                writer.writerow(anonymous_header)
                for i in indices:
                    writer.writerow(data[i])
            hashes[str(out.relative_to(STUDY))] = sha(out)
        records['tasks'].append({
            'dataset': task, 'upstream_file': f'datasets/{task}/{task}.tsv.gz',
            'upstream_sha256': sha(source), 'source_rows': len(data),
            'input_count': len(original_header) - 1,
            'training_rows': len(train_indices), 'heldout_rows': len(heldout_indices),
            'split_indices_sha256': hashlib.sha256(
                (','.join(map(str, train_indices)) + '|' + ','.join(map(str, heldout_indices))).encode()
            ).hexdigest(),
            'split_csv_sha256': hashes,
        })
    path = STUDY / 'inputs/split-manifest.json'
    path.write_text(json.dumps(records, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'status': 'prepared', 'tasks': len(records['tasks']),
                      'rows_per_task': [2560] * len(records['tasks']),
                      'manifest_sha256': sha(path)}, sort_keys=True))


if __name__ == '__main__':
    main()
