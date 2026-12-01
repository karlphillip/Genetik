#!/usr/bin/env python3
"""Independent additive checks for the frozen fixed-tree diagnostic; no fitting."""
import ast, csv, hashlib, json
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'v1'
OUT = Path(__file__).resolve().parents[1] / 'outputs' / 'additive-assessment.json'
HOLD = ROOT / 'inputs/task_A-assessment.csv'
NEG = ROOT / 'plan/frozen-program/runs/negative-g-rank-aware-target/stdout.bin'
POS = Path(__file__).resolve().parents[5] / 'research' / 'fixed_topology_fit_diagnostic_20261201/evidence/v1/v2/frozen-program/runs/target-always-rank-aware-lm/stdout.bin'

def sha(b): return hashlib.sha256(b).hexdigest()
def read_rows(path):
    raw=path.read_bytes(); return raw, [(Q(r['x']),Q(r['y'])) for r in csv.DictReader(raw.decode().splitlines())]
def exact_eval(n,x):
    if isinstance(n,ast.Constant): return Q.from_float(float(n.value))
    if isinstance(n,ast.Name): return x
    if isinstance(n,ast.UnaryOp): return -exact_eval(n.operand,x)
    if isinstance(n,ast.BinOp):
        a,b=exact_eval(n.left,x),exact_eval(n.right,x)
        if isinstance(n.op,ast.Add): return a+b
        if isinstance(n.op,ast.Sub): return a-b
        if isinstance(n.op,ast.Mult): return a*b
        if isinstance(n.op,ast.Div): return a/b
    raise ValueError(ast.dump(n))
def float_eval(n,x):
    if isinstance(n,ast.Constant): return float(n.value)
    if isinstance(n,ast.Name): return float(x)
    if isinstance(n,ast.UnaryOp): return -float_eval(n.operand,x)
    if isinstance(n,ast.BinOp):
        a,b=float_eval(n.left,x),float_eval(n.right,x)
        if isinstance(n.op,ast.Add): return a+b
        if isinstance(n.op,ast.Sub): return a-b
        if isinstance(n.op,ast.Mult): return a*b
        if isinstance(n.op,ast.Div): return a/b
    raise ValueError(ast.dump(n))
def expr_ast(s): return ast.parse(s.replace('x0','x'),mode='eval').body
def dec(q): return format(float(q),'.18g') if q.denominator.bit_length()<1024 else str(q)

