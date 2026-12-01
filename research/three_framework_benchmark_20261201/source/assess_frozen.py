#!/usr/bin/env python3
"""Independent post-freeze scorer; this file is SHA-pinned before target execution."""
import ast,csv,hashlib,json
from pathlib import Path
import numpy as np
import sympy as sp
ROOT=Path(__file__).resolve().parents[1]
X=sp.Symbol('x0',real=True)
TARGETS={'rational':(1+sp.Rational(7,10)*X)/(2-sp.Rational(3,10)*X+sp.Rational(2,5)*X**2), 'mixed':(1+sp.Rational(7,10)*X)/(2-sp.Rational(3,10)*X+sp.Rational(2,5)*X**2)+sp.Rational(35,100)*sp.sin(sp.Rational(14,10)*X-sp.Rational(2,10))}
BINOPS={ast.Add:lambda a,b:a+b,ast.Sub:lambda a,b:a-b,ast.Mult:lambda a,b:a*b,ast.Div:lambda a,b:a/b,ast.Pow:lambda a,b:a**b}
FUNCS={'sin':np.sin,'exp':np.exp,'log':np.log,'ln':np.log}
SYM_FUNCS={'sin':sp.sin,'exp':sp.exp,'log':sp.log,'ln':sp.log}
def readcsv(p):
 with p.open(newline='') as f:r=list(csv.DictReader(f))
 names=[k for k in r[0] if k!='y'];return np.array([[float(z[n]) for n in names] for z in r],dtype=np.float64),np.array([float(z['y']) for z in r],dtype=np.float64)
def count_nodes(n):
 if isinstance(n,ast.Expression):return count_nodes(n.body)
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):return 1
 if isinstance(n,ast.Name) and n.id.startswith('x') and n.id[1:].isdigit():return 1
 if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):return count_nodes(n.operand) if isinstance(n.operand,ast.Constant) else 1+count_nodes(n.operand)
 if isinstance(n,ast.BinOp) and type(n.op) in BINOPS:return 1+count_nodes(n.left)+count_nodes(n.right)
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in FUNCS and len(n.args)==1 and not n.keywords:return 1+count_nodes(n.args[0])
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2:return 1+count_nodes(n.args[0])+count_nodes(n.args[1])
 raise ValueError(f'unsupported expression syntax {ast.dump(n)}')
def eval_ast(n,x):
 if isinstance(n,ast.Expression):return eval_ast(n.body,x)
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):return np.full(len(x),float(n.value))
 if isinstance(n,ast.Name) and n.id.startswith('x') and n.id[1:].isdigit():return x[:,int(n.id[1:])]
 if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
  v=eval_ast(n.operand,x);return -v if isinstance(n.op,ast.USub) else v
 if isinstance(n,ast.BinOp) and type(n.op) in BINOPS:return BINOPS[type(n.op)](eval_ast(n.left,x),eval_ast(n.right,x))
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in FUNCS and len(n.args)==1 and not n.keywords:return FUNCS[n.func.id](eval_ast(n.args[0],x))
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2:return eval_ast(n.args[0],x)**float(ast.literal_eval(n.args[1]))
 raise ValueError(f'unsupported syntax {ast.dump(n)}')
def sym_ast(n,divs,ops):
 if isinstance(n,ast.Expression):return sym_ast(n.body,divs,ops)
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):return sp.Rational(str(n.value))
 if isinstance(n,ast.Name) and n.id=='x0':return X
 if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
  z=sym_ast(n.operand,divs,ops);return z if isinstance(n.op,ast.UAdd) else -z
 if isinstance(n,ast.BinOp) and type(n.op) in BINOPS:
  l=sym_ast(n.left,divs,ops);r=sym_ast(n.right,divs,ops);ops.add(type(n.op).__name__)
  if isinstance(n.op,ast.Div):divs.append(r)
  return BINOPS[type(n.op)](l,r)
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in SYM_FUNCS and len(n.args)==1 and not n.keywords:
  ops.add(n.func.id);return SYM_FUNCS[n.func.id](sym_ast(n.args[0],divs,ops))
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2:
  ops.add('powi');return sym_ast(n.args[0],divs,ops)**sp.Rational(str(ast.literal_eval(n.args[1])))
 raise ValueError(f'unsupported symbolic syntax {ast.dump(n)}')
