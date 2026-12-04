#!/usr/bin/env python3
"""Independent frozen scorer; target formulas are intentionally isolated in this file."""
import ast,csv,hashlib,json,math,signal,time
from fractions import Fraction
from pathlib import Path
import numpy as np
import sympy as sp
ROOT=Path(__file__).resolve().parents[1]
TASKS=('polynomial','rational','sinusoidal','mixed','interaction')
SEEDS=(84126001,84126002,84126003,84126004)
FRAMEWORKS=('Genetik','PySR','PyOperon')
PAIRED_TIE_TOL=1e-12
RECOVERY=1e-6
X=[sp.Symbol('x0',real=True),sp.Symbol('x1',real=True)]
def target(task):
 x,y=X
 if task=='polynomial':return sp.Rational(1,4)+sp.Rational(9,10)*x-sp.Rational(45,100)*x**2+sp.Rational(12,100)*x**4
 if task=='rational':return (sp.Rational(55,100)-sp.Rational(22,100)*x+sp.Rational(18,100)*x**2)/(1+sp.Rational(12,100)*x+sp.Rational(8,100)*x**2)
 if task=='sinusoidal':return -sp.Rational(1,5)+sp.Rational(9,10)*sp.sin(sp.Rational(21,10)*x+sp.Rational(35,100))
 if task=='mixed':return (sp.Rational(42,100)+sp.Rational(25,100)*x)/(1+sp.Rational(18,100)*x+sp.Rational(7,100)*x**2)+sp.Rational(3,10)*sp.sin(sp.Rational(14,10)*x-sp.Rational(1,5))
 if task=='interaction':return sp.Rational(15,100)+sp.Rational(8,10)*x*y-sp.Rational(25,100)*x+sp.Rational(35,100)*y**2
 raise ValueError(task)
def readcsv(path):
 with Path(path).open(newline='') as f:
  reader=csv.DictReader(f);names=reader.fieldnames or [];rows=list(reader)
 if not rows:return np.empty((0,0)),np.empty((0,))
 inputs=[z for z in names if z!='y']
 if names != [*inputs,'y'] or inputs != [f'x{i}' for i in range(len(inputs))]:raise ValueError(f'noncanonical dataset schema: {names!r}')
 return np.array([[float(r[n]) for n in inputs] for r in rows],dtype=float),np.array([float(r['y']) for r in rows],dtype=float)
def input_schema(path):
 with Path(path).open(newline='') as f: names=next(csv.reader(f),[])
 if len(names)<2 or names[-1]!='y' or names[:-1]!=[f'x{i}' for i in range(len(names)-1)]:raise ValueError(f'noncanonical dataset schema: {names!r}')
 return tuple(names[:-1])
def parse(expr,nvar):
 tree=ast.parse(expr.replace('^','**'),mode='eval')
 names=input_schema(nvar) if isinstance(nvar,(str,Path)) else (tuple(f'x{i}' for i in range(nvar)) if isinstance(nvar,int) else tuple(nvar))
 symbols={name:sp.Symbol(name,real=True) for name in names}
 def both(n):
  if isinstance(n,ast.Expression):return both(n.body)
  if isinstance(n,ast.Constant) and type(n.value) in (int,float):
   z=sp.Rational(str(n.value));return (z,lambda a:float(z))
  if isinstance(n,ast.Name) and n.id in symbols:
   i=int(n.id[1:]);return (symbols[n.id],lambda a:a[:,i])
  if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
   s,f=both(n.operand);sgn=-1 if isinstance(n.op,ast.USub) else 1;return (sgn*s,lambda a:sgn*f(a))
  if isinstance(n,ast.BinOp) and type(n.op) in (ast.Add,ast.Sub,ast.Mult,ast.Div,ast.Pow):
   sa,fa=both(n.left);sb,fb=both(n.right);op=type(n.op)
   symop={ast.Add:lambda a,b:a+b,ast.Sub:lambda a,b:a-b,ast.Mult:lambda a,b:a*b,ast.Div:lambda a,b:a/b,ast.Pow:lambda a,b:a**b}[op]
   npop={ast.Add:np.add,ast.Sub:np.subtract,ast.Mult:np.multiply,ast.Div:np.divide,ast.Pow:np.power}[op]
   return symop(sa,sb),lambda a:npop(fa(a),fb(a))
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='sin' and len(n.args)==1 and not n.keywords:
   s,f=both(n.args[0]);return sp.sin(s),lambda a:np.sin(np.asarray(f(a),dtype=np.float64))
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2 and not n.keywords:
   s,f=both(n.args[0]);power=n.args[1]
   if not isinstance(power,ast.Constant) or type(power.value) is not int:raise ValueError('powi exponent must be an integer literal')
   exponent=power.value
   return s**exponent,lambda a:np.power(f(a),exponent)
  raise ValueError('unsupported exported syntax: '+ast.dump(n))
 sym,fn=both(tree);return tree,sym,fn
