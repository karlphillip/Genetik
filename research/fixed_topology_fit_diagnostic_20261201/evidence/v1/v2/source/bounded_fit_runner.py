#!/usr/bin/env python3
"""Bounded preflight, fitting, held-out scoring and evidence stages."""
import ast, csv, hashlib, json, math, os, subprocess, sys
from pathlib import Path


def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def sha_file(path): return sha_bytes(Path(path).read_bytes())
def load_json(path): return json.loads(Path(path).read_text())
def run_fit(config):
    if sha_file(config['training_csv']) != config['training_sha256']:
        raise RuntimeError('training input hash mismatch')
    if sha_bytes(config['expression'].encode()) != config['expression_sha256']:
        raise RuntimeError('expression SHA mismatch')
    proc=subprocess.run([config['adapter_binary'], config['mode'], config['training_csv'], config['expression']],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'})
    if proc.returncode != 0:
        sys.stderr.buffer.write(proc.stderr); raise RuntimeError(f"adapter exit={proc.returncode}")
    out=json.loads(proc.stdout)
    if out['mode'] != config['mode'] or out['fallback_enabled']:
        raise RuntimeError('mode/fallback mismatch')
    if config.get('expected_literal_count') is not None and len(out['literal_indices']) != config['expected_literal_count']:
        raise RuntimeError('literal count mismatch')
    if config.get('expected_starting_literals') is not None and out['starting_literals'] != config['expected_starting_literals']:
        raise RuntimeError('starting literals mismatch')
    return out

def rows_from_bytes(content):
    return [(float(r['x']),float(r['y'])) for r in csv.DictReader(content.decode().splitlines())]

def expr_eval(expression, x):
    tree=ast.parse(expression.replace('x0','x'),mode='eval').body
    def ev(n):
        if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)): return float(n.value)
        if isinstance(n,ast.Name) and n.id=='x': return x
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub): return -ev(n.operand)
        if isinstance(n,ast.BinOp):
            a,b=ev(n.left),ev(n.right)
            if isinstance(n.op,ast.Add): return a+b
            if isinstance(n.op,ast.Sub): return a-b
            if isinstance(n.op,ast.Mult): return a*b
            if isinstance(n.op,ast.Div): return a/b
        raise ValueError('unsupported equation syntax')
    return ev(tree)

def main():
    stage=sys.argv[1]
    if stage=='score':
        config=load_json(sys.argv[2]); data=sys.stdin.buffer.read()
        rows=rows_from_bytes(data)
        outcomes=[]
        for run_id in config['target_runs']:
            out=load_json(Path(config['package_dir'])/'runs'/run_id/'stdout.bin')
            errors=[expr_eval(out['equation'],x)-y for x,y in rows]
            rmse=math.sqrt(sum(e*e for e in errors)/len(errors))
            rms_train=config['training_target_rms']
            outcomes.append({'run_id':run_id,'equation':out['equation'],'heldout_rmse':rmse,
                'normalized_rmse':rmse/max(1.0,rms_train),'recovered':rmse/max(1.0,rms_train)<=1e-6,
                'assessment_rows':len(rows),'metric':'held-out RMSE / max(1, training-target RMS)'})
        print(json.dumps({'assessment_sha256':sha_bytes(data),'outcomes':outcomes},sort_keys=True,separators=(',',':')))
        return
    cfg=json.load(sys.stdin)
    if stage=='rehearsal':
        outputs=[run_fit(load_json(path)) for path in cfg['configs']]
        if len(outputs)!=2 or any(o['status']!='completed' for o in outputs): raise RuntimeError('adapter rehearsal incomplete')
        if any(o['final_training_mse']>1e-10 for o in outputs): raise RuntimeError('synthetic adapter rehearsal did not fit affine control')
        print(json.dumps({'status':'passed','runs':outputs},sort_keys=True,separators=(',',':'))); return
    if stage=='fit':
        out=run_fit(cfg); print(json.dumps(out,sort_keys=True,separators=(',',':'))); return
    package=Path(cfg['package_dir'])
    target_ids=['target-ordinary-lm','target-always-rank-aware-lm']
    outputs=[load_json(package/'runs'/rid/'stdout.bin') for rid in target_ids]
    if stage=='verify':
        if any(o.get('status')!='completed' or o.get('fallback_enabled') is not False for o in outputs): raise RuntimeError('target fit output missing or invalid')
        if [o.get('mode') for o in outputs]!=['ordinary_lm','always_rank_aware_lm']: raise RuntimeError('arm order mismatch')
        print(json.dumps({'status':'verified','target_run_ids':target_ids,'target_output_sha256':[sha_file(package/'runs'/r/'stdout.bin') for r in target_ids]},sort_keys=True,separators=(',',':'))); return
    if stage=='aggregate':
        score=load_json(package/'runs'/'scoring'/'stdout.bin')
        print(json.dumps({'status':'aggregated','outcomes':score['outcomes']},sort_keys=True,separators=(',',':'))); return
    if stage=='recovery':
        verify=load_json(package/'runs'/'verification'/'stdout.bin')
        aggregate=load_json(package/'runs'/'aggregation'/'stdout.bin')
        if verify['status']!='verified' or len(aggregate['outcomes'])!=2: raise RuntimeError('recovery verification failed')
        print(json.dumps({'status':'recovered','verification_sha256':sha_file(package/'runs'/'verification'/'stdout.bin'),'aggregation_sha256':sha_file(package/'runs'/'aggregation'/'stdout.bin')},sort_keys=True,separators=(',',':'))); return
    raise RuntimeError('unknown bounded stage')

if __name__=='__main__':
    try: main()
    except Exception as e:
        print(f'bounded_fit_runner_error={e}',file=sys.stderr); raise
