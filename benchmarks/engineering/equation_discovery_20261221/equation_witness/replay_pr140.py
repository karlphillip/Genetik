"""Adapt an unchanged PR #140 benchmark directory or its results subdirectory."""
import csv
import json
from pathlib import Path
import sys
from collections import Counter
from witness import check

SPECS = {
    "mixed":(2,-.8,.8,".4*x0 + sin(x0*x1) - .2*x1"),
    "nested":(3,-.7,.7,"sin(x0*x1 + .3*x2) + .25*cos(x0+x2)"),
    "polynomial":(3,-.8,.8,".7*x0*x0 - .35*x0*x1 + .2*x2 + .1"),
    "transcendental":(2,-.8,.8,"sin(1.3*x0) + .25*cos(x0*x1)"),
    "logradical":(2,.1,1.8,"log(x0+1.0) + sqrt(x1+1.0)"),
    "feynman5":(5,-.8,.8,"x0*x1 / sqrt(1.0 + x2*x2 + x3*x3 + x4*x4)"),
    "nonlinear_product":(3,-.7,.7,".6*exp(x0*x1) + .4*sin(x2)"),
    "fitted_compound":(2,-.8,.8,".6*exp(.7*x0*x1) + .4*sin(1.2*x1)")
}

def items(base):
    for name,arms,count in [("fresh_confirmation_10cpu_v2.tsv","AB",510),
                             ("corrected_c_public_replay.tsv","C",170)]:
        with (base/name).open(encoding="utf-8",newline="") as src:
            rows = list(csv.DictReader(src,delimiter="\t"))
        if len(rows)!=count:
            raise ValueError(name)
        for row in rows:
            arm,w = row["arm"],row["workload"]
            if arm not in tuple(arms):
                continue
            fields = row["result_row"].split("\t")
            if len(fields)!=34 or fields[:2]!=[w,arm] or fields[3]!=row["dataset_seed"] or row["error"]!="-":
                raise ValueError("unmatched row")
            d,lo,hi,target = SPECS[w]
            yield {"id":arm+"/"+w+"/"+fields[3], "target":target,
                   "expression":fields[33], "box":[[lo,hi]]*d}

if __name__=="__main__":
    base=Path(sys.argv[1])
    if (base/"results").is_dir():
        base=base/"results"
    inputs = list(items(base))
    ids = {x["id"] for x in inputs}
    if len(inputs)!=510 or len(ids)!=510 or any({i[2:] for i in ids if i[0]==a} !=
            {i[2:] for i in ids if i[0]=="A"} for a in "BC"):
        raise ValueError("unexpected pairing")
    counts=Counter()
    for x in inputs:
        result=check(x)
        counts[x["id"][0],result["status"]]+=1
        print(json.dumps(result))
    print(counts,file=sys.stderr)
