"""Audit the diagnostic without reevaluating search. Run from the Genetik root."""
import ast
import collections
import csv
from fractions import Fraction
import itertools
from pathlib import Path
import statistics
import sys
import json

sys.path.insert(0,str(Path("benchmarks/engineering/equation_discovery_20261221/equation_witness").resolve()))
from witness import check

def poly(t):
    # Polynomial in independent variables over exact binary64 literal values.
    if isinstance(t,ast.Name) and t.id in ('x0','x1','x2'):
        return {(t.id,):Fraction(1)}
    if isinstance(t,ast.Constant):
        return {():Fraction(float(t.value))}
    if isinstance(t,ast.UnaryOp) and isinstance(t.op,ast.USub):
        return {k:-v for k,v in poly(t.operand).items()}
    if not isinstance(t,ast.BinOp): raise ValueError('unsupported')
    a=poly(t.left)
    b=poly(t.right)
    dst=collections.defaultdict(Fraction)
    if isinstance(t.op,ast.Mult):
        for i,j in itertools.product(a,b):
            dst[tuple(sorted(i+j))]+=a[i]*b[j]
    elif isinstance(t.op,(ast.Add,ast.Sub)):
        dst.update(a)
        for k,v in b.items(): dst[k]+=v if isinstance(t.op,ast.Add) else -v
    else: raise ValueError('unsupported')
    return {k:v for k,v in dst.items() if v}

def coefficients(s):
    return poly(ast.parse(s,mode='eval').body)

rows=list(csv.DictReader(open(sys.argv[1]),delimiter='\t'))
workloads=['polynomial3','nested3','exp_product3','feynman5']
arms=['compact','three','four']
seeds=['2026127201','2026127202','2026127203']
assert len(rows)==36 and {(r['workload'],r['arm'],r['seed']) for r in rows}==set(itertools.product(workloads,arms,seeds))
print('workload arm count joint1e-4 joint1e-12 joint1e-12+extra median_interp median_extra median_seconds')
for w,a in itertools.product(workloads,arms):
    group=[r for r in rows if r['workload']==w and r['arm']==a]
    def passes(t,extra=False):
        keys=['train','interp']+(['extra'] if extra else [])
        return sum(all(float(r[k])<=t for k in keys) for r in group)
    print(w,a,len(group),passes(1e-4),passes(1e-12),passes(1e-12,True),
          *['%.5g'%statistics.median(float(r[k]) for r in group) for k in ['interp','extra','constructor_cpu_s']])
statuses=collections.Counter()
with open(sys.argv[2],'w') as dst:
    for r in rows:
        assert int(r['count'])==2
        w=r['workload']
        out=check(dict(id='/'.join([w,r['arm'],r['seed']]),target=r['target'],expression=r['expression'],
            box=[[-1.44,1.44]]*(5 if w=='feynman5' else 3)))
        if w=='polynomial3':
            try:
                a,b=map(coefficients,(r['target'],r['expression']))
            except ValueError:
                pass
            else:
                out['same_polynomial_support']=a.keys()==b.keys()
                out['exact_polynomial_identity']=a==b
                if a==b: assert out['status']!='disproved'
                print(out['id'], 'same monomials',a.keys()==b.keys(),'same coefficients',a==b)
        statuses[out['status']]+=1
        print(json.dumps(out,sort_keys=True),file=dst)
print(statuses)

if len(sys.argv)>3:
    coverage=list(csv.DictReader(open(sys.argv[3]),delimiter='\t'))
    assert len(coverage)==84 and len({r['id'] for r in coverage})==84
    expected=set()
    counts=collections.Counter()
    for r in coverage:
        a,b=map(coefficients,(r['target'],r['expression']))
        expected.add(frozenset(a))
        assert len(a)==4 and () in a
        counts['same_support']+=a.keys()==b.keys()
        counts['same_coefficients']+=a==b
        counts['three_way_1e-12']+=all(float(r[k])<=1e-12 for k in ['train','interp','extra'])
        if a.keys()!=b.keys(): print("miss",r["id"],r["target"],r["expression"])
    assert len(expected)==84
    print('84 support cases',dict(counts))
