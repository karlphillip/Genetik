"""Optional mpmath cross-check of each archived point and both enclosure endpoints."""
import ast
import json
import sys
from pathlib import Path
import mpmath as mp
from replay_pr140 import items

mp.mp.dps = 140
funcs = {"log":mp.log, "sin":mp.sin, "cos":mp.cos, "exp":mp.exp, "sqrt":mp.sqrt}


def number(x):
    a,b = float(x).as_integer_ratio()
    return mp.mpf(a)/b


def ref(t,env):
    if isinstance(t,ast.Name):
        return env[t.id]
    if isinstance(t,ast.Constant):
        return number(t.value)
    if isinstance(t,ast.UnaryOp):
        v = ref(t.operand,env)
        if isinstance(t.op,ast.USub):
            return -v
        if isinstance(t.op,ast.UAdd):
            return v
    if isinstance(t,ast.BinOp):
        a,b = ref(t.left,env),ref(t.right,env)
        if isinstance(t.op,ast.Add):
            return a+b
        if isinstance(t.op,ast.Sub):
            return a-b
        if isinstance(t.op,ast.Mult):
            return a*b
        if isinstance(t.op,ast.Div):
            return a/b
    if isinstance(t,ast.Call) and len(t.args)==1 and not t.keywords and isinstance(t.func,ast.Name):
        return funcs[t.func.id](ref(t.args[0],env))
    raise ValueError("unsupported")


def main():
    source = Path(sys.argv[1])
    if (source/"results").is_dir():
        source=source/"results"
    records = {r["id"]:r for r in items(source)}
    n = 0
    with Path(__file__).with_name("pr140-witnesses.jsonl").open() as stream:
        for line in stream:
            proof=json.loads(line)
            row=records.pop(proof["id"])
            if proof["status"]=="unresolved":
                continue
            if proof["status"]!="disproved":
                raise ValueError(proof)
            point=[float.fromhex(x) for x in proof["point_hex"]]
            if len(point)!=len(row["box"]) or not all(a<x<b for x,(a,b) in zip(point,row["box"])):
                raise ValueError("outside box")
            env={"x"+str(i):number(x) for i,x in enumerate(point)}
            bounds=[]
            for field,key in [("target","target_bounds"),("expression","candidate_bounds")]:
                val=ref(ast.parse(row[field],mode="eval").body,env)
                a,b=map(int,proof[key])
                if not a<=val*(2**proof["scale_bits"])<=b:
                    raise ValueError((row["id"],field,val,a,b))
                bounds.append((a,b))
            if not (bounds[0][1]<bounds[1][0] or bounds[1][1]<bounds[0][0]):
                raise ValueError("overlap")
            n+=1
    if records or n!=505:
        raise ValueError("incomplete")
    print(n,"separating points and",2*n,"enclosures checked at",mp.mp.dps,"decimal digits")


if __name__=="__main__":
    main()