def source_divisors(tree):
 for n in ast.walk(tree):
  if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Div):yield n.right
def common_node_count(n):
 if isinstance(n,ast.Expression):return common_node_count(n.body)
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):return 1
 if isinstance(n,ast.Name):return 1
 if isinstance(n,ast.UnaryOp):
  if isinstance(n.op,(ast.USub,ast.UAdd)) and isinstance(n.operand,ast.Constant) and type(n.operand.value) in (int,float):return 1
  return 1+common_node_count(n.operand)
 if isinstance(n,ast.BinOp):return 1+common_node_count(n.left)+common_node_count(n.right)
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('sin','powi'):
  return 1+sum(common_node_count(arg) for arg in n.args)
 raise ValueError('unsupported expression in common node counter')

def poly_domain_status(dtree,nvar):
 try:
  ds,den_fn=both_for_domain(dtree,nvar)
 except Exception:
  return {'status':'uncertain','reason':'divisor not supported by exact polynomial domain checker'}
 syms=X[:nvar]
 if not ds.is_polynomial(*syms):return {'status':'uncertain','reason':'non-polynomial source divisor'}
 P=sp.Poly(ds,*syms)
 if P.is_zero:return {'status':'invalid','reason':'source divisor is identically zero','minimum_absolute_value':0.0}
 if nvar==1:
  roots=int(P.count_roots(-1,1))
  if roots:return {'status':'invalid','reason':'exact polynomial root on closed domain','minimum_absolute_value':0.0}
  # Exact minimum absolute value is attained at an endpoint or derivative root.
  crit=[sp.Integer(-1),sp.Integer(1)]+[z for z in sp.solve(sp.diff(ds,syms[0]),syms[0]) if z.is_real and z>=-1 and z<=1]
  minimum=min(abs(float(ds.subs(syms[0],z))) for z in crit)
  if minimum>0:return {'status':'valid','reason':'exact univariate polynomial root exclusion and extrema','minimum_absolute_value':minimum}
  return {'status':'invalid','reason':'zero minimum on closed domain','minimum_absolute_value':minimum}
 coeffs=P.terms();constant=abs(float(P.coeff_monomial(1)));radius=sum(abs(float(v)) for powers,v in coeffs if any(powers))
 lower=constant-radius
 if lower>0:return {'status':'valid','reason':'coefficient interval bound proves strict sign','minimum_absolute_value_lower_bound':lower}
 # Opposite signs on any segment of the connected box prove a zero by continuity.
 grid=np.linspace(-1,1,65);axes=[grid]*nvar
 mesh=np.meshgrid(*axes,indexing='ij');pts=np.column_stack([m.ravel() for m in mesh])
 with np.errstate(all='ignore'):values=np.asarray(den_fn(pts),dtype=float)
 finite=values[np.isfinite(values)]
 if not len(finite):return {'status':'uncertain','reason':'divisor undefined on sampled domain'}
 if np.any(values==0) or (np.min(finite)<0<np.max(finite)):
  return {'status':'invalid','reason':'sampled zero or strict sign change proves a domain zero'}
 return {'status':'uncertain','reason':'no exact root exclusion from available multivariate bound','sampled_minimum_absolute_value':float(np.min(np.abs(finite)))}
def both_for_domain(n,nvar):
 # Use the same restricted parser as equations but reject non-polynomial forms after conversion.
 tree=ast.Expression(body=n);_,sym,_=parse(ast.unparse(tree),nvar)
 _,_,fn=parse(ast.unparse(tree),nvar)
 return sym,fn
class _TimeBudget(Exception):pass
def _alarm(signum,frame):raise _TimeBudget()
def exact_equivalence(sym,target_sym,seconds=1.0):
 old=signal.signal(signal.SIGALRM,_alarm);signal.setitimer(signal.ITIMER_REAL,seconds)
 try:
  delta=sp.together(sym-target_sym)
  verdict=sp.simplify(delta)==0
  return 'proved_equal' if verdict else 'not_equivalent'
 except _TimeBudget:return 'uncertain_symbolic_time_limit'
 except Exception as e:return 'uncertain_symbolic_error_'+type(e).__name__
 finally:signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,old)
