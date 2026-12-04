#!/usr/bin/env python3
"""Capture the best saved synthetic PySR hall-of-fame row after process timeout."""
import csv,hashlib,json,math,sys
from pathlib import Path
import numpy as np
import assess

def capture(c):
    hof=Path(c['hall_of_fame_path']);receipt=json.loads(Path(c['search_receipt_path']).read_text());train=Path(c['training_path'])
    if receipt.get('run_id')!=c['run_id'] or receipt.get('status')!='timed_out':raise ValueError('source process identity/status is not the expected timeout')
    if not hof.is_file() or hof.stat().st_size==0:raise ValueError('missing/empty hall-of-fame export')
    mtime=hof.stat().st_mtime_ns;reserved=receipt.get('reserved_at_unix_ns')
    if not isinstance(reserved,int) or mtime<reserved:raise ValueError('untrustworthy hall-of-fame save timestamp')
    elapsed=(mtime-reserved)/1e9
    if elapsed>c.get('deadline_seconds',120):raise ValueError('hall-of-fame saved after deadline')
    raw=hof.read_bytes();decoded=raw.decode('utf-8');rows=list(csv.DictReader(decoded.splitlines()))
    if not rows or not {'Complexity','Loss','Equation'}.issubset(rows[0]):raise ValueError('partial or unsupported hall-of-fame export')
    parsed=[]
    for i,r in enumerate(rows):
        loss=float(r['Loss']);complexity=int(r['Complexity']);equation=r['Equation']
        if not math.isfinite(loss) or not equation:raise ValueError('partial hall-of-fame row')
        parsed.append((loss,complexity,equation,i))
    loss,complexity,expr,index=min(parsed,key=lambda x:(x[0],x[1],x[2]))
    schema=assess.input_schema(train);nvar=len(schema);tree,sym,fn=assess.parse(expr,schema);x,y=assess.readcsv(train)
    with np.errstate(all='ignore'):pred=np.asarray(fn(x),dtype=float)
    if len(pred)!=len(y) or not np.isfinite(pred).all():raise ValueError('selected HOF row has invalid training predictions')
    recomputed=float(np.mean((pred-y)**2))
    return {'run_id':c['run_id'],'task':c['task'],'framework':'PySR','seed':c['seed'],'expression':expr,'selected_expression':expr,'selected_hall_of_fame_index':index,'selected_hall_of_fame_row':{'index':index,'equation':expr,'loss':loss,'complexity':complexity},'training_loss':loss,'training_mse_from_selected_expression':recomputed,'complexity':complexity,'native_evaluation_counter':None,'native_counter_unit':'candidate count not exposed','public_training_predictions':pred.tolist(),'prediction_source':'independent evaluation of exact selected saved HOF row; PySR public predict call did not return before outer timeout','selected_by':'minimum native training loss, then complexity, then expression text; row index is CSV order','capture_elapsed_seconds':elapsed,'capture_time_basis':'HOF file st_mtime_ns minus bounded pre-launch reservation time (conservative upper bound on time from process launch)','export_durable':True,'durable_artifact_path':str(hof),'durable_artifact_sha256':hashlib.sha256(raw).hexdigest(),'durable_artifact_bytes':len(raw),'process_status':receipt['status'],'process_exit_code':receipt.get('returncode'),'process_tree_cpu_seconds':receipt.get('worker_process_tree_cpu_seconds'),'search_target_wall_seconds':receipt.get('target_wall_seconds'),'search_charged_cpu_seconds':receipt.get('charged_cpu_seconds'),'search_charged_wall_seconds':receipt.get('charged_wall_seconds'),'startup_seconds':None}
if __name__=='__main__':
 try:print(json.dumps(capture(json.load(sys.stdin)),sort_keys=True,allow_nan=False))
 except Exception as e:print(json.dumps({'status':'capture_failed','error':f'{type(e).__name__}: {e}'}));sys.exit(4)
