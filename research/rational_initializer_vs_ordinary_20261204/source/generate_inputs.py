#!/usr/bin/env python3
"""Deterministic data generator; target formula knowledge is confined here."""
import csv, math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def target(task, x):
    if task == 'A': return (0.62 - 0.21*x + 0.14*x*x)/(1.3 + 0.24*x + 0.09*x*x)
    if task == 'B': return (0.48 + 0.27*x)/(1.6 + 0.18*x*x) + 0.42*math.sin(1.7*x)
    if task == 'synthetic': return (0.31 - 0.12*x + 0.08*x*x)/(1.45 + 0.19*x + 0.06*x*x) + 0.17*math.sin(0.8*x)
    raise ValueError(task)
def write(path, xs, task):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='ascii') as f:
        w=csv.writer(f, lineterminator='\n'); w.writerow(['x0','y'])
        for x in xs: w.writerow([format(x,'.17g'),format(target(task,x),'.17g')])
def main():
    for task in ('A','B'):
        write(ROOT/'inputs'/f'task-{task}-training.csv',[-1+2*i/30 for i in range(31)],task)
        write(ROOT/'inputs'/f'task-{task}-heldout.csv',[-1+2*(i+.5)/32 for i in range(32)],task)
    write(ROOT/'rehearsal'/'synthetic-training.csv',[-1+2*i/30 for i in range(31)],'synthetic')
    write(ROOT/'rehearsal'/'synthetic-heldout.csv',[-1+2*(i+.5)/16 for i in range(16)],'synthetic')
if __name__=='__main__': main()
