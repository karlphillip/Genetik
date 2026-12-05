#!/usr/bin/env python3
"""Deterministic noiseless target and rehearsal dataset generator."""
import csv, math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TASKS={
 "A":("(0.62 - 0.21*x + 0.13*x**2)/(1.35 + 0.11*x + 0.06*x**2)",
      lambda x:(0.62-0.21*x+0.13*x*x)/(1.35+0.11*x+0.06*x*x)),
 "B":("(0.52 - 0.17*x + 0.08*x**2)/(1.25 + 0.14*x + 0.05*x**2) + 0.26*sin(0.9*x)",
      lambda x:(0.52-0.17*x+0.08*x*x)/(1.25+0.14*x+0.05*x*x)+0.26*math.sin(0.9*x))}
def write(path, grid, f):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",newline="",encoding="ascii") as stream:
        w=csv.writer(stream,lineterminator="\n");w.writerow(["x0","y"])
        for x in grid:w.writerow([format(x,".17g"),format(f(x),".17g")])
def main():
    for task,(_,fn) in TASKS.items():
        write(ROOT/"inputs"/f"task-{task}-training.csv",[-.985+1.97*i/30 for i in range(31)],fn)
        write(ROOT/"inputs"/f"task-{task}-heldout.csv",[-.99+1.98*(i+.5)/32 for i in range(32)],fn)
    rehearsal=lambda x: .41 + .33*math.sin(.73*x)
    write(ROOT/"rehearsal"/"training.csv",[-1+2*i/30 for i in range(31)],rehearsal)
    write(ROOT/"rehearsal"/"heldout.csv",[-1+2*(i+.5)/32 for i in range(32)],rehearsal)
if __name__=="__main__":main()
