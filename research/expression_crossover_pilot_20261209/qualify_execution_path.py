#!/usr/bin/env python3
"""Disposable synthetic end-to-end check of the actual CLI capture/scorer path."""
import base64,csv,hashlib,json,math,pathlib,subprocess,sys,tempfile
HERE=pathlib.Path(__file__).resolve().parent
PILOT=pathlib.Path('/home/karlphillip/workspaces/primeResearcher/Genetik/out/worktrees/expression-crossover-pilot-20261209')
FIX=PILOT/'research/expression_crossover_pilot_20261209/fixtures'
BIN=PILOT/'build/review/genetik_regression_search';EVAL=PILOT/'build/review/genetik_regression_evaluate'

def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def write(p,x):pathlib.Path(p).write_bytes(canon(x)+b'\n')
def run(a,cwd):
 p=subprocess.run([sys.executable,'-B',str(HERE/'pipeline_stage.py'),*a],cwd=cwd,text=True,capture_output=True)
 if p.returncode:raise RuntimeError(p.stderr+'\n'+p.stdout)
 return p.stdout

def main():
 with tempfile.TemporaryDirectory(prefix='crossover-qualified-path-') as td:
  root=pathlib.Path(td);train=(FIX/'t01-train.csv').read_bytes();held=(FIX/'t01-heldout.csv').read_bytes()
  train_id='qualification-training-t01';held_id='qualification-assessment-t01'
  train_sha=hashlib.sha256(train).hexdigest();held_sha=hashlib.sha256(held).hexdigest()
  bundle=root/'training-bundle.json';write(bundle,{'artifacts':[{'id':train_id,'sha256':train_sha,'content_base64':base64.b64encode(train).decode()}]})
  heldbundle=root/'assessment-bundle.json';write(heldbundle,{'artifacts':[{'id':held_id,'sha256':held_sha,'content_base64':base64.b64encode(held).decode()}]})
  runid='synthetic-path-qualification';rundir=root/runid;rundir.mkdir();outdir=rundir/'outputs';outdir.mkdir()
  candidate=outdir/'candidate_outputs.json';receipt=rundir/'receipt.json'
  runrow={'run_id':runid,'control_id':'t01','method':'ordinary','seed':202612101,'task_id':'t01','arm':'baseline','dimensions':2,
    'training_artifact':train_id,'training_sha256':train_sha,'training_path':str(FIX/'t01-train.csv'),
    'candidate_path':str(candidate),'receipt_path':str(receipt),'assessment_artifact':held_id,'assessment_sha256':held_sha}
  manifest=root/'runner-manifest.json';write(manifest,{'mode':'campaign','runs':[runrow]})
  cwd=rundir
  run(['runner','--manifest',str(manifest),'--training-bundle',str(bundle),'--output',str(candidate),'--binary',str(BIN)],cwd)
  row=json.loads(candidate.read_bytes())[0]
  if row['training_mse']>1e-14 or row['attribution'] is None:raise AssertionError('actual search did not return selected score and attribution')
  receipt.write_bytes(canon({'status':'completed','output_slots':{'candidate_outputs':{'path':str(candidate),'sha256':sha(candidate)}},'target_cpu_seconds':0.0,'target_wall_seconds':0.0})+b'\n')
  verified=root/'verified.json'
  final_manifest=root/'final-verifier-manifest.json';write(final_manifest,{'mode':'campaign','runs':[runrow]})
  run(['verifier','--manifest',str(final_manifest),'--output',str(verified),'--evaluator',str(EVAL)],root)
  scoremanifest=root/'score-manifest.json';write(scoremanifest,{'mode':'campaign','runs':[runrow]})
  scores=root/'scores.json'
  run(['scorer','--manifest',str(scoremanifest),'--verified-receipts',str(verified),'--assessment-bundle',str(heldbundle),'--output',str(scores),'--evaluator',str(EVAL)],root)
  score=json.loads(scores.read_bytes())[0]
  if score['status']!='scored' or score['heldout_rows']!=2048:raise AssertionError('public API scorer did not score all held-out rows')
  if not math.isclose(score['training_mse_public_api'],row['training_mse'],rel_tol=1e-12,abs_tol=1e-12):raise AssertionError('public API training score mismatch')
  print(json.dumps({'status':'passed','qualification_only':True,'target_searches':0,
    'synthetic_searches':1,'equation':row['equation'],'candidate_sha256':sha(candidate),
    'verifier_sha256':sha(verified),'scores_sha256':sha(scores),'training_mse':score['training_mse_public_api'],
    'heldout_mse':score['heldout_mse'],'heldout_nrmse':score['heldout_nrmse'],'heldout_rows':score['heldout_rows']},sort_keys=True))
if __name__=='__main__':main()
