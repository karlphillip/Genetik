#!/usr/bin/env python3
"""Deterministic, noiseless targets and disjoint training/held-out grids."""
import csv,hashlib,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];STUDY=ROOT/'research/accuracy_constrained_selection_20261205'
FORMULAS={
 'A':'(0.47 + 0.29*x - 0.08*x^2)/(1.2 + 0.17*x + 0.05*x^2)',
 'B':'(0.38 - 0.14*x + 0.06*x^2)/(1.15 - 0.13*x + 0.04*x^2) + 0.23*sin(0.85*x)'}
def value(task,x):
 if task=='A':return (0.47+0.29*x-0.08*x*x)/(1.2+0.17*x+0.05*x*x)
 return (0.38-0.14*x+0.06*x*x)/(1.15-0.13*x+0.04*x*x)+0.23*math.sin(0.85*x)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 root=STUDY/'inputs';root.mkdir(parents=True,exist_ok=True);hashes={}
 grids={'training':[-.985+1.97*i/30 for i in range(31)],'heldout':[-.99+1.98*(j+.5)/32 for j in range(32)]}
 for task in ('A','B'):
  for kind,xs in grids.items():
   p=root/f'task-{task}-{kind}.csv'
   with p.open('w',newline='',encoding='ascii') as f:
    w=csv.writer(f,lineterminator='\n');w.writerow(['x0','y'])
    for x in xs:w.writerow([format(x,'.17g'),format(value(task,x),'.17g')])
   hashes[p.name]=sha(p)
 manifest={'generator':'source/generate_inputs.py','numeric_format':'binary64 formula evaluation; CSV .17g','tasks':FORMULAS,
  'training_grid':'x_i=-0.985 + 1.97*i/30, i=0..30','heldout_grid':'x_j=-0.99 + 1.98*(j+0.5)/32, j=0..31; disjoint from training',
  'row_counts':{'training':31,'heldout':32},'sha256':hashes}
 (root/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n');print(json.dumps(manifest,sort_keys=True))
if __name__=='__main__':main()
