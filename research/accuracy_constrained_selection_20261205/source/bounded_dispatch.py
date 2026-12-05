#!/usr/bin/env python3
"""Bounded adapter stages and snapshot-backed offline selection."""
import csv, json, math, os, subprocess, sys
from pathlib import Path
from assess_select import score, rows, parse_equation, divisor_domain

def load_json(path): return json.loads(Path(path).read_text())
def atomic_json(path, value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n')
    os.replace(tmp,p)

def candidate_set(raw, snapshot=False):
    vals=[]
    if snapshot:
        vals=list(raw.get('committed_candidates',[]))
        best=raw.get('best_so_far')
    else:
        vals=list(raw.get('selector_candidates',[]))
        best=raw.get('lowest_training_loss')
    if best and all(x.get('equation')!=best.get('equation') for x in vals): vals.append(best)
    unique={c['equation']:c for c in vals if c and c.get('equation') and math.isfinite(float(c.get('training_mse',float('nan'))))}
    return list(unique.values())

def training_metrics(c, training_path):
    train=rows(training_path); rms=math.sqrt(sum(y*y for _,y in train)/len(train))
    out={**c,'training_normalized_rmse':math.sqrt(max(0,float(c['training_mse'])))/max(1.0,rms)}
    _,_,divs=parse_equation(c['equation']);out['domain']=divisor_domain(divs)
    return out

def choose(candidates, training_path):
    cs=[training_metrics(c,training_path) for c in candidates]
    low=min(cs,key=lambda c:(c['training_mse'],c['nodes'],c['equation'])) if cs else None
    result={'lowest_training_loss':low,'simplest_train_0_01':None,'simplest_train_1e_6':None}
    for key,threshold in [('simplest_train_0_01',0.01),('simplest_train_1e_6',1e-6)]:
        eligible=[c for c in cs if c['domain']['status']=='valid_proven' and c['training_normalized_rmse']<=threshold]
        result[key]=min(eligible,key=lambda c:(c['nodes'],c['training_mse'],c['equation'])) if eligible else None
    return result

def main():
    stage=sys.argv[1];cfg=json.load(sys.stdin)
    if stage=='search':
        args=[cfg['binary'],str(cfg['seed']),cfg['training_csv'],str(cfg['stop_seconds']),cfg['run_id'],cfg['snapshot_path']]
        child=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        if child.stdout: sys.stdout.buffer.write(child.stdout);sys.stdout.buffer.flush()
        if child.stderr: sys.stderr.buffer.write(child.stderr);sys.stderr.buffer.flush()
        raise SystemExit(child.returncode)
    if stage=='freeze_qualification':
        package=Path(cfg['package']);frozen=[]
        for rid in ('qual-full-100s','qual-forced-timeout'):
            run=package/'runs'/rid;stdout=(run/'stdout.bin').read_bytes() if (run/'stdout.bin').exists() else b''
            receipt=load_json(run/'receipt.json') if (run/'receipt.json').exists() else {}
            is_snapshot=not stdout
            if stdout:
                raw=json.loads(stdout);candidates=candidate_set(raw)
                state='returned_search'
                generation=raw.get('published_generations')
                elapsed=raw.get('elapsed_seconds')
            else:
                snap=load_json(cfg['snapshots'][rid]);candidates=candidate_set(snap,True)
                state=snap['capture_state'];generation=snap['generation'];elapsed=snap['elapsed_seconds']
            selected=choose(candidates,cfg['training_csv'])
            frozen.append({'run_id':rid,'process_status':receipt.get('status','unknown'),'stdout_bytes':len(stdout),
                'source': 'atomic_snapshot' if is_snapshot else 'returned_search','capture_state':state,
                'generation':generation,'capture_elapsed_seconds':elapsed,'candidate_count':len(candidates),**selected})
        atomic_json(cfg['frozen_path'],{'status':'frozen','runs':frozen});print(Path(cfg['frozen_path']).read_text(),end='');return
    if stage=='score_qualification':
        frozen=load_json(cfg['frozen_path']);out=[]
        for run in frozen['runs']:
            for selector in ('lowest_training_loss','simplest_train_0_01','simplest_train_1e_6'):
                c=run.get(selector)
                row={'run_id':run['run_id'],'selector':selector,'model_available':c is not None}
                if c: row.update({'equation':c['equation'],'nodes':c['nodes'],**score(c['equation'],cfg['training_csv'],cfg['heldout_csv'])})
                out.append(row)
        atomic_json(cfg['scores_path'],{'status':'scored','rows':out});print(Path(cfg['scores_path']).read_text(),end='');return
    if stage=='aggregate_qualification':
        frozen=load_json(cfg['frozen_path']);scores=load_json(cfg['scores_path'])
        lookup={(r['run_id'],r['selector']):r for r in scores['rows']}
        out=[]
        for run in frozen['runs']:
            base={'run_id':run['run_id'],'source':run['source'],'capture_state':run['capture_state'],
                  'generation':run['generation'],'capture_elapsed_seconds':run['capture_elapsed_seconds'],
                  'process_status':run['process_status'],'stdout_bytes':run['stdout_bytes']}
            base['selector_results']={s:lookup[(run['run_id'],s)] for s in ('lowest_training_loss','simplest_train_0_01','simplest_train_1e_6')}
            out.append(base)
        atomic_json(cfg['aggregate_path'],{'status':'passed','qualification':out});print(Path(cfg['aggregate_path']).read_text(),end='');return
    if stage=='freeze_targets':
        package=Path(cfg['package']);frozen=[]
        for item in cfg['runs']:
            run=package/'runs'/item['run_id'];stdout=(run/'stdout.bin').read_bytes() if (run/'stdout.bin').exists() else b''
            receipt=load_json(run/'receipt.json') if (run/'receipt.json').exists() else {}
            if stdout:
                raw=json.loads(stdout);candidates=candidate_set(raw);source='returned_search'
                state=raw.get('capture_state','returned_search');generation=raw.get('best_generation',raw.get('published_generations'));elapsed=raw.get('elapsed_seconds')
            else:
                snap_path=Path(cfg['snapshots'][item['run_id']]);raw=load_json(snap_path);candidates=candidate_set(raw,True)
                source='atomic_snapshot';state=raw.get('capture_state');generation=raw.get('generation');elapsed=raw.get('elapsed_seconds')
            selected=select({'selector_candidates':candidates,'seed':item['seed']},cfg['training_paths'][item['task']],item['task'])
            frozen.append({'run_id':item['run_id'],'task':item['task'],'seed':item['seed'],'process_status':receipt.get('status','unknown'),
                'source':source,'capture_state':state,'generation':generation,'capture_elapsed_seconds':elapsed,'stdout_bytes':len(stdout),
                'search_output_sha256':__import__('hashlib').sha256(stdout).hexdigest() if stdout else None,**selected})
        atomic_json(cfg['frozen_path'],{'status':'frozen','runs':frozen});print(Path(cfg['frozen_path']).read_text(),end='');return
    if stage=='score_targets':
        frozen=load_json(cfg['frozen_path']);out=[]
        selectors=('ordinary_lowest_training_loss','simplest_train_0_01','simplest_train_1e_6')
        for run in frozen['runs']:
            for selector in selectors:
                model=run.get(selector);row={'run_id':run['run_id'],'task':run['task'],'seed':run['seed'],'selector':selector,'model_available':model is not None}
                if model:
                    result=score(model['equation'],cfg['training_paths'][run['task']],cfg['heldout_paths'][run['task']])
                    result.update(structural=__import__('assess_select').structural_assessment(model['equation'],run['task'],cfg['references'][run['task']]))
                    row.update({'equation':model['equation'],'nodes':model['nodes'],'training_mse':model['training_mse'],
                                'training_normalized_rmse':model['training_normalized_rmse'],**result})
                out.append(row)
        atomic_json(cfg['scores_path'],{'status':'scored','rows':out});print(Path(cfg['scores_path']).read_text(),end='');return
    if stage=='aggregate_targets':
        scored=load_json(cfg['scores_path']);rows_out=scored['rows'];pairs=[];selectors=('ordinary_lowest_training_loss','simplest_train_0_01','simplest_train_1e_6')
        for task,seeds in cfg['seeds'].items():
            for seed in seeds:
                by={r['selector']:r for r in rows_out if r['task']==task and r['seed']==seed}
                base=by.get(selectors[0]);strict=by.get(selectors[2]);
                if not base or not strict or not base['model_available'] or not strict['model_available']:
                    outcome='incomplete_missing_model';size_reduction=None;retained=None
                else:
                    size_reduction=strict['nodes']<base['nodes'];retained=bool(strict['recovered'])
                    outcome='strict_smaller_and_recovered' if size_reduction and retained else ('strict_recovered_not_smaller' if retained else 'strict_not_recovered')
                pairs.append({'task':task,'seed':seed,'outcome':outcome,'strict_fewer_nodes':size_reduction,'strict_recovered':retained,
                              'lowest_nodes':base.get('nodes') if base else None,'strict_nodes':strict.get('nodes') if strict else None,
                              'lowest_error':base.get('normalized_rmse') if base else None,'strict_error':strict.get('normalized_rmse') if strict else None})
        summary={}
        for task in cfg['seeds']:
            subset=[p for p in pairs if p['task']==task]
            summary[task]={'planned_pairs':len(cfg['seeds'][task]),'incomplete_pairs':sum(p['outcome']=='incomplete_missing_model' for p in subset),
                'strict_smaller_and_recovered':sum(p['outcome']=='strict_smaller_and_recovered' for p in subset),
                'lowest_loss_recoveries':sum(bool(r.get('recovered')) for r in rows_out if r['task']==task and r['selector']==selectors[0] and r['model_available']),
                'strict_recoveries':sum(bool(r.get('recovered')) for r in rows_out if r['task']==task and r['selector']==selectors[2] and r['model_available'])}
        atomic_json(cfg['aggregate_path'],{'status':'aggregated','pairs':pairs,'summary':summary,'rows':rows_out});print(Path(cfg['aggregate_path']).read_text(),end='');return
    if stage=='verify_targets':
        a=load_json(cfg['aggregate_path']);expected={(t,s) for t,ss in cfg['seeds'].items() for s in ss};seen={(r['task'],r['seed']) for r in a['rows'] if r['selector']=='ordinary_lowest_training_loss'}
        if a.get('status')!='aggregated' or seen!=expected or len(a['rows'])!=len(expected)*3:raise RuntimeError('target rows do not match frozen 3x8 matrix')
        for r in a['rows']:
            if r['model_available']:
                actual=score(r['equation'],cfg['training_paths'][r['task']],cfg['heldout_paths'][r['task']])
                if abs(actual['normalized_rmse']-r['normalized_rmse'])>1e-14:raise RuntimeError('frozen score changed')
        print(json.dumps({'status':'verified','planned_runs':len(expected),'selector_rows':len(a['rows']),'pairs':len(a['pairs'])},sort_keys=True));return
    raise ValueError('unknown bounded stage '+stage)

if __name__=='__main__': main()
