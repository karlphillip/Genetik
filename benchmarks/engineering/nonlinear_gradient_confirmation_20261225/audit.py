"""Reconcile published winners against fit histories. Performs no model evaluation."""
import argparse
import ast
import csv
import hashlib
import io
import json
import math
import tarfile
from collections import Counter
from pathlib import Path
from statistics import median

ARMS = ('base', 'gradient', 'step', 'both')
SEEDS = (*range(2026129402, 2026129441), *range(2026129501, 2026129541))
DIGEST = '2ed0c425d07a1315931dc7e6524b63f5cc3ac6d6701cae58fe964823785b3cd9'


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def index(records, key):
    out = {}
    for r in records:
        k = key(r)
        check(k not in out, f'duplicate {k}')
        out[k] = r
    return out


class Erase(ast.NodeTransformer):
    def visit_Constant(self, n):
        return ast.Constant(1)

    def visit_UnaryOp(self, n):
        if isinstance(n.op, ast.USub) and isinstance(n.operand, ast.Constant):
            return ast.Constant(1)
        return self.generic_visit(n)


def skeleton(expr):
    return ast.dump(Erase().visit(ast.parse(expr, mode='eval')))


def data(replay):
    raw = (replay/'nonlinear-tolerance-raw.tar.gz').read_bytes()
    check(hashlib.sha256(raw).hexdigest() == DIGEST, 'archive digest')
    results = replay/'results'
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as tar:
        files = index(tar, lambda m: m.name)

        def lines(name):
            member = files[name]
            check(member.isfile(), name)
            return tar.extractfile(member).read().decode().splitlines()

        def table(name):
            return list(csv.DictReader(lines(name), delimiter='\t'))

        calls = index(map(json.loads, lines('invocations.jsonl')), lambda r: (r['seed'], r['arm']))
        check(set(calls) == {(s, a) for s in SEEDS for a in ARMS}, 'call list')
        witnesses = index(map(json.loads, (results/'witnesses.jsonl').read_text().splitlines()), lambda r: r['id'])
        inputs = index(map(json.loads, (results/'witness-inputs.jsonl').read_text().splitlines()), lambda r: r['id'])
        rescored = {}
        for a in ARMS:
            records = csv.reader((results/f'rescore-{a}.tsv').read_text().splitlines(), delimiter='\t')
            rescored[a] = index(records, lambda r: int(r[0]))
            check(set(rescored[a]) == set(SEEDS), a)
        domain = list(csv.DictReader((results/'domain-check.tsv').read_text().splitlines(), delimiter='\t'))
        check(len(domain) == len(calls), 'domain records')
        rows = {}
        for i, seed in enumerate(SEEDS):
            for j, arm in enumerate(ARMS):
                call = calls[seed, arm]
                prefix = f'{seed}/{arm}'
                selected = [r for r in table(prefix+'/stdout.tsv') if r['arm'] == 'SdivScale']
                fits = table(prefix+'/fit-history.tsv')
                check(len(selected) == 1 and len(fits) == 2 and call['return_code'] == 0, prefix)
                row = selected[0]
                check(all(int(r['seed']) == seed and r['mode'] == 'fixed' and r['arm'] == 'SdivScale'
                          for r in [row]+fits), prefix)
                check(all(0 < int(r['loss_attempts']) <= 128 for r in fits), prefix)
                winning = [r for r in fits if (r['generation'], r['rank']) == (row['generation'], row['rank'])]
                check(len(winning) == 1 and winning[0]['expression'] == row['expression']
                      == call['expression'] == inputs[prefix]['expression'], prefix)
                train = float(row['training_mse'])
                finish = float(winning[0]['finish_mse'])
                check(all((train <= 10**-k) == (finish <= 10**-k) for k in (12,18,24,28)), prefix)
                diff = abs(finish-train)/math.ulp(train)
                starts = [(r['generation'], r['rank'], float(r['start_mse'])) for r in fits]
                scores = [float(row[k+'_mse']) for k in ('training', 'interpolation', 'extrapolation')]
                sc = rescored[arm][seed]
                check(all(v >= 0 for v in scores) and scores == list(map(float, sc[1:4]))
                      and scores[2] == float(sc[4]) and int(sc[5]) == 256, prefix)
                dom = domain[4*i+j]
                check(int(dom['seed']) == seed and dom['valid'] in ('0', '1'), prefix)
                w = witnesses[prefix]
                a, b = map(int, w['target_bounds'])
                c, d = map(int, w['candidate_bounds'])
                check(w['status'] == 'disproved' and a <= b and c <= d and (b < c or d < a), prefix)
                rows[seed, arm] = dict(seed=seed, arm=arm, source=(row['generation'], row['rank']),
                    starts=starts, stop=winning[0]['stop'], worst=max(scores),
                    valid=dom['valid'] == '1', expr=row['expression'],
                    diff=diff, timer=call['driver_process_cpu_s'], in_fit=float(row['cpu_s']),
                    attempts=int(row['loss_attempts']))
    return rows


def summary(rows):
    reports = {}
    for arm in ARMS:
        pairs = [(rows[s, 'base'], rows[s, arm]) for s in SEEDS]
        arm_rows = [y for x, y in pairs]
        check(all(x['starts'] == y['starts'] and x['source'] == y['source']
                  and skeleton(x['expr']) == skeleton(y['expr']) for x, y in pairs), arm)
        gained = [(x, y) for x, y in pairs if y['worst'] <= 1e-24 < x['worst']]
        reports[arm] = dict(
            finish_mse_differences=sum(y['diff'] != 0 for y in arm_rows),
            max_finish_mse_diff_ulp_units=max(y['diff'] for y in arm_rows),
            changed_expressions=sum(x['expr'] != y['expr'] for x, y in pairs),
            all_three={f'1e-{k}': sum(r['worst'] <= 10**-k for r in arm_rows) for k in (12, 24, 28)},
            valid_and_1e24=sum(r['valid'] and r['worst'] <= 1e-24 for r in arm_rows),
            invalid=[r['seed'] for r in arm_rows if not r['valid']],
            wins_1e24=len(gained), losses_1e24=sum(x['worst'] <= 1e-24 < y['worst'] for x, y in pairs),
            winner_stops=Counter(y['stop'] for y in arm_rows),
            stops_at_1e12=Counter(y['stop'] for y in arm_rows if y['worst'] <= 1e-12),
            gained_transitions=Counter(f"{x['stop']} -> {y['stop']}" for x, y in gained),
            median_worst_mse=median(y['worst'] for y in arm_rows),
            driver_timer_s=math.fsum(y['timer'] for y in arm_rows),
            policy_timer_s=math.fsum(y['in_fit'] for y in arm_rows),
            attempts=sum(y['attempts'] for y in arm_rows))
    return reports


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('replay', type=Path)
    print(json.dumps(summary(data(parser.parse_args().replay)), indent=2, allow_nan=False))