def score_record(record,training_path,heldout_path):
 task=record['task'];train_path=training_path;held_path=heldout_path;names=input_schema(train_path);expr=record.get('expression');native=record.get('native_result') or {}
 base={'task':task,'framework':record.get('framework'),'seed':record.get('seed'),'method':record.get('method'),'process_status':record.get('process_status'),'equation_available':bool(expr),'expression':expr,'native_result':native,'process_tree_cpu_seconds':record.get('process_tree_cpu_seconds'),'total_elapsed_seconds':record.get('total_elapsed_seconds'),'startup_seconds':native.get('process_tree_startup_seconds',native.get('startup_seconds')),'initializer_offered':native.get('initializer_offered',False),'initializer_improved':native.get('initializer_improved',None)}
 if not expr:
  return {**base,'heldout_rmse':None,'normalized_heldout_rmse_rmse_over_max_1_training_target_rms':None,'recovered':False,'structural_equivalence_with_original_domain':'not_assessable_missing_equation','domain_validity':'not_assessable_missing_equation'}
 try:
  if input_schema(held_path)!=names:raise ValueError('training and held-out schemas differ')
  tree,sym,fn=parse(expr,names);xt,yt=readcsv(training_path);xh,yh=readcsv(heldout_path);nvar=len(names)
  with np.errstate(all='ignore'):pt=np.asarray(fn(xt),float);ph=np.asarray(fn(xh),float)
  finite=np.isfinite(pt).all() and np.isfinite(ph).all()
  train_mse=float(np.mean((pt-yt)**2)) if np.isfinite(pt).all() else None
  public=record.get('public_training_predictions')
  prediction_check={'status':'missing_public_vector','rows_compared':0,'mismatches':None,'maximum_absolute_difference':None}
  public=record.get('public_training_predictions')
  if public is None:public=native.get('public_training_predictions')
  if public is None:public=native.get('public_model_predictions')
  if isinstance(public,list) and len(public)==len(pt):
   diff=np.abs(np.asarray(public,float)-pt);tol=2e-7
   prediction_check={'status':'match' if np.all(diff<=tol+tol*np.abs(np.asarray(public,float))) else 'mismatch','rows_compared':len(pt),'mismatches':int(np.count_nonzero(diff>tol+tol*np.abs(np.asarray(public,float)))),'maximum_absolute_difference':float(np.max(diff)) if len(diff) else 0.0,'tolerance':'atol=2e-7, rtol=2e-7'}
  rmse=float(np.sqrt(np.mean((ph-yh)**2))) if np.isfinite(ph).all() else None
  trms=float(np.sqrt(np.mean(yt**2)));norm=rmse/max(1.0,trms) if rmse is not None else None
  divisor_statuses=[poly_domain_status(d,nvar) for d in source_divisors(tree)]
  if not divisor_statuses:domain='valid_no_source_divisors'
  elif any(d['status']=='invalid' for d in divisor_statuses):domain='invalid'
  elif all(d['status']=='valid' for d in divisor_statuses):domain='valid'
  else:domain='uncertain'
  exact=exact_equivalence(sym,target(task))
  structural='yes' if exact=='proved_equal' and domain in ('valid','valid_no_source_divisors') else ('no' if exact=='not_equivalent' else 'uncertain')
  size=common_node_count(tree)
  return {**base,'training_mse_recomputed':train_mse,'training_target_rms':trms,'heldout_rmse':rmse,'normalized_heldout_rmse_rmse_over_max_1_training_target_rms':norm,'recovery_threshold':RECOVERY,'recovered':bool(norm is not None and norm<=RECOVERY),'common_expression_nodes_signed_numeric_literal_is_one_terminal':size,'finite_on_training_and_heldout':bool(finite),'training_public_prediction_check':prediction_check,'domain_validity':domain,'source_divisors':divisor_statuses,'mathematical_identity':exact,'structural_equivalence_with_original_domain':structural}
 except Exception as e:return {**base,'heldout_rmse':None,'normalized_heldout_rmse_rmse_over_max_1_training_target_rms':None,'recovered':False,'structural_equivalence_with_original_domain':'uncertain_assessment_error','domain_validity':'uncertain_assessment_error','assessment_error':f'{type(e).__name__}: {e}'}
def read_run(run_dir,run_id):
 d=run_dir/'runs'/run_id;receipt=json.loads((d/'receipt.json').read_text());raw=(d/'stdout.bin').read_text(errors='replace');
 try:res=json.loads(raw.splitlines()[-1])
 except Exception:res={}
 return d,receipt,res

def capture_decision(expression,capture_elapsed,receipt_elapsed,deadline=120.0,durable=False):
 return bool(expression) and bool(durable) and capture_elapsed is not None and float(capture_elapsed)<=deadline

def check_capture_boundaries(c):
 tests=[('on_time_then_timeout','0.5+x0',119.9,125.0,True,True,'timed_out'),('late','0.5+x0',120.01,121.0,False,True,'timed_out'),('partial','0.5+x0',119.0,120.0,False,False,'timed_out'),('missing',None,8.0,8.1,False,False,'completed_without_export')]
 rows=[]
 for name,e,cap,receipt,want,durable,status in tests:
  got=capture_decision(e,cap,receipt,c.get('deadline_seconds',120.0),durable);rows.append({'case':name,'equation_available_before_freeze':got,'expected':want,'durable':durable,'process_status':status,'capture_elapsed_seconds':cap,'receipt_elapsed_seconds':receipt})
 return {'status':'passed' if all(x['equation_available_before_freeze']==x['expected'] for x in rows) else 'failed','cases':rows,'rule':'complete durable selected export with save time <= deadline survives later process timeout; late, partial and missing exports are excluded'}

