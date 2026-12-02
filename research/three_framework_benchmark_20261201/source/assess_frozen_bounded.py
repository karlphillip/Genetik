#!/usr/bin/env python3
"""Bounded post-freeze scorer; deliberately conservative on exact structure."""
import ast,csv,hashlib,json
from pathlib import Path
import numpy as np
import sympy as sp

ROOT=Path(__file__).resolve().parents[1]
TARGETS={'rational':(1+sp.Rational(7,10)*sp.Symbol('x0'))/(2-sp.Rational(3,10)*sp.Symbol('x0')+sp.Rational(2,5)*sp.Symbol('x0')**2)}
X=sp.Symbol('x0',real=True)
BINOPS={ast.Add:lambda a,b:a+b,ast.Sub:lambda a,b:a-b,ast.Mult:lambda a,b:a*b,ast.Div:lambda a,b:a/b,ast.Pow:lambda a,b:a**b}
FUNCS={'sin':np.sin,'exp':np.exp,'log':np.log,'ln':np.log}
def readcsv(p):
 with p.open(newline='') as f:r=list(csv.DictReader(f))
 names=[k for k in r[0] if k!='y'];return np.array([[float(z[n]) for n in names] for z in r]),np.array([float(z['y']) for z in r])
def node_count(n):
 if isinstance(n,ast.Expression):return node_count(n.body)
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):return 1
 if isinstance(n,ast.Name) and n.id.startswith('x') and n.id[1:].isdigit():return 1
 if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):return 1+node_count(n.operand)
 if isinstance(n,ast.BinOp) and type(n.op) in BINOPS:return 1+node_count(n.left)+node_count(n.right)
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in FUNCS and len(n.args)==1 and not n.keywords:return 1+node_count(n.args[0])
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2:return 1+node_count(n.args[0])+node_count(n.args[1])
 raise ValueError(f'unsupported expression: {ast.dump(n)}')
def ev(n,x):
 if isinstance(n,ast.Expression):return ev(n.body,x)
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):return np.full(len(x),float(n.value))
 if isinstance(n,ast.Name) and n.id.startswith('x') and n.id[1:].isdigit():return x[:,int(n.id[1:])]
 if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
  v=ev(n.operand,x);return -v if isinstance(n.op,ast.USub) else v
 if isinstance(n,ast.BinOp) and type(n.op) in BINOPS:return BINOPS[type(n.op)](ev(n.left,x),ev(n.right,x))
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in FUNCS and len(n.args)==1 and not n.keywords:return FUNCS[n.func.id](ev(n.args[0],x))
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2:return ev(n.args[0],x)**float(ast.literal_eval(n.args[1]))
 raise ValueError(f'unsupported expression: {ast.dump(n)}')
def contains_call(n):return isinstance(n,ast.Call) or any(contains_call(c) for c in ast.iter_child_nodes(n))
def divisors(n):
 if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Div):yield n.right
 for c in ast.iter_child_nodes(n):yield from divisors(c)
def sym_poly(n):
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):return sp.Rational(str(n.value))
 if isinstance(n,ast.Name) and n.id=='x0':return X
 if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
  z=sym_poly(n.operand);return -z if isinstance(n.op,ast.USub) else z
 if isinstance(n,ast.BinOp) and type(n.op) in BINOPS:return BINOPS[type(n.op)](sym_poly(n.left),sym_poly(n.right))
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2:return sym_poly(n.args[0])**int(ast.literal_eval(n.args[1]))
 raise ValueError('non-polynomial divisor')
def score(r):
 expr=r.get('expression');o=dict(r)
 if not expr:o['assessment']={'status':'missing_candidate'};return o
 try:
  t=ast.parse(expr.replace('^','**'),mode='eval');nodes=node_count(t);xt,yt=readcsv(ROOT/'inputs'/f"{r['task']}-training.csv");xh,yh=readcsv(ROOT/'inputs'/f"{r['task']}-heldout.csv")
  with np.errstate(all='ignore'):pt=np.asarray(ev(t,xt),float);ph=np.asarray(ev(t,xh),float);pg=np.asarray(ev(t,np.linspace(-1,1,10001).reshape(-1,1)),float)
  finite=np.isfinite(pt).all() and np.isfinite(ph).all();rmse=float(np.sqrt(np.mean((ph-yh)**2))) if finite else None;norm=rmse/max(1.,float(np.sqrt(np.mean(yt**2)))) if rmse is not None else None
  ds=[];uncertain=False;invalid=False
  for d in divisors(t):
   if contains_call(d) or any(isinstance(n,ast.BinOp) and isinstance(n.op,ast.Div) for n in ast.walk(d)):
    uncertain=True;continue
   z=sym_poly(d);p=sp.Poly(z,X);root=bool(p.count_roots(-1,1));invalid|=root
   if root:ds.append({'status':'root_on_closed_domain','divisor':ast.unparse(d)})
   else:ds.append({'status':'polynomial_root_free','divisor':ast.unparse(d)})
  domain='invalid' if invalid else ('uncertain' if uncertain else ('valid' if ds else 'valid_no_divisors'))
  calls=[n for n in ast.walk(t) if isinstance(n,ast.Call)];opnames=sorted({n.func.id for n in calls if isinstance(n.func,ast.Name)}|{type(n.op).__name__ for n in ast.walk(t) if isinstance(n,ast.BinOp)})
  structural='uncertain';exact='unresolved'
  if r['task']=='rational' and not calls and domain in ('valid','valid_no_divisors'):
   sy=sym_poly(t.body)
   if sp.cancel(sy-TARGETS['rational'])==0:structural='exact_target_structure';exact='proved'
   else:structural='rational_family_recognized'
  elif r['task']=='rational' and 'Div' in opnames:structural='rational_family_recognized'
  elif r['task']=='mixed' and 'Div' in opnames and 'sin' in opnames:structural='mixed_family_recognized'
  o['assessment']={'status':'scored','heldout_rmse':rmse,'training_target_rms':float(np.sqrt(np.mean(yt**2))),'heldout_normalized_rmse_rmse_over_max_1_training_rms':norm,'recovered':bool(norm is not None and norm<=1e-6),'threshold':1e-6,'common_expression_nodes':nodes,'domain':{'status':domain,'source_divisors':ds,'reason':'exact polynomial divisor roots checked; function-containing divisors remain uncertain' if uncertain else 'all polynomial source divisors checked on closed [-1,1]'},'finite_on_train_and_heldout':bool(finite),'whole_domain_prediction_validity':'sampled_finite_on_10001_points' if np.isfinite(pg).all() and domain in ('valid','valid_no_divisors') else ('invalid' if not np.isfinite(pg).all() or domain=='invalid' else 'uncertain'),'exact_equivalence':exact,'structural_recovery':{'classification':structural,'operator_names':opnames}}
 except Exception as e:o['assessment']={'status':'unscorable','error':f'{type(e).__name__}: {e}'}
 return o
def main():
 src=ROOT/'outputs/frozen-winners.jsonl';rows=[json.loads(s) for s in src.read_text().splitlines() if s];res=[score(r) for r in rows];out=ROOT/'outputs/assessment-bounded-v2.jsonl';out.write_text(''.join(json.dumps(a,sort_keys=True,allow_nan=False)+'\n' for a in res));print(json.dumps({'rows':len(res),'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'assessment_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'output':str(out)}))
if __name__=='__main__':main()
