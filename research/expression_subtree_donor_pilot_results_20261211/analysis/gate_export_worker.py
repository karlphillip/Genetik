#!/usr/bin/env python3
"""Synthetic bounded worker: run the pinned C++ runner and durably export its best committed candidate."""
import ast,csv,hashlib,json,math,os,pathlib,resource,signal,subprocess,sys,tarfile,tempfile,time
BASE=pathlib.Path(__file__).resolve().parents[1]
RUNNER_TAR=BASE/'evidence/runtime/campaign_runner.tar'
RUNNER_SHA='4f4ae0be93dea7efe9375895db2fd748a54c719a414dc04d547da1b29cfebb03'
CHILD_STOP_CPU=7.35
HANDOFF_WALL_RESERVE=0.4

def sha(b): return hashlib.sha256(b).hexdigest()
def atomic(path,obj):
 p=pathlib.Path(path); data=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode();tmp=p.with_name(p.name+'.tmp')
 with tmp.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 os.replace(tmp,p);fd=os.open(p.parent,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
 try:os.fsync(fd)
 finally:os.close(fd)
 return sha(data)
def nodes(text):
 def n(x):
  if isinstance(x,(ast.Name,ast.Constant)):return 1
  if isinstance(x,ast.UnaryOp):return n(x.operand)
  if isinstance(x,ast.BinOp):return 1+n(x.left)+n(x.right)
  if isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='sin':return 1+sum(n(a) for a in x.args)
  raise ValueError(type(x).__name__)
 return n(ast.parse(text,mode='eval').body)
def child_cpu(pid):
 try: x=pathlib.Path(f'/proc/{pid}/stat').read_text();f=x[x.rfind(')')+2:].split();return (int(f[11])+int(f[12]))/os.sysconf('SC_CLK_TCK')
 except (OSError,ValueError,IndexError):return 0.0
class Exporter:
 def __init__(self,trace,path,run_id,arm,input_hash):self.trace=trace;self.path=path;self.run_id=run_id;self.arm=arm;self.input_hash=input_hash;self.offset=0;self.partial=b'';self.candidates={};self.best=None;self.ack=None;self.ack_hash=None
 def poll(self,start):
  if not self.trace.exists():return
  with self.trace.open('rb') as f:f.seek(self.offset);new=f.read();self.offset+=len(new)
  lines=(self.partial+new).split(b'\n');self.partial=lines.pop();changed=False
  for raw in lines:
   if not raw:continue
   row=json.loads(raw)
   if row.get('stage')!='committed' or row.get('fitness_state')!='valid':continue
   score=row.get('training_mse');expr=row.get('expression')
   if not isinstance(score,(int,float)) or not math.isfinite(score) or not isinstance(expr,str):continue
   row['nodes_for_selection']=nodes(expr);self.candidates[str(row['candidate_id'])]=row
   key=(float(score),row['nodes_for_selection'],expr)
   if self.best is None or key<self.best:self.best=key;changed=True
  if changed:
   win=min(self.candidates.values(),key=lambda r:(float(r['training_mse']),r['nodes_for_selection'],r['expression']))
   payload={'schema':'genetik-bounded-training-winner/1','status':'bounded_prefix_selected','run_id':self.run_id,'task':'synthetic-export-handoff','arm':self.arm,'seed':43112026,'training_sha256':self.input_hash,'candidate_id':win['candidate_id'],'generation':win.get('generation'),'expression':win['expression'],'training_mse':win['training_mse'],'nodes':win['nodes_for_selection'],'normal_selection_rule':'best committed scored candidate by training MSE, then node count, then expression text','selected_only_from_committed_scored_candidates':True,'trace_prefix_bytes':self.offset-len(self.partial),'trace_prefix_sha256':sha(self.trace.read_bytes()[:self.offset-len(self.partial)]),'durable_ack_elapsed_seconds':time.monotonic()-start}
   self.ack_hash=atomic(self.path,payload);self.ack=payload['durable_ack_elapsed_seconds']
def main():
 run_id,arm,data_s,out_s=sys.argv[1:];data=pathlib.Path(data_s);out=pathlib.Path(out_s);out.mkdir(parents=True,exist_ok=False);trace=out/'lineage.jsonl';export=out/'candidate.json';input_sha=sha(data.read_bytes());cpus=sorted(os.sched_getaffinity(0));started=time.monotonic();self_cpu=time.process_time();children0=resource.getrusage(resource.RUSAGE_CHILDREN)
 with tempfile.TemporaryDirectory(prefix='pinned-runner-') as td:
  runner=pathlib.Path(td)/'campaign_runner'
  with tarfile.open(RUNNER_TAR,'r') as ar:
   member=ar.extractfile('campaign_runner')
   if member is None:raise RuntimeError('runner missing')
   runner.write_bytes(member.read())
  runner.chmod(0o755)
  if sha(runner.read_bytes())!=RUNNER_SHA:raise RuntimeError('pinned runner hash mismatch')
  # The worker applies affinity to itself and descendants; the outer bounded gate
  # independently meters the entire process tree.
  os.sched_setaffinity(0,{cpus[0]})
  child=subprocess.Popen([str(runner),str(data),'43112026','1' if arm=='subtree-donor' else '0',str(trace)],cwd=out,stdout=(out/'runner.stdout').open('wb'),stderr=(out/'runner.stderr').open('wb'))
  exporter=Exporter(trace,export,run_id,arm,input_sha);status='worker_complete'
  while True:
   exporter.poll(started);rc=child.poll()
   if rc is not None:status='runner_complete' if rc==0 else f'runner_exit_{rc}';break
   if child_cpu(child.pid)>=CHILD_STOP_CPU:
    child.send_signal(signal.SIGTERM)
    try:child.wait(timeout=.4)
    except subprocess.TimeoutExpired:child.kill();child.wait()
    status='worker_cpu_handoff';break
   if time.monotonic()-started>=11.0-HANDOFF_WALL_RESERVE:
    child.terminate()
    try:child.wait(timeout=.4)
    except subprocess.TimeoutExpired:child.kill();child.wait()
    status='worker_wall_handoff';break
   time.sleep(.025)
  exporter.poll(started)
  if child.poll() is None:child.kill();child.wait()
  children1=resource.getrusage(resource.RUSAGE_CHILDREN);child_cpu_used=(children1.ru_utime+children1.ru_stime)-(children0.ru_utime+children0.ru_stime)
 receipt={'schema':'synthetic-gate-export-receipt/1','run_id':run_id,'arm':arm,'status':status,'runner_returncode':child.returncode,'worker_cpu_seconds':time.process_time()-self_cpu+child_cpu_used,'runner_cpu_seconds':child_cpu_used,'elapsed_seconds':time.monotonic()-started,'worker_cpu_cap_seconds':10.0,'worker_wall_cap_seconds':11.0,'inner_runner_stop_cpu_seconds':CHILD_STOP_CPU,'handoff_wall_reserve_seconds':HANDOFF_WALL_RESERVE,'training_sha256':input_sha,'candidate_available':export.is_file(),'candidate_sha256':sha(export.read_bytes()) if export.is_file() else None,'durable_ack_elapsed_seconds':exporter.ack,'candidate_durably_acknowledged_before_worker_cutoff':bool(exporter.ack is not None and exporter.ack<11.0),'candidate_training_mse':json.loads(export.read_text())['training_mse'] if export.is_file() else None,'candidate_id':json.loads(export.read_text())['candidate_id'] if export.is_file() else None,'scored_committed_candidates_seen':len(exporter.candidates),'trace_bytes':trace.stat().st_size if trace.exists() else 0,'trace_sha256':sha(trace.read_bytes()) if trace.exists() else None,'runner_stdout_sha256':sha((out/'runner.stdout').read_bytes())}
 atomic(out/'receipt.json',receipt)
 if not receipt['candidate_available'] or not receipt['candidate_durably_acknowledged_before_worker_cutoff'] or receipt['candidate_training_mse']<=1e-24:raise RuntimeError('export handoff qualification failed: '+json.dumps(receipt))
 print(json.dumps({'status':'exported','run_id':run_id,'candidate_sha256':receipt['candidate_sha256'],'receipt_sha256':sha((out/'receipt.json').read_bytes())},sort_keys=True))
if __name__=='__main__':main()
