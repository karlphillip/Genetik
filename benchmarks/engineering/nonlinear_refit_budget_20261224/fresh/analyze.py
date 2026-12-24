#!/usr/bin/env python3
import csv,math,statistics
from collections import defaultdict
from pathlib import Path
D=Path(__file__).resolve().parent
P=D/'refit-chunks/all-refits.tsv'
out=D/'results';out.mkdir(exist_ok=True)
rows=list(csv.DictReader(P.open(),delimiter='\t'))
for r in rows:
 for k in ('seed','generation','rank','fits','scales','skipped','loss_attempts','jacobians','linear_solves','nodes','depth'):r[k]=int(r[k])
 for k in ('cpu_s','wall_s','training_mse','interpolation_mse','extrapolation_mse'):r[k]=float(r[k])

def fam(seed):return 'log_radical' if 2026127201<=seed<=2026127220 else 'exp_product3'
def rec(r,th):return r['training_mse']<=th and r['interpolation_mse']<=th
def exact_p(w,l):
 n=w+l
 if not n:return 1.0
 return min(1.0,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n)
def q(v,p):
 if not v:return float('nan')
 x=sorted(v); k=(len(x)-1)*p; lo=math.floor(k); hi=math.ceil(k)
 return x[lo]*(hi-k)+x[hi]*(k-lo) if lo!=hi else x[lo]
# summaries per family/mode/arm/threshold
with (out/'arm-summary.tsv').open('w') as f:
 f.write('family\tmode\tarm\tthreshold\tn\tjoint_hits\tmedian_train_mse\tmedian_interpolation_mse\tmedian_wider_mse\tmedian_cpu_s\tmedian_elapsed_s\tmedian_nodes\tmedian_depth\tmean_attempts\tmean_jacobians\tmean_linear_solves\tmean_fits\tmean_scales_inserted\tmean_scales_skipped\n')
 for family in ('log_radical','exp_product3'):
  for mode in ('fixed','cpu'):
   for arm in sorted({r['arm'] for r in rows}):
    g=[r for r in rows if fam(r['seed'])==family and r['mode']==mode and r['arm']==arm]
    if not g:continue
    for th in (1e-8,1e-12):
     f.write('\t'.join(map(str,[family,mode,arm,th,len(g),sum(rec(r,th) for r in g),statistics.median(r['training_mse'] for r in g),statistics.median(r['interpolation_mse'] for r in g),statistics.median(r['extrapolation_mse'] for r in g),statistics.median(r['cpu_s'] for r in g),statistics.median(r['wall_s'] for r in g),statistics.median(r['nodes'] for r in g),statistics.median(r['depth'] for r in g),statistics.mean(r['loss_attempts'] for r in g),statistics.mean(r['jacobians'] for r in g),statistics.mean(r['linear_solves'] for r in g),statistics.mean(r['fits'] for r in g),statistics.mean(r['scales'] for r in g),statistics.mean(r['skipped'] for r in g)]))+'\n')
# pairwise paired exact outcomes
with (out/'paired.tsv').open('w') as f:
 f.write('family\tmode\tthreshold\tarm\tcontrol\twins\tlosses\tties\tnet\tmcnemar_exact_two_sided_p\n')
 for family in ('log_radical','exp_product3'):
  for mode in ('fixed','cpu'):
   d=defaultdict(dict)
   for r in rows:
    if fam(r['seed'])==family and r['mode']==mode:d[r['seed']][r['arm']]=r
   for th in (1e-8,1e-12):
    for arm in ('A','B20','C20','LM20','LM1','LM2','LM2scale','LMdiv','LMdivScale','CdivScale','S2','S2scale','Sdiv','SdivScale'):
     for ctl in ('S1','SrandDivScale'):
      if arm==ctl:continue
      a=sum(rec(v[arm],th) and not rec(v[ctl],th) for v in d.values())
      b=sum((not rec(v[arm],th)) and rec(v[ctl],th) for v in d.values())
      t=len(d)-a-b
      f.write(f'{family}\t{mode}\t{th}\t{arm}\t{ctl}\t{a}\t{b}\t{t}\t{a-b}\t{exact_p(a,b):.12g}\n')
# individual per-seed result retained in original all-refits.tsv, emit shorter outcome audit.
with (out/'per-seed-thresholds.tsv').open('w') as f:
 f.write('family\tseed\tmode\tarm\ttraining_mse\tinterpolation_mse\twider_mse\tnodes\tdepth\trecover_1e-8\trecover_1e-12\tcpu_s\twall_s\tattempts\tfits\tjacobians\tlinear_solves\n')
 for r in rows:
  f.write(f"{fam(r['seed'])}\t{r['seed']}\t{r['mode']}\t{r['arm']}\t{r['training_mse']:.17g}\t{r['interpolation_mse']:.17g}\t{r['extrapolation_mse']:.17g}\t{r['nodes']}\t{r['depth']}\t{int(rec(r,1e-8))}\t{int(rec(r,1e-12))}\t{r['cpu_s']:.9g}\t{r['wall_s']:.9g}\t{r['loss_attempts']}\t{r['fits']}\t{r['jacobians']}\t{r['linear_solves']}\n")
print('wrote',out,'records',len(rows))
