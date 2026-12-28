"""One fit per scheduled ID. Freeze the raw response before parsing or selecting."""
import hashlib
import native
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import time

from proposals import proposals

PANEL = range(116000000, 116000240)
SMOKE = (117000000, 117000016, 117000032, 117000040, 117000159)
POLICIES = {'R': 'simple', 'D': 'decimal'}
ORDER = {'A': (), 'R': ('R',), 'D': ('D',), 'U': ('R', 'D')}
WORK = ('pair_visits', 'starts', 'fit_loss_attempts', 'projection_checks',
        'rejected_projections', 'max_features')
REFUSALS = {'residual', 'budget', 'no_candidate', 'domain', 'deficient_design',
            'input_range', 'constant_response'}
FIT_CAP = 6


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def binary_key(binary):
    return digest(encode([digest(binary.read_bytes()), digest(binary.with_name('driver').read_bytes())]))


def encode(record):
    return (json.dumps(record, sort_keys=True, allow_nan=False, separators=(',', ':')) + '\n').encode()


def sync_directory(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save(path, data):
    with path.open('xb') as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    sync_directory(path.parent)


def child_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def cpu():
    return time.process_time() + child_cpu()


def check_budget():
    require(cpu() < 480, 'stage CPU stop reached')


def bound():
    resource.setrlimit(resource.RLIMIT_CPU, (FIT_CAP, FIT_CAP))


def invoke(binary, mode, argument, rows=None, expression='-'):
    args = [binary, mode, str(argument), expression]
    before = child_cpu()
    start = time.monotonic()
    try:
        proc = subprocess.run(args, input=rows, capture_output=True, timeout=10,
                              preexec_fn=bound if mode == 'solve' else None)
        code, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        code, stdout, stderr = 124, exc.stdout or b'', exc.stderr or b''
    return dict(exit=code, stdout_hex=stdout.hex(), stderr_hex=stderr.hex(),
                child_cpu=child_cpu()-before, elapsed=time.monotonic()-start)


def output(response):
    require(response['exit'] == 0, 'child failed: ' + str(response))
    require(all(math.isfinite(response[k]) and response[k] >= 0
                for k in ('child_cpu', 'elapsed')), 'invalid timing')
    return bytes.fromhex(response['stdout_hex'])


def fields(data, count):
    require(data.endswith(b'\n') and data.count(b'\n') == 1, 'expected one complete line')
    parts = data[:-1].decode('ascii').split('\t')
    require(len(parts) == count and all(parts), 'wrong TSV width or empty field')
    return parts


def parse_fit(response):
    data = output(response)
    require(0 < response['child_cpu'] <= FIT_CAP, 'fit CPU unavailable or exceeded')
    status, *counters, expr = fields(data, 8)
    require(all(v.isdecimal() for v in counters), 'bad work counters')
    require((status == 'accepted' and expr != '-') or
            (status in REFUSALS and expr == '-'), 'reason/expression mismatch')
    return status, dict(zip(WORK, map(int, counters), strict=True)), None if expr == '-' else expr


def parse_score(data):
    status, probes, *numbers = fields(data, 5)
    require(status in ('parse', 'grammar', 'invalid', 'residual', 'admitted')
            and probes in ('0', '1'), 'bad score status')
    if status in ('parse', 'grammar'):
        require(probes == '0' and numbers == ['inf'] * 3, 'bad rejection')
    values = [float(x) for x in numbers]
    if status in ('admitted', 'residual'):
        require(probes == '1' and all(math.isfinite(v) and v >= 0 for v in values)
                and (values[1] <= 1e-12) == (status == 'admitted'), 'score inconsistency')
    mse, relative, l2 = [v if math.isfinite(v) else None for v in values]
    return dict(status=status, probes=probes == '1', mse=mse, relative=relative, l2=l2)


def winner(base, trials):
    # Input order breaks exact ties. No threshold rounding of the L2 norm.
    best = None
    for candidate in trials:
        if candidate['status'] != 'admitted':
            continue
        if candidate['l2'] < (best if best is not None else base)['l2']:
            best = candidate
    return best


def select(original, base, trials):
    best = winner(base, trials)
    return original if best is None else best['expression']


def run_arm(expr, arm, score):
    base = None
    candidates = []
    if expr is not None:
        base = score(expr)
        require(base['status'] == 'admitted', 'original failed score replay')
        for source in ORDER[arm]:
            for radius, text in proposals(expr, POLICIES[source]):
                candidates.append(dict(source=source, radius=radius, expression=text, **score(text)))
    best = winner(base, candidates)
    return dict(selected=expr if best is None else best['expression'],
                source=('-' if expr is None else 'A') if best is None else best['source'],
                base=base, candidates=candidates)


def decide(binary, rows, receipt):
    # Only training inputs and the immutable fit output enter each timed arm.
    def score(expression):
        nonlocal score_children
        response = invoke(binary, 'score', '-', rows, expression)
        score_children += response['child_cpu']
        return parse_score(output(response))

    status, work, expr = parse_fit(receipt)
    arms = {}
    costs = {}
    for arm in ORDER:
        score_children = 0.
        start = cpu()
        arms[arm] = run_arm(expr, arm, score)
        costs[arm] = dict(total=cpu()-start, child=score_children)
    # This check is outside the measured policies. U never reads control scores.
    require(all(v['base'] == arms['A']['base'] for v in arms.values()),
            'original score diverged')
    require(arms['U']['candidates'] == arms['R']['candidates']+arms['D']['candidates'],
            'live union and separate proposals disagree')
    start = cpu()
    native_arm, used, internal = native.execute(binary, rows, expr)
    costs['N'] = dict(total=cpu()-start, child=used, internal=internal)
    arms['N'] = native_arm
    return dict(status=status, work=work, expression=expr, arms=arms), costs


def receipt_path(root, case):
    return root / str(case) / 'fit.json'


def capture(binary, root, case, binary_hash):
    path = receipt_path(root, case)
    path.parent.mkdir(exist_ok=False)
    sync_directory(root)
    rows = output(invoke(binary, 'train', case))
    require(len(rows.splitlines()) == 128, 'wrong training row count')
    request = dict(id=case, binary=binary_hash, training_sha256=digest(rows))
    save(path.with_name('request.json'), encode(request))
    start = cpu()
    response = invoke(binary, 'solve', '-', rows)
    receipt = dict(**request, **response, total_cpu=cpu()-start)
    raw = encode(receipt)
    save(path, raw)
    # Force decisions to use the durable bytes. Even a parser error leaves the fit intact.
    require(path.read_bytes() == raw, 'fit write mismatch')
    decision, costs = decide(binary, rows, json.loads(raw))
    result = dict(id=case, receipt=digest(raw), fit_cpu=receipt['total_cpu'],
                  fit_child_cpu=receipt['child_cpu'], costs=costs, **decision)
    save(path.with_name('decision.json'), encode(result))
    return result


def freeze(binary, root, schedule=PANEL):
    root.mkdir(exist_ok=False)
    sync_directory(root.parent)
    sha = binary_key(binary)
    records = []
    for case in schedule:
        check_budget()
        records.append(encode(capture(binary, root, case, sha)))
    require(sha == binary_key(binary), 'executable changed during training')
    ledger = b''.join(records)
    save(root/'training.jsonl', ledger)
    save(root/'freeze.json', encode(dict(binary=sha, training=digest(ledger), count=len(records))))


def verify(binary, root, schedule=PANEL):
    # Re-evaluate the training decisions, never repeat a fit.
    sha = binary_key(binary)
    ledger = (root/'training.jsonl').read_bytes()
    require((root/'freeze.json').read_bytes() == encode(dict(binary=sha, training=digest(ledger),
            count=len(schedule))), 'freeze mismatch')
    records = [json.loads(line) for line in ledger.splitlines()]
    require([d['id'] for d in records] == list(schedule), 'incomplete or duplicated ID schedule')
    require({path.name for path in root.iterdir() if path.is_dir()} ==
            {str(i) for i in schedule}, 'unexpected receipt directories')
    for d in records:
        check_budget()
        case = d['id']
        path = receipt_path(root, case)
        raw = path.read_bytes()
        require(d['receipt'] == digest(raw) and path.with_name('decision.json').read_bytes()
                == encode(d), 'record mismatch')
        rows = output(invoke(binary, 'train', case))
        rec = json.loads(raw)
        request = dict(id=case, binary=sha, training_sha256=digest(rows))
        require(path.with_name('request.json').read_bytes() == encode(request)
                and all(rec[k] == v for k, v in request.items()), 'request mismatch')
        replay, _ = decide(binary, rows, rec)
        require(all(d[k] == v for k, v in replay.items()), 'decision did not reproduce')
        require(d['fit_cpu'] == rec['total_cpu'] and d['fit_child_cpu'] == rec['child_cpu']
                and math.isfinite(d['fit_cpu']) and d['fit_cpu'] >= d['fit_child_cpu'] > 0,
                'inconsistent fit cost')
        for arm in 'ARDUN':
            cost = d['costs'][arm]
            require(math.isfinite(cost['total']) and cost['total'] >= cost['child'] >= 0,
                    'bad policy cost')
    require(sha == binary_key(binary), 'executable changed during verification')
    return records
