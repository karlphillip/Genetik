import ast,pathlib
BINARY={ast.Add:2,ast.Sub:3,ast.Mult:4,ast.Div:5}
UNARY={'sin':7,'cos':8,'log':6,'exp':9,'sqrt':10}
def key(n):
 if isinstance(n,ast.Name) and n.id.startswith('x'):return '0:'+n.id+';'
 if isinstance(n,ast.Constant) and type(n.value) in (float,int):return '1:c;'
 if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub) and isinstance(n.operand,ast.Constant):return '1:c;'
 if isinstance(n,ast.BinOp):return key(n.left)+key(n.right)+str(BINARY[type(n.op)])+':;'
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and len(n.args)==1:return key(n.args[0])+str(UNARY[n.func.id])+':;'
 raise ValueError(ast.dump(n))
def parse_calls(text):
 out=[]
 def walk(n):
  if isinstance(n,ast.BinOp):walk(n.left);walk(n.right)
  elif isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
   for a in n.args:walk(a)
   if n.func.id in UNARY and len(n.args)==1:out.append((n.func.id,key(n.args[0]),None))
  elif isinstance(n,ast.UnaryOp):walk(n.operand)
 walk(ast.parse(text,mode='eval').body)
 return out
def read_trace(path):
 rows=path.read_text().splitlines();run=next(x for x in rows if x.startswith('RUN\t')).split('\t');d={'workload':run[1],'seed':int(run[4]),'target':run[5],'final_expression':run[27],'initial':[],'proposals':[],'members':{}}
 for line in rows:
  f=line.split('\t')
  if f[0]=='INITIAL':d['initial'].append({'text':'\t'.join(f[2:])})
  elif f[0]=='PROPOSAL':d['proposals'].append({'gen':int(f[1]),'slot':int(f[2]),'text':'\t'.join(f[9:])})
  elif f[0]=='MEMBER':d['members'].setdefault(int(f[1]),[]).append({'idx':int(f[2]),'state':int(f[3]),'score':f[4],'text':'\t'.join(f[5:])})
 return d
