#!/usr/bin/env python3
"""Synthetic five-input export and deadline-capture qualification."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / 'research/pmlb_external_discovery_20261206'
SYNTH = STUDY / 'inputs/synthetic-five-input.csv'
BIN = ROOT / 'out/pmlb-discovery-genetik'
PYTHON = Path('/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/venvs/pysr/bin/python')
OPERON_PYTHON = Path('/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/venvs/operon/bin/python')
JULIA = Path('/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/runtimes/julia-1.10.3/bin/julia')
JULIA_PROJECT = Path('/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/julia-project-1103')
JULIA_DEPOT = Path('/home/karlphillip/workspaces/primeResearcher/Genetik/out/tmp/d7/julia-depot')
ADAPTERS = {'Genetik': STUDY / 'source/run_genetik.cpp',
            'PySR': STUDY / 'source/run_pysr.py',
            'PyOperon': STUDY / 'source/run_operon.py'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def command(framework, seed, out, seconds):
    if framework == 'Genetik':
        return [str(BIN), str(seed), str(SYNTH), str(seconds)], {}
    if framework == 'PySR':
        return [str(PYTHON), str(ADAPTERS[framework]), '--seed', str(seed),
                '--task', 'synthetic5', '--train', str(SYNTH), '--output', str(out),
                '--seconds', str(seconds)], {
                    'PYTHON_JULIAPKG_EXE': str(JULIA),
                    'PYTHON_JULIAPKG_PROJECT': str(JULIA_PROJECT),
                    'PYTHON_JULIACALL_THREADS': 'auto',
                    'JULIA_DEPOT_PATH': str(JULIA_DEPOT)}
    return [str(OPERON_PYTHON), str(ADAPTERS[framework]), '--seed', str(seed),
            '--train', str(SYNTH), '--output', str(out), '--seconds', str(seconds)], {}


def supervise(framework, label, cap, seconds):
    run_dir = STUDY / 'outputs/qualification' / f'{label}-{framework}'
    run_dir.mkdir(parents=True, exist_ok=False)
    out = run_dir / 'adapter.json'
    cmd, extra = command(framework, 730001, out, seconds)
    args = [sys.executable, str(STUDY / 'source/supervise_run.py'),
            '--wall-cap', str(cap), '--memory-cap-gib', '6', '--cpu', '0',
            '--stdout', str(run_dir / 'stdout.bin'), '--stderr', str(run_dir / 'stderr.bin'),
            '--result', str(run_dir / 'supervisor.json'), '--cwd', str(ROOT)]
    for k, v in extra.items():
        args += ['--env', f'{k}={v}']
    args += ['--', *cmd]
    wrapper = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=False)
    result_path = run_dir / 'supervisor.json'
    if not result_path.exists():
        raise RuntimeError(f'{framework} supervisor lost its result: {wrapper.stderr}')
    result = json.loads(result_path.read_text())
    result['wrapper_exit_code'] = wrapper.returncode
    result['adapter_export_exists'] = out.is_file()
    if framework == 'Genetik' and result['outcome'] == 'completed' and result['exit_code'] == 0:
        lines = (run_dir / 'stdout.bin').read_text(errors='replace').splitlines()
        records = [line for line in lines if line.startswith('{')]
        if records:
            out.write_text(records[-1] + '\n')
            result['adapter_export_exists'] = True
    return run_dir, out, result


def main():
    if sum(1 for _ in open(SYNTH, encoding='utf-8')) != 97:
        raise SystemExit('synthetic qualification must have 96 five-input rows')
    receipts = {'synthetic_sha256': sha(SYNTH), 'input_count': 5,
                'successful_export_checks': [], 'deadline_capture_checks': []}
    for framework in ('Genetik', 'PySR', 'PyOperon'):
        run_dir, out, result = supervise(framework, 'five-input-v4', 120, 20)
        if result['outcome'] != 'completed' or result['exit_code'] != 0 or not out.is_file():
            raise SystemExit(f'{framework} five-input synthetic qualification failed: {result}')
        verify_cmd = [str(PYTHON), str(STUDY / 'source/verify_export.py'),
                      str(SYNTH), str(out)]
        if framework == 'Genetik':
            verify_cmd.append('--genetik-text')
        verify = subprocess.run(verify_cmd, cwd=ROOT,
                                capture_output=True, text=True, check=False)
        (run_dir / 'verify.stdout').write_text(verify.stdout)
        (run_dir / 'verify.stderr').write_text(verify.stderr)
        if verify.returncode != 0:
            raise SystemExit(f'{framework} synthetic export failed independent scoring: {verify.stderr}')
        verified = json.loads(verify.stdout.strip().splitlines()[-1])
        receipts['successful_export_checks'].append({
            'framework': framework, 'supervisor': result,
            'export_sha256': sha(out), 'verifier': verified,
        })
        _, _, timeout = supervise(framework, 'deadline-probe-v4', 0.25, 110)
        if timeout['outcome'] != 'wall_timeout':
            raise SystemExit(f'{framework} deadline probe was not captured as a timeout: {timeout}')
        receipts['deadline_capture_checks'].append({
            'framework': framework, 'supervisor': timeout,
            'explicit_timeout_preserved': True,
        })
    out_path = STUDY / 'outputs/qualification/qualification.json'
    out_path.write_text(json.dumps(receipts, indent=2, sort_keys=True, allow_nan=False) + '\n')
    print(json.dumps({'status': 'qualified', 'input_count': 5,
                      'successful_exports': len(receipts['successful_export_checks']),
                      'deadline_captures': len(receipts['deadline_capture_checks']),
                      'qualification_sha256': sha(out_path)}, sort_keys=True))


if __name__ == '__main__':
    main()
