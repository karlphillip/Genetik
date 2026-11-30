#!/usr/bin/env python3
"""Independent rational-function scorer and offline target-blind-trace classifier."""
import ast, base64, csv, json, math, pathlib, re, signal, sys, zlib
import sympy as sp

TARGETS = {
    "task_A": lambda x: (1.0 + 2.0*x)/(2.0+x),
    "task_B": lambda x: (1.0 + 2.0*x)/(2.0+x*x),
}
X = sp.Symbol("x0", real=True)


def read_rows(path):
    with pathlib.Path(path).open(newline="") as stream:
        return [{"x":float(r["x"]),"y":float(r["y"])} for r in csv.DictReader(stream)]


def parse_expr(text, symbolic_constants=False):
    root=ast.parse(text,mode="eval")
    constants=[]; divisors=[]
    def visit(n):
        if isinstance(n,ast.Expression): return visit(n.body)
        if isinstance(n,ast.Name) and n.id=="x0": return X
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):
            if symbolic_constants:
                s=sp.Symbol(f"c{len(constants)}", real=True); constants.append(s); return s
            return sp.Rational(str(n.value))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
            a=visit(n.operand); return a if isinstance(n.op,ast.UAdd) else -a
        if isinstance(n,ast.BinOp) and isinstance(n.op,(ast.Add,ast.Sub,ast.Mult,ast.Div)):
            a,b=visit(n.left),visit(n.right)
            if isinstance(n.op,ast.Add): return a+b
            if isinstance(n.op,ast.Sub): return a-b
            if isinstance(n.op,ast.Mult): return a*b
            divisors.append(b);return a/b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="powi" and len(n.args)==2:
            return visit(n.args[0])**visit(n.args[1])
        raise ValueError("expression outside frozen arithmetic grammar")
    return visit(root),constants,root,divisors


def zero_on_domain(expr):
    rat=sp.together(expr); num,den=sp.fraction(rat)
    for p in (num,den):
        p=sp.Poly(p,X)
        if p.is_zero: return True
        if p.degree()<=0: continue
        if p.eval(-1)==0 or p.eval(1)==0 or p.count_roots(-1,1)>0: return True
    return False


def restrictions_status(divisors, substitutions=None):
    """Require each source-level divisor to be defined and nonzero on [-1,1]."""
    for value in divisors:
        try:
            if substitutions: value=value.subs(substitutions)
            if value.free_symbols - {X}:
                return "uncertain"
            # zero_on_domain checks both numerator zeros (division by zero) and
            # denominator zeros (an undefined divisor), including endpoints.
            if zero_on_domain(value): return "division_restriction_violated"
        except Exception:
            return "uncertain"
    return "pole_free"


def target_symbolic(task):
    return (3-2*X)/(4+X) if task=="task_A" else (3-2*X)/(4+X**2)


def exact_equivalence(text,task):
    try:
        value,_,root,divisors=parse_expr(text)
        identity=sp.cancel(value-target_symbolic(task))==0
        domain=restrictions_status(divisors)
        return {"algebraic_identity":bool(identity),"division_restrictions":domain,
                "exact_equivalence":bool(identity and domain=="pole_free")}
    except Exception as e:
        return {"algebraic_identity":None,"division_restrictions":"uncertain",
                "exact_equivalence":None,"error":str(e)}


def whole_domain_status(text):
    try:
        _,_,root,divisors=parse_expr(text)
        return restrictions_status(divisors)
    except Exception:
        return "uncertain"


def evaluate(text,x):
    root=ast.parse(text,mode="eval")
    def visit(n):
        if isinstance(n,ast.Expression): return visit(n.body)
        if isinstance(n,ast.Name) and n.id=="x0": return x
        if isinstance(n,ast.Constant) and type(n.value) in (int,float): return float(n.value)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
            a=visit(n.operand); return a if isinstance(n.op,ast.UAdd) else -a
        if isinstance(n,ast.BinOp) and isinstance(n.op,(ast.Add,ast.Sub,ast.Mult,ast.Div)):
            a,b=visit(n.left),visit(n.right)
            if isinstance(n.op,ast.Add): return a+b
            if isinstance(n.op,ast.Sub): return a-b
            if isinstance(n.op,ast.Mult): return a*b
            return a/b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="powi" and len(n.args)==2:
            return visit(n.args[0])**int(visit(n.args[1]))
        raise ValueError("expression outside rational arithmetic grammar")
    return visit(root)


