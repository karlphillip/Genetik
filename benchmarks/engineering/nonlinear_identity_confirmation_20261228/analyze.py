"""Score only a complete frozen schedule. Report identity independently of sample error."""
from collections import Counter
import json
import math
import statistics

from canonical import form
from runner import PANEL, check_budget, digest, encode, fields, invoke, output, require, save, verify
import witness

PROVED = 'proved_restricted_canonical_identity'
SPLITS = ('train_mse', 'interpolation_mse', 'outside_mse')
FAMILIES = ('log_radical', 'exp_product', 'sin_product', 'cos_product', 'exp_sum', 'nested')
REGIMES = ('dyadic', 'simple_fraction', 'decimal', 'continuous', 'near_grid')


def identity(target, expr, family, name):
    if form(target) == form(expr):
        return dict(status=PROVED)
    box = [[.02, 2.5]]*2 if family == FAMILIES[0] else [[-1.44, 1.44]]*3
    proof = witness.check(dict(id=name, target=target, expression=expr, box=box))
    return dict(status=proof['status'], witness=proof)


def controls():
    pairs = [
        ('one_step', '0.5*sin(x0)', '0.5000000000000001*sin(x0)'),
        ('term', '0.5*sin(x0)+0.25*cos(x1)', '0.5*sin(x0)'),
        ('product', '0.5*sin(x0*x1)', '0.5*sin(x0+x1)'),
        ('shift', 'log(x0+1.1)', 'log(x0+1.1000000000000003)'),
    ]
    rows = {name: identity(target, expr, FAMILIES[0 if name == 'shift' else 1], name)
            for name, target, expr in pairs}
    require(all(v['status'] == 'disproved' for v in rows.values()), 'negative control failed')
    return rows


def assess(binary, case, expr):
    data = fields(output(invoke(binary, 'assess', case, expression=expr)), 12)
    require(data[0] in ('0', '1'), 'bad boundary flag')
    invalid, bits = list(map(int, data[6:9])), list(map(int, data[9:12]))
    errors = {}
    for key, n, equal, count, value in zip(SPLITS, invalid, bits, [128, 256, 256],
                                            map(float, data[3:6]), strict=True):
        require(0 <= n <= count and 0 <= equal <= count-n, 'bad observation counts')
        require((n == 0 and math.isfinite(value) and value >= 0)
                or (n > 0 and value == math.inf), 'bad split MSE')
        errors[key] = value if not n else None
    return dict(boundary_valid=data[0] == '1', nodes=int(data[1]), depth=int(data[2]),
                invalid_counts=invalid, bitwise_equal_rows=bits, **errors)


