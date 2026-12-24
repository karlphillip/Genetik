"""Recount archived prefixes and compare training-only refits on the original trials."""
import csv
import hashlib
import json
import math
import resource
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
src, binary, out = map(Path, sys.argv[1:])
# Each child (including each rotation) inherits this process CPU limit.
resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
for line in (HERE / 'inputs.sha256').read_text().splitlines():
    sha, filename = line.split()
    if hashlib.sha256((src / filename).read_bytes()).hexdigest() != sha:
        raise ValueError(f'wrong input {filename}')
sys.path.insert(0, str(src.resolve()))
from witness import check

out.mkdir(exist_ok=False)


def need(ok, what):
    if not ok:
        raise ValueError(what)


def read(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def write(name, data):
    with (out / name).open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=data[0].keys(), delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(data)


def joint(row, threshold):
    return all(0 <= float(row[k]) <= threshold for k in ('training_mse', 'interpolation_mse'))


def counts(data):
    return [sum(joint(row, t) for row in data) for t in (1e-8, 1e-12)]


def score_many(records):
    request = ''.join(r["seed"] + '\t' + r['expression'] + '\n' for r in records)
    lines = subprocess.check_output([binary, '--score'], input=request, text=True).splitlines()
    need(len(lines) == len(records), 'incomplete scoring')
    for r, line in zip(records, lines):
        seed, *scores = line.split('\t')
        need(seed == r['seed'] and len(scores) == 3, 'score association')
        for metric, score in zip(('training_mse', 'interpolation_mse', 'extrapolation_mse'), scores):
            need(math.isfinite(float(score)) and float(score) >= 0, 'score')
            if metric in r:
                need(math.isclose(float(score), float(r[metric]), rel_tol=1e-6, abs_tol=1e-28),
                     'score mismatch ' + metric)
            else:
                r[metric] = score


results = src / 'results'
batches = read(results / 'batch-results.tsv')
steps = read(results / 'd-steps.tsv')
archived = read(results / 'final-results.tsv')
targets = {r['seed']: r for r in read(results / 'reference-targets.tsv')}
need((len(batches), len(steps), len(archived), len(targets)) == (400, 9449, 20, 4), 'size')
score_many(archived)
by_id = {(r['seed'], r['generation'], r['arm']): r for r in batches}
need(len(by_id) == 400, 'duplicate batch')
traces = {}
for r in steps:
    t = traces.setdefault((r['seed'], r['generation']), [])
    need(int(r['trial']) == len(t) + 1 and (not t or float(r['cpu_s']) >= float(t[-1]['cpu_s'])), 'prefix')
    t.append(r)
for key, t in traces.items():
    c = by_id[key + ('C',)]
    prefix = [r for r in t if float(r['cpu_s']) <= float(c['cpu_s'])]
    for arm, segment in [('D', t), ('D_cpu', prefix)]:
        row = by_id[key + (arm,)]
        need(len(segment) == int(row['attempts']) and segment[-1]['best_expression'] == row['expression']
             and segment[-1]['best_mse'] == row['training_mse'], 'archive trace')
need(len(traces) == 80, 'trace count')
# Post hoc scheduling only. Pick one candidate before examining its projected trace.
pooled = []
for seed in sorted(targets):
    group = [r for r in batches if r['seed'] == seed]
    best = min((r for r in group if r['arm'] == 'A'),
               key=lambda r: (float(r['training_mse']), int(r['nodes']), r['expression']))
    cap = math.fsum(float(r['cpu_s']) for r in group if r['arm'] == 'C')
    t = traces[seed, best['generation']]
    last = [r for r in t if float(r['cpu_s']) <= cap][-1]
    pooled.append(dict(seed=seed, arm='pooledD', generation=best['generation'], cap=cap,
                       trial=last['trial'], prefix_cpu=last['cpu_s'], qr=last['qr_solves'],
                       expression=last['best_expression'], training_mse=last['best_mse']))
score_many(pooled)
write('pooled.tsv', pooled)

arms = 'C20 LM20 LM1 LM2 LM2scale LMdiv LMdivScale CdivScale S1 S2 S2scale Sdiv SdivScale'.split()
timings = []
baseline = {}
for rotation in range(len(arms)):
    file = out / 'last.tsv'
    with file.open('w') as stream:
        run = subprocess.run([binary, src / 'trials.tsv', str(rotation)], stdout=stream,
                             stderr=subprocess.PIPE, text=True, check=True)
    records = read(file)
    file.unlink()
    need(len(records) == 52 and {(r['seed'], r['arm']) for r in records} ==
         {(seed, arm) for seed in targets for arm in arms}, 'record inventory')
    for r in records:
        need(0 < int(r['loss_attempts']) <= 128 * int(r['fits']) and
             int(r['nodes']) <= 31 and int(r['depth']) <= 8, 'fit limits')
        k = (r['seed'], r['arm'])
        timings.append(dict(rotation=rotation, seed=k[0], arm=k[1], cpu_s=r.pop('cpu_s'),
                            wall_s=r.pop('wall_s')))
        need(baseline.setdefault(k, r) == r, 'rotation changed outputs')
    print(rotation, run.stderr.strip())
write('timing.tsv', timings)
native = list(baseline.values())
score_many(native)
frozen = read(results / 'frozen-pairs.tsv')
for seed in targets:
    expected = {(r['generation'], r['trial_rank']) for r in frozen if r['seed'] == seed}
    for arm in ('C20', 'LM20'):
        calls = baseline[seed, arm]['stops'].rstrip(',').split(',')
        ids = {tuple(c.split('=')[0].split('/')) for c in calls}
        need(len(calls) == len(expected) == 20 and expected == ids, 'frozen winner drift')
for r in archived:
    if r['arm'] == 'C':
        need(baseline[r['seed'], 'C20']['expression'] == r['expression'], 'C winner drift')
write('refits.tsv', native)
for row in pooled + native:
    target = targets[row['seed']]
    box = [[0.02, 2.5]] * 2 if target['family'] == 'log_radical' else [[-1.44, 1.44]] * 3
    witness = check(dict(id=row['seed'] + '/' + row['arm'], target=target['target_expression'],
                         expression=row['expression'], box=box))
    with (out / 'witnesses.jsonl').open('a') as f:
        f.write(json.dumps(witness, sort_keys=True) + '\n')
    row['status'] = witness['status']

print('Jetson D trials pooled at trajectory granularity:', counts(pooled))
print('arm, joint 1e-8 and 1e-12, trials, loss attempts, median total CPU ms, median wall ms, disproved')
for arm in arms:
    rec = [r for r in native if r['arm'] == arm]

    def median_ms(field):
        return round(1000 * statistics.median(
            sum(float(r[field]) for r in timings if r['arm'] == arm and r['rotation'] == i)
            for i in range(len(arms))), 3)

    print(arm, counts(rec), sum(int(r['fits']) for r in rec), sum(int(r['loss_attempts']) for r in rec),
          median_ms('cpu_s'), median_ms('wall_s'), sum(r['status'] == 'disproved' for r in rec))
