#!/usr/bin/env python3
import csv,math,pathlib
root=pathlib.Path(__file__).resolve().parents[1]/"rehearsal"
for name,fn in (("synthetic-search",lambda x: .25+1.5*x+.2*x*x),
                ("synthetic-control",lambda x: (2+.4*x)/(3+.2*x))):
 with (root/(name+".csv")).open("w",newline="",encoding="utf-8") as f:
  w=csv.writer(f,lineterminator="\n");w.writerow(("x0","y"))
  for i in range(20):
   x=-1+2*(i+.3)/20;w.writerow((format(x,".17g"),format(fn(x),".17g")))
