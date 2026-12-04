#!/usr/bin/env python3
import csv,json,time,os
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'inputs';out.mkdir(parents=True,exist_ok=True)
 rng=np.random.Generator(np.random.PCG64(202612040901))
 for name,count in [('qualification-training.csv',64),('qualification-heldout.csv',24)]:
  x=rng.uniform(-1,1,(count,2));y=x[:,0]+x[:,1];p=out/name
  with p.open('w',newline='') as f:
   w=csv.writer(f,lineterminator='\n');w.writerow(['x0','x1','y']);w.writerows((*[format(float(v),'.17g') for v in row],format(float(value),'.17g')) for row,value in zip(x,y))
 hof=out/'qualification-two-input-hof.csv'
 hof.write_text('Complexity,Loss,Equation\n3,0.0,"x0 + x1"\n')
 st=hof.stat().st_mtime_ns
 (out/'qualification-two-input-timeout-receipt.json').write_text(json.dumps({'run_id':'synthetic-two-input-timeout','status':'timed_out','returncode':-15,'reserved_at_unix_ns':st-100000000,'target_wall_seconds':120.02,'target_cpu_seconds':119.7},sort_keys=True,indent=2)+'\n')
 print(json.dumps({'training':str(out/'qualification-training.csv'),'heldout':str(out/'qualification-heldout.csv'),'hof':str(hof),'receipt':str(out/'qualification-two-input-timeout-receipt.json')}))
if __name__=='__main__':main()
