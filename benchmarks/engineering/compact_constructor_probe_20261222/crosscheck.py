"""Optional independent SymPy check of the additional 84 cases."""
import ast
import csv
import sys
from pathlib import Path
from collections import Counter
import sympy as sp

sys.path.insert(0,str(Path("benchmarks/engineering/equation_discovery_20261221/equation_witness").resolve()))
from witness import check

def exact(s):
    def expr(n):
        if isinstance(n,ast.Name): return sp.Symbol(n.id)
        if isinstance(n,ast.Constant): return sp.Rational(float(n.value))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub): return -expr(n.operand)
        if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Add): return expr(n.left)+expr(n.right)
        if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Mult): return expr(n.left)*expr(n.right)
        raise ValueError("unsupported polynomial")
    return sp.Poly(expr(ast.parse(s,mode='eval').body),*sp.symbols('x0 x1 x2'))

c=Counter()
for r in csv.DictReader(open(sys.argv[1]),delimiter='\t'):
    p=exact(r['target'])
    q=exact(r['expression'])
    d=check(dict(id=r['id'],target=r['target'],expression=r['expression'],box=[[-1.44,1.44]]*3))
    assert p!=q or d['status']!='disproved'
    c[p.monoms()==q.monoms(),p==q,d['status']]+=1
assert sum(c.values())==84
print('same support, same coefficients, witness status',c)
