#!/usr/bin/env python3
"""Corrected stage adapter; propagates child verifier failures to its caller."""
import json,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
SCRIPTS={'verification':'freeze_and_verify_failure_probe.py','scoring':'assess_frozen_retrospective.py','aggregation':'aggregate_retrospective.py','recovery':'verify_final.py'}
def main():
    cfg=json.loads(sys.argv[1]);stage=cfg['stage']
    if stage not in SCRIPTS:raise ValueError('unsupported corrected stage')
    script=ROOT/'source'/SCRIPTS[stage];argv=[sys.executable,str(script)]
    if cfg.get('test_verifier_failure'):
        argv.append('--test-failure')
    proc=subprocess.run(argv,text=True,capture_output=True,timeout=cfg.get('stage_timeout',30),check=False)
    if proc.stdout:print(proc.stdout,end='')
    if proc.stderr:print(proc.stderr,file=sys.stderr,end='')
    return proc.returncode
if __name__=='__main__':sys.exit(main())
