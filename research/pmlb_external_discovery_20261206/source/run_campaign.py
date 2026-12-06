#!/usr/bin/env python3
"""One-shot, serial campaign runner with a 120-second startup-inclusive cap."""
import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / 'research/pmlb_external_discovery_20261206'
FREEZE_PATH = STUDY / 'PRETARGET_FREEZE.json'
FREEZE = json.loads(FREEZE_PATH.read_text())
FRAMEWORKS = ('Genetik', 'PySR', 'PyOperon')
TASKS = ('feynman_I_12_1', 'feynman_I_13_12', 'feynman_I_12_11')
ROTATION = (('Genetik', 'PySR', 'PyOperon'),
            ('PySR', 'PyOperon', 'Genetik'),
            ('PyOperon', 'Genetik', 'PySR'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def schedule():
    rows = []
    for task in TASKS:
        for i, seed in enumerate(FREEZE['seeds']):
            rows.extend((task, framework, seed) for framework in ROTATION[i])
    return rows


def verify_frozen_inputs():
    protocol = STUDY / 'protocol.json'
    if sha(protocol) != FREEZE['protocol_sha256']:
        raise SystemExit('frozen protocol bytes changed')
    for relative, expected in FREEZE['source_sha256'].items():
        if sha(STUDY / relative) != expected:
            raise SystemExit(f'frozen source changed: {relative}')
    if sha(ROOT / FREEZE['genetik_binary_path']) != FREEZE['genetik_binary_sha256']:
        raise SystemExit('Genetik adapter binary changed')
    for key in ('pysr_python', 'operon_python', 'julia_exe', 'pyoperon_extension'):
        binding = FREEZE['runtime_paths'][key]
        if sha(binding['path']) != binding['sha256']:
            raise SystemExit(f'frozen runtime changed: {key}')
    for key, expected in FREEZE['training_csv_sha256'].items():
        if sha(STUDY / key) != expected:
            raise SystemExit(f'frozen training input changed: {key}')
    # Deliberately do not read held-out CSVs or the PMLB source archives here.


def read_hall_of_fame(path):
    import pandas as pd
    path = Path(path)
    if not path.exists():
        return None
    try:
        data = pd.read_csv(path)
        if data.empty:
            return None
        row = data.sort_values(['Loss', 'Complexity', 'Equation'], kind='mergesort').iloc[0]
        return {'expression': str(row['Equation']),
                'native_training_loss': float(row['Loss']),
                'native_complexity': int(row['Complexity']),
                'candidate_provenance': 'persisted PySR hall-of-fame row; process status retained'}
    except Exception as exc:
        return {'capture_error': f'{type(exc).__name__}: {exc}'}


def make_command(task, framework, seed, train, adapter_path):
    if framework == 'Genetik':
        return [str(ROOT / FREEZE['genetik_binary_path']), str(seed), str(train), '110'], {}
    if framework == 'PySR':
        runtime = FREEZE['runtime_paths']
        env = {'PYTHON_JULIAPKG_EXE': runtime['julia_exe']['path'],
               'PYTHON_JULIAPKG_PROJECT': runtime['julia_project']['path'],
               'PYTHON_JULIACALL_THREADS': 'auto',
               'JULIA_DEPOT_PATH': runtime['julia_depot']['path']}
        return [runtime['pysr_python']['path'], str(STUDY / 'source/run_pysr.py'),
                '--seed', str(seed), '--task', task, '--train', str(train),
                '--output', str(adapter_path), '--seconds', '110'], env
    runtime = FREEZE['runtime_paths']
    return [runtime['operon_python']['path'], str(STUDY / 'source/run_operon.py'),
            '--seed', str(seed), '--train', str(train), '--output', str(adapter_path),
            '--seconds', '110'], {}


def run_one(task, framework, seed, freeze_commit):
    run_id = f'{task}-{framework}-seed-{seed}'
    train = STUDY / 'inputs/splits' / f'{task}-training.csv'
    run_dir = STUDY / 'outputs/raw' / run_id
    if run_dir.exists():
        raise RuntimeError(f'target slot already exists; refusing retry: {run_id}')
    run_dir.mkdir(parents=True)
    adapter_path = run_dir / 'adapter.json'
    command, extra_env = make_command(task, framework, seed, train, adapter_path)
    args = [sys.executable, str(STUDY / 'source/supervise_run.py'),
            '--wall-cap', '120', '--memory-cap-gib', '6', '--cpu', '0',
            '--stdout', str(run_dir / 'stdout.bin'), '--stderr', str(run_dir / 'stderr.bin'),
            '--result', str(run_dir / 'supervisor.json'), '--cwd', str(ROOT)]
    for key, value in extra_env.items():
        args += ['--env', f'{key}={value}']
    args += ['--', *command]
    outer = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=False)
    supervisor_path = run_dir / 'supervisor.json'
    if not supervisor_path.exists():
        raise RuntimeError(f'supervisor failed to save a record for {run_id}: {outer.stderr}')
    supervisor = json.loads(supervisor_path.read_text())
    capture_source = None
    adapter_data = {}
    expression = None
    if framework == 'Genetik':
        lines = (run_dir / 'stdout.bin').read_text(errors='replace').splitlines()
        for line in reversed(lines):
            try:
                candidate = json.loads(line)
            except json.JSONDecodeError:
                continue
            if 'equation' in candidate:
                adapter_data = candidate
                expression = candidate.get('equation')
                capture_source = 'Genetik final return'
                adapter_path.write_text(json.dumps(candidate, allow_nan=False) + '\n')
                break
    elif adapter_path.is_file():
        try:
            adapter_data = json.loads(adapter_path.read_text().splitlines()[-1])
            expression = adapter_data.get('expression')
            if expression:
                capture_source = 'adapter-selected equation'
        except (json.JSONDecodeError, IndexError):
            adapter_data = {'capture_error': 'adapter JSON export was incomplete'}
    if not expression and framework == 'PySR':
        h = read_hall_of_fame(run_dir / 'pysr' / f'{task}-{seed}' / 'hall_of_fame.csv')
        if h and h.get('expression'):
            adapter_data.update(h)
            expression = h['expression']
            capture_source = 'persisted hall-of-fame fallback'
    outcome = supervisor.get('outcome', 'failed')
    if outcome == 'wall_timeout':
        status = 'timeout'
    elif outcome != 'completed':
        status = outcome
    elif supervisor.get('exit_code') != 0:
        status = 'nonzero_exit'
    elif not expression:
        status = 'missing_export'
    else:
        status = 'completed'
    record = {
        'run_id': run_id, 'task': task, 'framework': framework, 'seed': seed,
        'status': status, 'supervisor_outcome': outcome,
        'supervisor_exit_code': supervisor.get('exit_code'),
        'supervisor_wrapper_exit_code': outer.returncode,
        'equation_captured': bool(expression), 'capture_source': capture_source,
        'expression': expression, 'adapter': adapter_data,
        'cpu_seconds': supervisor.get('cpu_seconds'),
        'wall_seconds': supervisor.get('wall_seconds'),
        'wall_cap_seconds': 120.0, 'cpu_affinity': supervisor.get('cpu_affinity'),
        'peak_rss_gib': supervisor.get('peak_rss_gib'),
        'training_csv_sha256': sha(train), 'training_rows': sum(1 for _ in train.open()) - 1,
        'freeze_commit': freeze_commit,
        'heldout_opened': False,
    }
    (run_dir / 'run-record.json').write_text(
        json.dumps(record, sort_keys=True, allow_nan=False) + '\n')
    return record


def main():
    verify_frozen_inputs()
    planned = schedule()
    if len(planned) != 27 or len(set(planned)) != 27:
        raise SystemExit('planned target schedule is not exactly 27 unique slots')
    records_path = STUDY / 'outputs/run-records.jsonl'
    if records_path.exists():
        raise SystemExit('target campaign already has records; refusing a second launch')
    freeze_commit = subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    status = subprocess.check_output(
        ['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    if status:
        raise SystemExit('target launch requires a clean committed freeze')
    with records_path.open('x', encoding='utf-8') as stream:
        for index, (task, framework, seed) in enumerate(planned, 1):
            rec = run_one(task, framework, seed, freeze_commit)
            stream.write(json.dumps(rec, sort_keys=True, allow_nan=False) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
            print(json.dumps({'slot': index, 'of': len(planned), 'run_id': rec['run_id'],
                              'status': rec['status'], 'equation_captured': rec['equation_captured'],
                              'wall_seconds': rec['wall_seconds']}, sort_keys=True), flush=True)
    print(json.dumps({'target_slots': len(planned), 'record_sha256': sha(records_path)}, sort_keys=True))


if __name__ == '__main__':
    main()
