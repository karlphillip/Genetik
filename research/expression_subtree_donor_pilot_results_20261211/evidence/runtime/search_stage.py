#!/usr/bin/env python3
"""Training-only search dispatcher. Does not read held-out data or target laws."""
import hashlib,json,os,pathlib,subprocess,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[1]
STUDY=json.loads((ROOT/'study.json').read_text())
CAPTURES=ROOT/'captures'
def sha(p):
 h=hashlib.sha256()
 with pathlib.Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def atomic_json(path,value):
 path=pathlib.Path(path);tmp=path.with_name(path.name+'.tmp')
 data=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 with tmp.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 os.replace(tmp,path);fd=os.open(path.parent,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
 try:os.fsync(fd)
 finally:os.close(fd)
def run_capture(run_id):
 spec=STUDY['runs'].get(run_id)
 if not spec or spec['kind'] not in {'qualification','search'}:raise ValueError('not an allowlisted search')
 out=CAPTURES/run_id;out.mkdir(parents=True,exist_ok=False);lineage=out/'lineage.jsonl'
 args=[str(ROOT/'campaign_runner'),spec['training_path'],str(spec['seed']),'1' if spec['arm']=='subtree-donor' else '0',str(lineage)]
 start=time.monotonic();result=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,check=False)
 (out/'stdout.txt').write_text(result.stdout,encoding='utf-8');(out/'stderr.txt').write_text(result.stderr,encoding='utf-8')
 if result.returncode:sys.stderr.write(result.stderr);raise RuntimeError(f'runner exited {result.returncode}; no retry')
 record=json.loads(result.stdout)
 if record.get('status')!='completed' or record.get('seed')!=spec['seed']:raise RuntimeError('invalid runner completion record')
 record.update({'run_id':run_id,'task':spec['task'],'arm':spec['arm'],'training_sha256':spec['training_sha256'],'lineage_path':str(lineage),'lineage_sha256':sha(lineage),'child_stdout_sha256':hashlib.sha256(result.stdout.encode()).hexdigest(),'child_wall_seconds':time.monotonic()-start})
 atomic_json(out/'candidate.json',record)
 print(json.dumps({'status':'exported','run_id':run_id,'candidate_id':record['candidate_id'],'candidate_sha256':sha(out/'candidate.json'),'lineage_sha256':record['lineage_sha256']},sort_keys=True))
