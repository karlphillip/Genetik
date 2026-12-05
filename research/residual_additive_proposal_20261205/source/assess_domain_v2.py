#!/usr/bin/env python3
"""Additive exact-rational interval/domain review of frozen assessor output."""
from __future__ import annotations
import argparse, ast, json, pathlib, itertools, math
from fractions import Fraction

BOX = {'A': {'x0': (Fraction(-1), Fraction(1))},
       'B': {'x0': (Fraction(-1), Fraction(1)), 'x1': (Fraction(-1), Fraction(1))}}

def interval(node, box):
    if isinstance(node, ast.Expression): return interval(node.body, box)
    if isinstance(node, ast.Name) and node.id in box: return box[node.id]
    if isinstance(node, ast.Constant) and type(node.value) is int:
        z=Fraction(node.value); return z,z
    if isinstance(node, ast.Constant) and type(node.value) is float:
        # Match the actual binary64 value parsed from a C++ numeric literal.
        z=Fraction.from_float(node.value); return z,z
    if isinstance(node, ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
        a,b=interval(node.operand,box); return (a,b) if isinstance(node.op,ast.UAdd) else (-b,-a)
    if isinstance(node, ast.BinOp):
        a,b=interval(node.left,box); c,d=interval(node.right,box)
        if isinstance(node.op,ast.Add): return a+c,b+d
        if isinstance(node.op,ast.Sub): return a-d,b-c
        if isinstance(node.op,ast.Mult):
            v=(a*c,a*d,b*c,b*d); return min(v),max(v)
        if isinstance(node.op,ast.Div):
            if c<=0<=d: raise ZeroDivisionError('source subexpression interval contains zero')
            v=(a/c,a/d,b/c,b/d); return min(v),max(v)
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name):
        if node.func.id=='sin' and len(node.args)==1: return Fraction(-1),Fraction(1)
        if node.func.id=='powi' and len(node.args)==2:
            a,b=interval(node.args[0],box); e=ast.literal_eval(node.args[1])
            if type(e) is not int: raise ValueError('noninteger powi exponent')
            if e<0 and a<=0<=b: raise ZeroDivisionError('negative power interval contains zero')
            vals=[a**e,b**e]
            if e%2==0 and a<=0<=b: vals.append(Fraction(0))
            return min(vals),max(vals)
    raise ValueError('unsupported source expression')

def exact_minimum(iv):
    a,b=iv
    return min(abs(a),abs(b)) if a>0 or b<0 else Fraction(0)

def point_value(node, env):
    if isinstance(node,ast.Expression): return point_value(node.body,env)
    if isinstance(node,ast.Name): return env[node.id]
    if isinstance(node,ast.Constant) and type(node.value) in (int,float): return float(node.value)
    if isinstance(node,ast.UnaryOp):
        z=point_value(node.operand,env); return z if isinstance(node.op,ast.UAdd) else -z
    if isinstance(node,ast.BinOp):
        a=point_value(node.left,env); b=point_value(node.right,env)
        if isinstance(node.op,ast.Add): return a+b
        if isinstance(node.op,ast.Sub): return a-b
        if isinstance(node.op,ast.Mult): return a*b
        if isinstance(node.op,ast.Div): return a/b
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name):
        if node.func.id=='sin': return math.sin(point_value(node.args[0],env))
        if node.func.id=='powi': return point_value(node.args[0],env)**int(ast.literal_eval(node.args[1]))
    raise ValueError('unsupported point expression')

def main():
    p=argparse.ArgumentParser(); p.add_argument('--historical',required=True,type=pathlib.Path); p.add_argument('--output',required=True,type=pathlib.Path); a=p.parse_args()
    old=json.loads(a.historical.read_text()); out=[]
    for row in old['scores']:
        q=dict(row); task=row['task']; tree=ast.parse(row['equation'],mode='eval'); divs=[]; states=[]
        for node in ast.walk(tree):
            if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Div):
                try:
                    iv=interval(node.right,BOX[task]); mn=exact_minimum(iv)
                    state='certified_nonzero' if iv[0]>0 or iv[1]<0 else 'uncertain_contains_zero'
                    witness=None
                    if state=='uncertain_contains_zero':
                        names=list(BOX[task])
                        for point in itertools.product((-1.0,-0.5,0.0,0.5,1.0),repeat=len(names)):
                            env=dict(zip(names,point))
                            try:
                                if point_value(node.right,env)==0.0:
                                    state='invalid_found'; witness=env; break
                            except (ArithmeticError,ValueError,OverflowError): pass
                    record={'source_divisor':ast.unparse(node.right),'exact_interval':[str(iv[0]),str(iv[1])],
                            'minimum_absolute_enclosure':str(mn),'status':state,'zero_witness':witness}
                except ZeroDivisionError as e:
                    record={'source_divisor':ast.unparse(node.right),'exact_interval':None,
                            'minimum_absolute_enclosure':None,'status':'uncertain_contains_zero','reason':str(e)}
                except Exception as e:
                    record={'source_divisor':ast.unparse(node.right),'exact_interval':None,
                            'minimum_absolute_enclosure':None,'status':'uncertain','reason':str(e)}
                divs.append(record); states.append(record['status'])
        if not states: domain='valid_certified_no_source_divisors'
        elif all(s=='certified_nonzero' for s in states): domain='valid_certified_exact_rational_interval'
        elif any(s=='invalid_found' for s in states): domain='invalid_found'
        else: domain='uncertain'
        # Exact identity is the strict, rearrangement-invariant definition of
        # recovering the full generating structure. Keep the historical
        # component-presence heuristic as a separate descriptive field.
        exact=q.get('exact_equivalence')
        q['full_structure_recovery']='recovered' if exact is True else ('not_recovered' if exact is False else 'uncertain')
        q['strict_generating_structure_v2']=q['full_structure_recovery']
        q['strict_structure_basis_v2']='strict full-structure rule is frozen exact symbolic equivalence after algebraic simplification; unsupported or timed-out proofs remain uncertain'
        q['domain_review_v2']=domain; q['source_divisors_exact_interval_v2']=divs
        out.append(q)
    a.output.write_text(json.dumps({'assessment_source':'additive exact-rational interval review v2; historical scores and labels retained','scores':out},sort_keys=True,indent=2)+'\n')
    print(json.dumps({'rows':len(out),'full_structure':{s:sum(r['full_structure_recovery']==s for r in out) for s in ('recovered','not_recovered','uncertain')},
                      'domain':{s:sum(r['domain_review_v2']==s for r in out) for s in sorted({r['domain_review_v2'] for r in out})}}))
if __name__=='__main__': main()
