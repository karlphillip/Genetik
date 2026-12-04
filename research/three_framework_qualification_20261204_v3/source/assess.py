#!/usr/bin/env python3
"""Independent scoring and package checks for the synthetic qualification."""
import ast,csv,hashlib,json,math
from pathlib import Path
import numpy as np
import sympy as sp

RECOVERY=1e-6
X=(sp.Symbol('x0',real=True),sp.Symbol('x1',real=True))

def readcsv(path):
    with Path(path).open(newline='') as f: rows=list(csv.DictReader(f))
    if not rows:return np.empty((0,0)),np.empty((0,))
    names=[k for k in rows[0] if k!='y']
    return np.array([[float(r[k]) for k in names] for r in rows]),np.array([float(r['y']) for r in rows])

def parse(text,nvar):
    node=ast.parse(text.replace('^','**'),mode='eval');symbols={f'x{i}':X[i] for i in range(nvar)}
    def cv(n):
        if isinstance(n,ast.Expression):return cv(n.body)
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):
            q=sp.Rational(str(n.value));return q,lambda a,q=float(q):np.full(len(a),q)
        if isinstance(n,ast.Name) and n.id in symbols:
            i=int(n.id[1:]);return symbols[n.id],lambda a,i=i:a[:,i]
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            s,f=cv(n.operand);sgn=-1 if isinstance(n.op,ast.USub) else 1;return sgn*s,lambda a,f=f,sgn=sgn:sgn*f(a)
        if isinstance(n,ast.BinOp) and type(n.op) in (ast.Add,ast.Sub,ast.Mult,ast.Div,ast.Pow):
            sa,fa=cv(n.left);sb,fb=cv(n.right);op=type(n.op)
            sm={ast.Add:lambda a,b:a+b,ast.Sub:lambda a,b:a-b,ast.Mult:lambda a,b:a*b,ast.Div:lambda a,b:a/b,ast.Pow:lambda a,b:a**b}[op]
            nm={ast.Add:np.add,ast.Sub:np.subtract,ast.Mult:np.multiply,ast.Div:np.divide,ast.Pow:np.power}[op]
            if op is ast.Pow and (not sb.is_Integer or int(sb)<0):raise ValueError('only nonnegative integer powers are supported')
            return sm(sa,sb),lambda a,fa=fa,fb=fb,nm=nm:nm(fa(a),fb(a))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='sin' and len(n.args)==1 and not n.keywords:
            s,f=cv(n.args[0]);return sp.sin(s),lambda a,f=f:np.sin(f(a))
        raise ValueError('unsupported expression syntax '+ast.dump(n))
    sym,fn=cv(node);return node,sym,fn

def divisors(tree):
    return [n.right for n in ast.walk(tree) if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Div)]

def domain_status(divisor,nvar):
    try:_,sym,fn=parse(ast.unparse(ast.Expression(body=divisor)),nvar)
    except Exception as e:return {'status':'uncertain','reason':type(e).__name__}
    syms=X[:nvar]
    if not sym.is_polynomial(*syms):return {'status':'uncertain','reason':'non-polynomial divisor'}
    p=sp.Poly(sym,*syms)
    if p.is_zero:return {'status':'invalid','reason':'identically-zero source divisor','minimum_abs':0.0}
    if nvar==1:
        if int(p.count_roots(-1,1)):return {'status':'invalid','reason':'closed-domain root','minimum_abs':0.0}
        xx=syms[0];points=[sp.Integer(-1),sp.Integer(1)]+[z for z in sp.solve(sp.diff(sym,xx),xx) if z.is_real and z>=-1 and z<=1]
        m=min(abs(float(sym.subs(xx,z))) for z in points)
        return {'status':'valid' if m>0 else 'invalid','reason':'univariate polynomial root exclusion and extrema','minimum_abs':m}
    coeffs=p.terms();constant=abs(float(p.coeff_monomial(1)));radius=sum(abs(float(v)) for powers,v in coeffs if any(powers));lower=constant-radius
    if lower>0:return {'status':'valid','reason':'coefficient interval bound proves strict sign','minimum_abs_lower_bound':lower}
    grid=np.linspace(-1,1,65);mesh=np.meshgrid(*([grid]*nvar),indexing='ij');pts=np.column_stack([m.ravel() for m in mesh])
    with np.errstate(all='ignore'):values=np.asarray(fn(pts),float)
    vals=values[np.isfinite(values)]
    if not len(vals):return {'status':'uncertain','reason':'no finite domain samples'}
    if np.any(vals==0) or np.min(vals)<0<np.max(vals):return {'status':'invalid','reason':'sampled zero or strict sign change proves a zero','minimum_abs':float(np.min(np.abs(vals)))}
    return {'status':'uncertain','reason':'multivariate root exclusion inconclusive','sampled_minimum_abs':float(np.min(np.abs(vals)))}