def topology_and_witness(text,task):
    """Return one bounded-coefficient identity witness when SymPy solves it."""
    try:
        expr,constants,root,divisors=parse_expr(text,True)
        if not constants: return {"status":"not_established","reason":"tree has no adjustable constants"}
        if len(constants)>8: return {"status":"uncertain","reason":"more than eight fitted constants; offline solve cap"}
        difference=sp.together(expr-target_symbolic(task))
        numerator=sp.expand(sp.fraction(difference)[0])
        equations=sp.Poly(numerator,X).all_coeffs()
        def timeout_handler(signum,frame): raise TimeoutError("symbolic witness time cap")
        old=signal.signal(signal.SIGALRM,timeout_handler);signal.setitimer(signal.ITIMER_REAL,0.1)
        try: solutions=sp.solve(equations,constants,dict=True,simplify=False)
        finally: signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,old)
        for sol in solutions:
            filled={c:sol.get(c,sp.Integer(0)) for c in constants}
            if any(v.free_symbols or not v.is_real or v < -8 or v > 8 for v in filled.values()): continue
            if sp.cancel(expr.subs(filled)-target_symbolic(task))!=0: continue
            if restrictions_status(divisors,filled)!="pole_free": continue
            return {"status":"witness_found","constants":[float(filled[c]) for c in constants],
                    "assignment":"constant occurrences in AST traversal order",
                    "division_restrictions":"pole_free_on_closed_domain"}
        return {"status":"not_established","reason":"no bounded witness returned by exact symbolic solver"}
    except Exception as e:
        return {"status":"uncertain","reason":type(e).__name__+": "+str(e)[:240]}


def trace_rows(candidate):
    payload=candidate.get("trace_compressed_b64","")
    if not payload:return ""
    return zlib.decompress(base64.b64decode(payload)).decode("utf-8",errors="replace")


def topology_key(text):
    tree=ast.parse(text,mode="eval")
    class Literals(ast.NodeTransformer):
        def visit_Constant(self,node):
            if type(node.value) in (int,float): return ast.copy_location(ast.Name(id="C",ctx=ast.Load()),node)
            return node
    return ast.dump(Literals().visit(tree),include_attributes=False)


def offline_trace(candidates,task):
    out=[]; seen={}
    for c in candidates:
        try: raw=trace_rows(c)
        except Exception: raw=""
        init=[];preps=[];survivors=[];events=[];observed=[]
        def add_tree(kind,expression):
            expression=expression.strip()
            if not expression or expression.startswith("<"): return
            try: key=topology_key(expression)
            except Exception: return
            if key not in seen: seen[key]=topology_and_witness(expression,task)
            observed.append({"kind":kind,"expression":expression,"topology_key":key,
                             "capability_assessment":seen[key]})
        for line in raw.splitlines():
            if line.startswith("TRACE_EVENT init "):
                expression=line[len("TRACE_EVENT init "):];init.append(expression);add_tree("initialization",expression)
            elif line.startswith("TRACE_EVENT mutation "):
                events.append(line); parts=line.split(" => ",1)
                if len(parts)==2:add_tree("mutation_output",parts[1])
            elif line.startswith("TRACE_EVENT crossover "):
                events.append(line); parts=line.split(" => ",1)
                if len(parts)==2:
                    for expression in parts[1].split(" | "):add_tree("crossover_output",expression)
            elif line.startswith("TRACE_EVENT mutation_unchanged "):
                events.append(line);add_tree("unchanged_offspring",line[len("TRACE_EVENT mutation_unchanged "):])
            elif line.startswith("TRACE_EVENT mutation_fallback "):
                events.append(line);add_tree("mutation_fallback",line[len("TRACE_EVENT mutation_fallback "):])
            elif line.startswith("TRACE_EVENT "):
                events.append(line)
            elif line.startswith("TRACE_PREP "):
                m=re.match(r"TRACE_PREP generation=(\d+) origin=(\d+) before=(.*?) after=(.*?) loss=([^ ]+) stop=([^ ]+) calls=(\d+) improved=([^ ]+)$",line)
                if m:
                    gen,origin,before,after,loss,stop,calls,improved=m.groups();add_tree("pre_fit",before);add_tree("post_fit",after)
                    preps.append({"generation":int(gen),"origin_code":int(origin),"origin":{0:"initialization",1:"changed_offspring",2:"unchanged_offspring",3:"elite",4:"unspecified"}.get(int(origin),"uncertain"),"before":before,"after":after,"training_mse":float(loss) if loss!="invalid" else None,"invalid_loss":loss=="invalid","fit_stop":stop,"fitting_work_loss_attempts":int(calls),"improved":improved=="1"})
            elif line.startswith("TRACE_POP "):
                events.append(line)
            elif line.startswith("TRACE_SURVIVE "):
                p=line.split(" ",3)
                if len(p)==4:
                    try: survivors.append({"generation":int(p[1].split("=",1)[1]),"training_mse":float(p[2]),"expression":p[3]})
                    except ValueError: pass
        for row in preps:
            row["topology_key"]=topology_key(row["before"]);row["capability_assessment"]=seen[row["topology_key"]]
            row["fitted_candidate_entered_population"]=any(s["expression"]==row["after"] for s in survivors)
        capable=[r for r in observed if r["capability_assessment"].get("status")=="witness_found"]
        out.append({"run_id":c["run_id"],"trace_bytes_observed":c.get("trace_bytes_observed"),"trace_complete":c.get("trace_complete",True),"initial_tree_count":len(init),"variation_event_count":len(events),"fit_record_count":len(preps),"survivor_record_count":len(survivors),"observed_tree_record_count":len(observed),"capable_tree_records":capable,"capable_fit_records":[r for r in preps if r["capability_assessment"].get("status")=="witness_found"],"fit_records":preps,"variation_events":events,"survivors":survivors,"unique_topology_count":len({r["topology_key"] for r in observed}),"witnessed_topology_count":len({r["topology_key"] for r in observed if r["capability_assessment"].get("status")=="witness_found"}),"unclassified_topology_count":len({r["topology_key"] for r in observed if r["capability_assessment"].get("status")!="witness_found"})})
    return {"runs":out,"unique_topologies_across_runs":len(seen),"witnessed_topologies_across_runs":sum(v.get("status")=="witness_found" for v in seen.values()),"unclassified_topologies_across_runs":sum(v.get("status")!="witness_found" for v in seen.values()),"topology_assessments":seen}


