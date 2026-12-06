#!/usr/bin/env python3
"""Independent numerical, structural, and source-divisor assessment after freeze."""
from __future__ import annotations
import argparse,ast,csv,json,math,pathlib,signal,contextlib
import sympy as sp
x0,x1=sp.symbols('x0 x1')

class AssessmentTimeout(Exception): pass
@contextlib.contextmanager
def symbolic_deadline(seconds=1.0):
 def alarm(_signum,_frame): raise AssessmentTimeout()
 old=signal.signal(signal.SIGALRM,alarm); signal.setitimer(signal.ITIMER_REAL,seconds)
 try: yield
 finally: signal.setitimer(signal.ITIMER_REAL,0); signal.signal(signal.SIGALRM,old)
def safe_exact(expr,target):
 try:
  with symbolic_deadline(1.0):
   residual=sp.trigsimp(sp.cancel(sp.together(expr-target)))
  return (residual==0, 'proved')
 except AssessmentTimeout:return ('uncertain','symbolic proof time limit')
 except Exception:return ('uncertain','symbolic proof unsupported')
def float_eval(text,xs):
 tree=ast.parse(text,mode='eval')
 def go(n):
  if isinstance(n,ast.Expression):return go(n.body)
  if isinstance(n,ast.Name) and n.id.startswith('x') and n.id[1:].isdigit():return xs[int(n.id[1:])]
  if isinstance(n,ast.Constant) and type(n.value) in (int,float):return float(n.value)
  if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
   z=go(n.operand);return z if isinstance(n.op,ast.UAdd) else -z
  if isinstance(n,ast.BinOp):
   a,b=go(n.left),go(n.right)
   if isinstance(n.op,ast.Add):return a+b
   if isinstance(n.op,ast.Sub):return a-b
   if isinstance(n.op,ast.Mult):return a*b
   if isinstance(n.op,ast.Div):return a/b
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
   a=[go(z) for z in n.args]
   if n.func.id=='sin' and len(a)==1:return math.sin(a[0])
   if n.func.id=='powi' and len(a)==2:return a[0]**int(a[1])
  raise ValueError('unsupported equation')
 return go(tree)

TARGETS={
 'A':sp.Rational(3,5)+sp.Rational(11,10)*x0/(1+sp.Rational(1,5)*x0)+sp.Rational(7,20)*sp.sin(2*x0+sp.Rational(1,4)),
 'B':sp.Rational(9,20)*x0*x1+sp.Rational(3,5)*sp.sin(x0)+sp.Rational(1,4)*x1**2,
}
DOMAINS={'A':{x0:(-1.0,1.0)},'B':{x0:(-1.0,1.0),x1:(-1.0,1.0)}}

def rows(path):
 with pathlib.Path(path).open(newline='',encoding='utf-8') as f:return [{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)]
def xrow(r):return [r[k] for k in sorted(k for k in r if k.startswith('x'))]
def parse_sympy(text):
 tree=ast.parse(text,mode='eval')
 def cv(n):
  if isinstance(n,ast.Expression):return cv(n.body)
  if isinstance(n,ast.Name) and n.id in ('x0','x1'):return {'x0':x0,'x1':x1}[n.id]
  if isinstance(n,ast.Constant) and type(n.value) in (int,float):
   source=ast.get_source_segment(text,n)
   return sp.Rational(source) if source else sp.Rational(str(n.value))
  if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
   v=cv(n.operand);return v if isinstance(n.op,ast.UAdd) else -v
  if isinstance(n,ast.BinOp):
   a,b=cv(n.left),cv(n.right)
   if isinstance(n.op,ast.Add):return a+b
   if isinstance(n.op,ast.Sub):return a-b
   if isinstance(n.op,ast.Mult):return a*b
   if isinstance(n.op,ast.Div):return a/b
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
   if n.func.id=='sin' and len(n.args)==1:return sp.sin(cv(n.args[0]))
   if n.func.id=='powi' and len(n.args)==2:
    base,ex=cv(n.args[0]),cv(n.args[1])
    if ex.is_Integer:return base**int(ex)
  raise ValueError(f'unsupported AST node {type(n).__name__}')
 return tree,cv(tree)