def score_case(binary, decision):
    check_budget()
    case = decision['id']
    data = fields(output(invoke(binary, 'meta', case)), 8)
    index = case % 1000000
    family, regime = FAMILIES[index//40], REGIMES[index%40//8]
    require(data[:4] == [str(case), family, regime, str(index%8)], 'metadata mismatch')
    selected = {}
    for arm, choice in decision['arms'].items():
        expr = choice['selected']
        selected[arm] = dict(expression=expr, assessment=assess(binary, case, expr) if expr else None,
                             identity=identity(data[-1], expr, family, f'{case}/{arm}')
                             if expr else {'status': 'no_candidate'})
    return dict(id=case, family=family, regime=regime, replicate=index%8,
                seeds=list(map(int, data[4:7])), target=data[-1], arms=selected,
                fit_status=decision['status'], receipt=decision['receipt'])


def proved(record):
    return record['identity']['status'] == PROVED


def hit(record, tolerance):
    item = record['assessment']
    return item is not None and all(item[key] is not None and item[key] <= tolerance for key in SPLITS)


def invalid(record):
    item = record['assessment']
    return bool(item and (not item['boundary_valid'] or any(item['invalid_counts'])))


def stats(rows, arm):
    group = [r['arms'][arm] for r in rows]
    valid = [item['assessment'] for item in group if item['assessment']]
    def median(key):
        numbers = [item[key] for item in valid if item[key] is not None]
        return statistics.median(numbers) if numbers else None
    return dict(n=len(group), candidates=len(valid), proved=sum(map(proved, group)),
                dispositions=dict(Counter(item['identity']['status'] for item in group)),
                hits={key: sum(hit(item, float(key)) for item in group) for key in ('1e-12', '1e-24')},
                bits=[sum(item['bitwise_equal_rows'][k] == n for item in valid)
                      for k, n in enumerate((128, 256, 256))],
                proved_and_bitwise_train=sum(proved(item) and item['assessment']['bitwise_equal_rows'][0] == 128
                                             for item in group),
                bitwise_all=sum(item['bitwise_equal_rows'] == [128, 256, 256] for item in valid),
                invalid=sum(map(invalid, group)),
                median={key: median(key) for key in (*SPLITS, 'nodes', 'depth')})


def paired(rows, comparator):
    delta = [int(proved(r['arms']['R'])) - int(proved(r['arms'][comparator])) for r in rows]
    w, l = delta.count(1), delta.count(-1)
    n = w+l
    p = min(1., 2*sum(math.comb(n, k) for k in range(min(w, l)+1))/(2**n))
    return dict(n=len(rows), wins=w, losses=l, ties=len(rows)-n, net=w-l, exact_p=p)


def changes(rows, arm):
    result = dict(lost_identities=[], gained_identities=[], lost_1e24=[], lost_1e12=[],
                  new_invalid=[], changed=[], outside_increases=[])
    for row in rows:
        a, b = row['arms']['A'], row['arms'][arm]
        case = row['id']
        if proved(a) != proved(b):
            result['lost_identities' if proved(a) else 'gained_identities'].append(case)
        if b['expression'] != a['expression']:
            result['changed'].append(case)
        for key, tol in [('lost_1e24', 1e-24), ('lost_1e12', 1e-12)]:
            if hit(a, tol) and not hit(b, tol):
                result[key].append(case)
        if invalid(b) and not invalid(a):
            result['new_invalid'].append(case)
        if row['regime'] in ('continuous', 'near_grid') and a['assessment'] and b['assessment']:
            x, y = a['assessment']['outside_mse'], b['assessment']['outside_mse']
            if x is not None and (y is None or y > x):
                result['outside_increases'].append(dict(id=case, baseline=x, candidate=y))
    return result


def summarize(rows, decisions, schedule=PANEL):
    require([r['id'] for r in rows] == [d['id'] for d in decisions] == list(schedule), 'bad order')
    primary = [r for r in rows if r['regime'] in REGIMES[:2]]
    tests = {arm: paired(primary, arm) for arm in 'AZ'}
    first, second = sorted(tests.values(), key=lambda t: t['exact_p'])
    first['holm_p'] = min(1., 2*first['exact_p'])
    second['holm_p'] = max(first['holm_p'], second['exact_p'])
    costs = {}
    for kind in ('total', 'child'):
        fit = sum(d['fit_cpu' if kind == 'total' else 'fit_child_cpu'] for d in decisions)
        policies = {arm: sum(d['costs'][arm][kind] for d in decisions) for arm in 'AZRD'}
        base = fit + policies['A']
        costs[kind] = dict(fit=fit, policies=policies, shared_execution=fit+sum(policies.values()),
                           standalone={arm: base+(policies[arm] if arm != 'A' else 0.) for arm in 'AZRD'},
                           overhead_vs_A={arm: policies[arm]/base for arm in 'ZRD'})
    retention = {arm: changes(rows, arm) for arm in 'ZRD'}
    gates = {arm: t['net'] >= 16 and t['holm_p'] <= .05 for arm, t in tests.items()}
    for key in ('lost_identities', 'new_invalid', 'lost_1e24', 'lost_1e12'):
        gates[key] = not retention['R'][key]
    gates['overhead'] = costs['total']['overhead_vs_A']['R'] <= .15
    groups = {'overall': rows, 'primary': primary}
    for key in ('family', 'regime'):
        for label in sorted({r[key] for r in rows}):
            groups[label] = [r for r in rows if r[key] == label]
    decision = 'smoke_only'
    if list(schedule) == list(PANEL):
        require(len(primary) == 96 and all(len(groups[k]) == 40 for k in FAMILIES)
                and all(len(groups[k]) == 48 for k in REGIMES), 'unbalanced panel')
        decision = 'pass' if all(gates.values()) else 'fail'
    return dict(decision=decision, gates=gates, primary_R_vs=tests, secondary_R_vs_D=paired(rows, 'D'),
                changes_vs_A=retention, fit_status=dict(Counter(d['status'] for d in decisions)),
                cpu_seconds=costs, negative_controls=controls(),
                results={key: {arm: stats(group, arm) for arm in 'AZRD'} for key, group in groups.items()})


def analyze(binary, root, schedule=PANEL, check=False):
    decisions = verify(binary, root, schedule)
    rows = [score_case(binary, decision) for decision in decisions]
    require(digest(binary.read_bytes()) == json.loads((root/'freeze.json').read_bytes())['binary'],
            'executable changed during assessment')
    summary = summarize(rows, decisions, schedule)
    per_id = b''.join(encode(row) for row in rows)
    summary.update(scored_sha256=digest(per_id), training_sha256=digest((root/'training.jsonl').read_bytes()))
    for name, data in [('per_id.jsonl', per_id), ('summary.json', encode(summary))]:
        if check:
            require((root/name).read_bytes() == data, 'assessment replay mismatch: ' + name)
        else:
            save(root/name, data)
    return summary