def main():
    if len(sys.argv)!=5: raise SystemExit("usage: assess_targets.py CANDIDATES.json TRAINING_DIR ASSESSMENT_DIR OUTPUT.json")
    candidates=json.loads(pathlib.Path(sys.argv[1]).read_text());train_dir=pathlib.Path(sys.argv[2]);hold_dir=pathlib.Path(sys.argv[3]);out=pathlib.Path(sys.argv[4])
    rows=[]
    for c in candidates:
        task=c["control_id"];text=c.get("equation");train=read_rows(train_dir/f"{task}-training.csv");held=read_rows(hold_dir/f"{task}-assessment.csv")
        base={k:c.get(k) for k in ("run_id","control_id","method","seed","process_status","process_error","process_cpu_seconds","process_wall_seconds","work")};base["equation"]=text
        if not isinstance(text,str):
            base.update({"heldout_rmse":None,"training_target_rms":math.sqrt(sum(r['y']**2 for r in train)/len(train)),"heldout_normalized_rmse":None,"recovery_threshold":1e-6,"recovered":False,"whole_domain_status":"no_returned_equation","exact_equivalence":{"algebraic_identity":None,"division_restrictions":"uncertain","exact_equivalence":None}})
        else:
            try:
                err=[evaluate(text,r['x'])-r['y'] for r in held];rmse=math.sqrt(sum(v*v for v in err)/len(err));rms=math.sqrt(sum(r['y']**2 for r in train)/len(train));norm=rmse/max(1.,rms)
                base.update({"heldout_rmse":rmse,"training_target_rms":rms,"heldout_normalized_rmse":norm,"recovery_threshold":1e-6,"recovered":norm<=1e-6,"whole_domain_status":whole_domain_status(text),"exact_equivalence":exact_equivalence(text,task)})
            except Exception as e:
                base.update({"heldout_rmse":None,"training_target_rms":math.sqrt(sum(r['y']**2 for r in train)/len(train)),"heldout_normalized_rmse":None,"recovery_threshold":1e-6,"recovered":False,"whole_domain_status":"evaluation_failed","evaluation_error":str(e),"exact_equivalence":{"algebraic_identity":None,"division_restrictions":"uncertain","exact_equivalence":None}})
        rows.append(base)
    payload={"assessor":"independent-pole-free-rational-v1","normalized_metric":"held-out RMSE / max(1, training-target RMS)","threshold":1e-6,"rows":rows,"trace_analysis":offline_trace(candidates,"task_A") if False else {}}
    # Capability is task-specific; traces are classified using the corresponding target only after winner freeze.
    payload["trace_analysis_by_task"]={task:offline_trace([c for c in candidates if c["control_id"]==task],task) for task in TARGETS}
    out.write_text(json.dumps(payload,sort_keys=True,indent=2)+"\n")

if __name__=="__main__":main()
