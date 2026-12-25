"""Validate and derive compact per-family evidence from the frozen Jetson panel."""
import collections
import csv
import json
import math
from statistics import median
from pathlib import Path
import subprocess
import sys

import fresh
import replay
import summarize


def row_hit(row, threshold):
    return (row['status'] == 'success' and row['stage'] != 'none' and
            row['axis'] == row['corners'] == '1' and
            all(math.isfinite(float(row[k])) and 0 <= float(row[k]) <= threshold
                for k in ('train', 'interpolation', 'wide')))


def exact_p(wins, losses):
    from math import comb
    n = wins + losses
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / (2 ** n))


def main(panel, bin_dir, destination):
    calls = replay.table(panel / 'calls.tsv')
    scores = replay.table(panel / 'scores.tsv')
    expected = [(str(seed), arm) for seed, _, _, _, order in fresh.schedule() for arm in order]
    replay.check(len(calls) == 540 and [(r['seed'], r['arm']) for r in calls] == expected,
                 'calls do not exactly match frozen schedule')
    replay.check(len(scores) == 540, 'scorecard row count')
    fam_by_id = {str(seed): fam for seed, fam, *_ in fresh.schedule()}
    output = {'families': {}, 'engine_return': {}, 'paired': {}, 'fitting': {}}

    # Public search's own returned candidate is independently rescored only after all choices.
    engine_rows = []
    for seed, fam, _, _, order in fresh.schedule():
        for arm in order:
            if arm == 'X':
                continue
            lines = (panel / str(seed) / f'{arm}.tsv').read_text().splitlines()
            search = next(x.split('\t') for x in lines if x.startswith('SEARCH\t'))
            expression = search[7]
            if expression == '.':
                hit1 = hit2 = False
            else:
                scored = subprocess.check_output([bin_dir / 'fixtures', 'score', str(seed)],
                    input=(expression + '\n').encode(), timeout=3).decode().strip().split('\t')
                hit1 = scored[0:2] == ['1', '1'] and all(math.isfinite(float(x)) and 0 <= float(x) <= 1e-24 for x in scored[2:5])
                hit2 = scored[0:2] == ['1', '1'] and all(math.isfinite(float(x)) and 0 <= float(x) <= 1e-12 for x in scored[2:5])
            engine_rows.append(dict(seed=seed, family=fam, arm=arm,
                generations=int(search[2]), candidate_evaluations=int(search[3]),
                loss_attempts=int(search[4]), strict=hit1, loose=hit2, expression=expression))
    with (destination / 'engine_returns.tsv').open('x') as f:
        print('seed\tfamily\tarm\tgenerations\tcandidate_evaluations\tloss_attempts\tstrict\tloose\texpression', file=f)
        for r in engine_rows:
            print(r['seed'], r['family'], r['arm'], r['generations'], r['candidate_evaluations'],
                  r['loss_attempts'], int(r['strict']), int(r['loose']), r['expression'], sep='\t', file=f)
    for fam in fresh.FAMILIES:
        rs = [r for r in scores if fam_by_id[r['seed']] == fam]
        table = {}
        for arm in fresh.ARMS:
            ar = [r for r in rs if r['arm'] == arm]
            valid = [r for r in ar if r['status'] == 'success' and r['stage'] != 'none' and
                     r['axis'] == r['corners'] == '1' and
                     all(math.isfinite(float(r[k])) and float(r[k]) >= 0 for k in ('train', 'interpolation', 'wide'))]
            table[arm] = dict(strict=sum(row_hit(r, 1e-24) for r in ar),
                loose=sum(row_hit(r, 1e-12) for r in ar), invalid=len(ar) - len(valid),
                source=collections.Counter(r['stage'] for r in ar),
                strict_by_source={s: sum(row_hit(r, 1e-24) for r in ar if r['stage'] == s)
                                  for s in sorted({r['stage'] for r in ar})},
                cpu=sum(float(r['cpu']) for r in ar),
                median_train=median(float(r['train']) for r in valid) if valid else None,
                median_interpolation=median(float(r['interpolation']) for r in valid) if valid else None,
                median_wide=median(float(r['wide']) for r in valid) if valid else None)
        output['families'][fam] = table
        for pair in [('H','P'),('H','J')]:
            for threshold, tag in [(1e-24, 'strict'), (1e-12, 'loose')]:
                left = {r['seed']: r for r in rs if r['arm'] == pair[0]}
                right = {r['seed']: r for r in rs if r['arm'] == pair[1]}
                delta = [int(row_hit(left[i], threshold)) - int(row_hit(right[i], threshold)) for i in left]
                output['paired'][f'{fam}/{pair[0]}{pair[1]}/{tag}'] = dict(
                    wins=delta.count(1), losses=delta.count(-1), ties=delta.count(0),
                    p=exact_p(delta.count(1), delta.count(-1)))

    # Fit work and direct search work are kept separate.
    for fam in fresh.FAMILIES:
        output['fitting'][fam] = {}
        for arm in fresh.ARMS:
            starts = attempts = 0
            stages = collections.Counter()
            for seed, f, *_ in fresh.schedule():
                if f != fam:
                    continue
                for line in (panel / str(seed) / f'{arm}.tsv').read_text().splitlines():
                    q = line.split('\t')
                    if q[0] == 'FIT':
                        starts += 1
                        attempts += int(q[6])
                        stages[q[1]] += 1
            output['fitting'][fam][arm] = dict(starts=starts, loss_attempts=attempts,
                                               starts_by_stage=dict(stages))
    work_names = ('primary', 'reserve', 'projections', 'uniquePairs', 'qrSolves', 'qrWork',
                  'featureRows', 'publicRows', 'invalidStarts')
    screen_work = {}
    for fam in fresh.FAMILIES:
        screen_work[fam] = {}
        for arm in fresh.ARMS:
            totals = {tag: collections.Counter() for tag in ('WORK', 'STATIC_WORK')}
            for seed, f, *_ in fresh.schedule():
                if f != fam:
                    continue
                for line in (panel / str(seed) / f'{arm}.tsv').read_text().splitlines():
                    q = line.split('\t')
                    if q[0] in totals:
                        for ix, name in enumerate(work_names, 1):
                            totals[q[0]][name] += int(q[ix])
                        totals[q[0]]['calls'] += 1
            screen_work[fam][arm] = {tag: dict(counter) for tag, counter in totals.items()}
    (destination / 'screen-work.json').write_text(
        json.dumps(screen_work, indent=2, sort_keys=True, allow_nan=False) + '\n')
    output['engine_return'] = {fam: {arm: dict(strict=sum(r['strict'] for r in engine_rows if r['family']==fam and r['arm']==arm),
        loose=sum(r['loose'] for r in engine_rows if r['family']==fam and r['arm']==arm),
        generations=sum(r['generations'] for r in engine_rows if r['family']==fam and r['arm']==arm),
        candidate_evaluations=sum(r['candidate_evaluations'] for r in engine_rows if r['family']==fam and r['arm']==arm),
        loss_attempts=sum(r['loss_attempts'] for r in engine_rows if r['family']==fam and r['arm']==arm)) for arm in 'DPHJ'} for fam in fresh.FAMILIES}
    (destination / 'mechanism.json').write_text(json.dumps(output, indent=2, sort_keys=True, allow_nan=False) + '\n')

    # Expression complexity for every returned final candidate.
    specs = []
    for r in scores:
        if r['status'] == 'success' and r['stage'] != 'none':
            dims = 2 if fam_by_id[r['seed']] == 'log_radical' else 3
            specs.append((r, f"{dims}\t{r['expression']}\n"))
    metric_raw = subprocess.check_output([bin_dir / 'inspect'], input=''.join(s for _,s in specs).encode())
    metrics = [list(map(int, x.split('\t'))) for x in metric_raw.decode().splitlines()]
    replay.check(len(metrics) == len(specs), 'complexity row count')
    with (destination / 'complexity.tsv').open('x') as f:
        print('seed\tfamily\tarm\tnodes\tdepth\tstage', file=f)
        for (r, _), (nodes, depth) in zip(specs, metrics, strict=True):
            print(r['seed'], fam_by_id[r['seed']], r['arm'], nodes, depth, r['stage'], sep='\t', file=f)
    # The archived prospective summary has the preregistered exact sign tests/Holm values.
    summary = summarize.report(panel / 'scores.tsv')
    replay.check(summary['complete'], 'incomplete runner outcomes')
    output_path = destination / 'mechanism.json'
    current = json.loads(output_path.read_text())
    current['overall_summary'] = summary
    output_path.write_text(json.dumps(current, indent=2, sort_keys=True, allow_nan=False) + '\n')
    print('analysis complete; records=', len(scores), 'engine returns=', len(engine_rows),
          'witnesses=', len((panel / 'scores.jsonl').read_text().splitlines()))


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
