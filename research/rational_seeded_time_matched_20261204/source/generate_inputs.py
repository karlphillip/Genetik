#!/usr/bin/env python3
"""Generate synthetic qualification and prospective target CSVs."""
import csv, math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TARGETS={
 'A': lambda x:(0.71-0.23*x+0.11*x*x)/(1.35+0.17*x+0.08*x*x),
 'B': lambda x:(0.39+0.22*x)/(1.45+0.13*x*x)+0.37*math.sin(1.45*x),
 'synthetic': lambda x:(0.28-0.16*x+0.09*x*x)/(1.25+0.2*x+0.06*x*x)+0.21*math.sin(0.9*x),
}
def write(path,xs,task):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('w',newline='',encoding='ascii') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(['x0','y'])
  for x in xs:w.writerow([format(x,'.17g'),format(TARGETS[task](x),'.17g')])
def main():
 for task in ('A','B'):
  write(ROOT/'inputs'/f'task-{task}-training.csv',[-1+2*i/30 for i in range(31)],task)
  write(ROOT/'inputs'/f'task-{task}-heldout.csv',[-1+2*(i+.5)/32 for i in range(32)],task)
 write(ROOT/'rehearsal'/'synthetic-training.csv',[-1+2*i/30 for i in range(31)],'synthetic')
 write(ROOT/'rehearsal'/'synthetic-heldout.csv',[-1+2*(i+.5)/32 for i in range(32)],'synthetic')
if __name__=='__main__':main()