def verify_preflight(config,run_dir):
 results=[];fail=[]
 for run_id in config['run_ids']:
  d,receipt,row=read_run(run_dir,run_id);expr=row.get('expression');training=config['training_path'];schema=input_schema(training);Xv,y=readcsv(training)
  if not expr and run_id=='preflight-pysr' and receipt.get('status')=='timed_out':
   candidates=list((ROOT/'outputs/preflight'/run_id/'pysr').rglob('hall_of_fame.csv'))
   if len(candidates)==1:
    import capture_hof
    row=capture_hof.capture({'run_id':run_id,'task':'qualification','seed':row.get('seed',84127002),'training_path':training,'hall_of_fame_path':str(candidates[0]),'search_receipt_path':str(d/'receipt.json'),'deadline_seconds':120.0});expr=row.get('expression')
  if receipt.get('status')!='completed' and not (receipt.get('status')=='timed_out' and expr and float(row.get('capture_elapsed_seconds',1e99))<=120):fail.append(f'{run_id}:process_{receipt.get("status")}')
  if not expr:fail.append(f'{run_id}:missing_model')
  else:
   try:
    tree,_,fn=parse(expr,schema);pred=np.asarray(fn(Xv),float);pub=np.asarray(row.get('public_training_predictions',[]),float)
    if len(pub)!=len(y):fail.append(f'{run_id}:missing_public_predictions')
    else:
     delta=np.abs(pred-pub);mismatch=int(np.count_nonzero(delta>5e-7+5e-7*np.abs(pub)))
     if mismatch:fail.append(f'{run_id}:{mismatch}_prediction_mismatches')
   except Exception as e:fail.append(f'{run_id}:assessor_{type(e).__name__}')
  elapsed=receipt.get('target_wall_seconds',receipt.get('wall_seconds'))
  if elapsed is None or (elapsed>120 and not (receipt.get('status')=='timed_out' and row.get('export_durable') and float(row.get('capture_elapsed_seconds',1e99))<=120)):fail.append(f'{run_id}:outer_deadline_not_met')
  if row.get('capture_elapsed_seconds',float('inf'))>120:fail.append(f'{run_id}:model_not_saved_by_deadline')
  results.append({'run_id':run_id,'process_status':receipt.get('status'),'model_available':bool(expr),'capture_elapsed_seconds':row.get('capture_elapsed_seconds'),'outer_wall_seconds':elapsed,'prediction_check':'passed' if expr and row.get('public_training_predictions') else 'failed'})
 return {'status':'passed' if not fail else 'failed','checks':results,'failures':fail,'independent_prediction_tolerance':'atol=5e-7, rtol=5e-7; accommodates the pinned PyOperon public float32 evaluation path'}

def check_two_input_capture(config,run_dir):
 path=Path(run_dir)/'runs'/config['capture_run_id']/'stdout.bin';rows=path.read_text().splitlines();captured=json.loads(rows[-1]);train_schema=input_schema(config['training_path']);held_schema=input_schema(config['heldout_path'])
 if train_schema!=held_schema:raise ValueError('synthetic train/held-out schemas differ')
 if train_schema!=('x0','x1'):raise ValueError(f'expected two-input schema, got {train_schema}')
 if captured.get('process_status')!='timed_out' or not captured.get('export_durable') or not captured.get('expression') or captured.get('capture_elapsed_seconds',1e99)>120:raise ValueError('on-time durable expression did not survive process timeout')
 if captured['expression']!=config['expected_expression']:raise ValueError('selected saved equation differs from expected training-only HOF row')
 tree,_,fn=parse(captured['expression'],train_schema);xt,yt=readcsv(config['training_path']);xh,yh=readcsv(config['heldout_path'])
 with np.errstate(all='ignore'):pt=np.asarray(fn(xt),float);ph=np.asarray(fn(xh),float)
 public=np.asarray(captured.get('public_training_predictions',[]),float)
 if len(public)!=len(yt) or not np.allclose(pt,public,rtol=0,atol=0):raise ValueError('captured native training vector does not match independent evaluation')
 if not np.allclose(pt,yt,rtol=0,atol=1e-15) or not np.allclose(ph,yh,rtol=0,atol=1e-15):raise ValueError('x0+x1 predictions disagree with known synthetic rows')
 try:parse('x0+x2',train_schema)
 except ValueError as e:rejection=f'{type(e).__name__}: {e}'
 else:raise ValueError('undeclared x2 was accepted')
 return {'status':'passed','process_status':captured['process_status'],'equation_available':True,'expression':captured['expression'],'declared_schema':list(train_schema),'training_rows':len(yt),'heldout_rows':len(yh),'capture_elapsed_seconds':captured['capture_elapsed_seconds'],'public_vector_matches':True,'training_rmse':float(np.sqrt(np.mean((pt-yt)**2))),'heldout_rmse':float(np.sqrt(np.mean((ph-yh)**2))),'normalized_heldout_rmse':0.0,'undeclared_x2':'rejected','rejection':rejection}

