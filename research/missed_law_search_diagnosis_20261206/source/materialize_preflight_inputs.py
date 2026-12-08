#!/usr/bin/env python3
"""Materialize controller manifests and synthetic files from the frozen spec."""
import hashlib,json,sys
from pathlib import Path

root=Path(__file__).resolve().parents[1]
proto=json.loads((root/'plan/bounded-program-protocol.json').read_text())
spec_path=Path(next(a['path'] for a in proto['artifacts'] if a['id']=='synthetic-preflight-spec'))
spec=json.loads(spec_path.read_text())
frozen=Path(sys.argv[1]).resolve(); inputs=frozen/'inputs'; inputs.mkdir(parents=True,exist_ok=True)
work=root/'outputs/qualification/materialized'; work.mkdir(parents=True,exist_ok=True)
def canon(v): return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def sha(b): return hashlib.sha256(b).hexdigest()
controls={}
for c in spec['controls']:
    row={'id':c['id'],'training':{},'assessment':{}}
    for role in ('training','assessment'):
        fixture=c[role]; payload={'control_id':c['id'],'role':role,'rows':fixture['synthetic_rows']}
        data=canon(payload)+b'\n'; path=work/f'{fixture["id"]}.json';path.write_bytes(data)
        row[role]={'id':fixture['id'],'path':str(path.resolve()),'sha256':sha(data)}
    controls[c['id']]=row
runs=spec['runs']
runner_runs=[]
for r in runs:
    train=controls[r['control_id']]['training']
    runner_runs.append({k:r[k] for k in ('run_id','control_id','method','seed')}|{'training_artifact':train['id']})
runner_controls=[{'id':cid,'training':c['training']} for cid,c in controls.items()]
scorer_controls=[{'id':cid,**c} for cid,c in controls.items()]
pre_id=spec['preflight_id']
write=lambda name,obj:(inputs/name).write_bytes(canon(obj)+b'\n')
write('preflight-runner.json',{'schema':1,'preflight_id':pre_id,'controls':runner_controls,'runs':runner_runs})
write('preflight-verifier.json',{'schema':1,'preflight_id':pre_id,'controls':scorer_controls,'runs':runs})
write('preflight-scorer.json',{'schema':1,'preflight_id':pre_id,'controls':scorer_controls,'runs':runs})
write('preflight-aggregator.json',{'schema':1,'preflight_id':pre_id,'runs':[{k:r[k] for k in ('run_id','control_id','method','seed')} for r in runs]})
write('preflight-assessment.json',{})
record={'preflight_id':pre_id,'spec_sha256':sha(spec_path.read_bytes()),'controller_inputs':{},'synthetic_files':{}}
for p in sorted(inputs.glob('preflight-*.json')):record['controller_inputs'][p.name]=sha(p.read_bytes())
for p in sorted(work.glob('*.json')):record['synthetic_files'][p.name]=sha(p.read_bytes())
(root/'outputs/qualification/materialized-inputs-manifest.json').write_bytes(canon(record)+b'\n')
print(json.dumps(record,sort_keys=True))
