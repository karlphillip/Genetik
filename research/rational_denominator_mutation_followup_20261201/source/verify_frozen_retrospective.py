#!/usr/bin/env python3
"""Additive verifier for the already-frozen winner snapshots; runs no fitter."""
import ast,csv,hashlib,json,math,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ev(s,x):
 def walk(n):
  if isinstance(n,ast.Expression):return walk(n.body)
  if isinstance(n,ast.Name) and n.id=='x0':return x
  if isinstance(n,ast.Constant) and type(n.value) in (int,float):return float(n.value)
  if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):return -walk(n.operand)
  if isinstance(n,ast.BinOp):
   a,b=walk(n.left),walk(n.right)
   if type(n.op) not in (ast.Add,ast.Sub,ast.Mult,ast.Div):raise ValueError('unsupported binary op')
   return {ast.Add:lambda:a+b,ast.Sub:lambda:a-b,ast.Mult:lambda:a*b,ast.Div:lambda:a/b}[type(n.op)]()
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
   if n.func.id in ('sin','exp') and len(n.args)==1 and not n.keywords:
    a=walk(n.args[0]);return math.sin(a) if n.func.id=='sin' else math.exp(a)
   if n.func.id=='powi' and len(n.args)==2 and not n.keywords:return walk(n.args[0])**int(walk(n.args[1]))
   raise ValueError(f'unsupported operator/arity {n.func.id}/{len(n.args)}')
  raise ValueError('unsupported syntax '+type(n).__name__)
 return walk(ast.parse(s,mode='eval'))
manifest=json.loads((ROOT/'outputs/frozen-winners/manifest.json').read_text());out=[]
for rec in manifest['winners']:
 p=ROOT/'outputs/frozen-winners'/rec['path'];d=json.loads(p.read_text());eq=d.get('equation')
 if sha(p)!=rec['sha256']:raise RuntimeError('frozen winner checksum mismatch')
 task=rec['run_id'].split('-')[0]
 with (ROOT/'inputs'/f'{task}-training.csv').open(newline='') as f:rows=list(csv.DictReader(f))
 if eq:
  mse=sum((ev(eq,float(r['x0']))-float(r['y']))**2 for r in rows)/len(rows)
  expected=d.get('training_mse')
  if expected is None and d.get('training_sse') is not None:expected=d['training_sse']/len(rows)
  if expected is not None and not math.isclose(mse,expected,rel_tol=1e-10,abs_tol=1e-12):raise RuntimeError(f'train MSE mismatch {rec["run_id"]}')
 out.append({'run_id':rec['run_id'],'winner_sha256':rec['sha256'],'training_status':'verified' if eq else 'not_checkable'})
result={'frozen_count':len(out),'verified_count':sum(x['training_status']=='verified' for x in out),'verification':out,'historical_stage_receipts':'The originally pinned final stages did not surface their subprocess failures; this additive verifier ran directly on frozen snapshots.'}
p=ROOT/'results/verification-retrospective.json';p.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps({'frozen_count':len(out),'verified_count':result['verified_count'],'sha256':sha(p)}))