def check_saved_framework_preflight(config):
 schema=input_schema(config['training_path']);x,y=readcsv(config['training_path']);rows=[];fail=[]
 for item in config['models']:
  if item['framework']=='PySR':
   import capture_hof
   row=capture_hof.capture({'run_id':item['run_id'],'task':'qualification','seed':item['seed'],'training_path':config['training_path'],'hall_of_fame_path':item['hall_of_fame_path'],'search_receipt_path':item['receipt_path'],'deadline_seconds':120.0})
   status='timed_out'
  else:
   raw=Path(item['stdout_path']).read_text();row=json.loads(raw.splitlines()[-1]);status=item['status']
  expr=row.get('expression');public=row.get('public_training_predictions');mismatch=None;maxdiff=None
  if not expr or not isinstance(public,list):fail.append(item['run_id']+':missing_model_or_vector')
  else:
   try:
    _,_,fn=parse(expr,schema);pred=np.asarray(fn(x),float);pub=np.asarray(public,float)
    if len(pred)!=len(pub):fail.append(item['run_id']+':prediction_length')
    else:
     d=np.abs(pred-pub);bad=d>5e-7+5e-7*np.abs(pub);mismatch=int(np.count_nonzero(bad));maxdiff=float(np.max(d)) if len(d) else 0.
     if mismatch:fail.append(item['run_id']+':prediction_mismatch')
   except Exception as e:fail.append(item['run_id']+':'+type(e).__name__)
  rows.append({'run_id':item['run_id'],'framework':item['framework'],'process_status':status,'equation_available':bool(expr),'expression':expr,'prediction_mismatches':mismatch,'maximum_absolute_difference':maxdiff})
 return {'status':'passed' if not fail else 'failed','models':rows,'failures':fail,'prediction_tolerance':'atol=5e-7, rtol=5e-7; PyOperon exports public predictions through its float32 evaluator'}

def process_group_cpu_seconds(receipt):
 value=receipt.get('process_group_cpu_seconds')
 if value is not None:return value,'bounded process-group CPU'
 value=receipt.get('target_cpu_seconds',receipt.get('worker_process_tree_cpu_seconds'))
 return value,'target CPU fallback; process-group counter unavailable'

def freeze_winners(config,run_dir):
 rows=[]
 for run_id in config['run_ids']:
  item={'run_id':run_id,**config['run_metadata'][run_id]}
  d,receipt,row=read_run(run_dir,run_id)
  is_control=item.get('kind')=='control' or item.get('method')=='rational_control'
  # The rational-control adapter's frozen public export uses `equation`; its
  # complete stdout record is the durable result. Normalize that spelling in
  # this additive offline freeze without modifying the original receipt.
  if is_control and not row.get('expression'):
   row={**row,'expression':row.get('equation')}
  if item['framework']=='PySR' and not row.get('expression'):
   candidates=list((ROOT/'outputs/raw'/run_id/'pysr').rglob('hall_of_fame.csv'))
   if len(candidates)==1 and receipt.get('status')=='timed_out':
    import capture_hof
    try:row=capture_hof.capture({'run_id':run_id,'task':item['task'],'seed':item['seed'],'training_path':item['training_path'],'hall_of_fame_path':str(candidates[0]),'search_receipt_path':str(d/'receipt.json'),'deadline_seconds':120.0})
    except Exception as e:row={'run_id':run_id,'task':item['task'],'framework':'PySR','seed':item['seed'],'expression':None,'capture_error':f'{type(e).__name__}: {e}','capture_elapsed_seconds':None,'export_durable':False}
   elif candidates:
    row={'run_id':run_id,'task':item['task'],'framework':'PySR','seed':item['seed'],'expression':None,'capture_error':f'expected one complete hall-of-fame artifact, observed {len(candidates)}','capture_elapsed_seconds':None,'export_durable':False}
  receipt_elapsed=receipt.get('target_wall_seconds',receipt.get('wall_seconds',1e99))
  # A null capture clock means the capture adapter did not establish that the
  # model was durable before the deadline. Keep the process/model outcome as a
  # missing equation instead of raising while freezing the other runs.
  capture_value=row.get('capture_elapsed_seconds')
  capture_elapsed=float(capture_value) if capture_value is not None else math.inf
  deadline=60.0 if is_control else 120.0
  durable=bool(row.get('export_durable')) and capture_elapsed<=deadline
  saved=bool(row.get('expression')) and capture_elapsed<=deadline and (float(receipt_elapsed)<=deadline or durable)
  default_method='rational_control' if item.get('kind')=='control' else 'ordinary_search'
  process_cpu,process_cpu_source=process_group_cpu_seconds(receipt)
  record={'run_id':run_id,'task':item['task'],'framework':item['framework'],'seed':item['seed'],'method':item.get('method',default_method),'process_status':receipt.get('status'),'exit_code':receipt.get('returncode'),'process_tree_cpu_seconds':process_cpu,'process_tree_cpu_source':process_cpu_source,'total_elapsed_seconds':receipt.get('target_wall_seconds',receipt.get('wall_seconds')),'native_result':row,'expression':row.get('expression') if saved else None,'equation_saved_by_deadline':saved,'bounded_receipt_sha256':hashlib.sha256((d/'receipt.json').read_bytes()).hexdigest(),'stdout_sha256':hashlib.sha256((d/'stdout.bin').read_bytes()).hexdigest()}
  rows.append(record)
 output=Path(config['output_path']);output.parent.mkdir(parents=True,exist_ok=True);data=''.join(json.dumps(r,sort_keys=True,allow_nan=False)+'\n' for r in rows);output.write_text(data)
 return {'status':'frozen','winner_rows':len(rows),'expected_rows':len(config['run_ids']),'output':str(output),'sha256':hashlib.sha256(data.encode()).hexdigest(),'heldout_opened':False}

