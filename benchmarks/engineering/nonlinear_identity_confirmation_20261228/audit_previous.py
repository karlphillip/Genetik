"""Read-only recount of the published partial archive. No native calls or refits."""
from collections import Counter
import json
from pathlib import Path
import sys

from analyze import identity, paired, stats
from proposals import proposals
from runner import digest, POLICIES, require, select

HASHES = {
    'per_id': '95d7d4bb264dedf1e4de67174dc28935700fcaf6f16515c8ac7a1a6372775746',
    'raw-harness-v1': '0eedcc4cae5b35b1bc94e5cfd6cc149892051b6a0111bbb281eedfbdf77e6fe9',
    'training_decisions': '247dcf9fa04e0af5fa960ed75fbcd311b547052d03ca6efeb6dc17d35b3dd7e5',
}


def recount(path):
    def load(stem, start=0):
        data = (path/(stem+'.jsonl')).read_bytes()
        require(digest(data) == HASHES[stem], 'wrong archive '+stem)
        records = [json.loads(row) for row in data.splitlines()]
        require([r['id'] for r in records] == list(range(start, 240)), 'old schedule')
        return records

    rows, decisions = load('per_id'), load('training_decisions')
    missing = [d['id'] for d in decisions if d['status'] == 'pipeline_failure_after_fit']
    require(missing == [0, 1], 'old missing IDs')
    old = load('raw-harness-v1', 2)
    for raw, d, row in zip(old, decisions[2:], rows[2:], strict=True):
        count, expr = raw['expression'].split('\t')
        require(d['expression'] == (expr or None) and
                d['work'] == dict(raw['work'], max_features=int(count)) and
                d['solver_cpu'] == raw['solver_cpu'], 'old fit')
        if not expr:
            require(d['status'] == 'residual' and all(not a['candidate_present']
                    for a in row['arms'].values()), 'old refusal')
            continue
        require(d['arms']['A']['selected'] == expr, 'old original')
        for arm, policy in POLICIES.items():
            candidates = d['arms'][arm]['candidates']
            require([(c['radius'], c['expression']) for c in candidates]
                    == list(proposals(expr, policy)), 'old proposals')
            require(select(expr, d['shared_original_score'], candidates)
                    == d['arms'][arm]['selected'], 'old selection')
        for arm, slot in row['arms'].items():
            text = d['arms'][arm]['selected']
            status = identity(row['target'], text, row['family'], str(row['id']))['status']
            require(slot['expression'] == text and slot['identity']['status'] == status,
                    'old disposition')
    complete = rows[2:]
    primary = [r for r in complete if r['id']%40 < 16]
    return dict(missing=missing, fit_status=dict(Counter(d['status'] for d in decisions)),
                observed_R_vs={a: paired(primary, a) for a in 'AZ'},
                observed={a: stats(complete, a) for a in 'AZRD'})


if __name__ == '__main__':
    print(json.dumps(recount(Path(sys.argv[1])), indent=2, sort_keys=True))
