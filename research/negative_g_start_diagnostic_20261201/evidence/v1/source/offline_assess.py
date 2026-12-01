#!/usr/bin/env python3
"""Offline exact-rational/domain and held-out assessor for the frozen fit."""
import ast, csv, hashlib, json
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "plan/frozen-program/runs/negative-g-rank-aware-target/stdout.bin"
TRAIN = ROOT / "inputs/task_A-training.csv"
HELDOUT = ROOT / "inputs/task_A-assessment.csv"
OUT = ROOT / "outputs/offline-assessment.json"

def sha(data): return hashlib.sha256(data).hexdigest()
def read_rows(path):
    raw = path.read_bytes()
    return raw, [(Fraction(row["x"]), Fraction(row["y"])) for row in csv.DictReader(raw.decode().splitlines())]
def exact_poly(expr):
    node = ast.parse(expr.replace("x0", "x"), mode="eval").body
    def add(a, b, sign=1):
        out = a.copy()
        for k, v in b.items(): out[k] = out.get(k, Fraction(0)) + sign*v
        return {k:v for k,v in out.items() if v}
    def mul(a, b):
        out = {}
        for i, v in a.items():
            for j, w in b.items(): out[i+j] = out.get(i+j, Fraction(0)) + v*w
        return {k:v for k,v in out.items() if v}
    def walk(n):
        if isinstance(n, ast.Constant): return ({0:Fraction.from_float(float(n.value))}, {0:Fraction(1)})
        if isinstance(n, ast.Name): return ({1:Fraction(1)}, {0:Fraction(1)})
        if isinstance(n, ast.UnaryOp):
            p, q = walk(n.operand); return ({k:-v for k,v in p.items()}, q)
        if isinstance(n, ast.BinOp):
            a, ad = walk(n.left); b, bd = walk(n.right)
            if isinstance(n.op, ast.Add): return add(mul(a,bd),mul(b,ad)),mul(ad,bd)
            if isinstance(n.op, ast.Sub): return add(mul(a,bd),mul(b,ad),-1),mul(ad,bd)
            if isinstance(n.op, ast.Mult): return mul(a,b),mul(ad,bd)
            if isinstance(n.op, ast.Div): return mul(a,bd),mul(ad,b)
        raise ValueError(f"unsupported expression node: {ast.dump(n)}")
    return walk(node)
def eval_exact(expr, x):
    node = ast.parse(expr.replace("x0", "x"), mode="eval").body
    def walk(n):
        if isinstance(n, ast.Constant): return Fraction.from_float(float(n.value))
        if isinstance(n, ast.Name): return x
        if isinstance(n, ast.UnaryOp): return -walk(n.operand)
        if isinstance(n, ast.BinOp):
            a,b=walk(n.left),walk(n.right)
            if isinstance(n.op,ast.Add): return a+b
            if isinstance(n.op,ast.Sub): return a-b
            if isinstance(n.op,ast.Mult): return a*b
            if isinstance(n.op,ast.Div): return a/b
        raise ValueError(f"unsupported expression node: {ast.dump(n)}")
    return walk(node)
def eval_float(expr, x):
    return float(eval_exact(expr, Fraction.from_float(float(x))))
def mse_exact(expr, rows): return sum((eval_exact(expr,x)-y)**2 for x,y in rows)/len(rows)
def poly_mul(a,b):
    out={}
    for i,v in a.items():
        for j,w in b.items(): out[i+j]=out.get(i+j,Fraction(0))+v*w
    return {k:v for k,v in out.items() if v}
def decimal(value):
    with localcontext() as ctx:
        ctx.prec=25
        return format(Decimal(value.numerator)/Decimal(value.denominator), ".20g")
def summarize_q(value): return {"decimal":decimal(value),"sha256_of_exact_fraction":sha(f"{value.numerator}/{value.denominator}".encode())}

model_raw=RUN.read_bytes(); model=json.loads(model_raw)
train_raw,train=read_rows(TRAIN); hold_raw,hold=read_rows(HELDOUT)
# Scoring follows the study's binary64 held-out prediction metric.
errors=[eval_float(model["equation"],float(x))-float(y) for x,y in hold]
rmse=(sum(e*e for e in errors)/len(errors))**0.5
training_rms=(sum(float(y)**2 for x,y in train)/len(train))**0.5
normalized=rmse/max(1.0,training_rms)
# Exact rational function identity by cross multiplication of rational polynomials.
num,den=exact_poly(model["equation"]); target_num={0:Fraction(3),1:Fraction(-2)}; target_den={0:Fraction(4),1:Fraction(1)}
cross={}
for i,v in poly_mul(num,target_den).items(): cross[i]=cross.get(i,Fraction(0))+v
for i,v in poly_mul(target_num,den).items(): cross[i]=cross.get(i,Fraction(0))-v
exact_identity=not any(cross.values())
# Preserve original source division restrictions for the actual saved tree.
literals=[Fraction.from_float(float(v)) for v in model["returned_literal_values"]]
e,f,g=literals[4],literals[5],literals[6]; ef=e*f
min_abs=Fraction(0) if -1<=ef<=1 else min(abs(ef+1),abs(ef-1))
domain=bool(g) and (ef < -1 or ef > 1)
# Exact one-unit positive-start finite differences with the other six literals fixed.
positive=json.loads(Path("research/fixed_topology_fit_diagnostic_20261201/evidence/v1/v2/frozen-program/runs/target-always-rank-aware-lm/stdout.bin").read_text())
expr=positive["input_equation"]; g0=Fraction.from_float(3.9645280381674475)
def with_g(v):
    marker="3.9645280381674475"
    if expr.count(marker)!=1: raise AssertionError("saved positive-start g literal changed")
    return expr.replace(marker, f"({float(v):.17g})")
base_mse=mse_exact(with_g(g0),train)
fd={}
for label,gv in (("g_plus_1",g0+1),("g_minus_1",g0-1)):
    candidate=with_g(gv)
    fd[label]={"training_mse":summarize_q(mse_exact(candidate,train)),
               "max_abs_training_prediction_change":summarize_q(max(abs(eval_exact(candidate,x)-eval_exact(with_g(g0),x)) for x,y in train))}
result={"assessment":"offline; held-out scoring occurred after the bounded target output was frozen",
 "model_output_sha256":sha(model_raw),"training_sha256":sha(train_raw),"heldout_sha256":sha(hold_raw),
 "equation":model["equation"],"heldout_rmse":rmse,"training_target_rms":training_rms,
 "normalized_rmse_heldout_rmse_over_max_1_training_target_rms":normalized,"recovered_at_1e-6":normalized<=1e-6,
 "exact_equivalent_to_target":exact_identity,"whole_domain_valid_closed_minus1_to1":domain,
 "original_source_divisor":{"e":str(e),"f":str(f),"e_times_f":decimal(ef),"g":str(g),"interval_min_abs_exact":summarize_q(min_abs)},
 "positive_start_finite_difference_exact_rational":{"g0":str(g0),"step":1,"grid":"15 saved training rows parsed as exact decimal rationals","base_training_mse":summarize_q(base_mse),**fd,
 "scope":"one-unit finite differences with other six literals fixed; maximum per-row prediction change over saved grid, not a global optimizer guarantee"}}
OUT.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps(result,indent=2,sort_keys=True))
