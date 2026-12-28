"""Descriptive cross-host comparison of two complete 116000000-series archives."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

from audit_results import audit
from native import tree
from runner import ORDER, PANEL, require


def read(path):
    audit(path)
    blob = json.loads(gzip.decompress(path.read_bytes()))
    ds = map(json.loads, blob['training'].splitlines())
    rows = map(json.loads, blob['per_id'].splitlines())
    records = {}
    for case, d, r, receipt in zip(PANEL, ds, rows, map(json.loads, blob['receipts']), strict=True):
        fields = dict(training_sha256=receipt['training_sha256'], target=r['target'],
                      fit_status=d['status'], fit_work=d['work'], fit_tree=tree(d['expression']))
        for arm in (*ORDER, 'N'):
            decision, result = d['arms'][arm], r['arms'][arm]
            trials = decision['candidates']
            values = dict(source=decision['source'], text=result['expression'],
                          tree=tree(result['expression']), identity=result['identity']['status'],
                          work=decision.get('work'), assessment=result['assessment'],
                          order=[(c['source'], c['radius']) for c in trials],
                          proposals=[tree(c['expression']) for c in trials],
                          verdicts=[c['status'] for c in trials],
                          scores=[(c['l2'], c['relative'], c['mse']) for c in trials])
            fields.update({arm+'.'+key: value for key, value in values.items()})
        records[case] = fields
    return records, json.loads(blob['summary'])


def compare(first, second):
    a, left = read(first)
    b, right = read(second)
    require(a.keys() == b.keys(), 'different schedules')
    changed = {}
    counts = Counter()
    for case, values in a.items():
        fields = sorted(k for k in values if values[k] != b[case][k])
        counts.update(fields)
        if fields:
            changed[case] = fields
    return dict(observed=len(a), change_counts=dict(counts), differences=changed,
                decisions=[s['decision'] for s in (left, right)],
                native_overhead=[s['cpu_seconds']['total']['N_overhead'] for s in (left, right)])


if __name__ == '__main__':
    print(json.dumps(compare(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