def equation_domain(tree,nvar):
    checks=[domain_status(d,nvar) for d in divisors(tree)]
    if not checks:return 'valid_no_source_divisors',checks
    if any(v['status']=='invalid' for v in checks):return 'invalid',checks
    if all(v['status']=='valid' for v in checks):return 'valid',checks
    return 'uncertain',checks

def target(task):
    x=X[0]
    return sp.Rational(1,4)+sp.Rational(45,100)*sp.sin(sp.Rational(11,10)*x) if task=='synthetic_sinusoid' else (sp.Rational(3,10)+sp.Rational(1,5)*x)/(1+sp.Rational(1,4)*x)

def _identity(item,native):
    for k in ('run_id','task','framework','seed'):
        if native.get(k)!=item.get(k):raise ValueError(f'run identity mismatch for {item.get("run_id")}: {k}')

def capture_decision(expression,capture_elapsed,receipt_elapsed,deadline=120.0):
    saved=bool(expression) and capture_elapsed is not None and receipt_elapsed is not None and float(capture_elapsed)<=deadline and float(receipt_elapsed)<=deadline
    return bool(saved)

def check_capture_boundaries(c):
    tests=[('on_time','0.5+x0',119.9,119.95,True),('first_saved_after_deadline','0.5+x0',120.01,120.02,False),('missing',None,8.0,8.1,False)]
    rows=[]
    for name,e,cap,receipt,want in tests:
        got=capture_decision(e,cap,receipt,c.get('deadline_seconds',120.0));rows.append({'case':name,'equation_available_before_freeze':got,'expected':want,'process_status':'completed' if name!='missing' else 'completed_without_export'})
    return {'status':'passed' if all(x['equation_available_before_freeze']==x['expected'] for x in rows) else 'failed','cases':rows,'rule':'equation must be present and both model capture and bounded completion elapsed times must be <= frozen deadline'}

def check_semantic_cases(c):
    rows=[]
    for case in c['cases']:
        nvar=case['nvar'];pts=np.asarray(case['points'],float);expected=np.asarray(case['expected'],float);tree,sym,fn=parse(case['expression'],nvar)
        with np.errstate(all='ignore'):pred=np.asarray(fn(pts),float)
        domain,source=equation_domain(tree,nvar);match=len(pred)==len(expected) and bool(np.isfinite(pred).all()) and bool(np.allclose(pred,expected,rtol=0,atol=case.get('tolerance',1e-12)))
        ok=match and domain==case['expected_domain']
        rows.append({'case':case['name'],'expression':case['expression'],'predictions':pred.tolist(),'expected_predictions':expected.tolist(),'prediction_match':match,'domain_status':domain,'source_divisors':source,'expected_domain':case['expected_domain'],'passed':ok})
    return {'status':'passed' if all(r['passed'] for r in rows) else 'failed','cases':rows}

def score_record(record,train_path,held_path):
    expr=record.get('expression');base={k:record.get(k) for k in ('run_id','task','framework','seed','process_status','equation_available','expression','process_tree_cpu_seconds','total_elapsed_seconds','startup_seconds')}
    if not expr:return {**base,'heldout_rmse':None,'normalized_heldout_rmse':None,'recovered':False,'domain_validity':'not_assessable_missing_equation','native_prediction_check':{'status':'missing_vector'}}
    nvar=2 if record['task']=='synthetic_multivariate_rational' else 1;tree,sym,fn=parse(expr,nvar);xt,yt=readcsv(train_path);xh,yh=readcsv(held_path)
    with np.errstate(all='ignore'):pt=np.asarray(fn(xt),float);ph=np.asarray(fn(xh),float)
    if np.isfinite(pt).all():train_mse=float(np.mean((pt-yt)**2))
    else:train_mse=None
    native=record.get('native_result') or {};public=native.get('public_training_predictions')
    if public is None:public=native.get('public_model_predictions')
    if public is None:check={'status':'missing_vector','rows_compared':0,'mismatches':None,'maximum_absolute_difference':None}
    elif len(public)!=len(pt):check={'status':'length_mismatch','rows_compared':min(len(public),len(pt)),'mismatches':None,'maximum_absolute_difference':None}
    else:
        delta=np.abs(np.asarray(public,float)-pt);mismatch=delta>2e-7+2e-7*np.abs(np.asarray(public,float));check={'status':'match' if not np.any(mismatch) else 'mismatch','rows_compared':len(pt),'mismatches':int(np.count_nonzero(mismatch)),'maximum_absolute_difference':float(np.max(delta)) if len(delta) else 0.0}
    trms=float(np.sqrt(np.mean(yt**2)));rmse=float(np.sqrt(np.mean((ph-yh)**2))) if np.isfinite(ph).all() else None;norm=rmse/max(1.0,trms) if rmse is not None else None
    domain,source=equation_domain(tree,nvar);identity=sp.simplify(sp.together(sym-target(record['task'])))==0
    return {**base,'training_mse_recomputed':train_mse,'training_target_rms':trms,'heldout_rmse':rmse,'normalized_heldout_rmse':norm,'recovery_threshold':RECOVERY,'recovered':bool(norm is not None and norm<=RECOVERY),'domain_validity':domain,'source_divisors':source,'mathematical_identity_with_fixture':bool(identity),'native_prediction_check':check}

