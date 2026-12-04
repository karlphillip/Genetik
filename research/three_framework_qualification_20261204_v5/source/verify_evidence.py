#!/usr/bin/env python3
"""Read-only additive verifier for the committed synthetic qualification evidence."""
import hashlib,importlib.util,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];STUDY=ROOT/'research/three_framework_qualification_20261204_v3'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    manifest=STUDY/'results/evidence-manifest.sha256';fail=[];checked=0
    for line in manifest.read_text().splitlines():
        expected,rel=line.split('  ',1);p=STUDY/rel
        if not p.is_file() or sha(p)!=expected:fail.append('checksum:'+rel)
        checked+=1
    module_spec=importlib.util.spec_from_file_location('frozen_qual_assessor',STUDY/'source/assess.py');assess=importlib.util.module_from_spec(module_spec);module_spec.loader.exec_module(assess)
    winners={r['run_id']:r for r in (json.loads(s) for s in (STUDY/'outputs/frozen-winners.jsonl').read_text().splitlines() if s)}
    scores={r['run_id']:r for r in (json.loads(s) for s in (STUDY/'outputs/assessment.jsonl').read_text().splitlines() if s)}
    for rid,row in winners.items():
        if row.get('native_result',{}).get('run_id')!=rid:fail.append('identity:'+rid)
        fresh=assess.score_record(row,STUDY/'inputs'/('sinusoid-training.csv' if row['task']=='synthetic_sinusoid' else 'rational-training.csv'),STUDY/'inputs'/('sinusoid-heldout.csv' if row['task']=='synthetic_sinusoid' else 'rational-heldout.csv'))
        saved=scores.get(rid,{})
        if fresh.get('normalized_heldout_rmse')!=saved.get('normalized_heldout_rmse'):fail.append('score:'+rid)
        if fresh.get('native_prediction_check')!=saved.get('native_prediction_check'):fail.append('prediction:'+rid)
    p=subprocess.run([sys.executable,str(ROOT/'scripts/research_execution.py'),'verify-program','--protocol-dir',str(STUDY/'frozen-program')],cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    try:bounded=json.loads(p.stdout)
    except Exception:bounded={}
    if p.returncode!=0 or bounded.get('status')!='valid':fail.append('bounded-package-integrity')
    result={'status':'passed' if not fail else 'failed','manifest_entries_checked':checked,'winner_scores_recomputed':len(winners),'bounded_program_status':bounded.get('status'),'failures':fail}
    print(json.dumps(result,sort_keys=True));return 0 if not fail else 1
if __name__=='__main__':sys.exit(main())
