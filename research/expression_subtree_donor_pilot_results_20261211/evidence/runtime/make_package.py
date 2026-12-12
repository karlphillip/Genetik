#!/usr/bin/env python3
import csv,hashlib,json,pathlib
root=pathlib.Path(__file__).resolve().parents[1]
# Nonconstant, five-input synthetic qualification target; exact terminal x0 is available.
qual=root/'inputs'/'qualification.csv';qual.parent.mkdir(parents=True,exist_ok=True)
with qual.open('w',newline='',encoding='utf-8') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['x0','x1','x2','x3','x4','y'])
 for i in range(512):
  xs=[((i*p)%512)/64.0-4.0 for p in (1,73,137,211,313)]
  w.writerow([*(format(x,'.17g') for x in xs),format(xs[0],'.17g')])
tasks={
 'feynman_I_13_12':{'training':'inputs/feynman_I_13_12-training.csv','training_sha256':'331ae70e57d60c7cceab85aa513cb5bdb3c0d977354ccf08e4394a1d122ed321','heldout':'inputs/feynman_I_13_12-heldout.csv','heldout_sha256':'5fee8d10a77558cb07c1ba567369c7aa62e1af80ad755def8271ec0cb9b421f6','target':'x4*x0*x1*(1/x3 - 1/x2)'},
 'feynman_I_12_11':{'training':'inputs/feynman_I_12_11-training.csv','training_sha256':'761f4651782df6be33a305d406eaa4c18b8a9d2d3fa61a8704388451d44819eb','heldout':'inputs/feynman_I_12_11-heldout.csv','heldout_sha256':'46bf3cd4cca579214b99e937f0e7bbe8477d0475f32d932ab348f36b20328227','target':'x0*(x1 + x2*x3*sin(x4))'}}
seeds=[202612061,202612062,202612063];slots=[]
runs={'synthetic-qualification':{'kind':'qualification','task':'synthetic','seed':1,'arm':'subtree-donor','training_path':str(qual),'training_sha256':hashlib.sha256(qual.read_bytes()).hexdigest()}}
for task in tasks:
 for seed in seeds:
  for arm in ('baseline','subtree-donor'):
   rid=f'{task}-{seed}-{arm}';slots.append({'run_id':rid,'task':task,'seed':seed,'arm':arm})
   runs[rid]={'kind':'search','task':task,'seed':seed,'arm':arm,'training_path':str(root/tasks[task]['training']),'training_sha256':tasks[task]['training_sha256']}
search={'schema':'subtree-donor-search-package/1','source_revision':'fa0de4bb396bbf113dd1f160a91293baca554997','runs':runs}
(root/'study.json').write_text(json.dumps(search,sort_keys=True,indent=2)+'\n')
assess={'schema':'subtree-donor-assessment-package/1','source_revision':search['source_revision'],'seeds':seeds,'domain':'[1,5]^5','domain_sha256':hashlib.sha256(b'cube:[1,5]^5/v1').hexdigest(),'tasks':tasks,'slots':slots,'selection':'training PredictionLoss best-seen, exports frozen before heldout reads','nrmse':'sqrt(heldout MSE)/max(1, training-target RMS)','recovery_threshold':1e-6,'symbolic_divisor_rule':'source expression divisors must be nonzero over [1,5]^5'}
(root/'assessment_plan.json').write_text(json.dumps(assess,sort_keys=True,indent=2)+'\n')
