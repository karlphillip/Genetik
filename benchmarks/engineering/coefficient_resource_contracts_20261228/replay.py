"""Re-score saved incumbents with the live reference and the revised C++ header.

Uses only the pinned fixture's train, score and assess commands. It never calls
solve and uses a separate output directory. Both archives must be unmodified.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import platform
import sys
import struct
import math
import time

DIGESTS = {
    'first': '941e9cf1a87e20fe362d20b9d1db72887cc4414582130673a9cc23ff0c84fbcc',
    'x86_64': '168e419f8c4aba21b661eb7f105571ec1d0ee3e49468394e1c62518103d9ac4c',
    'aarch64': 'b31116ca10c70d93e728ef49c1e93b15c011f9917a180b5c75e45c862c9db406',
}


def score_drift(original, revised):
    """Report maximum ULP distance per score, separately from selection drift."""
    def bits(x):
        if not math.isfinite(x) or x < 0:
            raise ValueError('invalid score in admitted record')
        return int.from_bytes(struct.pack('>d', x), 'big')

    maxima = Counter()
    if not original['selected']:
        return maxima
    accepted = [trial for trial in original['candidates'] if trial['status'] == 'admitted']
    best = min([original['base'], *accepted], key=lambda v: v['l2'])
    for a, b in zip([best, *original['candidates']], [revised, *revised['candidates']], strict=True):
        for k in ('mse', 'l2', 'relative'):
            if k in b:
                maxima[k] = max(maxima[k], abs(bits(a[k]) - bits(b[k])))
    return maxima


def run(args, label, file):
    import native
    from runner import check_budget, encode, digest, invoke, output, parse_fit, parse_score, require, run_arm
    from analyze import assess, identity

    raw = file.read_bytes()
    require(digest(raw) == DIGESTS[label], 'archive hash mismatch')
    archive = json.loads(gzip.decompress(raw))
    training = archive['training']
    require(digest(training.encode()) == json.loads(archive['freeze'])['training'], 'training hash')
    records = list(map(json.loads, training.splitlines()))
    scored = list(map(json.loads, archive['per_id'].splitlines()))
    first = 106000000 if label == 'first' else 116000000
    mismatches, drift = {}, {}
    maxima = Counter()
    decisions = hashlib.sha256()
    counts = Counter()
    seen = set()
    binary = args.bin / 'fixtures'
    for i, d, old, text in zip(range(first, first+240), records, scored, archive['receipts'], strict=True):
        check_budget()
        rec = json.loads(text)
        require(i == d['id'] == rec['id'] == old['id'] and
                digest(text.encode()) == d['receipt'] == old['receipt'], 'receipt binding')
        status, work, expr = parse_fit(rec)
        require((status, work, expr) == (d['status'], d['work'], d['expression']), 'incumbent')
        rows = output(invoke(binary, 'train', i))
        h = digest(rows)
        require(h == rec['training_sha256'] and h not in seen, 'invalid training data')
        seen.add(h)

        def score(expression):
            return parse_score(output(invoke(binary, 'score', '-', rows, expression)))

        # Decisions use the original training rows and expression alone.
        n = native.execute(binary, rows, expr)[0]
        u = run_arm(expr, 'U', score)
        errors = native.differences(u, n)
        diffs = native.differences(d['arms']['U'], n)
        if not set(diffs).difference({'relative', 'l2', 'mse', 'selected_score'}):
            maxima |= score_drift(d['arms']['U'], n)
        counts['ids'] += 1
        counts['returned' if expr else 'refused'] += 1
        counts['trials'] += len(n['candidates'])
        decisions.update(encode(dict(id=i, revised=n)))
        if expr:
            prediction = assess(binary, i, n['selected'])
            ident = identity(old['target'], n['selected'], old['family'], str(i))['status']
            if prediction != assess(binary, i, u['selected']):
                errors.append('assessment')
            if prediction != old['arms']['U']['assessment']:
                diffs.append('assessment')
            if ident != old['arms']['U']['identity']['status']:
                diffs.append('identity')
            counts[ident] += 1
            if 'N' in d['arms']:
                prev = d['arms']['N']
                if prev['selected'] != n['selected']:
                    diffs.append('native_text')
                if any(prev['work'][k] != n['work'][k] for k in ('rows', 'probes', 'loss_rows')):
                    diffs.append('evaluation_accounting')
        if errors:
            mismatches[i] = errors
        if diffs:
            drift[i] = diffs
    return dict(counts=dict(counts), source_sha256=DIGESTS[label],
                max_score_ulp={key: maxima[key] for key in ('mse', 'l2', 'relative')},
                revised_sha256=decisions.hexdigest(), same_host_mismatches=mismatches,
                archive_differences=drift)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('prior', 'bin', 'first', 'arm64', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    sys.path.insert(0, str(args.prior.resolve()))
    from runner import cpu
    start, elapsed = cpu(), time.monotonic()
    host = platform.machine()
    if host not in ('x86_64', 'aarch64'):
        raise ValueError('the archives cover x86_64 and aarch64')
    same_host_ok = True
    for label, file in [('first', args.first), ('x86_64', args.prior/'evidence/records.json.gz'),
                        ('aarch64', args.arm64)]:
        result = run(args, label, file)
        (args.output/(label+'.json')).write_text(json.dumps(result, indent=2, sort_keys=True,
                                                          allow_nan=False)+'\n')
        native_archive = label == host or (label == 'first' and host == 'x86_64')
        drift = result['archive_differences']
        # Keep the two questions separate. Same-host comparisons are exact.
        # Cross-host score changes are descriptive and retain the maximum ULP
        # distance. Escalate anything else for explicit investigation.
        other = {'relative', 'l2', 'selected_score'}
        ok = not result['same_host_mismatches'] and (not drift or
              (not native_archive and all(set(x) <= other for x in drift.values())
               and result['max_score_ulp']['mse'] == 0))
        same_host_ok &= ok
        print(label, result['counts'], 'same-host mismatches', len(result['same_host_mismatches']),
              'archive differences', len(drift), 'maximum ULP', result['max_score_ulp'], flush=True)
    print(host, 'CPU', cpu()-start, 'elapsed', time.monotonic()-elapsed)
    return 0 if same_host_ok else 1


if __name__ == '__main__':
    sys.exit(main())
