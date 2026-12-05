#!/usr/bin/env python3
"""Training-only selector and independent held-out/equivalence assessor."""
import ast, csv, json, math, sys
from pathlib import Path
import sympy as sp

X = sp.Symbol("x", real=True)
DOMAIN = sp.Interval(-1, 1)

def rows(path):
    with open(path, newline="", encoding="ascii") as f:
        return [(float(r["x0"]), float(r["y"])) for r in csv.DictReader(f)]

def to_symbolic(node, divisors):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int,float)):
        return sp.Rational(str(node.value))
    if isinstance(node, ast.Name) and node.id == "x": return X
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub): return -to_symbolic(node.operand, divisors)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        args=[to_symbolic(a,divisors) for a in node.args]
        if node.func.id == "sin" and len(args)==1: return sp.sin(args[0])
        if node.func.id == "powi" and len(args)==2 and args[1].is_Integer: return args[0]**int(args[1])
    if isinstance(node, ast.BinOp):
        a=to_symbolic(node.left,divisors); b=to_symbolic(node.right,divisors)
        if isinstance(node.op,ast.Add): return a+b
        if isinstance(node.op,ast.Sub): return a-b
        if isinstance(node.op,ast.Mult): return a*b
        if isinstance(node.op,ast.Div):
            divisors.append((node.right, b))
            return a/b
    raise ValueError("unsupported expression node")

def parse_equation(text):
    tree=ast.parse(text.replace("x0","x"), mode="eval").body
    divs=[]; expr=to_symbolic(tree,divs)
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

def interval_ast(n):
    if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)): return float(n.value),float(n.value)
    if isinstance(n,ast.Name) and n.id=="x": return -1.,1.
    if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):
        q=interval_ast(n.operand); return None if q is None else (-q[1],-q[0])
    if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
        if n.func.id=="sin": return -1.,1.
        if n.func.id=="powi" and len(n.args)==2:
            q=interval_ast(n.args[0]);
            if q is None: return None
            try: k=int(eval_ast(n.args[1],0))
            except Exception:return None
            if k<0 and q[0]<=0<=q[1]:return None
            vals=[q[0]**k,q[1]**k]
            if k%2==0 and q[0]<=0<=q[1]: vals.append(0.)
            return min(vals),max(vals)
    if isinstance(n,ast.BinOp):
        a,b=interval_ast(n.left),interval_ast(n.right)
        if a is None or b is None:return None
        if isinstance(n.op,ast.Add):return a[0]+b[0],a[1]+b[1]
        if isinstance(n.op,ast.Sub):return a[0]-b[1],a[1]-b[0]
        if isinstance(n.op,ast.Mult):
            if ast.dump(n.left)==ast.dump(n.right):
                v=0. if a[0]<=0<=a[1] else min(a[0]*a[0],a[1]*a[1]);return v,max(a[0]*a[0],a[1]*a[1])
            z=[a[0]*b[0],a[0]*b[1],a[1]*b[0],a[1]*b[1]];return min(z),max(z)
        if isinstance(n.op,ast.Div):
            if b[0]<=0<=b[1]:return None
            z=[a[0]/b[0],a[0]/b[1],a[1]/b[0],a[1]/b[1]];return min(z),max(z)
    return None

def divisor_domain(divisors):
    rows_out=[]; overall="valid_proven"
    for source, sym in divisors:
        result={"source_divisor":ast.unparse(source)}
        try:
            interval=interval_ast(source)
            if interval is not None and (interval[0]>0 or interval[1]<0):
                result.update(status="valid_proven",minimum_absolute_lower_bound=min(abs(interval[0]),abs(interval[1])))
            else:
                poly=sp.Poly(sym,X)
                endpoint_values=(poly.eval(-1),poly.eval(1))
                if endpoint_values[0]==0 or endpoint_values[1]==0:
                    result.update(status="invalid_zero",roots=[-1.0 if endpoint_values[0]==0 else 1.0])
                elif poly.count_roots(-1,1)>0:
                    result.update(status="invalid_zero",roots="interior polynomial root")
                else:
                    result.update(status="valid_proven",minimum_absolute_lower_bound=None)
        except sp.PolynomialError:
            result.update(status="uncertain",solver_result="non-polynomial divisor and interval contains zero")
        except Exception as e: result.update(status="uncertain",reason=str(e))
        if result["status"]=="invalid_zero":overall="invalid"
        elif result["status"]!="valid_proven" and overall!="invalid":overall="uncertain"
        rows_out.append(result)
    return {"status":overall,"divisors":rows_out,"divisor_count":len(rows_out)}

def candidate_report(c, train):
    tree,expr,divs=parse_equation(c["equation"])
    domain=divisor_domain(divs)
    return {**c,"domain":domain,"training_normalized_rmse":math.sqrt(c["training_mse"])/max(1.0,math.sqrt(sum(y*y for _,y in train)/len(train)))}

def select(search_output, training_path, task):
    train=rows(training_path); candidate_by_expr={}
    for c in search_output.get("selector_candidates",[]): candidate_by_expr[c["equation"]]=c
    cands=[candidate_report(c,train) for c in candidate_by_expr.values()]
    if not cands: raise ValueError("search returned no candidate records")
    # The search winner is the min training MSE, then node count, then canonical text.
    lowest=min(cands,key=lambda c:(c["training_mse"],c["nodes"],c["equation"]))
    qualifies=[c for c in cands if c["domain"]["status"]=="valid_proven" and c["training_normalized_rmse"]<=0.01]
    simple=min(qualifies,key=lambda c:(c["nodes"],c["training_mse"],c["equation"])) if qualifies else None
    return {"task":task,"seed":search_output["seed"],"selector_candidate_count":len(cands),
            "candidate_set_scope":"union of public best-seen candidate and final committed Pareto frontier; both selectors use this same already-scored set",
            "ordinary_lowest_training_loss":lowest,
            "simplest_valid_training_qualifier":simple,
            "simplest_empty_reason":None if simple else "no candidate in the returned selector set was both source-domain-valid on [-1,1] and within normalized training RMSE <= 0.01",
            "evaluated_structure_evidence":"Candidates in this returned set were evaluated. Absence from the set does not establish that a structure was never evaluated earlier and later discarded."}

def score(equation, train_path, held_path):
    train,held=rows(train_path),rows(held_path); tree,expr,divs=parse_equation(equation)
    train_rms=math.sqrt(sum(y*y for _,y in train)/len(train))
    errors=[eval_ast(tree,x)-y for x,y in held]
    rmse=math.sqrt(sum(e*e for e in errors)/len(errors))
    return {"heldout_rmse":rmse,"normalized_rmse":rmse/max(1.0,train_rms),"recovered":rmse/max(1.0,train_rms)<=1e-6,
            "heldout_rows":len(held),"training_target_rms":train_rms,"domain":divisor_domain(divs)}

def main():
    mode=sys.argv[1]
    if mode=="select":
        _,_,path,task=sys.argv
        print(json.dumps(select(json.load(sys.stdin),path,task),sort_keys=True,separators=(",",":")))
    elif mode=="score":
        _,equation,train_path,held_path=sys.argv
        print(json.dumps(score(equation,train_path,held_path),sort_keys=True,separators=(",",":")))
    else: raise ValueError("unknown assessor mode")

if __name__=="__main__": main()
