#!/usr/bin/env python3
import argparse,json,time,os,tempfile,hashlib
from pathlib import Path
import numpy as np,pandas as pd
p=argparse.ArgumentParser();p.add_argument('--run-id',required=True);p.add_argument('--seed',type=int,required=True);p.add_argument('--task',required=True);p.add_argument('--train',type=Path,required=True);p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--stop-deadline',type=float,required=True);p.add_argument('--launch-monotonic',type=float,required=True);a=p.parse_args()
proc0=time.monotonic();d=pd.read_csv(a.train);X=d.drop(columns=['y']);y=d.y.to_numpy(dtype=np.float64)
t=time.monotonic();from pysr import PySRRegressor
import_s=time.monotonic()-t;remaining=a.stop_deadline-time.monotonic()
if remaining<=1:raise RuntimeError('startup exceeded graceful-stop deadline before PySR fit')
m=PySRRegressor(binary_operators=['+','-','*','/'],unary_operators=['sin'],populations=1,population_size=64,niterations=1000000,maxsize=25,maxdepth=8,warmup_maxsize_by=0.0,timeout_in_seconds=remaining,elementwise_loss='L2DistLoss()',loss_scale='linear',should_optimize_constants=True,optimizer_algorithm='BFGS',optimizer_nrestarts=2,optimizer_f_calls_limit=10000,optimize_probability=.14,parsimony=0.,precision=64,random_state=a.seed,parallelism='serial',deterministic=True,run_id=f'{a.task}-{a.seed}',output_directory=str(a.output_dir),temp_equation_file=False,delete_tempfiles=False,verbosity=0,progress=False)
t=time.monotonic();m.fit(X,y);fit_s=time.monotonic()-t;es=m.equations_.copy();es['text']=es.equation.map(str);best=es.sort_values(['loss','complexity','text'],kind='mergesort').iloc[0];expr=str(best.equation);pred=np.asarray(m.predict(X,index=int(best.name)),dtype=float)
out={'run_id':a.run_id,'framework':'PySR','framework_version':'2.7.2','julia_version':'1.10.3','task':a.task,'seed':a.seed,'expression':expr,'selected_expression':expr,'selected_hall_of_fame_index':int(best.name),'selected_hall_of_fame_row':{'index':int(best.name),'equation':expr,'loss':float(best.loss),'complexity':int(best.complexity)},'training_loss':float(best.loss),'complexity':int(best.complexity),'native_rows':len(es),'native_evaluation_counter':None,'native_counter_unit':'candidate count not exposed','startup_seconds':time.monotonic()-proc0-fit_s,'search_seconds':fit_s,'process_elapsed_seconds':time.monotonic()-proc0,'import_seconds':import_s,'public_training_predictions':pred.tolist(),'selected_by':'minimum native training loss, then complexity, then expression text; public predictions requested for exact selected equations_ row','export_durable':True}
a.output_dir.mkdir(parents=True,exist_ok=True)
payload=(json.dumps(out,sort_keys=True,allow_nan=False)+'\n').encode()
fd,tmp=tempfile.mkstemp(prefix='.native-export-',dir=a.output_dir)
with os.fdopen(fd,'wb') as f:
    f.write(payload);f.flush();os.fsync(f.fileno())
os.replace(tmp,a.output_dir/'native-export.json')
dfd=os.open(a.output_dir,os.O_RDONLY);os.fsync(dfd);os.close(dfd)
marker={'run_id':a.run_id,'sha256':hashlib.sha256(payload).hexdigest(),'capture_elapsed_seconds':time.monotonic()-a.launch_monotonic,'saved_after_sidecar_fsync':True}
marker_data=(json.dumps(marker,sort_keys=True)+'\n').encode();mfd,mtmp=tempfile.mkstemp(prefix='.native-export-marker-',dir=a.output_dir)
with os.fdopen(mfd,'wb') as f:
    f.write(marker_data);f.flush();os.fsync(f.fileno())
os.replace(mtmp,a.output_dir/'native-export.complete.json')
dfd=os.open(a.output_dir,os.O_RDONLY);os.fsync(dfd);os.close(dfd)
out.update(marker)
print(json.dumps(out,allow_nan=False),flush=True)