def freeze_winners(c,run_dir):
    rows=[]
    for item in c['expected_runs']:
        d=Path(run_dir)/'runs'/item['run_id'];receipt=json.loads((d/'receipt.json').read_text());raw=(d/'stdout.bin').read_text(errors='replace');native={}
        for line in reversed(raw.splitlines()):
            try:
                z=json.loads(line)
                if isinstance(z,dict):native=z;break
            except Exception:pass
        if native:_identity(item,native)
        elapsed=receipt.get('target_wall_seconds',receipt.get('wall_seconds'));captured=native.get('capture_elapsed_seconds')
        expr=native.get('expression');saved=capture_decision(expr,captured,elapsed,120.0)
        rows.append({'run_id':item['run_id'],'task':item['task'],'framework':item['framework'],'seed':item['seed'],'method':item['method'],'process_status':receipt.get('status'),'process_exit_code':receipt.get('returncode'),'equation_available':saved,'expression':expr if saved else None,'native_result':native,'process_tree_cpu_seconds':receipt.get('worker_process_tree_cpu_seconds',receipt.get('target_cpu_seconds')),'total_elapsed_seconds':elapsed,'bounded_charged_cpu_seconds':receipt.get('charged_cpu_seconds',receipt.get('cpu_seconds')),'bounded_charged_wall_seconds':receipt.get('charged_wall_seconds',receipt.get('wall_seconds')),'startup_seconds':native.get('process_tree_startup_seconds'),'receipt_sha256':hashlib.sha256((d/'receipt.json').read_bytes()).hexdigest()})
    out=Path(c['output_path']);out.parent.mkdir(parents=True,exist_ok=True);data=''.join(json.dumps(r,sort_keys=True,allow_nan=False)+'\n' for r in rows);out.write_text(data)
    return {'status':'frozen','rows':len(rows),'expected_rows':len(c['expected_runs']),'sha256':hashlib.sha256(data.encode()).hexdigest(),'models_available':sum(r['equation_available'] for r in rows)}

def score_frozen(c):
    rows=[json.loads(s) for s in Path(c['frozen_winners_path']).read_text().splitlines() if s];scores=[]
    for row in rows:scores.append(score_record(row,c['training_paths'][row['task']],c['heldout_paths'][row['task']]))
    out=Path(c['assessment_path']);out.parent.mkdir(parents=True,exist_ok=True);data=''.join(json.dumps(r,sort_keys=True,allow_nan=False)+'\n' for r in scores);out.write_text(data)
    return {'status':'completed','rows':len(scores),'sha256':hashlib.sha256(data.encode()).hexdigest(),'prediction_mismatches':sum(r['native_prediction_check']['status']=='mismatch' for r in scores)}

