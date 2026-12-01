#!/usr/bin/env python3
"""Offline exact/domain and selected-coordinate analysis of frozen fit outputs."""
import ast, csv, hashlib, json, math
from pathlib import Path
import sympy as sp

HERE=Path(__file__).resolve().parents[1]
PACKAGE=HERE/'frozen-program'
HIST=Path(__file__).resolve().parents[5]/'rational_discovery_prospective_20261130/evidence/v1'
X=sp.Symbol('x')
TARGET=(3-2*X)/(4+X)
START=json.loads((HIST/'retrospective-witness-A-96103.json').read_text())

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def parse_tree(s): return ast.parse(s.replace('x0','x'),mode='eval').body

def as_exact_float(v): return sp.Rational(float(v))
def symbolic(node, symbolic_constants=None, ordinal=None):
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.USub) and isinstance(node.operand,ast.Constant):
        if symbolic_constants is not None:
            i=ordinal[0]; ordinal[0]+=1; return symbolic_constants[i]
        return -as_exact_float(node.operand.value)
    if isinstance(node,ast.Constant) and isinstance(node.value,(float,int)):
        if symbolic_constants is not None:
            i=ordinal[0]; ordinal[0]+=1; return symbolic_constants[i]
        return as_exact_float(node.value)
    if isinstance(node,ast.Name) and node.id=='x': return X
    if isinstance(node,ast.BinOp):
        a=symbolic(node.left,symbolic_constants,ordinal); b=symbolic(node.right,symbolic_constants,ordinal)
        if isinstance(node.op,ast.Add): return a+b
        if isinstance(node.op,ast.Sub): return a-b
        if isinstance(node.op,ast.Mult): return a*b
        if isinstance(node.op,ast.Div): return a/b
    raise ValueError(f'unsupported tree node {ast.dump(node)}')

def divisors(node):
    out=[]
    def walk(n):
        if isinstance(n,ast.BinOp):
            if isinstance(n.op,ast.Div): out.append(n.right)
            walk(n.left); walk(n.right)
        elif isinstance(n,ast.UnaryOp): walk(n.operand)
    walk(node); return out

def numeric(node, x):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub): return -numeric(node.operand,x)
    if isinstance(node, ast.Constant) and isinstance(node.value,(float,int)): return float(node.value)
    if isinstance(node, ast.Name) and node.id=='x': return x
    if isinstance(node, ast.BinOp):
        a,b=numeric(node.left,x),numeric(node.right,x)
        if isinstance(node.op,ast.Add): return a+b
        if isinstance(node.op,ast.Sub): return a-b
        if isinstance(node.op,ast.Mult): return a*b
        if isinstance(node.op,ast.Div): return a/b
    raise ValueError(f'unsupported numeric tree node {ast.dump(node)}')

def no_closed_roots(p):
    p=sp.Poly(sp.cancel(p),X,domain=sp.QQ)
    if p.is_zero: return False
    if p.eval(-1)==0 or p.eval(1)==0: return False
    return p.count_roots(-1,1)==0

def domain_valid(node, substitutions=None):
    for div in divisors(node):
        d=sp.cancel(symbolic(div).subs(substitutions or {}))
        num,den=sp.fraction(sp.together(d))
        if not no_closed_roots(num) or not no_closed_roots(den): return False
    return True

def coefficient_occurrences(node):
    vals=[]
    def walk(n):
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub) and isinstance(n.operand,ast.Constant): vals.append(-float(n.operand.value))
        elif isinstance(n,ast.Constant) and isinstance(n.value,(float,int)): vals.append(float(n.value))
        elif isinstance(n,ast.BinOp): walk(n.left);walk(n.right)
        elif isinstance(n,ast.UnaryOp): walk(n.operand)
    walk(node); return vals

def selected_witness(start_expr, literal_indices, selected_indices, starting_values, mode):
    tree=parse_tree(start_expr); symbols=sp.symbols('a b c d e f g')
    ordinal=[0]; templ=symbolic(tree,symbols,ordinal)
    index_to_ordinal={idx:i for i,idx in enumerate(literal_indices)}
    adjustable=([*literal_indices] if mode=='ordinary_lm' else list(selected_indices))
    adjustable_ord={index_to_ordinal[i] for i in adjustable}
    fixed={symbols[i]:as_exact_float(starting_values[i]) for i in range(7) if i not in adjustable_ord}
    unknown=[symbols[i] for i in sorted(adjustable_ord)]
    # The independent exact witness is used only as a certificate after fitting.
    candidates=[]
    if len(unknown)==7:
        w=[3-2*sp.sqrt(3),3+2*sp.sqrt(3),sp.Integer(1),sp.Integer(1),sp.Integer(1),sp.Integer(-4),sp.Integer(-1)]
        candidates.append(dict(zip(symbols,w)))
    else:
        reduced=sp.cancel(templ.subs(fixed)-TARGET)
        num=sp.together(reduced).as_numer_denom()[0]
        candidates=sp.solve(sp.Poly(num,X).all_coeffs(),unknown,dict=True)
    accepted=[]
    for partial in candidates:
        sub={**fixed,**partial}
        if not all(v in sub for v in symbols): continue
        vals=[sp.simplify(sub[z]) for z in symbols]
        if not all(sp.ask(sp.Q.real(v)) is True and sp.ask(sp.Q.nonnegative(v+8)) is True and sp.ask(sp.Q.nonnegative(8-v)) is True for v in vals): continue
        if sp.cancel(templ.subs(sub)-TARGET)!=0: continue
        if not domain_valid(tree,sub): continue
        accepted.append({'coefficients':{str(k):str(v) for k,v in zip(symbols,vals)},'numeric_coefficients':[float(sp.N(v,17)) for v in vals],'all_bounds_satisfied':True,'identity_proved':True,'original_division_restrictions_valid_on_closed_interval':True})
    return {'adjustable_literal_indices':adjustable,'selected_literal_indices':list(selected_indices),'fixed_literal_ordinals':[i for i in range(7) if i not in adjustable_ord],'representable_with_selected_coordinates':bool(accepted),'witness':accepted[0] if accepted else None}