def run():
    hold_raw, rows=read_rows(HOLD); neg_raw=NEG.read_bytes(); neg=json.loads(neg_raw)
    pos=json.loads(POS.read_text()); expr=pos['equation']; n=expr_ast(expr)
    # Bind the claimed parameterized tree structure and its fitted binary64 constants.
    # F = x - ((a+x)*(((b*c)*d)+x))/(((e*f)-x)*g)
    vals=[Q.from_float(float(v)) for v in pos['returned_literal_values']]
    a,b,c,d,e,f,g=vals; q=e*f
    # P = (x-q)(x+4)(F-T), polynomial coefficients in ascending order.
    # Algebraically P=(x+4)*((x-q)*(x-T)+N/g), N=(a+x)*((b*c*d)+x).
    # Expanded coefficient construction, exact over binary64 literal rationals.
    def mul(p,r):
        z=[Q(0)]*(len(p)+len(r)-1)
        for i,u in enumerate(p):
            for j,v in enumerate(r): z[i+j]+=u*v
        return z
    def add(p,r):
        z=[Q(0)]*max(len(p),len(r))
        for i,u in enumerate(p): z[i]+=u
        for i,v in enumerate(r): z[i]+=v
        return z
    # (x-q)*(x^2+6x-3) + N*(x+4)/g ; this is P exactly.
    xm_q=[-q,Q(1)]; x2p6xm3=[Q(-3),Q(6),Q(1)]
    N=mul([a,Q(1)],[b*c*d,Q(1)])
    P=add(mul(xm_q,x2p6xm3),[Q(0)])
    term=mul(N,[Q(4),Q(1)])
    if len(P)<len(term): P += [Q(0)]*(len(term)-len(P))
    for i,v in enumerate(term): P[i]+=v/g
    P += [Q(0)]*(4-len(P))
    assert len(P)==4 and P[3]==1+1/g
    grid=[x for x,y in rows]
    assert len(rows)==16 and [grid[i] for i in (0,5,10,15)]==[Q(-29,32),Q(-9,32),Q(11,32),Q(31,32)]
    assert all(grid[i+5]-grid[i]==Q(5,8) for i in range(11))
    # For cubic leading coefficient c and h=5/8: forward third difference is 6*c*h^3.
    third=6*P[3]*Q(5,8)**3
    target_min=Q(3375,2048)
    assert g>0 and g<=8 and third>=target_min
    # Convex quadratic A=(x-q)(x+4): max absolute on closed interval is at endpoints or its vertex.
    # Evaluate all candidate extrema exactly.
    A=lambda x:(x-q)*(x+4)
    vertex=(q-4)/2
    candidates=[Q(-1),Q(1)] + ([vertex] if -1<=vertex<=1 else [])
    maxA=max(abs(A(x)) for x in candidates)
    assert maxA<=325
    # Exact target-vs-stored CSV rounding contribution to the selected third difference.
    inds=(0,5,10,15); weights=(-1,3,-3,1)
    rounding=sum((Q(w)*A(rows[i][0])*(rows[i][1]-(3-2*rows[i][0])/(4+rows[i][0]))) for i,w in zip(inds,weights))
    assert target_min-abs(rounding)>0
    score_lower=Q(135,851968)
    adjusted_lower=(target_min-abs(rounding))/(Q(10400))
    # Actual serialized target discrepancy's bound in normalized RMSE units; denominator=max(1,train RMS)=1.
    assert score_lower==target_min/Q(10400)
    # Negative result's source-level divisor minima, keeping g multiplier separate.
    nl=[Q.from_float(float(v)) for v in neg['returned_literal_values']]
    en,fn,gn=nl[4],nl[5],nl[6]; qn=en*fn
    min_div=min(abs(qn-Q(-1)),abs(qn-Q(1))) if abs(qn)>1 else Q(0)
    min_scaled=abs(gn)*min_div
    # Re-evaluate the frozen negative model in binary64, rounding at every tree operation.
    na=expr_ast(neg['equation'])
    float_errors=[float_eval(na,float(x))-float(y) for x,y in rows]
    float_rmse=(sum(v*v for v in float_errors)/len(rows))**0.5
    # Historical metric uses exact rational operations and rounds only at the final score.
    exact_errors=[float(exact_eval(na,Q.from_float(float(x))))-float(y) for x,y in rows]
    exact_then_round=(sum(v*v for v in exact_errors)/len(rows))**0.5
    result={
      'kind':'additive offline assessment; frozen v1 records and historical assessment not modified',
      'inputs':{'heldout_sha256':sha(hold_raw),'positive_model_sha256':sha(POS.read_bytes()),'negative_model_sha256':sha(neg_raw)},
      'positive_g_rmse_lower_bound':{
        'heldout_row_count':16,'selected_rows':[0,5,10,15],
        'selected_x':['-29/32','-9/32','11/32','31/32'],'spacing':'5/8',
        'q_ef_exact':str(q),'g_exact':str(g),'P_coefficients_ascending':[str(v) for v in P],
        'P_cubic_leading_coefficient_exact':str(P[3]),'third_difference_exact':str(third),
        'third_difference_minimum_for_0_lt_g_le_8':str(target_min),
        'max_abs_(x-q)(x+4)_exact_on_closed_interval':str(maxA),
        'asserted_product_bound':325,
        'inequalities':'For each selected row |F-T| <= 4 R (since 16-row RMSE R); |(x-q)(x+4)| <= 325. Thus each |P_i| <= 1300 R. The third-difference absolute weights sum to 8, hence |Delta^3 P| <= 10400 R. Since Delta^3 P >= 3375/2048, mathematical-target RMSE R >= 135/851968.',
        'mathematical_target_rmse_lower_bound_exact':str(score_lower),
        'stored_target_rounding':{
          'exact_signed_contribution_to_selected_delta3':str(rounding),
          'absolute_contribution':str(abs(rounding)),
          'rmse_effect_bound_exact':str(abs(rounding)/10400),
          'rounding_adjusted_rmse_lower_bound_exact':str(adjusted_lower),
          'rounding_adjusted_rmse_lower_bound_decimal':dec(adjusted_lower),
          'method':'Exact rational difference between each CSV y and T(x), multiplied by A(x) and the signed third-difference weights.'},
        'observed_positive_comparator_normalized_heldout_rmse':0.004814484299821334,
        'normalization':'max(1, training-target RMS); for this task the denominator is 1.'},
      'positive_start_g_plus_minus_1':'The pre-existing training calculation is a local sensitivity check only: one-unit perturbations on the saved training grid with other literals fixed; it is not the RMSE lower-bound proof.',
      'negative_model_source_divisor':{
        'q_ef_exact':str(qn),'min_abs_ef_minus_x_on_closed_minus1_to1_exact':str(min_div),
        'min_abs_ef_minus_x_decimal':dec(min_div),
        'min_abs_g_times_ef_minus_x_on_closed_minus1_to1_exact':str(min_scaled),
        'min_abs_g_times_ef_minus_x_decimal':dec(min_scaled)},
      'negative_model_heldout_replay':{
        'binary64_round_each_original_tree_operation_rmse':float_rmse,
        'binary64_round_each_operation_normalized_rmse':float_rmse,
        'historical_exact_then_round_rmse':exact_then_round,
        'historical_exact_then_round_normalized_rmse':exact_then_round,
        'difference_binary64_minus_historical':float_rmse-exact_then_round,
        'method':'Both scores are recomputed offline from the same frozen negative equation and rows. Binary64 replay rounds after every original AST operation; historical replay uses Fraction arithmetic for each operation and converts only final row errors to binary64.'}
    }
    OUT.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=='__main__': run()
