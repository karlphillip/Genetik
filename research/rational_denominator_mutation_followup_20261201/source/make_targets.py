#!/usr/bin/env python3
"""Frozen target generator; search and fitting executables receive training CSVs only."""
import csv, math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def target_a(x): return (1.0+0.5*x)/(2.0-0.25*x)
def target_b(x): return math.sin(1.1*x)+(1.0+0.5*x)/(2.0+0.5*x*x)
def emit(task, split, xs, fn):
    with (ROOT/'inputs'/f'{task}-{split}.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(('x0','y'))
        for x in xs:w.writerow((format(x,'.17g'),format(fn(x),'.17g')))
train=[-1+2*(i+.25)/20 for i in range(20)]
held=[-1+2*(i+.75)/20 for i in range(20)]
for task,fn in (('task_A',target_a),('task_B',target_b)):
    emit(task,'training',train,fn);emit(task,'assessment',held,fn)