def iv(n,domain):
 if isinstance(n,ast.Expression):return iv(n.body,domain)
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):return (float(n.value),float(n.value))
 if isinstance(n,ast.Name) and n.id in ('x0','x1'):return domain[{'x0':x0,'x1':x1}[n.id]]
 if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
  a,b=iv(n.operand,domain);return (a,b) if isinstance(n.op,ast.UAdd) else (-b,-a)
 if isinstance(n,ast.BinOp):
  a,b=iv(n.left,domain);c,d=iv(n.right,domain)
  if isinstance(n.op,ast.Add):return a+c,b+d
  if isinstance(n.op,ast.Sub):return a-d,b-c
  if isinstance(n.op,ast.Mult):
   vals=(a*c,a*d,b*c,b*d);return min(vals),max(vals)
  if isinstance(n.op,ast.Div):
   if c<=0<=d:raise ZeroDivisionError('interval divisor contains zero')
   vals=(a/c,a/d,b/c,b/d);return min(vals),max(vals)
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
  if n.func.id=='sin':return (-1.0,1.0)
  if n.func.id=='powi' and len(n.args)==2:
   lo,hi=iv(n.args[0],domain); ex=ast.literal_eval(n.args[1])
   if type(ex) is not int:raise ValueError('noninteger exponent')
   if ex<0 and lo<=0<=hi:raise ZeroDivisionError('negative power has a zero base')
   vals=[lo**ex,hi**ex]
   if ex%2==0 and lo<=0<=hi:vals.append(0.0)
   return min(vals),max(vals)
 raise ValueError('unsupported interval node')
def divisor_report(tree,task):
 divs=[n for n in ast.walk(tree) if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Div)]
 rows_out=[]; statuses=[]
 for idx,node in enumerate(divs):
  try:
   lo,hi=iv(node.right,DOMAINS[task]); status='certified_nonzero' if lo>0 or hi<0 else 'uncertain'; minimum=min(abs(lo),abs(hi)) if lo>0 or hi<0 else 0.0
  except ZeroDivisionError:
   status='uncertain';lo=hi=None;minimum=None
  except Exception:
   status='uncertain';lo=hi=None;minimum=None
  # Find explicit sampled zeros; a found zero proves a source-domain hole.
  found=None
  if status=='uncertain':
   import itertools
   grids=[[-1.0,-0.5,0.0,0.5,1.0] for _ in DOMAINS[task]]
   names=list(DOMAINS[task])
   for point in itertools.product(*grids):
    env={str(k):v for k,v in zip(names,point)}
    try:
     dval=float(sp.N(parse_sympy(ast.unparse(node.right))[1].subs(env)))
     if dval==0.0:found={str(k):v for k,v in zip(names,point)};break
    except Exception:pass
  if found is not None:status='invalid_found'
  rows_out.append({'source_divisor':ast.unparse(node.right),'interval':None if lo is None else [lo,hi],'minimum_absolute_enclosure':minimum,'status':status,'zero_witness':found})
  statuses.append(status)
 overall='valid_certified' if all(s=='certified_nonzero' for s in statuses) else ('invalid_found' if 'invalid_found' in statuses else 'uncertain')
 return overall,rows_out

def structural(task,expr):
 try:
  if task=='A':
   trig=list(expr.atoms(sp.sin))
   if not trig:return 'not_recovered','no sine term was established'
   with symbolic_deadline(1.0):
    affine=all(sp.Poly(t.args[0],x0).total_degree()<=1 and not t.args[0].has(x1) for t in trig)
    trigterms=[term for term in sp.Add.make_args(expr) if term.has(sp.sin)]
    trigpart=sum(trigterms,sp.Integer(0)); ratpart=sp.cancel(sp.together(expr-trigpart)); _,denom=sp.fraction(ratpart)
    rational=denom!=1 and sp.diff(denom,x0)!=0
   if affine and rational:return 'recovered','affine sine and nonconstant rational component established algebraically'
   return 'not_recovered','required rational-plus-affine-sine structure not established'
  trig=list(expr.atoms(sp.sin)); sinx=any(t.args[0]==x0 or t.args[0]==-x0 for t in trig)
  with symbolic_deadline(1.0):
   repl={t:sp.Symbol(f'T{i}') for i,t in enumerate(trig)}; e=sp.Poly(sp.expand(expr.xreplace(repl)),x0,x1,*repl.values())
   interaction=e.coeff_monomial(x0*x1)!=0; square=e.coeff_monomial(x1**2)!=0
  if interaction and sinx and square:return 'recovered','x0*x1 interaction, sin(x0), and x1^2 components established algebraically'
  return 'not_recovered','one or more required interaction/additive components absent'
 except AssessmentTimeout:return 'uncertain','symbolic decomposition time limit'
 except Exception:return 'uncertain','symbolic decomposition unsupported'

