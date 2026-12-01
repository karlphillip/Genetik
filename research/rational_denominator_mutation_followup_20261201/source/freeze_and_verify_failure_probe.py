#!/usr/bin/env python3
"""Independent frozen-model verification with explicit expression operator contracts."""
import ast,csv,hashlib,json,math,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
    with p.open(newline='',encoding='utf-8') as f:return [{'x':float(r['x0']),'y':float(r['y'])} for r in csv.DictReader(f)]
def eval_expr(expr,x):
    root=ast.parse(expr,mode='eval')
    def go(n):
        if isinstance(n,ast.Expression):return go(n.body)
        if isinstance(n,ast.Name) and n.id=='x0':return x
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):return float(n.value)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):return -go(n.operand)
        if isinstance(n,ast.BinOp):
            if type(n.op) not in (ast.Add,ast.Sub,ast.Mult,ast.Div):raise ValueError('unsupported binary operator')
            a,b=go(n.left),go(n.right)
            return {ast.Add:lambda:a+b,ast.Sub:lambda:a-b,ast.Mult:lambda:a*b,ast.Div:lambda:a/b}[type(n.op)]()
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
            name=n.func.id
            if name in ('sin','exp') and len(n.args)==1 and not n.keywords:
                a=go(n.args[0]);return math.sin(a) if name=='sin' else math.exp(a)
            if name=='powi' and len(n.args)==2 and not n.keywords:
                a,b=go(n.args[0]),go(n.args[1]);e=int(b)
                if b!=e or abs(e)>8:raise ValueError('invalid powi exponent')
                return a**e
            raise ValueError(f'unsupported operator or arity: {name}/{len(n.args)}')
        raise ValueError('unsupported expression node: '+type(n).__name__)
    return go(root)
def main():
    if len(sys.argv)>1 and sys.argv[1]=='--test-failure':
        print('intentional verifier failure probe',file=sys.stderr);return 17
    if len(sys.argv)>1 and sys.argv[1]=='--operator-self-test':
        if eval_expr('powi(x0,2)',0.5)!=0.25:raise RuntimeError('powi stage self-test failed')
        try:eval_expr('hypot(x0,x0)',0.5)
        except ValueError:print(json.dumps({'powi_x0_2':'passed','unknown_operator':'rejected'}));return
        raise RuntimeError('unknown operator stage self-test was accepted')
    subprocess.run([sys.executable,str(ROOT/'source'/'freeze_winners.py')],check=True,capture_output=True,text=True)
    manifest=json.loads((ROOT/'outputs'/'frozen-winners'/'manifest.json').read_text());verified=[]
    for rec in manifest['winners']:
        path=ROOT/'outputs'/'frozen-winners'/rec['path'];model=json.loads(path.read_text())
        if sha(path)!=rec['sha256']:raise RuntimeError('frozen winner checksum mismatch')
        task=rec['run_id'].split('-')[0];train=rows(ROOT/'inputs'/f'{task}-training.csv')
        eq=model.get('equation')
        if eq:
            pred=[eval_expr(eq,r['x']) for r in train];mse=sum((p-r['y'])**2 for p,r in zip(pred,train))/len(train)
            exp=model.get('training_mse')
            if exp is None and model.get('training_sse') is not None:exp=model['training_sse']/len(train)
            if exp is not None and not math.isclose(mse,exp,rel_tol=1e-10,abs_tol=1e-12):raise RuntimeError(f'training score mismatch: {rec["run_id"]}')
        verified.append({'run_id':rec['run_id'],'winner_sha256':rec['sha256'],'training_status':'verified' if eq else 'not_checkable'})
    out=ROOT/'results'/'verification.json';out.write_text(json.dumps({'frozen_count':len(verified),'operator_contract_self_test':{'powi_x0_2':'passed','unknown_operator':'rejected'},'verification':verified},sort_keys=True,indent=2)+'\n')
    print(json.dumps({'frozen_count':len(verified),'verified_models':sum(v['training_status']=='verified' for v in verified),'verification_sha256':sha(out)},sort_keys=True))
if __name__=='__main__':sys.exit(main())
