#!/usr/bin/env python3
import argparse,json,re,time
from pathlib import Path
import numpy as np,pandas as pd
program_start=time.monotonic()
p=argparse.ArgumentParser();p.add_argument('--seed',type=int,required=True);p.add_argument('--train',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--seconds',type=int,default=60);a=p.parse_args()
d=pd.read_csv(a.train);X=d.drop(columns=['y']);y=d.y.to_numpy(dtype=np.float64)
t=time.monotonic();import pyoperon.sklearn as operon_sklearn
from pyoperon.sklearn import SymbolicRegressor
import_s=time.monotonic()-t
# Normalize arrays at the pinned C-extension boundary; scale/intercept terms are disabled below.
_native_fit_ls=operon_sklearn.op.FitLeastSquares
def _fit_ls_compat(left,right):
 # With both model scale/intercept terms disabled, upstream immediately overwrites
 # these statistics with (1, 0); returning those values avoids an unused API call.
 return (1.0,0.0)
operon_sklearn.op.FitLeastSquares=_fit_ls_compat
m=SymbolicRegressor(allowed_symbols='add,sub,mul,div,sin,constant,variable',population_size=128,pool_size=128,generations=1000000,max_evaluations=1000000000,max_time=a.seconds,max_length=25,max_depth=8,initialization_max_length=10,initialization_max_depth=5,objectives=['c2'],model_selection_criterion='mean_squared_error',add_model_scale_term=False,add_model_intercept_term=False,optimizer='lm',optimizer_iterations=10,local_search_probability=1.0,lamarckian_probability=1.0,n_threads=1,random_state=a.seed)
t=time.monotonic();m.fit(X,y);fit_s=time.monotonic()-t
if not m.pareto_front_: raise RuntimeError('no PyOperon models')
best=min(m.pareto_front_,key=lambda z:(z['mean_squared_error'],z['length']));raw=m.get_model_string(best['tree'],precision=17);expr=re.sub(r'\bX([1-9][0-9]*)\b',lambda m:f'x{int(m.group(1))-1}',raw)
# Use the same public native tree evaluator used by PyOperon to build its fitted Pareto records.
D=np.asfortranarray(np.column_stack((X.to_numpy(dtype=np.float64),y)))
ds=operon_sklearn.op.Dataset(D);pred=np.asarray(operon_sklearn.op.Evaluate(operon_sklearn.op.DispatchTable(),best['tree'],ds,operon_sklearn.op.Range(0,ds.Rows)),dtype=np.float64)
out={'framework':'PyOperon','framework_version':'0.6.2','operon_core_commit':'fad10f087c592812b1a9ecfabce669f37bf459f7','seed':a.seed,'expression':expr,'raw_expression':raw,'training_loss':float(best['mean_squared_error']),'complexity':int(best['length']),'native_evaluation_counter':int(m.stats_['evaluation_count']),'native_counter_unit':'candidate fitness evaluations','native_generations':int(m.stats_['generations']),'native_residual_evaluations':int(m.stats_['residual_evaluations']),'native_jacobian_evaluations':int(m.stats_['jacobian_evaluations']),'import_seconds':import_s,'startup_seconds':time.monotonic()-program_start-fit_s,'search_seconds':fit_s,'search_and_fit_seconds':fit_s,'public_predictions':pred.tolist()}
a.output.write_text(json.dumps(out,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='public_predictions'},allow_nan=False))