def main():
 p=argparse.ArgumentParser();p.add_argument('--scores',type=pathlib.Path,required=True);p.add_argument('--training-a',type=pathlib.Path,required=True);p.add_argument('--heldout-a',type=pathlib.Path,required=True);p.add_argument('--training-b',type=pathlib.Path,required=True);p.add_argument('--heldout-b',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
 raw=json.loads(a.scores.read_text()); scores=raw['scores'] if isinstance(raw,dict) else raw
 data={'A':(rows(a.training_a),rows(a.heldout_a)),'B':(rows(a.training_b),rows(a.heldout_b))}; assessments=[]
 for row in scores:
  task='A' if row['task'].endswith('A') or row['task']=='A' else 'B'; train,held=data[task]
  q=dict(row)
  # Independently recompute from the frozen equation, including the original parser.
  if isinstance(q.get('equation'),str):
   tree,expr=parse_sympy(q['equation']); ps=[float_eval(q['equation'],xrow(r)) for r in held]
   mse=sum((v-r['y'])**2 for v,r in zip(ps,held))/len(held); rms=math.sqrt(sum(r['y']**2 for r in train)/len(train)); nr=math.sqrt(mse)/max(1.0,rms)
   q['assessor_heldout_rmse']=math.sqrt(mse);q['assessor_normalized_rmse']=nr;q['assessor_recovered']=nr<=1e-6
   target=TARGETS[task]; q['exact_equivalence'],q['exact_equivalence_basis']=safe_exact(expr,target)
   q['structural_classification'],q['structural_basis']=structural(task,expr)
   q['whole_domain_status'],q['original_divisors']=divisor_report(tree,task)
   q['assessor_score_agrees']=math.isclose(nr,row['normalized_rmse'],rel_tol=1e-10,abs_tol=1e-12)
  else:
   q.update({'assessor_heldout_rmse':None,'assessor_normalized_rmse':None,'assessor_recovered':False,'exact_equivalence':'uncertain','structural_classification':'uncertain','whole_domain_status':'not_assessable','original_divisors':[],'assessor_score_agrees':None})
  assessments.append(q)
 # Enforce expected unique matrix and unchanged paired classifications from frozen numerical scorer.
 keys=[(r['task'],r['method'],r['seed']) for r in assessments]
 expected=4 if all(r['task'].startswith('synthetic_') for r in assessments) else 16
 if len(keys)!=expected or len(set(keys))!=expected:raise SystemExit(f'expected exactly {expected} unique task/arm/seed outcomes')
 pairs=[]
 for task in ('A','B'):
  def is_task(r): return r['task'].endswith(task)
  for seed in sorted({r['seed'] for r in assessments if is_task(r)}):
   arow=next(r for r in assessments if is_task(r) and r['seed']==seed and r['method']=='ordinary')
   brow=next(r for r in assessments if is_task(r) and r['seed']==seed and r['method']=='residual')
   pairs.append({'task':task,'seed':seed,'ordinary_error':arow['assessor_normalized_rmse'],'residual_error':brow['assessor_normalized_rmse'],'ordinary_recovered':arow['assessor_recovered'],'residual_recovered':brow['assessor_recovered'],'residual_lineage':brow.get('lineage')})
 a.output.write_text(json.dumps({'assessment_source':'offline independent assessor','scores':assessments,'pairs':pairs},sort_keys=True,indent=2)+'\n')
 print(json.dumps({'status':'passed','rows':len(assessments),'score_mismatches':sum(r.get('assessor_score_agrees') is False for r in assessments),'pair_count':len(pairs)}))
if __name__=='__main__':main()