def aggregate(c):
    rows=[json.loads(s) for s in Path(c['assessment_path']).read_text().splitlines() if s];lines=['# Synthetic three-framework path qualification','','No target data or target execution is part of this package. Process status and equation availability are separate fields.','', '| Run ID | Framework | Process status | Equation | NRMSE | Recovery | Domain | Startup s | Elapsed s | Process-tree CPU s | Charged CPU s | Charged wall s |','|---|---|---|---|---:|---|---|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r.get('run_id')} | {r.get('framework')} | {r.get('process_status')} | `{r.get('expression') or 'MISSING'}` | {'' if r.get('normalized_heldout_rmse') is None else format(r['normalized_heldout_rmse'],'.12g')} | {'yes' if r.get('recovered') else 'no'} | {r.get('domain_validity')} | {r.get('startup_seconds')} | {r.get('total_elapsed_seconds')} | {r.get('process_tree_cpu_seconds')} | {r.get('bounded_charged_cpu_seconds')} | {r.get('bounded_charged_wall_seconds')} |")
    lines+=['','## Public prediction agreement','','All available models were parsed independently and compared against the adapter’s public prediction vector at absolute and relative tolerances 2e-7. The rational control uses its public-model prediction field.','', '| Run ID | Check | Rows compared | Mismatches | Maximum absolute difference |','|---|---|---:|---:|---:|']
    for r in rows:
        p=r['native_prediction_check'];lines.append(f"| {r.get('run_id')} | {p.get('status')} | {p.get('rows_compared')} | {p.get('mismatches')} | {p.get('maximum_absolute_difference')} |")
    text='\n'.join(lines)+'\n';Path(c['scorecard_path']).write_text(text)
    acceptable=lambda r:(r.get('equation_available') and r['native_prediction_check']['status']=='match') or (not r.get('equation_available') and r['native_prediction_check']['status']=='missing_vector')
    summary={'status':'passed' if len(rows)==4 and all(acceptable(r) for r in rows) else 'failed','rows':len(rows),'framework_models':{r['framework']:r.get('equation_available') for r in rows},'scorecard_sha256':hashlib.sha256(text.encode()).hexdigest(),'assessment_sha256':hashlib.sha256(Path(c['assessment_path']).read_bytes()).hexdigest()};Path(c['aggregate_path']).write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');return summary

def verify_package(c,run_dir):
    w=[json.loads(s) for s in Path(c['frozen_winners_path']).read_text().splitlines() if s];a=[json.loads(s) for s in Path(c['assessment_path']).read_text().splitlines() if s];agg=json.loads(Path(c['aggregate_path']).read_text());fail=[]
    if len(w)!=4 or len(a)!=4:fail.append('expected_four_rows')
    if len({r['run_id'] for r in w})!=4:fail.append('duplicate_run_identity')
    for r in w:
        if r['equation_available'] and r['expression']!=r['native_result'].get('selected_expression',r['native_result'].get('expression')):fail.append('selected_equation_changed')
        if r['equation_available'] and r['native_result'].get('run_id')!=r['run_id']:fail.append('native_run_identity_mismatch')
        if r['equation_available'] and r['native_result'].get('capture_elapsed_seconds',float('inf'))>120:fail.append('late_equation_included')
    if any(not ((r.get('equation_available') and r['native_prediction_check']['status']=='match') or (not r.get('equation_available') and r['native_prediction_check']['status']=='missing_vector')) for r in a):fail.append('prediction_vector_mismatch_or_missing')
    if agg.get('status')!='passed':fail.append('aggregate_failed')
    stage_records={}
    for rid in c['source_run_ids']:
        d=Path(run_dir)/'runs'/rid
        if not (d/'receipt.json').exists():fail.append('missing_receipt_'+rid)
        else:
            try:stage_records[rid]=json.loads((d/'stdout.bin').read_text().splitlines()[-1])
            except Exception:stage_records[rid]={}
    semantic=stage_records.get('qual-semantic-cases',{});boundary=stage_records.get('qual-capture-boundaries',{})
    semantic_ok=semantic.get('status')=='passed' and all(v.get('passed') for v in semantic.get('cases',[]))
    boundary_ok=boundary.get('status')=='passed' and {v.get('case'):v.get('equation_available_before_freeze') for v in boundary.get('cases',[])}=={'on_time':True,'first_saved_after_deadline':False,'missing':False}
    if not semantic_ok:fail.append('semantic_expression_cases_failed')
    if not boundary_ok:fail.append('capture_boundary_cases_failed')
    checks={}
    for p in (Path(c['frozen_winners_path']),Path(c['assessment_path']),Path(c['scorecard_path']),Path(c['aggregate_path'])):checks[str(p.relative_to(Path(c['study_root'])))]=hashlib.sha256(p.read_bytes()).hexdigest()
    Path(c['checksum_path']).write_text(''.join(f'{v}  {k}\n' for k,v in sorted(checks.items())))
    return {'status':'passed' if not fail else 'failed','winner_rows':len(w),'assessment_rows':len(a),'synthetic_semantic_cases':'passed' if semantic_ok else 'failed','capture_boundary_cases':'passed' if boundary_ok else 'failed','checksums':checks,'failures':fail}
