#!/usr/bin/env python3
import argparse,json,re,time,math
from pathlib import Path
import numpy as np,pandas as pd
p=argparse.ArgumentParser();p.add_argument('--run-id',required=True);p.add_argument('--seed',type=int,required=True);p.add_argument('--task',required=True);p.add_argument('--train',type=Path,required=True);p.add_argument('--stop-deadline',type=float,required=True);a=p.parse_args()
proc0=time.monotonic();d=pd.read_csv(a.train);X=d.drop(columns=['y']);y=d.y.to_numpy(dtype=np.float64)
t=time.monotonic();import pyoperon.sklearn as osklearn
from pyoperon.sklearn import SymbolicRegressor
import_s=time.monotonic()-t;remaining=a.stop_deadline-time.monotonic()
if remaining<=1:raise RuntimeError('startup exceeded graceful-stop deadline before Operon fit')
_native_fit_ls=osklearn.op.FitLeastSquares
def _fit_ls_compat(left,right):return (1.0,0.0)
osklearn.op.FitLeastSquares=_fit_ls_compat
m=SymbolicRegressor(allowed_symbols='add,sub,mul,div,sin,constant,variable',population_size=128,pool_size=128,generations=1000000,max_evaluations=1000000000,max_time=max(1,math.floor(remaining)),max_length=25,max_depth=8,initialization_max_length=10,initialization_max_depth=5,objectives=['c2'],model_selection_criterion='mean_squared_error',add_model_scale_term=False,add_model_intercept_term=False,optimizer='lm',optimizer_iterations=10,local_search_probability=1.0,lamarckian_probability=1.0,n_threads=1,random_state=a.seed)
t=time.monotonic();m.fit(X,y);fit_s=time.monotonic()-t
if not m.pareto_front_:raise RuntimeError('no PyOperon models')
best=min(m.pareto_front_,key=lambda z:(z['mean_squared_error'],z['length']));raw=m.get_model_string(best['tree'],precision=17);expr=re.sub(r'\bX([1-9][0-9]*)\b',lambda m:f'x{int(m.group(1))-1}',raw)
D=np.asfortranarray(np.column_stack((X.to_numpy(dtype=np.float64),y)));ds=osklearn.op.Dataset(D);pred=np.asarray(osklearn.op.Evaluate(osklearn.op.DispatchTable(),best['tree'],ds,osklearn.op.Range(0,ds.Rows)),dtype=np.float64)
out={'run_id':a.run_id,'framework':'PyOperon','framework_version':'0.6.2','operon_core_commit':'fad10f087c592812b1a9ecfabce669f37bf459f7','task':a.task,'seed':a.seed,'expression':expr,'selected_expression':expr,'raw_expression':raw,'training_loss':float(best['mean_squared_error']),'complexity':int(best['length']),'native_evaluation_counter':int(m.stats_['evaluation_count']),'native_counter_unit':'candidate fitness evaluations','native_generations':int(m.stats_['generations']),'native_residual_evaluations':int(m.stats_['residual_evaluations']),'native_jacobian_evaluations':int(m.stats_['jacobian_evaluations']),'startup_seconds':time.monotonic()-proc0-fit_s,'search_seconds':fit_s,'process_elapsed_seconds':time.monotonic()-proc0,'import_seconds':import_s,'public_training_predictions':pred.tolist(),'selected_by':'minimum training MSE, then length over returned Pareto front','effective_integer_timeout_seconds':max(1,math.floor(remaining))}
print(json.dumps(out,allow_nan=False),flush=True)
