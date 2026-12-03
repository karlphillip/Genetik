#!/usr/bin/env python3
"""Offline exact-tree analysis layered onto the frozen independent scores."""
import ast, json, math
from pathlib import Path
import sympy as sp
ROOT=Path(__file__).resolve().parents[1]
x=sp.Symbol('x0', real=True)
def symbolic(node):
    if isinstance(node,ast.Expression): return symbolic(node.body)
    if isinstance(node,ast.Constant) and isinstance(node.value,(int,float)): return sp.Rational(str(node.value))
    if isinstance(node,ast.Name) and node.id=='x0': return x
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.USub): return -symbolic(node.operand)
    if isinstance(node,ast.BinOp):
        a,b=symbolic(node.left),symbolic(node.right)
        if isinstance(node.op,ast.Add): return a+b
        if isinstance(node.op,ast.Sub): return a-b
        if isinstance(node.op,ast.Mult): return a*b
        if isinstance(node.op,ast.Div): return a/b
        if isinstance(node.op,ast.Pow): return a**b
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name):
        args=[symbolic(a) for a in node.args]
        if node.func.id=='sin' and len(args)==1: return sp.sin(args[0])
        if node.func.id=='powi' and len(args)==2 and args[1].is_Integer: return args[0]**args[1]
    raise ValueError(f'unsupported expression node: {ast.dump(node)}')
def source_divisors(node):
    result=[]
    if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Div): result.append(symbolic(node.right))
    for child in ast.iter_child_nodes(node): result.extend(source_divisors(child))
    return result
def polynomial_degree(expr):
    p=sp.Poly(expr,x)
    return max(0,p.degree())
def interval_min_abs(poly_expr):
    poly=sp.Poly(poly_expr,x)
    roots=sp.solve(sp.Eq(poly_expr,0),x)
    real_roots=[sp.N(r,30) for r in roots if sp.im(sp.N(r,30))==0]
    if any(float(sp.re(r))>=-1.0 and float(sp.re(r))<=1.0 for r in real_roots):
        return {'valid':False,'minimum_absolute_value':0.0,'reason':'source divisor has a zero in [-1,1]'}
    candidates=[-sp.Integer(1),sp.Integer(1)]
    if poly.degree()==2:
        vertex=sp.solve(sp.diff(poly_expr,x),x)
        candidates.extend(v for v in vertex if v.is_real and sp.N(v)>=-1 and sp.N(v)<=1)
    minimum=min(abs(float(sp.N(poly_expr.subs(x,c),30))) for c in candidates)
    return {'valid':minimum>0.0,'minimum_absolute_value':minimum,'reason':'no source-divisor zero on closed [-1,1]'}
def main():
    scores=json.loads((ROOT/'results/assessment.json').read_text())
    enriched=[]
    for row in scores['rows']:
        tree=ast.parse(row['offered_equation'],mode='eval')
        full=symbolic(tree)
        reduced=sp.cancel(full)
        num,den=sp.fraction(reduced)
        divs=[interval_min_abs(d) for d in source_divisors(tree)]
        enriched.append({**row,'offered_numerator_degree':polynomial_degree(num),
            'offered_denominator_degree':polynomial_degree(den),
            'source_divisor_checks':divs,
            'winner_is_offered_expression':sp.cancel(symbolic(ast.parse(row['winner_equation'],mode='eval'))-full)==0})
    result={**scores,'rows':enriched,'analysis':'Exact decimal-rational SymPy parsing of complete exported tree; source divisors retained before cancellation.'}
    (ROOT/'results/refinement-assessment.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    lines=['# Four-search scorecard','',
      'Held-out error is independently recomputed RMSE / max(1, training-target RMS); recovery threshold is <= 1e-6. Degrees are those of the offered equation after rational cancellation; original source divisors are checked separately.', '',
      '| Task | refineWithLM | Initializer status / detail | Initializer work | Offered degrees (num/den) | Offered held-out NRMSE | Winner held-out NRMSE | Search improved initializer (train / held-out) | Recovery | Candidate evals | Fit-loss attempts | Search LM objective/Jacobian/math ops | Init CPU / total executable CPU s |',
      '|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---|---:|']
    for r in enriched:
      o,w=r['offered_heldout'],r['winner_heldout']
      lines.append(f"| {r['task']} | {r['mode']} | {r['initializer_status']} / {r['initializer_detail']} | {r['initializer_work_units']} | {r['offered_numerator_degree']}/{r['offered_denominator_degree']} | {o['normalized_rmse']:.9g} | {w['normalized_rmse']:.9g} | {r['search_improved_initializer_training']} / {r['search_improved_initializer_heldout']} | {w['recovered']} | {r['candidate_evaluations']} | {r['fitting_loss_attempts']} | {r['lm_objective_evaluations']}/{r['lm_jacobian_evaluations']}/{r['lm_mathematical_operations']} | {r['initializer_cpu_seconds']:.6f} / {r['total_cpu_seconds']:.6f} |")
    lines += ['', '## Frozen equations', '']
    for r in enriched:
      lines += [f"### Task {r['task']} / {r['mode']}", '', f"Offered: `{r['offered_equation']}`", '', f"Winner: `{r['winner_equation']}`", '', f"Original source-divisor check: {r['source_divisor_checks']}", '']
    (ROOT/'results/SCORECARD.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'status':'enriched','rows':len(enriched),'degrees':[(r['task'],r['mode'],r['offered_numerator_degree'],r['offered_denominator_degree']) for r in enriched]},sort_keys=True))
if __name__=='__main__': main()
