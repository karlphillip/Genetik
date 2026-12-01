#!/usr/bin/env python3
import ast,csv,hashlib,json,math,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
 with p.open(newline="",encoding="utf-8") as f:return [{"x":float(r["x0"]),"y":float(r["y"])} for r in csv.DictReader(f)]
def eval_expr(expr,x):
 root=ast.parse(expr,mode="eval")
 def go(n):
  if isinstance(n,ast.Expression):return go(n.body)
  if isinstance(n,ast.Name) and n.id=="x0":return x
  if isinstance(n,ast.Constant) and type(n.value) in (int,float):return float(n.value)
  if isinstance(n,ast.UnaryOp):return -go(n.operand) if isinstance(n.op,ast.USub) else go(n.operand)
  if isinstance(n,ast.BinOp):
   a,b=go(n.left),go(n.right)
   if isinstance(n.op,ast.Add):return a+b
   if isinstance(n.op,ast.Sub):return a-b
   if isinstance(n.op,ast.Mult):return a*b
   if isinstance(n.op,ast.Div):return a/b
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
   if n.func.id=="powi":
    a,b=go(n.args[0]),go(n.args[1])
    if int(b)!=b:raise ValueError("powi exponent is not integral")
    return a**int(b)
   a=go(n.args[0]);return math.sin(a) if n.func.id=="sin" else math.exp(a)
  raise ValueError(ast.dump(n))
 return go(root)

def main():
 manifest=json.loads((ROOT/"outputs"/"frozen-winners"/"manifest.json").read_text())
 verification=[]
 for rec in manifest["winners"]:
  path=ROOT/"outputs"/"frozen-winners"/rec["path"];model=json.loads(path.read_text())
  if sha(path)!=rec["sha256"]:raise RuntimeError("frozen winner checksum mismatch")
  run_id=rec["run_id"]
  task=run_id.split("-")[0]
  train=rows(ROOT/"inputs"/f"{task}-training.csv")
  measured={"run_id":run_id,"winner_sha256":rec["sha256"],"process_status":model["process_status"],"training_status":"not_checkable"}
  equation=model.get("equation")
  if isinstance(equation,str):
   pred=[eval_expr(equation,r["x"]) for r in train]
   mse=sum((a-r["y"])**2 for a,r in zip(pred,train))/len(train)
   expected=model.get("training_mse")
   if expected is None and model.get("training_sse") is not None:expected=model["training_sse"]/len(train)
   measured.update({"training_status":"verified","independent_training_mse":mse,"reported_training_mse":expected})
   if expected is not None and not math.isclose(mse,expected,rel_tol=1e-10,abs_tol=1e-12):raise RuntimeError(f"training score mismatch: {run_id}")
  verification.append(measured)
 result={"frozen_count":len(verification),"frozen_manifest_sha256":sha(ROOT/"outputs"/"frozen-winners"/"manifest.json"),"verification":verification}
 out=ROOT/"results"/"verification-retrospective.json";out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
 print(json.dumps({"frozen_count":len(verification),"verified_models":sum(x["training_status"]=="verified" for x in verification),"verification_sha256":sha(out)},sort_keys=True))
if __name__=="__main__":main()