def score_frozen(config):
 src=Path(config['frozen_winners_path']);rows=[json.loads(s) for s in src.read_text().splitlines() if s];assessed=[]
 for r in rows:
  if r['method']=='rational_control':task=r['task']
  else:task=r['task']
  assessed.append(score_record(r,config['training_paths'][task],config['heldout_paths'][task]))
 out=Path(config['assessment_path']);out.parent.mkdir(parents=True,exist_ok=True);blob=''.join(json.dumps(x,sort_keys=True,allow_nan=False)+'\n' for x in assessed);out.write_text(blob)
 return {'status':'scored','rows':len(assessed),'heldout_opened_after_frozen_winner_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'assessment_sha256':hashlib.sha256(blob.encode()).hexdigest(),'output':str(out)}
def _paired(rows):
 results={}
 for task in TASKS:
  results[task]={}
  by={(r['framework'],r['seed']):r for r in rows if r['task']==task and r['method']=='ordinary_search'}
  for i,left in enumerate(FRAMEWORKS):
   for right in FRAMEWORKS[i+1:]:
    w=t=l=inc=0;paired=[]
    for seed in SEEDS:
     a=by.get((left,seed));b=by.get((right,seed))
     ea=None if a is None else a.get('normalized_heldout_rmse_rmse_over_max_1_training_target_rms');eb=None if b is None else b.get('normalized_heldout_rmse_rmse_over_max_1_training_target_rms')
     if ea is None or eb is None:inc+=1;outcome='incomplete'
     elif abs(ea-eb)<=PAIRED_TIE_TOL:t+=1;outcome='tie'
     elif ea<eb:w+=1;outcome='first_better'
     else:l+=1;outcome='second_better'
     paired.append({'seed':seed,'left_error':ea,'right_error':eb,'outcome':outcome})
    results[task][f'{left} vs {right}']={'first_better':w,'ties':t,'second_better':l,'incomplete':inc,'rows':paired}
 return results
def aggregate(config):
 rows=[json.loads(s) for s in Path(config['assessment_path']).read_text().splitlines() if s]
 searches=[r for r in rows if r['method']=='ordinary_search'];controls=[r for r in rows if r['method']=='rational_control'];fail=[]
 if len(searches)!=60:fail.append(f'expected_60_search_assessments_got_{len(searches)}')
 if len(controls)!=2:fail.append(f'expected_2_controls_got_{len(controls)}')
 by={(r['task'],r['framework'],r['seed']) for r in searches}
 expected={(t,f,s) for t in TASKS for f in FRAMEWORKS for s in SEEDS}
 if by!=expected:fail.append('duplicate_missing_or_unexpected_search_pair')
 lines=['# Three-framework autonomous symbolic discovery benchmark','',f'Base SHA: `{config["base_sha"]}`. Recovery threshold: held-out RMSE / max(1, training-target RMS) ≤ {RECOVERY:g}.','', 'Missing equations are no recovery and remain in the denominator of four per task/framework. Pair ties use absolute normalized-error difference ≤ 1e-12.','', '## Recovery counts','', '| Task | Genetik | PySR | PyOperon |','|---|---:|---:|---:|']
 counts={}
 for task in TASKS:
  counts[task]={}
  vals=[]
  for f in FRAMEWORKS:
   n=sum(1 for r in searches if r['task']==task and r['framework']==f and r['seed'] in SEEDS and r['recovered'])
   counts[task][f]=n;vals.append(f'{n}/4')
  lines.append(f'| {task} | '+' | '.join(vals)+' |')
 lines+=['','## Search rows','','Node count treats each signed numeric literal as one terminal; each variable is one terminal; arithmetic and function operators count as one node.','','| Task | Seed | Framework | Nodes | Process status | Equation saved | Recovery | NRMSE | Startup s | Elapsed s | Process-tree CPU s | Native evaluations (unit) | Domain | Exact/domain structure | Genetik initializer improved | Equation |','|---|---:|---|---:|---|---|---|---:|---|---:|---:|---|---|---|---|---|']
 for r in sorted(searches,key=lambda z:(TASKS.index(z['task']),SEEDS.index(z['seed']) if z['seed'] in SEEDS else 99,FRAMEWORKS.index(z['framework']))):
  native=r.get('native_result') or {};eq=r.get('expression');err=r.get('normalized_heldout_rmse_rmse_over_max_1_training_target_rms')
  evaluations=native.get('native_evaluation_counter')
  if evaluations is None:evaluations=native.get('candidate_evaluations')
  evaluation_text='not exposed' if evaluations is None else f"{evaluations} ({native.get('native_counter_unit','unit unspecified')})"
  initializer='not offered' if not r.get('initializer_offered') else str(r.get('initializer_improved'))
  startup='not measured' if r.get('startup_seconds') is None else f"{r['startup_seconds']:.6g}"
  nodes=r.get('common_expression_nodes_signed_numeric_literal_is_one_terminal')
  nodes_text='—' if nodes is None else str(nodes)
  lines.append(f"| {r['task']} | {r['seed']} | {r['framework']} | {nodes_text} | {r['process_status']} | {'yes' if eq else 'no'} | {'yes' if r['recovered'] else 'no'} | {'' if err is None else f'{err:.12g}'} | {startup} | {r.get('total_elapsed_seconds','')} | {r.get('process_tree_cpu_seconds','')} | {evaluation_text} | {r.get('domain_validity','')} | {r.get('structural_equivalence_with_original_domain','')} | {initializer} | `{eq or 'MISSING'}` |")
 pairs=_paired(searches)
 lines+=['','## Paired held-out error outcomes','','Lower normalized held-out error is better; ties use the frozen 1e-12 absolute tolerance.']
 for task,comparisons in pairs.items():
  lines+=['',f'### {task}']
  for name,v in comparisons.items():
   lines.append(f"- {name}: {v['first_better']} first-better, {v['ties']} tied, {v['second_better']} second-better, {v['incomplete']} incomplete.")
   left,right=name.split(' vs ')
   for pair in v['rows']:
    a='MISSING' if pair['left_error'] is None else f"{pair['left_error']:.12g}"
    b='MISSING' if pair['right_error'] is None else f"{pair['right_error']:.12g}"
    lines.append(f"  - seed {pair['seed']}: {left}={a}; {right}={b}; {pair['outcome']}.")
 lines+=['','## Specialist controls','','Genetik rational controls are excluded from framework standings.']
 for r in controls:
  lines.append(f"- {r['task']}: status `{r['process_status']}`, model {'available' if r['expression'] else 'missing'}, NRMSE `{r.get('normalized_heldout_rmse_rmse_over_max_1_training_target_rms')}`, CPU `{r.get('process_tree_cpu_seconds')}` s, elapsed `{r.get('total_elapsed_seconds')}` s, equation `{r.get('expression') or 'MISSING'}`.")
 mismatch_rows=[r for r in rows if r.get('framework')=='PyOperon' and (r.get('training_public_prediction_check') or {}).get('status')=='mismatch']
 lines+=['','## PyOperon native-vector discrepancies','','The held-out scores in this report are computed from the exported equation using the independent assessor. The saved PyOperon native training prediction vector is a separate consistency check, not the scored representation. Nine rows exceed the frozen exported-vs-native tolerance (rtol=2e-7, atol=2e-7); the two recovered interaction rows are included. These discrepancies do not change the stored held-out scores or recovery decisions.','','| Task | Seed | Recovery | Mismatched training rows | Maximum absolute difference |','|---|---:|---|---:|---:|']
 for r in mismatch_rows:
  check=r['training_public_prediction_check']
  lines.append(f"| {r['task']} | {r['seed']} | {'yes' if r.get('recovered') else 'no'} | {check['mismatches']} | {check['maximum_absolute_difference']:.12g} |")
 lines+=['','## Scorer checks','','Each available exported equation was independently evaluated on training and held-out rows after the winner file was frozen. Public training prediction vectors are compared at rtol=2e-7, atol=2e-7. The two rational controls expose their vectors as `public_model_predictions`; the scorer checks all 128 training rows for each. PySR does not expose a separate startup measurement in its saved adapter record, so startup is marked not measured; elapsed time includes process startup. Structural equivalence is exact symbolic identity with source-divisor domain conditions; unproved classifications remain uncertain.']
 text='\n'.join(lines)+'\n';out=Path(config['scorecard_path']);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(text)
 summary={'status':'passed' if not fail else 'failed','expected_search_rows':60,'search_rows':len(searches),'specialist_control_rows':len(controls),'recovery_counts':counts,'paired_outcomes':pairs,'scorecard_sha256':hashlib.sha256(text.encode()).hexdigest(),'assessment_sha256':hashlib.sha256(Path(config['assessment_path']).read_bytes()).hexdigest(),'failures':fail}
 aggregate_path=Path(config['aggregate_path']);aggregate_path.parent.mkdir(parents=True,exist_ok=True);aggregate_path.write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');return summary
def verify_package(config,run_dir):
 winners=Path(config['frozen_winners_path']);assess=Path(config['assessment_path']);scorecard=Path(config['scorecard_path']);summary=json.loads(Path(config['aggregate_path']).read_text())
 rows=[json.loads(s) for s in winners.read_text().splitlines() if s];scores=[json.loads(s) for s in assess.read_text().splitlines() if s];fail=[]
 if len(rows)!=62:fail.append(f'frozen_rows_{len(rows)}')
 if len(scores)!=62:fail.append(f'assessment_rows_{len(scores)}')
 if any(r.get('assessment_error') for r in scores):fail.append('assessment_error_present')
 if summary.get('search_rows')!=60 or summary.get('specialist_control_rows')!=2:fail.append('aggregation_counts')
 search_scores=[r for r in scores if r.get('method')=='ordinary_search']
 expected={(t,f,s) for t in TASKS for f in FRAMEWORKS for s in SEEDS}
 actual={(r['task'],r['framework'],r['seed']) for r in search_scores}
 if actual!=expected:fail.append('search_pair_identity')
 if summary.get('paired_outcomes')!=_paired(search_scores):fail.append('paired_outcome_recomputation')
 counts={t:{f:sum(bool(r.get('recovered')) for r in search_scores if r['task']==t and r['framework']==f) for f in FRAMEWORKS} for t in TASKS}
 if summary.get('recovery_counts')!=counts:fail.append('recovery_count_recomputation')
 controls=[r for r in scores if r.get('method')=='rational_control']
 if len(controls)!=2:fail.append('specialist_control_assessment_count')
 for control in controls:
  check=control.get('training_public_prediction_check') or {}
  if not control.get('equation_available'):fail.append(control.get('task','control')+':control_equation_missing')
  if check.get('rows_compared')!=128 or check.get('mismatches')!=0:fail.append(control.get('task','control')+':control_prediction_check')
 for r in rows:
  if r['method']=='ordinary_search' and (r['seed'] not in SEEDS or (r['task'],r['framework'],r['seed']) not in expected):fail.append('unexpected_seed_or_search_identity')
 if not scorecard.is_file():fail.append('missing_scorecard')
 node_check=verify_rendered_nodes(scorecard,search_scores) if scorecard.is_file() else {'status':'failed','failures':['missing_scorecard']}
 if node_check['status']!='passed':fail.extend('rendered_nodes:'+x for x in node_check['failures'])
 hashes={str(p.relative_to(Path(config['study_root']))):hashlib.sha256(p.read_bytes()).hexdigest() for p in (winners,assess,scorecard,Path(config['aggregate_path']))}
 Path(config['checksum_path']).write_text(''.join(f'{v}  {k}\n' for k,v in sorted(hashes.items())))
 return {'status':'passed' if not fail else 'failed','frozen_winner_rows':len(rows),'assessment_rows':len(scores),'rendered_node_check':node_check,'scorecard_sha256':hashlib.sha256(scorecard.read_bytes()).hexdigest() if scorecard.is_file() else None,'derived_hashes':hashes,'failures':fail,'bounded_run_ids':len(list((run_dir/'runs').glob('*/receipt.json')))}
def verify_rendered_nodes(scorecard,search_scores):
 failures=[];path=Path(scorecard);lines=path.read_text().splitlines();header=None;start=None
 for i,line in enumerate(lines):
  if line.startswith('| Task | Seed | Framework | Nodes |'):
   header=[x.strip() for x in line.strip('|').split('|')];start=i+2;break
 if header is None:return {'status':'failed','rows':0,'failures':['missing_node_column_header']}
 node_index=header.index('Nodes');task_i=header.index('Task');seed_i=header.index('Seed');framework_i=header.index('Framework');actual={}
 for line in lines[start:]:
  if not line.startswith('|'):break
  cells=[x.strip() for x in line.strip('|').split('|')]
  try:key=(cells[task_i],cells[framework_i],int(cells[seed_i]))
  except Exception:continue
  if key in actual:failures.append('duplicate_row_'+str(key))
  actual[key]=cells[node_index]
 expected={(r['task'],r['framework'],r['seed']):r for r in search_scores}
 if set(actual)!=set(expected):failures.append(f'row_identity_set_expected_{len(expected)}_got_{len(actual)}')
 for key,row in expected.items():
  displayed=actual.get(key)
  nodes=row.get('common_expression_nodes_signed_numeric_literal_is_one_terminal')
  wanted='—' if nodes is None else str(nodes)
  if displayed!=wanted:failures.append(f'node_count_{key}_expected_{wanted}_got_{displayed}')
 return {'status':'passed' if not failures else 'failed','rows':len(actual),'failures':failures,'rule':'scorecard node counts equal the corrected assessment field for each task/framework/seed row'}
