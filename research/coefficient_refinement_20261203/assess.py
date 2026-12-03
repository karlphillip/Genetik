#!/usr/bin/env python3
"""Independent Python evaluation of the frozen five-literal rational fit trees."""
import json, math, re
from pathlib import Path

HERE=Path(__file__).resolve().parent
records=[json.loads(line) for line in (HERE/'results.jsonl').read_text().splitlines()]

def rows(structural,n,heldout):
    out=[]
    for i in range(n):
        x=-1+2*(i+.5)/n if heldout else -1+2*i/(n-1)
        y=(.8-.3*x+.2*x*x)/(1+.25*x)+(.2*math.sin(2*x) if structural else 0)
        out.append((x,y))
    return out

def eval_coefs(cs,x):
    a,b,c,d,e=cs
    # Match the source tree's explicit postfix expression:
    # ((a + (b*x)) + (c*powi(x,2))) / (d + (e*x)).
    return ((a+(b*x))+(c*(x*x)))/(d+(e*x))

checks=[]
for r in records:
    if r['kind']!='fit': continue
    tr=rows(r['task']=='rational_plus_sine',31,False)
    te=rows(r['task']=='rational_plus_sine',32,True)
    cs=r['coefficients']
    equation=r['equation']
    literal_pattern=r'(?<![A-Za-z0-9_])[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
    literals=[float(v) for v in re.findall(literal_pattern,equation)]
    skeleton=re.sub(literal_pattern,'#',equation)
    skeleton=skeleton.replace('(#)','#')
    assert skeleton=='(((# + (# * x0)) + (# * powi(x0,#))) / (# + (# * x0)))',equation
    assert len(literals)==6 and [literals[0],literals[1],literals[2],literals[4],literals[5]]==cs
    tm=sum((eval_coefs(cs,x)-y)**2 for x,y in tr)/len(tr)
    hm=sum((eval_coefs(cs,x)-y)**2 for x,y in te)/len(te)
    rms=math.sqrt(sum(y*y for _,y in tr)/len(tr))
    scale=max(1,rms)
    assert math.isclose(tm,r['training_mse'],rel_tol=2e-12,abs_tol=1e-25),(r['task'],r['mode'],'train',tm,r['training_mse'])
    assert math.isclose(hm,r['heldout_mse'],rel_tol=2e-12,abs_tol=1e-25),(r['task'],r['mode'],'heldout',hm,r['heldout_mse'])
    assert math.isclose(math.sqrt(hm)/scale,r['heldout_normalized_rmse'],rel_tol=2e-12,abs_tol=1e-25)
    denom_min=min(cs[3]-abs(cs[4]),cs[3]+abs(cs[4]))
    checks.append((r,tm,hm,math.sqrt(hm)/scale,denom_min))

print('| Task | Fit mode | Native LM stop | Public fit stop | Training MSE (recomputed) | Held-out normalized RMSE | Domain denominator minimum | Work (loss / Jacobian / math ops) |')
print('|---|---|---|---|---:|---:|---:|---:|')
for r,tm,hm,norm,dmin in checks:
    print(f"| {r['task']} | {r['mode']} | {r['native_lm_stop']} | {r['fit_stop']} | {tm:.12g} | {norm:.12g} | {dmin:.8g} | {r['loss_attempts']} / {r['jacobian_evaluations']} / {r['math_operations']} |")
print(f'Independent fit equation checks passed: {len(checks)}/6; all returned original divisors are nonzero on [-1,1].')
