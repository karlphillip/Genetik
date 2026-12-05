#!/usr/bin/env python3
"""Training-only selector and independent held-out/equivalence assessor."""
import ast, csv, json, math, sys
from fractions import Fraction
from pathlib import Path
import sympy as sp

X = sp.Symbol("x", real=True)
DOMAIN = sp.Interval(-1, 1)

def rows(path):
    with open(path, newline="", encoding="ascii") as f:
        return [(float(r["x0"]), float(r["y"])) for r in csv.DictReader(f)]

def exact_literal(node, source):
    # Keep the source decimal, rather than its rounded Python float value.
    # This is required for sound source-domain checks near cancellation.
    return Fraction(ast.get_source_segment(source, node))

def exact_source_signature(node, source):
    """Structural identity with numeric tokens compared as exact decimals."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        value=exact_literal(node,source)
        return ("literal",value.numerator,value.denominator)
    if isinstance(node, ast.Name): return ("name",node.id)
    if isinstance(node, ast.UnaryOp):
        return (type(node.op).__name__,exact_source_signature(node.operand,source))
    if isinstance(node, ast.BinOp):
        return (type(node.op).__name__,exact_source_signature(node.left,source),exact_source_signature(node.right,source))
    if isinstance(node, ast.Call) and isinstance(node.func,ast.Name):
        return ("call",node.func.id,tuple(exact_source_signature(arg,source) for arg in node.args))
    return ("unsupported",ast.dump(node,include_attributes=False))

def to_symbolic(node, divisors, source):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int,float)):
        value=exact_literal(node,source)
        return sp.Rational(value.numerator,value.denominator)
    if isinstance(node, ast.Name) and node.id == "x": return X
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub): return -to_symbolic(node.operand, divisors,source)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        args=[to_symbolic(a,divisors,source) for a in node.args]
        if node.func.id == "sin" and len(args)==1: return sp.sin(args[0])
        if node.func.id == "powi" and len(args)==2 and args[1].is_Integer: return args[0]**int(args[1])
    if isinstance(node, ast.BinOp):
        a=to_symbolic(node.left,divisors,source); b=to_symbolic(node.right,divisors,source)
        if isinstance(node.op,ast.Add): return a+b
        if isinstance(node.op,ast.Sub): return a-b
        if isinstance(node.op,ast.Mult): return a*b
        if isinstance(node.op,ast.Div):
            divisors.append((node.right, b))
            return a/b
    raise ValueError("unsupported expression node")

def parse_equation(text):
    source=text.replace("x0","x")
    tree=ast.parse(source, mode="eval").body
    divs=[]; expr=to_symbolic(tree,divs,source)
    return tree,expr,divs

def eval_ast(n,x):
    if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)): return float(n.value)
    if isinstance(n,ast.Name) and n.id=="x": return x
    if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub): return -eval_ast(n.operand,x)
    if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
        a=[eval_ast(v,x) for v in n.args]
        if n.func.id=="sin" and len(a)==1:return math.sin(a[0])
        if n.func.id=="powi" and len(a)==2 and a[1]==int(a[1]):return a[0]**int(a[1])
    if isinstance(n,ast.BinOp):
        a,b=eval_ast(n.left,x),eval_ast(n.right,x)
        if isinstance(n.op,ast.Add):return a+b
        if isinstance(n.op,ast.Sub):return a-b
        if isinstance(n.op,ast.Mult):return a*b
        if isinstance(n.op,ast.Div):return a/b
    raise ValueError("unsupported expression")

def interval_ast(n,source):
    if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)):
        q=exact_literal(n,source);return q,q
    if isinstance(n,ast.Name) and n.id=="x": return Fraction(-1),Fraction(1)
    if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):
        q=interval_ast(n.operand,source); return None if q is None else (-q[1],-q[0])
    if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
        if n.func.id=="sin": return Fraction(-1),Fraction(1)
        if n.func.id=="powi" and len(n.args)==2:
            q=interval_ast(n.args[0],source);
            if q is None: return None
            try:
                exponent=to_symbolic(n.args[1],[],source)
                if not exponent.is_Integer:return None
                k=int(exponent)
            except Exception:return None
            if k<0 and q[0]<=0<=q[1]:return None
            vals=[q[0]**k,q[1]**k]
            if k%2==0 and q[0]<=0<=q[1]: vals.append(Fraction(0))
            return min(vals),max(vals)
    if isinstance(n,ast.BinOp):
        a,b=interval_ast(n.left,source),interval_ast(n.right,source)
        if a is None or b is None:return None
        if isinstance(n.op,ast.Add):return a[0]+b[0],a[1]+b[1]
        if isinstance(n.op,ast.Sub):return a[0]-b[1],a[1]-b[0]
        if isinstance(n.op,ast.Mult):
            if exact_source_signature(n.left,source)==exact_source_signature(n.right,source):
                v=Fraction(0) if a[0]<=0<=a[1] else min(a[0]*a[0],a[1]*a[1]);return v,max(a[0]*a[0],a[1]*a[1])
            z=[a[0]*b[0],a[0]*b[1],a[1]*b[0],a[1]*b[1]];return min(z),max(z)
        if isinstance(n.op,ast.Div):
            if b[0]<=0<=b[1]:return None
            z=[a[0]/b[0],a[0]/b[1],a[1]/b[0],a[1]/b[1]];return min(z),max(z)
    return None

def source_is_polynomial(n,source):
    if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)): return True
    if isinstance(n,ast.Name): return n.id=="x"
    if isinstance(n,ast.UnaryOp): return isinstance(n.op,(ast.USub,ast.UAdd)) and source_is_polynomial(n.operand,source)
    if isinstance(n,ast.BinOp):
        return isinstance(n.op,(ast.Add,ast.Sub,ast.Mult)) and source_is_polynomial(n.left,source) and source_is_polynomial(n.right,source)
    if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="powi" and len(n.args)==2:
        try:
            exponent=to_symbolic(n.args[1],[],source)
            return exponent.is_Integer and exponent>=0 and source_is_polynomial(n.args[0],source)
        except Exception:
            return False
    return False

def divisor_domain(divisors,source):
    rows_out=[]; overall="valid_proven"
    for source_node, sym in divisors:
        result={"source_divisor":ast.get_source_segment(source,source_node)}
        try:
            enclosure=interval_ast(source_node,source)
            if enclosure is not None and (enclosure[0]>0 or enclosure[1]<0):
                result.update(status="valid_proven",minimum_absolute_lower_bound=float(min(abs(enclosure[0]),abs(enclosure[1]))))
            else:
                if not source_is_polynomial(source_node,source):
                    raise sp.PolynomialError("source divisor is non-polynomial; interval enclosure contains zero")
                poly=sp.Poly(sym,X)
                endpoint_values=(poly.eval(-1),poly.eval(1))
                if endpoint_values[0]==0 or endpoint_values[1]==0:
                    result.update(status="invalid_zero",roots=[-1.0 if endpoint_values[0]==0 else 1.0])
                elif poly.count_roots(-1,1)>0:
                    result.update(status="invalid_zero",roots="interior polynomial root")
                else:
                    result.update(status="valid_proven",minimum_absolute_lower_bound=None,
                                  proof="exact polynomial root count on closed interval")
        except sp.PolynomialError:
            result.update(status="uncertain",solver_result="non-polynomial divisor and interval contains zero")
        except Exception as e: result.update(status="uncertain",reason=str(e))
        if result["status"]=="invalid_zero":overall="invalid"
        elif result["status"]!="valid_proven" and overall!="invalid":overall="uncertain"
        rows_out.append(result)
    return {"status":overall,"divisors":rows_out,"divisor_count":len(rows_out)}

def candidate_report(c, train):
    tree,expr,divs=parse_equation(c["equation"])
    domain=divisor_domain(divs,c["equation"].replace("x0","x"))
    return {**c,"domain":domain,"training_normalized_rmse":math.sqrt(c["training_mse"])/max(1.0,math.sqrt(sum(y*y for _,y in train)/len(train)))}

def select(search_output, training_path, task):
    train=rows(training_path); candidate_by_expr={}
    for c in search_output.get("selector_candidates",[]): candidate_by_expr[c["equation"]]=c
    cands=[candidate_report(c,train) for c in candidate_by_expr.values()]
    if not cands: raise ValueError("search returned no candidate records")
    # The search winner is the min training MSE, then node count, then canonical text.
    lowest=min(cands,key=lambda c:(c["training_mse"],c["nodes"],c["equation"]))
    result={"task":task,"seed":search_output["seed"],"selector_candidate_count":len(cands),
            "candidate_set_scope":"same captured already-scored best-so-far/Pareto candidate set; no fitting or prediction work is added by selection",
            "ordinary_lowest_training_loss":lowest}
    for selector,threshold in (("simplest_train_0_01",0.01),("simplest_train_1e_6",1e-6)):
        eligible=[c for c in cands if c["domain"]["status"]=="valid_proven" and c["training_normalized_rmse"]<=threshold]
        result[selector]=min(eligible,key=lambda c:(c["nodes"],c["training_mse"],c["equation"])) if eligible else None
        result[selector+"_empty_reason"]=None if eligible else f"no source-domain-valid candidate met normalized training RMSE <= {threshold:g}"
    result["evaluated_structure_evidence"]="Candidates in this captured set were evaluated. Absence from the set does not establish that a structure was never evaluated earlier and later discarded."
    return result

def score(equation, train_path, held_path):
    train,held=rows(train_path),rows(held_path); tree,expr,divs=parse_equation(equation)
    train_rms=math.sqrt(sum(y*y for _,y in train)/len(train))
    errors=[eval_ast(tree,x)-y for x,y in held]
    rmse=math.sqrt(sum(e*e for e in errors)/len(errors))
    return {"heldout_rmse":rmse,"normalized_rmse":rmse/max(1.0,train_rms),"recovered":rmse/max(1.0,train_rms)<=1e-6,
            "heldout_rows":len(held),"training_target_rms":train_rms,"domain":divisor_domain(divs,equation.replace("x0","x"))}

def structural_assessment(equation, task, reference):
    tree,candidate,divs=parse_equation(equation)
    target=sp.sympify(reference,locals={"x":X,"sin":sp.sin},rational=True)
    candidate_sines=candidate.atoms(sp.sin);target_sines=target.atoms(sp.sin)
    exact=None;work_candidate=candidate;work_target=target;symbols=[]
    if candidate_sines==target_sines:
        substitutions={atom:sp.Dummy(f"s{i}") for i,atom in enumerate(sorted(candidate_sines,key=str))}
        work_candidate=candidate.xreplace(substitutions);work_target=target.xreplace(substitutions)
        symbols=list(substitutions.values())
        try:exact=sp.Poly(sp.together(work_candidate-work_target).as_numer_denom()[0],X,*symbols).is_zero
        except Exception:exact=None
    elif task=="A" and not candidate_sines:
        try:exact=sp.Poly(sp.together(candidate-target).as_numer_denom()[0],X).is_zero
        except Exception:exact=None
    elif task=="B" and not candidate_sines:
        # A rational-only expression cannot equal the frozen nonzero sinusoidal
        # component on an interval; preserve the absent component explicitly.
        exact=False
    result={"exact_identity":exact,"source_divisor_validity":divisor_domain(divs,equation.replace("x0","x")),
            "approximate_form":"not_decidable","maximum_coefficient_difference":None}
    if sum(1 for _ in ast.walk(tree))>60:
        result["exact_identity"]=None
        result["approximate_reason"]="structural comparison complexity cap; retained as uncertain"
        return result
    try:
        if candidate_sines!=target_sines:raise ValueError("candidate sine basis differs or is undecidable")
        rational=work_candidate;target_rational=work_target;sine_diff=0.0
        if symbols:
            symbol=symbols[0]
            rational=work_candidate.subs(symbol,0);target_rational=work_target.subs(symbol,0)
            coeff=sp.diff(work_candidate,symbol);target_coeff=sp.diff(work_target,symbol)
            if symbol in coeff.free_symbols or symbol in target_coeff.free_symbols:raise ValueError("not linear in sine basis")
            if task=="B":
                if coeff.has(X) or target_coeff.has(X):raise ValueError("sine amplitude depends on x")
                sine_diff=abs(float(coeff-target_coeff))
        elif task=="B":raise ValueError("candidate is rational-only; target sine component absent")
        cn,cd=sp.fraction(rational);tn,td=sp.fraction(target_rational)
        cn=sp.Poly(cn,X);cd=sp.Poly(cd,X);tn=sp.Poly(tn,X);td=sp.Poly(td,X)
        degree=max(cn.degree(),cd.degree(),tn.degree(),td.degree())
        cv=[float(cn.nth(i)) for i in range(degree+1)]+[float(cd.nth(i)) for i in range(degree+1)]
        tv=[float(tn.nth(i)) for i in range(degree+1)]+[float(td.nth(i)) for i in range(degree+1)]
        dot=sum(a*b for a,b in zip(cv,tv));norm=sum(a*a for a in cv)
        if norm==0:raise ValueError("zero rational form")
        scale=dot/norm;diff=max(abs(scale*a-b) for a,b in zip(cv,tv));diff=max(diff,sine_diff)
        result.update(approximate_form="rational-rescaling-and-sine-component",maximum_coefficient_difference=diff,
                      approximate_agreement_at_0_01=diff<=0.01)
    except Exception as e:result["approximate_reason"]=str(e)
    return result

def main():
    mode=sys.argv[1]
    if mode=="select":
        _,_,path,task=sys.argv
        print(json.dumps(select(json.load(sys.stdin),path,task),sort_keys=True,separators=(",",":")))
    elif mode=="score":
        _,equation,train_path,held_path=sys.argv
        print(json.dumps(score(equation,train_path,held_path),sort_keys=True,separators=(",",":")))
    elif mode=="structure":
        _,equation,task,reference=sys.argv
        print(json.dumps(structural_assessment(equation,task,reference),sort_keys=True,separators=(",",":")))
    else: raise ValueError("unknown assessor mode")

if __name__=="__main__": main()
