#!/usr/bin/env python3
import argparse,json,time
from pathlib import Path
import numpy as np,pandas as pd
program_start=time.monotonic()
p=argparse.ArgumentParser(); p.add_argument('--seed',type=int,required=True);p.add_argument('--task',default='synthetic');p.add_argument('--train',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--seconds',type=float,default=60.0); a=p.parse_args()
d=pd.read_csv(a.train);X=d.drop(columns=['y']);y=d.y.to_numpy(dtype=np.float64)
t=time.monotonic();from pysr import PySRRegressor
import_s=time.monotonic()-t
m=PySRRegressor(binary_operators=['+','-','*','/'],unary_operators=['sin'],populations=1,population_size=64,niterations=1000000,maxsize=25,maxdepth=8,warmup_maxsize_by=0.0,timeout_in_seconds=a.seconds,elementwise_loss='L2DistLoss()',loss_scale='linear',should_optimize_constants=True,optimizer_algorithm='BFGS',optimizer_nrestarts=2,optimizer_f_calls_limit=10000,optimize_probability=.14,parsimony=0.,precision=64,random_state=a.seed,parallelism='serial',deterministic=True,run_id=f'{a.task}-{a.seed}',output_directory=str(a.output.parent/'pysr'),temp_equation_file=False,delete_tempfiles=False,verbosity=0,progress=False)
t=time.monotonic();m.fit(X,y);fit_s=time.monotonic()-t
es=m.equations_.copy();es['text']=es.equation.map(str);best=es.sort_values(['loss','complexity','text'],kind='mergesort').iloc[0];expr=str(best.equation);pred=np.asarray(m.predict(X),dtype=float)
out={'framework':'PySR','framework_version':'2.7.2','julia_version':'1.10.3','seed':a.seed,'task':a.task,'expression':expr,'training_loss':float(best.loss),'complexity':int(best.complexity),'native_rows':len(es),'native_evaluation_counter':None,'native_counter_unit':'not exposed by PySR adapter','import_seconds':import_s,'startup_seconds':time.monotonic()-program_start-fit_s,'search_seconds':fit_s,'search_and_fit_seconds':fit_s,'public_predictions':pred.tolist()}
a.output.write_text(json.dumps(out,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='public_predictions'},allow_nan=False))
