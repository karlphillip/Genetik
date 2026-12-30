#!/usr/bin/env python3
"""Disposable target/candidate exact and deliberately wrong-control checks."""
import argparse
import importlib.util
import math
import subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
COUNTS=(128,256,256,27)

def load(p,n):
 s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m

def main():
 ap=argparse.ArgumentParser(); ap.add_argument("worker",type=Path); args=ap.parse_args()
 algebra=load(HERE/"algebra.py","algebra_smoke"); witness=load(HERE/"witness.py","witness_smoke")
 target="0.4*sin(x0*x1)+-0.2*x2+0.125"
 wrong="0.4*x0*x1+-0.2*x2+0.125"
 fn=lambda x: 0.4*math.sin(x[0]*x[1])-0.2*x[2]+0.125
 rows=[]
 for count,radius,kind in ((128,.9,"train"),(256,.9,"interpolation"),(256,1.4,"outside"),(27,.9,"boundary")):
  for i in range(count):
   if kind=="boundary":
    point=((-0.9,0.0,0.9)[i%3],(-0.9,0.0,0.9)[(i//3)%3],(-0.9,0.0,0.9)[(i//9)%3])
   else:
    point=tuple((((i*(j+5)+17*j)%101)/50.0-1.0)*radius for j in range(3))
   rows.append(" ".join(repr(x) for x in (*point,fn(point)))+"\n")
 payload="".join(rows).encode()
 def run(candidate):
  p=subprocess.run([str(args.worker),"binary64"],input=(target+"\n"+candidate+"\n").encode()+payload,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=10)
  f=p.stdout.decode().strip().split("\t"); assert len(f)==14
  return [int(f[3*i+3]) for i in range(4)], [int(f[3*i+4]) for i in range(4)], [float(f[3*i+2]) for i in range(4)]
 exact,invalid,mse=run(target)
 assert exact==list(COUNTS) and invalid==[0]*4 and all(v<=1e-24 for v in mse)
 assert algebra.identity(target,target)
 nonexact,invalid_bad,mse_bad=run(wrong)
 assert sum(nonexact)<sum(COUNTS) and invalid_bad==[0]*4 and any(v>1e-12 for v in mse_bad[:3])
 assert not algebra.identity(target,wrong)
 witness_row=witness.check({"id":"sin-product-negative-control","target":target,"expression":wrong,"box":[[-1.4,1.4]]*3})
 assert witness_row["status"]=="disproved", witness_row
 print("exact target: bitwise equal on all 667 rows; negative control: partial bitwise count %d, nontrivial MSE, interval-disproved" % sum(nonexact))

if __name__=="__main__": main()
