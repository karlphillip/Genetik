#!/usr/bin/env python3
"""Classify retained expression stages with the unchanged exact polynomial checker."""
import csv,importlib.util,re,sys
from pathlib import Path
if len(sys.argv)!=3:raise SystemExit("usage: stage_evidence.py SCREEN.raw.tsv OUT.tsv")
spec=importlib.util.spec_from_file_location("polycheck",Path(__file__).parent/"reference/factor/reference/polynomial_identity.py")
check=importlib.util.module_from_spec(spec);spec.loader.exec_module(check)
stages=[("raw_initial",46,True),("prepared_initial",47,True),("generation0_best",40,False),
        ("pre_final_refinement",41,False),("post_final_refinement",42,False),
        ("quadratic_proposal",43,False),("quadratic_second_solve",44,False),("selected_final",45,False)]
out=open(sys.argv[2],"w",newline="",encoding="utf-8");w=csv.writer(out,delimiter="\t",lineterminator="\n")
w.writerow(["workload_index","replicate","arm","dataset_seed","stage","candidate_count","exact_real_polynomial_count","any_exact","first_exact_stage"])
with open(sys.argv[1],newline="",encoding="utf-8") as source:
 for row in csv.DictReader(source,delimiter="\t"):
  if not row["run_output"]:continue
  f=row["run_output"].split("\t");target=f[39]
  dims=max((int(v[1:]) for v in re.findall(r"\bx\d+\b",target)),default=-1)+1
  target_poly=check.parse_polynomial(target,dims)
  found=[]
  for name,index,packed in stages:
   texts=f[index].split(" || ") if packed else ([f[index]] if f[index] else [])
   exact=0
   for text in texts:
    poly=check.parse_polynomial(text,dims)
    if target_poly is not None and poly==target_poly:exact+=1
   if exact and not found:found=[name]
   w.writerow([row["workload_index"],row["replicate"],row["arm"],row["dataset_seed"],name,len(texts),exact,bool(exact),found[0] if found else ""])
out.close()
