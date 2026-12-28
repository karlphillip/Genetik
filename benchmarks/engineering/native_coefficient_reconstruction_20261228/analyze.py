"""Score only a complete frozen schedule. Report identity independently of sample error."""
from collections import Counter
import ast
import json
import math
import statistics

from canonical import form
from runner import PANEL, check_budget, digest, encode, fields, invoke, output, require, save, verify
import witness
import native
from runner import binary_key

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
    delta = [int(proved(r['arms']['U'])) - int(proved(r['arms'][comparator])) for r in rows]
    w, l = delta.count(1), delta.count(-1)
    n = w+l
    p = min(1., 2*sum(math.comb(n, k) for k in range(min(w, l)+1))/(2**n))
    return dict(n=len(rows), wins=w, losses=l, ties=len(rows)-n, net=w-l, exact_p=p)


def changes(rows, arm, comparator='A'):
    result = dict(lost_identities=[], gained_identities=[], lost_1e24=[], lost_1e12=[],
                  new_invalid=[], changed=[], outside_increases=[])
    for row in rows:
        a, b = row['arms'][comparator], row['arms'][arm]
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
        if a['assessment'] and b['assessment']:
            x, y = a['assessment']['outside_mse'], b['assessment']['outside_mse']
            if x is not None and (y is None or y > x):
                result['outside_increases'].append(dict(id=case, baseline=x, candidate=y))
    return result


def unperturbed(target, count):
    tree = ast.parse(target, mode='eval')
    slots = [node for node in ast.walk(tree) if isinstance(node, ast.Constant)
             and 0 < node.value < 1]
    require(len(slots) == count, 'unexpected coefficient count')
    off = 0
    for node in slots:
        unit = round(node.value*16)
        require(5 <= unit <= 14, 'wrong coefficient range')
        grid = unit/16
        if node.value != grid:
            require(node.value in (grid-1e-10, grid+1e-10), 'wrong perturbation')
            off += 1
        node.value = grid
    require(off == 1, 'wrong number of perturbations')
    return form(ast.unparse(tree))


def control_audit(rows, decisions):
    details = []
    for row, d in zip(rows, decisions, strict=True):
        if row['regime'] != 'near_grid':
            continue
        key = unperturbed(row['target'], 3 if row['family'] == 'log_radical' else 4)
        arm = d['arms']['U']
        matches = [c['status'] for c in arm['candidates'] if form(c['expression']) == key]
        wrong = bool(arm['selected'] and form(arm['selected']) == key)
        details.append(dict(id=row['id'], returned=bool(arm['selected']), trials=matches, wrong=wrong))
    return dict(cases=len(details), fits=sum(x['returned'] for x in details),
                wrong_proposed=sum(bool(x['trials']) for x in details),
                wrong_admitted=sum('admitted' in x['trials'] for x in details),
                wrong_selected=sum(x['wrong'] for x in details), details=details)


def adjust(tests):
    previous = 0.
    for factor, test in enumerate(sorted(tests.values(), key=lambda t: t['exact_p'])):
        previous = max(previous, min(1., (len(tests)-factor)*test['exact_p']))
        test['holm_p'] = previous


def summarize(rows, decisions, schedule=PANEL):
    require([r['id'] for r in rows] == [d['id'] for d in decisions] == list(schedule), 'bad order')
    primary = [r for r in rows if r['regime'] in REGIMES[:3]]
    tests = {arm: paired(primary, arm) for arm in 'ARD'}
    adjust(tests)
    control = control_audit(rows, decisions)
    costs = {}
    for kind in ('total', 'child'):
        fit = sum(d['fit_cpu' if kind == 'total' else 'fit_child_cpu'] for d in decisions)
        policies = {arm: sum(d['costs'][arm][kind] for d in decisions) for arm in 'ARDUN'}
        standalone = {arm: fit+value for arm, value in policies.items()}
        costs[kind] = dict(fit=fit, policies=policies, shared_execution=fit+sum(policies.values()),
                           standalone=standalone, U_overhead=standalone['U']/standalone['A']-1,
                           N_overhead=standalone['N']/standalone['A']-1)
    retention = {arm: changes(rows, 'U', arm) for arm in 'ARD'}
    gates = {arm: t['net'] >= 16 and t['holm_p'] <= .05 for arm, t in tests.items()}
    gates['preserve_identities'] = all(not v['lost_identities'] for v in retention.values())
    for key in ('new_invalid', 'lost_1e24', 'lost_1e12'):
        gates[key] = not retention['A'][key]
    gates['near_grid'] = (control['fits'] >= 32 and control['wrong_proposed'] >= 32
                          and control['wrong_selected'] == 0)
    gates['overhead'] = costs['total']['U_overhead'] <= .15
    diff = native.compare(decisions, rows)
    gates['native_trials'] = not diff['mismatches']
    gates['native_assessment'] = not diff['assessment_mismatches']
    gates['native_cost'] = costs['total']['N_overhead'] <= .15
    groups = {'overall': rows, 'primary': primary}
    for key in ('family', 'regime'):
        for label in sorted({r[key] for r in rows}):
            groups[label] = [r for r in rows if r[key] == label]
    decision = 'smoke_only'
    if list(schedule) == list(PANEL):
        require(len(primary) == 144 and all(len(groups[k]) == 40 for k in FAMILIES)
                and all(len(groups[k]) == 48 for k in REGIMES), 'unbalanced panel')
        require(len({seed for r in rows for seed in r['seeds']}) == 720, 'reused seed tag')
        decision = 'pass' if all(gates.values()) else 'fail'
    return dict(decision=decision, gates=gates, native_comparison=diff, primary_U_vs=tests, near_grid=control,
                choices=dict(Counter(d['arms']['U']['source'] for d in decisions)),
                changes_U_vs=retention, fit_status=dict(Counter(d['status'] for d in decisions)),
                cpu_seconds=costs, negative_controls=controls(),
                results={key: {arm: stats(group, arm) for arm in 'ARDUN'} for key, group in groups.items()})


def analyze(binary, root, schedule=PANEL, check=False):
    decisions = verify(binary, root, schedule)
    rows = [score_case(binary, decision) for decision in decisions]
    require(binary_key(binary) == json.loads((root/'freeze.json').read_bytes())['binary'],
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
