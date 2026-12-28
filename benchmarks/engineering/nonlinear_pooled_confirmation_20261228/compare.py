"""Generate a descriptive comparison of two archives with the same scheduled IDs."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

from audit_results import audit
from runner import PANEL, require


def read(path):
    audit(path)
    blob = json.loads(gzip.decompress(path.read_bytes()))
    def data(rows):
        return map(json.loads, rows.splitlines())
    records = {}
    for case, d, r, receipt in zip(PANEL, data(blob['training']), data(blob['per_id']),
                                     map(json.loads, blob['receipts']), strict=True):
        u = r['arms']['U']
        score = u['assessment']
        records[case] = dict(input=receipt['training_sha256'], target=r['target'], decision=d['status'],
                             source=d['arms']['U']['source'], expression=u['expression'],
                             proof=u['identity']['status'], bit_counts=score and score['bitwise_equal_rows'],
                             errors=score and [score[k] for k in ('train_mse', 'interpolation_mse', 'outside_mse')])
    return records, json.loads(blob['summary'])


def compare(first, second):
    a, left = read(first)
    b, right = read(second)
    require(a.keys() == b.keys(), 'different schedules')
    changed = {}
    counts = Counter()
    for case, values in a.items():
        fields = [k for k in values if values[k] != b[case][k]]
        counts.update(fields)
        if fields:
            changed[case] = fields
    return dict(observed=len(a), change_counts=dict(counts), differences=changed,
                decisions=[s['decision'] for s in (left, right)],
                overhead=[s['cpu_seconds']['total']['U_overhead'] for s in (left, right)])


if __name__ == '__main__':
    print(json.dumps(compare(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