def domain_check(expr):
 try:
  tree=ast.parse(expr.replace('^','**'),mode='eval');divs=[];ops=set();symbolic=sym_ast(tree,divs,ops);mins=[]
  for d in divs:
   poly=sp.Poly(d,X);roots=poly.count_roots(sp.Rational(-1),sp.Rational(1));grid=np.linspace(-1,1,10001);fn=sp.lambdify(X,d,'numpy');vals=np.asarray(fn(grid),dtype=float);mn=float(np.min(np.abs(vals)));mins.append(mn)
   if roots:return {'status':'invalid','divisor_min_abs_sampled':mins,'reason':'source divisor has a root on [-1,1]'},symbolic,ops
  return {'status':'valid' if divs and all(m>1e-14 for m in mins) else ('valid_no_divisors' if not divs else 'uncertain'),'divisor_min_abs_sampled':mins,'reason':'source polynomial divisors have no closed-interval roots' if divs else 'no division nodes'},symbolic,ops
 except Exception as e:return {'status':'uncertain','reason':f'{type(e).__name__}: {e}'},None,set()
def assess(rec):
 expr=rec.get('expression');result={**rec}
 if not expr:return {**result,'assessment':{'status':'missing_candidate'}}
 try:
  tree=ast.parse(expr.replace('^','**'),mode='eval');nodes=count_nodes(tree);dom,symbolic,ops=domain_check(expr)
  xt,yt=readcsv(ROOT/'inputs'/f"{rec['task']}-training.csv");xh,yh=readcsv(ROOT/'inputs'/f"{rec['task']}-heldout.csv")
  with np.errstate(all='ignore'):pt=np.asarray(eval_ast(tree,xt),dtype=float);ph=np.asarray(eval_ast(tree,xh),dtype=float)
  grid=np.linspace(-1,1,10001).reshape(-1,1)
  with np.errstate(all='ignore'):pg=np.asarray(eval_ast(tree,grid),dtype=float)
  valid=np.isfinite(ph).all() and np.isfinite(pt).all();whole_valid=np.isfinite(pg).all();rmse=float(np.sqrt(np.mean((ph-yh)**2))) if valid else None;train_rms=float(np.sqrt(np.mean(yt**2)));norm=rmse/max(1.0,train_rms) if rmse is not None else None
  exact='unresolved'
  if symbolic is not None and dom['status']=='valid':exact='proved' if sp.simplify(symbolic-TARGETS[rec['task']])==0 else 'not_proved'
  structure={'division_present':'Div' in ops,'sin_present':'sin' in ops,'operator_names':sorted(ops),'classification':'uncertain'}
  if exact=='proved':structure['classification']='exact_target_structure'
  elif rec['task']=='rational' and structure['division_present']:structure['classification']='rational_family_recognized'
  elif rec['task']=='mixed' and structure['division_present'] and structure['sin_present']:structure['classification']='mixed_family_recognized'
  result['assessment']={'status':'scored','heldout_rmse':rmse,'training_target_rms':train_rms,'heldout_normalized_rmse_rmse_over_max_1_training_rms':norm,'recovered':bool(norm is not None and norm<=1e-6),'threshold':1e-6,'common_expression_nodes':nodes,'domain':dom,'finite_on_train_and_heldout':bool(valid),'whole_domain_prediction_validity':('sampled_valid_on_10001_point_grid' if whole_valid and dom['status'] in ('valid','valid_no_divisors') else ('invalid' if dom['status']=='invalid' or not whole_valid else 'uncertain')),'exact_equivalence':exact,'structural_recovery':structure}
  return result
 except Exception as e:return {**result,'assessment':{'status':'unscorable','error':f'{type(e).__name__}: {e}'}}
def main():
 p=ROOT/'outputs'/'frozen-winners.jsonl';out=ROOT/'outputs'/'assessment.jsonl';rows=[json.loads(s) for s in p.read_text().splitlines() if s];ass=[assess(r) for r in rows];out.write_text(''.join(json.dumps(a,sort_keys=True,allow_nan=False)+'\n' for a in ass));print(json.dumps({'rows':len(ass),'assessment_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'output':str(out)}))
if __name__=='__main__':main()