def main():
    train=list(csv.DictReader((HERE/'inputs/task_A-training.csv').open(newline='')))
    held=list(csv.DictReader((HERE/'inputs/task_A-assessment.csv').open(newline='')))
    trms=math.sqrt(sum(float(r['y'])**2 for r in train)/len(train)); norm=max(1.,trms)
    outputs=[]
    for run_id,mode in [('target-ordinary-lm','ordinary_lm'),('target-always-rank-aware-lm','always_rank_aware_lm')]:
        raw_path=PACKAGE/'runs'/run_id/'stdout.bin'; out=json.loads(raw_path.read_text())
        receipt=json.loads((PACKAGE/'runs'/run_id/'receipt.json').read_text())
        eq_tree=parse_tree(out['equation']); model=symbolic(eq_tree)
        exact=sp.cancel(model-TARGET)==0
        pred=[numeric(eq_tree,float(r['x'])) for r in held]
        rmse=math.sqrt(sum((p-float(r['y']))**2 for p,r in zip(pred,held))/len(held))
        start_tree=parse_tree(out['input_equation'])
        starts=out['starting_literals']; finals=out['returned_literal_values']; idx=out['literal_indices']
        selected=list(out['selected_literal_indices'])
        if mode=='ordinary_lm': selected=idx
        ordinal={node:i for i,node in enumerate(idx)}; g_node=idx[-1]; g_start=starts[-1];g_final=finals[-1]
        proof=selected_witness(out['input_equation'],idx,selected,starts,mode)
        outputs.append({'run_id':run_id,'arm':mode,'process_status':receipt['status'],'binary_returncode':receipt['returncode'],'bounded_target_cpu_seconds':receipt.get('target_cpu_seconds'),'bounded_target_wall_seconds':receipt.get('target_wall_seconds'),'bounded_worker_process_tree_cpu_seconds':receipt.get('worker_process_tree_cpu_seconds'),'bounded_total_invocation_wall_seconds':receipt.get('total_invocation_wall_seconds'),'equation':out['equation'],'training_mse_start':out['starting_training_mse'],'training_mse_final':out['final_training_mse'],'improved':out['improved'],'public_fit_stop':out['public_fit_stop'],'native_lm_stop':out['native_lm_stop'],'rank_selection_stop':out['rank_selection_stop'],'all_literal_node_indices':idx,'adjustable_literal_node_indices':selected,'selected_literal_values':[finals[idx.index(i)] for i in selected],'starting_coefficients_by_occurrence':starts,'returned_coefficients_by_occurrence':finals,'work':{'shared_work_cap':170,'shared_work_used':out['total_shared_work_units'],'loss_attempts':out['loss_attempts'],'rank_selection_evaluations':out['rank_selection_evaluations'],'objective_evaluations':out['objective_evaluations'],'jacobian_evaluations':out['jacobian_evaluations'],'iterations':out['iterations'],'LM_mathematical_operations':out['mathematical_operations'],'rank_selection_operations':out['rank_selection_operations'],'supplemental_operations':out['supplemental_operations'],'supplemental_field_evaluations':out['supplemental_field_evaluations']},'heldout_rmse':rmse,'training_target_rms':trms,'normalizer':norm,'heldout_normalized_rmse':rmse/norm,'recovered_at_1e-6':rmse/norm<=1e-6,'exact_equivalence':exact,'whole_domain_valid':domain_valid(eq_tree),'g_node_index':g_node,'rank_aware_kept_g_adjustable':(g_node in selected) if mode=='always_rank_aware_lm' else None,'g_start':g_start,'g_final':g_final,'g_sign_changed':(g_start<0<g_final or g_final<0<g_start),'selected_coordinates_can_represent_target_with_other_literals_fixed':proof})
    result={'assessor':'offline exact arithmetic and interval-domain analysis of frozen models','assessor_source_sha256':sha(Path(__file__)),'target_equation':'(3-2*x)/(4+x)','training_sha256':sha(HERE/'inputs/task_A-training.csv'),'heldout_sha256':sha(HERE/'inputs/task_A-assessment.csv'),'normalization':'held-out RMSE / max(1, training-target RMS)','threshold':1e-6,'results':outputs,'limitations':'Selected-coordinate witnesses are retrospective symbolic certificates. They do not show that LM traversed to them within its budget. Held-out scoring occurred only after both fit output blobs were frozen.'}
    (HERE/'outputs/offline-assessment.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=='__main__': main()
