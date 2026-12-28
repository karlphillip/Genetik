"""Recount prior host ledgers and verify the exploratory pooling policy."""
import gzip
import json
from pathlib import Path
import sys
from collections import Counter

from canonical import form
from proposals import proposals
from runner import digest, require, select


def decide(d, row):
    original = d['expression']
    require(d['id'] == row['id'] and d['receipt'] == row['receipt'], 'binding')
    if not original:
        require(d['status'] == 'residual' and all(v['expression'] is None for v in row['arms'].values()),
                'unexpected absence')
        return '-', False, None
    best, winner, text = d['base']['l2'], 'A', original
    for arm, name in [('R', 'simple'), ('D', 'decimal')]:
        trials = d['arms'][arm]['candidates']
        require([(v['radius'], v['expression']) for v in trials] == list(proposals(original, name)),
                'proposals differ')
        require(select(original, d['base'], trials) == row['arms'][arm]['expression'], 'selection drift')
        for v in trials:
            if v['status'] == 'admitted' and v['l2'] < best:
                best, winner, text = v['l2'], arm, v['expression']
    require(text == row['arms'][winner]['expression'], 'pooled choice')
    return winner, form(text) == form(row['target']), text


def load(raw):
    dec = list(map(json.loads, raw['training'].splitlines()))
    rows = list(map(json.loads, raw['per_id'].splitlines()))
    require(digest(raw['training'].encode()) == json.loads(raw['freeze'])['training'], 'training hash')
    return {d['id']: decide(d, row) for d, row in zip(dec, rows, strict=True)}


def main(arm, host):
    for line in Path(__file__).with_name('arm64_input.sha256').read_text().splitlines():
        sha, path = line.split()
        require(digest((arm/path).read_bytes()) == sha, path)
    for panel in ('primary', 'control'):
        directory = arm/'results'/'arm64'/panel
        a = load({k: (directory/(k+suffix)).read_text() for k, suffix in
                  [('freeze','.json'), ('training','.jsonl'), ('per_id','.jsonl')]})
        b = load(json.loads(gzip.decompress((host/(panel+'.json.gz')).read_bytes())))
        ids = [96000000+i for i in range(240)] if panel == 'primary' else [
            98000000+i for i in range(240) if i%40 >= 32]
        require(list(a) == list(b) == ids, 'schedule')
        print(panel, 'ARM choices', dict(Counter(v[0] for v in a.values())),
              'identities', sum(v[1] for v in a.values()))
        print('differences in winner / proof / literal',
              [sum(a[i][k] != b[i][k] for i in ids) for k in range(3)])


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
