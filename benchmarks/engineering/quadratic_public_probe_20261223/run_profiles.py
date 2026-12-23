#!/usr/bin/env python3
"""Profile only the released initializer on the frozen training seeds."""
import csv, subprocess, sys, time
from pathlib import Path
if len(sys.argv)!=3: raise SystemExit("usage: run_profiles.py PROFILE_BINARY OUT.tsv")
binary=str(Path(sys.argv[1]).resolve());out=Path(sys.argv[2])
names=["poly2","lograd2","poly3_sparse","poly3_correlated","nested3","exp_product3","rational3","trig3","feynman5","sparsepoly8","outclass3","poly5_sparse","poly3_cubic","poly5_interactions"]
with out.open("w",newline="",encoding="utf-8") as f:
 w=csv.writer(f,delimiter="\t",lineterminator="\n");w.writerow(["workload_index","replicate","profile_cpu","process_peak_rss_kib","profile_output"])
 for wi,name in enumerate(names):
  for rep in range(5):
   ds=30300001+wi*100+rep;ss=40400001+wi*100+rep
   p=subprocess.Popen([binary,str(wi),str(ds),str(ss)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
   peak=0
   while p.poll() is None:
    try:
     for line in Path(f"/proc/{p.pid}/status").read_text().splitlines():
      if line.startswith("VmHWM:"): peak=max(peak,int(line.split()[1]));break
    except FileNotFoundError: pass
    time.sleep(.005)
   stdout,stderr=p.communicate()
   try:
    for line in Path(f"/proc/{p.pid}/status").read_text().splitlines():
     if line.startswith("VmHWM:"): peak=max(peak,int(line.split()[1]));break
   except FileNotFoundError: pass
   if p.returncode or not stdout.strip():raise RuntimeError(f"profile failed {wi}/{rep}: {stderr}")
   vals=stdout.strip().split("\t");cpu=float(vals[17]);rss=int(vals[18])
   w.writerow([wi,rep,f"{cpu:.9f}",rss,stdout.strip()]);f.flush()
   print(f"profile {wi+1}/14 {rep+1}/5 {name} cpu={cpu:.3f}s rss={rss}KiB",flush=True)
