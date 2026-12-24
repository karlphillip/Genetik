"""Audit the archived top-32 arm, both local full-pool replays and their witnesses."""
import csv
import json
import math
import statistics as st
import sys
from pathlib import Path

src, work, dest = map(Path, sys.argv[1:])
sys.path.insert(0, str(src.resolve()))
from witness import check

dest.mkdir(exist_ok=False)
seeds = [str(n + i) for n in (2026127200, 2026128200) for i in range(1, 21)]
arms = 'A S1 S2scale Sdiv LMdivScale SdivScale SrandDivScale'.split()
main = 'SdivScale'


def need(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def write(name, rows):
    with (dest / name).open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def joint(r):
    return all(0 <= float(r[k]) <= 1e-12 for k in ('training_mse', 'interpolation_mse'))


def compare(a, b):
    w, l = len(a - b), len(b - a)
    n = w + l
    p = min(1., 2 * sum(math.comb(n, k) for k in range(min(w, l) + 1)) / 2**n)
    return w, l, 40 - n, p


def slot_id(r):
    return (r['seed'], r['generation'], r['rank'])


def pool_slots(path):
    rows = read(path)
    slots = {slot_id(r): r for r in rows}
    keys = {(s, str(g), str(i)) for s in seeds for g in range(1, 21) for i in range(1, 9)}
    need(len(rows) == 6400 and slots.keys() == keys, 'slots')
    return slots


def usable(rows):
    return {(r['arm'], r['seed']) for r in rows if joint(r)}


jet = read(src / 'all-refits.tsv')
cpu = [r for r in jet if r['mode'] == 'cpu' and r['arm'] in arms]
fixed = [r for r in jet if r['mode'] == 'fixed' and r['arm'] in arms]
need(len(cpu) == len(fixed) == 280 and usable(cpu) == usable(fixed), 'matched label drift')
print('archived overshoot counts by arm', {a: sum(r['arm'] == a and r['mode'] == 'cpu'
      and float(r['cpu_s']) > .0918385 for r in jet) for a in ('C20', 'LM20', main, 'S1', 'SrandDivScale')})
timing = read(src / 'timing.tsv')
for a in ('C20', 'LM20', 'S1', main):
    ms = [sum(float(r['cpu_s']) * 1000 for r in timing if r['arm'] == a and int(r['rotation']) == i)
          for i in range(13)]
    print('archived Jetson four-trajectory median aggregate CPU ms', a, round(st.median(ms), 4))
refs = [json.loads(x) for x in (src / 'witness-inputs.jsonl').read_text().splitlines()]
need(len(refs) == 200 and all(check(r)['status'] == 'disproved' for r in refs), 'archived witnesses')
targets = {r['id'].split(':')[0]: r for r in refs if r['id'].endswith(':cpu:S1')}
need(set(targets) == set(seeds), 'target coverage')
old = pool_slots(src / 'all-pair-slots.tsv')
top = pool_slots(work / 'cap32/slots.tsv')
for key in ('left', 'right', 'status', 'expression', 'training_mse'):
    mismatch = sum(old[k][key] != top[k][key] for k in old)
    print('local top32 vs Jetson mismatches', key, mismatch)
    if key in ('left', 'right', 'status'):
        need(mismatch == 0, 'resolve local replay drift')
for name in ['slots.tsv', 'ranks.tsv', 'scores.tsv', 'fit-history.tsv']:
    need((work / 'cap0' / name).read_bytes() == (work / 'capcached' / name).read_bytes(),
         f'cached ranking differs in {name}, inspect before drawing conclusions')

hits, records, witnesses, costs = {}, [], [], []
for mode in ('32', '0', 'cached', 'fast32'):
    d = work / ('cap' + mode)
    rows = read(d / 'fits.tsv')
    need(len(rows) == 280 and {(r['seed'], r['arm']) for r in rows} ==
         {(s, a) for s in seeds for a in arms}, 'fit records')
    if mode == '32':
        need(usable(rows) == usable(fixed), 'threshold replay')
    slots = pool_slots(d / 'slots.tsv')
    stats = [r for s in seeds for r in read(d / f'pair-work-{s}.tsv')]
    need(len(stats) == 800 and all(int(r['raw_proposals']) == 46 for r in stats), 'batches')
    for s in seeds:
        group = [r for r in stats if r['seed'] == s]
        need({int(r['generation']) for r in group} == set(range(1, 21)), 'generations')
        costs.append(dict(pool=mode, seed=s, pairs=sum(int(r['possible_pairs']) for r in group),
                          max_features=max(int(r['valid_features']) for r in group),
                          screen_cpu_s=math.fsum(float(r['cpu_seconds']) for r in group),
                          refit_cpu_s=next(r['cpu_s'] for r in rows if r['seed'] == s and r['arm'] == main)))
    print('pool, pairs, screening CPU s, valid slots', mode,
          sum(int(r['possible_pairs']) for r in stats), round(math.fsum(float(r['cpu_seconds']) for r in stats), 6),
          sum(r['status'] == 'ok' for r in slots.values()))
    if mode == 'fast32':
        moved = [k for k in slots if top[k] != slots[k]]
        print('cached top32 changed slots', len(moved), 'previously valid',
              sum(top[k]['status'] == 'ok' for k in moved))
        for name in ('scores.tsv', 'fit-history.tsv'):
            need((work / 'cap32' / name).read_bytes() == (d / name).read_bytes(), 'cached top32 outcome drift')
        continue
    if mode == 'cached':
        need([{k: v for k, v in r.items() if k not in ('cpu_s', 'wall_s')} for r in rows] == full, 'cached drift')
        continue
    if mode == '0':
        full = [{k: v for k, v in r.items() if k not in ('cpu_s', 'wall_s')} for r in rows]
    ranks = {tuple(r[:3]): r[3:] for r in csv.reader((d / 'ranks.tsv').read_text().splitlines(), delimiter='\t')}
    scores = (d / 'scores.tsv').read_text().splitlines()
    for r, line in zip(rows, scores, strict=True):
        seed, tr, interp, wide, outside, n = line.split('\t')
        need((seed, tr, interp, wide) == (r['seed'], r['training_mse'], r['interpolation_mse'],
                                          r['extrapolation_mse']) and int(n) > 0, 'rescore')
        need(int(r['loss_attempts']) <= 128 * int(r['fits']) and int(r['nodes']) <= 31
             and int(r['depth']) <= 8 and slots[slot_id(r)]['status'] == 'ok', 'limits')
        ra, rb = ranks[slot_id(r)]
        item = dict(pool=mode, seed=seed, arm=r['arm'], generation=r['generation'], slot=r['rank'],
                    a_rank=ra, b_rank=rb, joint=int(joint(r)), training=tr, interpolation=interp,
                    wider=wide, outside=outside, outside_n=n, nodes=r['nodes'], attempts=r['loss_attempts'])
        records.append(item)
        if r['arm'] == main:
            ref = targets[seed]
            verdict = check(dict(id=f"{mode}/{seed}", expression=r['expression'],
                                 target=ref['target'], box=ref['box']))
            witnesses.append(dict(**verdict, expression=r['expression']))
    for arm in arms:
        subset = [r for r in records if r['pool'] == mode and r['arm'] == arm]
        hit = {r['seed'] for r in subset if r['joint']}
        hits[mode, arm] = hit
        print(arm, 'hits by family', len(hit.intersection(seeds[:20])), len(hit.intersection(seeds[20:])),
              'outside medians', *(f"{st.median(float(r['outside']) for r in subset if r['seed'] in family):.6g}"
                                   for family in [seeds[:20], seeds[20:]]),
              'nonfinite outside', sum(not math.isfinite(float(r['outside'])) for r in subset))
    print('winning hits beyond 32', sum(r['pool'] == mode and r['arm'] == main and r['joint']
                                        and int(r['b_rank']) > 32 for r in records))

for mode, arm in [('32', main), ('0', 'S1'), ('0', 'SrandDivScale'), ('0', 'S2scale'), ('0', 'LMdivScale')]:
    print('full SdivScale vs', mode, arm, 'wins/losses/ties/unadjusted p',
          *compare(hits['0', main], hits[mode, arm]))
print('full hits passing outside at 1e-12', sum(r['arm'] == main and r['pool'] == '0' and
      r['joint'] and float(r['outside']) <= 1e-12 for r in records))
print('lost', sorted(hits['32', main] - hits['0', main]))
print('witnesses disproved', sum(r['status'] == 'disproved' for r in witnesses), 'of', len(witnesses))
write('paired.tsv', records)
write('costs.tsv', costs)
with (dest / 'witnesses.jsonl').open('x') as out:
    for r in witnesses:
        print(json.dumps(r, sort_keys=True), file=out)
