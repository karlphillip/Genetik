#!/usr/bin/env python3
"""Offline consistency checks for the preserved preflight refusal and rehearsal."""
import hashlib, json, pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parents[3]
STUDY=pathlib.Path(__file__).resolve().parent
PACKAGE=ROOT/'out/frozen/rank-aware-lm-fallback-prospective-20261128'
LEDGER=pathlib.Path.home()/'.local/state/genetik/research-process-ledgers/rank-aware-lm-fallback-prospective-20261128'
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def read(p): return json.loads(pathlib.Path(p).read_text())

def main():
    prog=read(PACKAGE/'program.json')
    assert sha(PACKAGE/'program.json') == (PACKAGE/'PROGRAM.sha256').read_text().split()[0]
    assert len(prog['runs'])==35
    assert len(next(p for p in prog['phase_plan'] if p['phase_id']=='campaign')['run_ids'])==28
    receipt=read(PACKAGE/'runs/preflight-runner/receipt.json')
    assert receipt['phase_id']=='preflight' and receipt['status']=='launch_error'
    assert receipt['run_id']=='preflight-runner' and receipt['returncode'] is None
    assert receipt['target_cpu_seconds']==0.0 and receipt['target_wall_seconds']==0.01276405603857711
    assert 'FileNotFoundError' in receipt['harness_diagnostic']
    state=read(LEDGER/'process-budget.json')
    assert state['invocations_reserved']==1 and state['qualification_status']=='preflight_pending'
    assert state['cpu_seconds_charged']==123.0 and state['wall_seconds_charged']==123.0
    events=[json.loads(line) for line in (LEDGER/'process-events.jsonl').read_text().splitlines()]
    assert [e['run_id'] for e in events if e.get('event')=='reserved']==['preflight-runner']
    assert not any(e.get('run_id','').startswith('campaign-') for e in events)
    target_artifacts={a['id']:a for a in prog['artifacts'] if a['role'] in {'training','assessment'}}
    for a in target_artifacts.values(): assert sha(a['path'])==a['sha256']
    for a in prog['artifacts']:
        if a['id'].startswith('manifest-') and a['id'] not in {'manifest-verifier','manifest-scorer','manifest-aggregator'}:
            manifest=read(a['path'])
            assert 'assessment' not in json.dumps(manifest).lower()
    old=read(ROOT/'research/rank_aware_lm_fallback_20261128/admission-v3/target-run-status.json')
    assert old['ad_hoc_target_run_count']==1 and old['official_target_run_count']==0
    synthetic=read(STUDY/'synthetic-rehearsal-final/paired-report.json')
    assert synthetic['paired_recovery']['affine']['gains']==0
    assert synthetic['paired_recovery']['affine']['ties']==1
    assert synthetic['paired_recovery']['affine']['losses']==0
    commands=read(STUDY/'synthetic-rehearsal-final/pipeline-commands.json')
    assert any('verifier' in ' '.join(c['argv']) and c['exit_code']==1 for c in commands)
    assert any('aggregator' in ' '.join(c['argv']) and c['exit_code']==0 for c in commands)
    print('evidence consistency passed: 0 target searches; 1 failed synthetic preflight reservation; 1 prior seed-91001 study search preserved')
if __name__=='__main__': main()
