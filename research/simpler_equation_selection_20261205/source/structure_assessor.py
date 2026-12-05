#!/usr/bin/env python3
"""Post-freeze structural/equation assessment; reference formulas live only here."""
import json,sys,ast
from pathlib import Path
import sympy as sp
from assess_select import parse_equation,divisor_domain

X=sp.Symbol("x",real=True)
RATIONAL_A=(sp.Rational(62,100)-sp.Rational(21,100)*X+sp.Rational(13,100)*X**2)/(sp.Rational(135,100)+sp.Rational(11,100)*X+sp.Rational(6,100)*X**2)
RATIONAL_B=(sp.Rational(52,100)-sp.Rational(17,100)*X+sp.Rational(8,100)*X**2)/(sp.Rational(125,100)+sp.Rational(14,100)*X+sp.Rational(5,100)*X**2)
SINE_B=sp.Rational(26,100)*sp.sin(sp.Rational(9,10)*X)
TARGETS={"A":RATIONAL_A,"B":RATIONAL_B+SINE_B}

def coefficient_delta(candidate,task):
    target=RATIONAL_A if task=="A" else RATIONAL_B
    sine_delta=None
    expr=sp.expand(candidate)
    if task=="B":
        sine=sp.sin(sp.Rational(9,10)*X)
        sin_atoms=expr.atoms(sp.sin)
        if any(atom!=sine for atom in sin_atoms):return {"status":"not_decidable_other_sinusoid","max_abs_coefficient_difference":None}
        amp=sp.expand(expr).coeff(sine)
        if amp.has(X):return {"status":"not_decidable_variable_sine_amplitude","max_abs_coefficient_difference":None}
        rational=sp.cancel(expr-amp*sine)
        if rational.has(sp.sin):return {"status":"not_decidable_sinusoidal_remainder","max_abs_coefficient_difference":None}
        sine_delta=abs(float(amp-sp.Rational(26,100)))
        expr=rational
    try:
        n,d=sp.fraction(sp.cancel(expr));tn,td=sp.fraction(target)
        np_=sp.Poly(n,X);dp=sp.Poly(d,X);tnp=sp.Poly(tn,X);tdp=sp.Poly(td,X)
        dc=dp.nth(0)
        if dc==0:return {"status":"not_decidable_zero_denominator_constant","max_abs_coefficient_difference":None}
        scale=tdp.nth(0)/dc
        maxdeg=max(np_.degree(),dp.degree(),tnp.degree(),tdp.degree())
        diffs=[abs(float(scale*np_.nth(i)-tnp.nth(i))) for i in range(maxdeg+1)]
        diffs += [abs(float(scale*dp.nth(i)-tdp.nth(i))) for i in range(maxdeg+1)]
        if sine_delta is not None:diffs.append(sine_delta)
        delta=max(diffs,default=0.0)
        return {"status":"measured","normalization":"candidate denominator constant matched to target denominator constant",
                "max_abs_coefficient_difference":delta,"agreement_at_0_01":delta<=0.01,"sine_amplitude_abs_difference":sine_delta}
    except Exception as e:return {"status":"not_decidable_nonrational_decomposition","max_abs_coefficient_difference":None,"reason":str(e)}

def common_node_count(node):
    if isinstance(node,ast.Constant):return 1
    if isinstance(node,ast.Name):return 1
    if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.USub) and isinstance(node.operand,ast.Constant):return 1
    if isinstance(node,ast.BinOp):return 1+common_node_count(node.left)+common_node_count(node.right)
    if isinstance(node,ast.UnaryOp):return 1+common_node_count(node.operand)
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name):
        if node.func.id=="powi" and len(node.args)==2:return 1+common_node_count(node.args[0])
        return 1+sum(common_node_count(a) for a in node.args)
    raise ValueError("unsupported node for common size rule")

def classify(equation,task):
    tree,expr,divs=parse_equation(equation);domain=divisor_domain(divs)
    try: identity=sp.cancel(sp.together(expr-TARGETS[task]))==0
    except Exception: identity=None
    return {"equation":equation,"nodes":common_node_count(tree),
            "identity_after_cancellation":identity,"original_divisor_domain":domain,
            "exact_generating_form_recovery":identity is True and domain["status"]=="valid_proven",
            "approximate_coefficient_agreement":coefficient_delta(expr,task)}

def main():
    freeze=json.loads(Path(sys.argv[1]).read_text()); raw_by_run={x["run_id"]:x for x in freeze["search_records"]}
    results=[]
    for row in freeze["runs"]:
        task=row["task"];rid=row["run_id"];raw=raw_by_run[rid]
        all_candidates=raw.get("selector_candidates",[])
        refs=[]
        for c in all_candidates:
            item=classify(c["equation"],task)
            if item["exact_generating_form_recovery"] or item["approximate_coefficient_agreement"].get("agreement_at_0_01"):
                refs.append(item)
        selected={}
        for selector in ("ordinary_lowest_training_loss","simplest_valid_training_qualifier"):
            chosen=row.get(selector)
            selected[selector]=None if chosen is None else classify(chosen["equation"],task)
        recognized=bool(refs)
        chosen_eq={v["equation"] for v in selected.values() if v}
        passed=[c for c in refs if c["equation"] not in chosen_eq]
        results.append({"run_id":rid,"task":task,"seed":row["seed"],"returned_candidate_set_size":len(all_candidates),
                        "recognized_form_in_returned_candidate_set":recognized,"recognized_candidates":refs,
                        "selection_passed_over_recognized_form":bool(passed),"passed_over_candidates":passed,
                        "all_history_evaluation_status":"unknown; public result does not expose a complete historical candidate trace",
                        "selected_outputs":selected})
    print(json.dumps({"status":"assessed","structural_rows":results,
                      "rule":"exact identity is algebraic cancellation plus separately valid original divisors; coefficient distance is scale-normalized with <=0.01 approximate-agreement threshold"},sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
