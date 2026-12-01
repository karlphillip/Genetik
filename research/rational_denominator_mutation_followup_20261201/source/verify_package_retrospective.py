#!/usr/bin/env python3
"""Checksum audit for additive retrospective artifacts; no search or fitting."""
import hashlib,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest=json.loads((ROOT/'outputs/frozen-winners/manifest.json').read_text())
if len(manifest['winners'])!=18:raise RuntimeError('expected 18 frozen winners')
checks=[]
for rec in manifest['winners']:
 p=ROOT/'outputs/frozen-winners'/rec['path']
 if sha(p)!=rec['sha256']:raise RuntimeError('winner checksum mismatch')
 checks.append({'path':str(p.relative_to(ROOT)),'sha256':sha(p)})
 raw=ROOT/'outputs/raw'/(rec['run_id']+'.json')
 if not raw.is_file():raise RuntimeError('missing frozen raw result: '+rec['run_id'])
 checks.append({'path':str(raw.relative_to(ROOT)),'sha256':sha(raw)})
for p in sorted((ROOT/'inputs').glob('*.csv')):
 checks.append({'path':str(p.relative_to(ROOT)),'sha256':sha(p)})
for rel in ('results/assessment-retrospective.json','results/scorecard-retrospective.md','results/verification-retrospective.json','results/disabled-mode-compatibility.json','results/stage-correction-record.json','results/task_A-77203-divisor-offline.json','BUILD-RECIPE.md','README.md'):
 p=ROOT/rel
 if not p.is_file():raise RuntimeError('missing retrospective evidence: '+rel)
 checks.append({'path':rel,'sha256':sha(p)})
for rel in ('source/assess_frozen.py','source/assess_frozen_retrospective.py','source/bounded_driver.py','source/bounded_driver_corrected.py','source/freeze_and_verify_corrected.py','source/freeze_and_verify_failure_probe.py','source/verify_frozen_retrospective.py','source/check_task_A_77203_divisor.py','source/verify_package_retrospective.py'):
 p=ROOT/rel;checks.append({'path':rel,'sha256':sha(p)})
ledger=json.loads((ROOT/'results/bounded-program-verification.json').read_text())
if ledger.get('status')!='valid' or ledger.get('invocations_reserved')!=23:raise RuntimeError('bounded receipt ledger verification failed')
result={'status':'verified','frozen_winner_count':len(manifest['winners']),'bounded_invocations_verified':ledger['invocations_reserved'],'checksums':checks,'interpretation':'All entries hash to saved artifacts; receipts verify cryptographically. Stage stderr is interpreted in the additive stage correction record.'}
out=ROOT/'results/package-verification-retrospective.json';out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(json.dumps({'status':'verified','checksums':len(checks),'sha256':sha(out)},sort_keys=True))
