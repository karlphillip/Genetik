import argparse,ast,json,math
from pathlib import Path
import numpy as np,pandas as pd
OPS={ast.Add:lambda a,b:a+b,ast.Sub:lambda a,b:a-b,ast.Mult:lambda a,b:a*b,ast.Div:lambda a,b:a/b,ast.Pow:lambda a,b:a**b}
def evaluate(src,x):
 src=src.replace('^','**')
 tree=ast.parse(src,mode='eval')
 def walk(n):
  if isinstance(n,ast.Expression):return walk(n.body)
  if isinstance(n,ast.Constant) and type(n.value) in (int,float):return np.full(len(x),float(n.value))
  if isinstance(n,ast.Name) and n.id.startswith('x') and n.id[1:].isdigit():return x[:,int(n.id[1:])]
  if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
   v=walk(n.operand);return -v if isinstance(n.op,ast.USub) else v
  if isinstance(n,ast.BinOp) and type(n.op) in OPS:return OPS[type(n.op)](walk(n.left),walk(n.right))
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and len(n.args)==1 and not n.keywords and n.func.id in {'sin','exp','log','ln'}:
   return {'sin':np.sin,'exp':np.exp,'log':np.log,'ln':np.log}[n.func.id](walk(n.args[0]))
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2:return walk(n.args[0])**float(ast.literal_eval(n.args[1]))
  raise ValueError(f'unsupported expression syntax {ast.dump(n)}')
 return np.asarray(walk(tree),dtype=np.float64)
p=argparse.ArgumentParser();p.add_argument('csv',type=Path);p.add_argument('export',type=Path);p.add_argument('--force-failure',action='store_true');p.add_argument('--genetik-text',action='store_true');a=p.parse_args()
if a.force_failure: raise SystemExit('intentional verifier rejection')
d=pd.read_csv(a.csv);x=d.drop(columns=['y']).to_numpy(); y=d.y.to_numpy()
if a.genetik_text:
 text=a.export.read_text(); expressions=[line.partition('=')[2] for line in text.splitlines() if line.startswith('expression=')]; expr=expressions[-1] if expressions else ''
 if not expr:
  try: expr=json.loads(text.splitlines()[-1]).get('equation') or ''
  except (json.JSONDecodeError,IndexError): pass
 if not expr:raise SystemExit('Genetik did not export an expression')
 row={'expression':expr};pred=evaluate(expr,x);reproduced='independent expression parsed and scored'
else:
 row=json.loads(a.export.read_text().splitlines()[-1]);expr=row['expression'];pred=evaluate(expr,x)
 if len(pred)!=len(row['public_predictions']) or not np.allclose(pred,row['public_predictions'],rtol=2e-7,atol=2e-7):raise SystemExit('independent expression predictions disagree with framework public model')
 reproduced=True
if not np.isfinite(pred).all():raise SystemExit('non-finite independent prediction')
print(json.dumps({'expression':expr,'reproduced_public_predictions':reproduced,'independent_training_mse':float(np.mean((pred-y)**2))}))
