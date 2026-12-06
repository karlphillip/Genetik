#!/usr/bin/env python3
"""Read-only validation of the frozen PMLB discovery evidence bundle."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / 'research/pmlb_external_discovery_20261206'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rows(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s]


def main():
    freeze = json.loads((STUDY / 'PRETARGET_FREEZE.json').read_text())
    protocol = STUDY / 'protocol.json'
    if sha(protocol) != freeze['protocol_sha256']:
        raise SystemExit('protocol hash differs from pre-target freeze')
    for rel, expected in freeze['source_sha256'].items():
        if sha(STUDY / rel) != expected:
            raise SystemExit(f'frozen source hash mismatch: {rel}')
    manifest = json.loads((STUDY / 'inputs/split-manifest.json').read_text())
    for task in manifest['tasks']:
        source = STUDY / 'inputs/source' / f"{task['dataset']}.tsv.gz"
        if sha(source) != task['upstream_sha256']:
            raise SystemExit(f"dataset payload hash mismatch: {task['dataset']}")
        for rel, expected in task['split_csv_sha256'].items():
            path = STUDY / rel
            if sha(path) != expected:
                raise SystemExit(f'split hash mismatch: {rel}')
            with path.open(newline='', encoding='utf-8') as f:
                count = sum(1 for _ in csv.reader(f)) - 1
            required = task['training_rows'] if rel.endswith('-training.csv') else task['heldout_rows']
            if count != required:
                raise SystemExit(f'split row count mismatch: {rel}: {count}')
    records_path = STUDY / 'outputs/run-records.jsonl'
    verifies_path = STUDY / 'outputs/training-verification.jsonl'
    winners_path = STUDY / 'outputs/selected-winners.jsonl'
    selection_path = STUDY / 'outputs/selection-freeze.json'
    score_path = STUDY / 'outputs/heldout-scores.jsonl'
    winner_score_path = STUDY / 'outputs/winner-scorecard.jsonl'
    assessment_path = STUDY / 'outputs/assessment-freeze.json'
    records, verifies, winners = rows(records_path), rows(verifies_path), rows(winners_path)
    if len(records) != 27 or len({r['run_id'] for r in records}) != 27:
        raise SystemExit('expected exactly 27 unique target records')
    expected_ids = {
        f'{task}-{framework}-seed-{seed}'
        for task in ('feynman_I_12_1', 'feynman_I_13_12', 'feynman_I_12_11')
        for framework in ('Genetik', 'PySR', 'PyOperon')
        for seed in (202612061, 202612062, 202612063)
    }
    if {r['run_id'] for r in records} != expected_ids:
        raise SystemExit('scheduled target matrix is incomplete or contains an unexpected slot')
    if any(r['heldout_opened'] is not False for r in records):
        raise SystemExit('target runner indicates held-out access')
    status_counts = Counter((r['framework'], r['status']) for r in records)
    if status_counts != Counter({('Genetik', 'completed'): 9,
                                 ('PyOperon', 'completed'): 9,
                                 ('PySR', 'timeout'): 9}):
        raise SystemExit(f'unexpected target status matrix: {status_counts}')
    if len(verifies) != 27 or len(winners) != 9 or not all(v['export_valid'] for v in verifies):
        raise SystemExit('training verification or selection counts are incomplete')
    selection = json.loads(selection_path.read_text())
    if selection['heldout_files_read'] is not False:
        raise SystemExit('selection freeze does not attest training-only selection')
    for path, key in ((records_path, 'run_records_sha256'),
                      (verifies_path, 'training_verification_sha256'),
                      (winners_path, 'selected_winners_sha256')):
        if sha(path) != selection[key]:
            raise SystemExit(f'selection freeze hash mismatch: {path.name}')
    scores, winner_scores = rows(score_path), rows(winner_score_path)
    if len(scores) != 27 or len(winner_scores) != 9:
        raise SystemExit('held-out score rows are incomplete')
    assessment = json.loads(assessment_path.read_text())
    if assessment['selection_freeze_sha256'] != sha(selection_path):
        raise SystemExit('held-out assessment is not bound to the committed selection freeze')
    if assessment['scores_sha256'] != sha(score_path) or assessment['winner_scorecard_sha256'] != sha(winner_score_path):
        raise SystemExit('held-out score hashes do not match assessment freeze')
    for rel, expected in assessment['heldout_csv_sha256'].items():
        if sha(STUDY / rel) != expected:
            raise SystemExit(f'held-out split hash mismatch: {rel}')
    report = STUDY / 'REPORT.md'
    if 'per-slot elapsed-time deviation' not in report.read_text():
        raise SystemExit('report does not disclose the timeout cleanup deviation')
    checksum_path = STUDY / 'checksums.sha256'
    if checksum_path.exists():
        for line in checksum_path.read_text().splitlines():
            expected, rel = line.split('  ', 1)
            if rel == 'checksums.sha256' or sha(STUDY / rel) != expected:
                raise SystemExit(f'evidence checksum mismatch: {rel}')
    print(json.dumps({
        'status': 'verified', 'target_slots': len(records),
        'status_counts': {f'{a}|{b}': n for (a, b), n in sorted(status_counts.items())},
        'valid_exports': sum(v['export_valid'] for v in verifies),
        'selected_winners': len(winners), 'heldout_scores': len(scores),
        'heldout_rows_per_task': assessment['heldout_rows_per_task'],
        'report_sha256': sha(report),
    }, sort_keys=True))


if __name__ == '__main__':
    main()
