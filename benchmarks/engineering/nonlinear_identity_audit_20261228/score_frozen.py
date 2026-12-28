"""Post-decision assessment. This program is invoked only after training ledger commit."""
import collections, importlib.util, json, math, statistics, subprocess, sys, time
from pathlib import Path
from canonical import form

HERE=Path(__file__).resolve().parent
BIN=Path(sys.argv[1]).resolve(); DECISIONS=Path(sys.argv[2]); OUT=Path(sys.argv[3])
WITNESS=Path(sys.argv[4])
if OUT.exists(): raise FileExistsError(OUT)
spec=importlib.util.spec_from_file_location('identity_witness',WITNESS)
witness=importlib.util.module_from_spec(spec);spec.loader.exec_module(witness)

def meta(i):
    p=subprocess.run([BIN,'meta',str(i),'-'],capture_output=True,text=True,check=True)
    f=p.stdout.rstrip('\n').split('\t',7)
    return {'id':int(f[0]),'family':f[1],'regime':f[2],'replicate':int(f[3]),
            'coefficient_seed':int(f[4]),'sampling_seed':int(f[5]),'control_seed':int(f[6]),'target':f[7]}
def assess(i,expr):
    p=subprocess.run([BIN,'assess',str(i),expr],capture_output=True,text=True,timeout=10)
    if p.returncode: return {'assessment_error':p.stderr,'boundary_valid':False}
    f=p.stdout.strip().split('\t')
    if len(f)!=12: return {'assessment_error':'malformed scorer row','raw':p.stdout}
    val=lambda s: (lambda x: x if math.isfinite(x) else None)(float(s))
    return {'boundary_valid':f[0]=='1','nodes':int(f[1]),'depth':int(f[2]),
        'train_mse':val(f[3]),'interpolation_mse':val(f[4]),'outside_mse':val(f[5]),
        'invalid_counts':list(map(int,f[6:9])),'bitwise_equal_rows':list(map(int,f[9:12]))}
def key_disposition(target,candidate,ident,family):
    try:
        if form(candidate)==form(target): return {'status':'proved_restricted_canonical_identity','rational_key_equal':True}
    except (ValueError,TypeError,SyntaxError,RecursionError) as e:
        canonical_error=str(e)
    else: canonical_error=None
    box=[[.02,2.5]]*2 if family=='log_radical' else [[-1.44,1.44]]*3
    proof=witness.check({'id':ident,'target':target,'expression':candidate,'box':box})
    result={'status':proof['status'],'rational_key_equal':False,'witness':proof}
    if canonical_error: result['canonicalizer_error']=canonical_error
    return result
def exact_binomial_two_sided(wins,losses):
    n=wins+losses
    if n==0:return 1.0
    tail=sum(math.comb(n,k) for k in range(min(wins,losses)+1))/(2**n)
    return min(1.0,2.0*tail)
def holm(pvals):
    order=sorted(pvals.items(),key=lambda x:x[1]);out={};running=0.0;m=len(order)
    for rank,(name,p) in enumerate(order):
        running=max(running,min(1.0,(m-rank)*p));out[name]=running
    return out
def main():
    decisions=[json.loads(x) for x in DECISIONS.read_text().splitlines()]
    if len(decisions)!=240 or [r['id'] for r in decisions]!=list(range(240)): raise ValueError('decision schedule not exact')
    rows=[];start=time.process_time();wall=time.monotonic()
    for d in decisions:
        m=meta(d['id']); row={'id':d['id'],'family':m['family'],'regime':m['regime'],'replicate':m['replicate'],
            'seeds':{'coefficient':m['coefficient_seed'],'sampling':m['sampling_seed'],'negative_control':m['control_seed']},
            'target':m['target'],'fit_status':d['status'],'fit_work':d.get('work'), 'solver_cpu':d.get('solver_cpu'), 'arms':{}}
        for arm in 'AZRD':
            expr=d.get('arms',{}).get(arm,{}).get('selected')
            if not expr:
                row['arms'][arm]={'candidate_present':False,'identity':{'status':'no_candidate'},'assessment':None}
            else:
                a=assess(d['id'],expr)
                ident=key_disposition(m['target'],expr,f'{d["id"]}/{arm}',m['family'])
                row['arms'][arm]={'candidate_present':True,'expression':expr,'identity':ident,'assessment':a,
                    'training_policy':d.get('arms',{}).get(arm)}
        rows.append(row)
    elapsed=time.monotonic()-wall;cpu=time.process_time()-start
    OUT.mkdir(parents=True)
    (OUT/'per_id.jsonl').write_text(''.join(json.dumps(r,sort_keys=True,allow_nan=False)+'\n' for r in rows))
    summary={'datasets':len(rows),'scoring_process_cpu_seconds':cpu,'scoring_elapsed_seconds':elapsed,'by_arm':{},'by_family':{},'primary_comparisons':{},'negative_controls':[]}
    for arm in 'AZRD':
        cases=[r['arms'][arm] for r in rows];present=[x for x in cases if x['candidate_present']]
        exact=sum(x['identity']['status']=='proved_restricted_canonical_identity' for x in present)
        proved=sum(x['identity']['status']=='proved_restricted_canonical_identity' for x in present)
        disproved=sum(x['identity']['status']=='disproved' for x in present)
        unresolved=sum(x['identity']['status']=='unresolved' for x in present)
        metrics=[x['assessment'] for x in present if x['assessment'] and 'train_mse' in x['assessment']]
        hits={str(t):sum(all(a[k] is not None and a[k]<=t for k in ('train_mse','interpolation_mse','outside_mse')) for a in metrics) for t in (1e-24,1e-12)}
        summary['by_arm'][arm]={'candidate_count':len(present),'missing':len(rows)-len(present),'identity':{'proved':proved,'disproved':disproved,'unresolved':unresolved},
            'three_split_hits':hits,'bitwise_training_equal':sum(a['bitwise_equal_rows'][0]==128 for a in metrics),
            'invalid_selected':sum(bool(x.get('assessment') and (x['assessment'].get('assessment_error') or any(x['assessment'].get('invalid_counts',[])))) for x in present),
            'median_mse':{k:statistics.median([a[k] for a in metrics if a[k] is not None]) if any(a[k] is not None for a in metrics) else None for k in ('train_mse','interpolation_mse','outside_mse')},
            'median_nodes':statistics.median([a['nodes'] for a in metrics]) if metrics else None,
            'median_depth':statistics.median([a['depth'] for a in metrics]) if metrics else None,
            'training_policy':{'proposals':sum(r.get('training_policy',{}).get('attempted',0) for r in present),
                'admitted':sum(r.get('training_policy',{}).get('admitted',0) for r in present),
                'selected_changes':sum(r.get('training_policy',{}).get('changed',False) for r in present)}}
    for family in sorted({r['family'] for r in rows}):
        frows=[r for r in rows if r['family']==family];summary['by_family'][family]={}
        for arm in 'AZRD':
            selected=[r['arms'][arm] for r in frows];valid=[x['assessment'] for x in selected if x['assessment'] and 'train_mse' in x['assessment']]
            summary['by_family'][family][arm]={'n':len(frows),'candidates':sum(x['candidate_present'] for x in selected),
                'proved':sum(x['identity']['status']=='proved_restricted_canonical_identity' for x in selected),
                'disproved':sum(x['identity']['status']=='disproved' for x in selected),
                'unresolved':sum(x['identity']['status']=='unresolved' for x in selected),
                'hits_1e-24':sum(all(a[k] is not None and a[k]<=1e-24 for k in ('train_mse','interpolation_mse','outside_mse')) for a in valid),
                'hits_1e-12':sum(all(a[k] is not None and a[k]<=1e-12 for k in ('train_mse','interpolation_mse','outside_mse')) for a in valid)}
    for regime in sorted({r['regime'] for r in rows}):
        reg=[r for r in rows if r['regime']==regime];summary.setdefault('by_regime',{})[regime]={}
        for arm in 'AZRD':
            selected=[r['arms'][arm] for r in reg];valid=[x['assessment'] for x in selected if x['assessment'] and 'train_mse' in x['assessment']]
            summary['by_regime'][regime][arm]={'n':len(reg),'candidates':sum(x['candidate_present'] for x in selected),
              'proved':sum(x['identity']['status']=='proved_restricted_canonical_identity' for x in selected),
              'disproved':sum(x['identity']['status']=='disproved' for x in selected),
              'unresolved':sum(x['identity']['status']=='unresolved' for x in selected),
              'hits_1e-24':sum(all(a[k] is not None and a[k]<=1e-24 for k in ('train_mse','interpolation_mse','outside_mse')) for a in valid),
              'hits_1e-12':sum(all(a[k] is not None and a[k]<=1e-12 for k in ('train_mse','interpolation_mse','outside_mse')) for a in valid)}
    for comparator in ('A','Z'):
        wins=losses=ties=0
        primary=[r for r in rows if r['regime'] in ('dyadic','simple_fraction')]
        for r in primary:
            a=r['arms']['R']['identity']['status']=='proved_restricted_canonical_identity'
            b=r['arms'][comparator]['identity']['status']=='proved_restricted_canonical_identity'
            if a and not b:wins+=1
            elif b and not a:losses+=1
            else:ties+=1
        summary['primary_comparisons']['R_vs_'+comparator]={'n':len(primary),'wins':wins,'losses':losses,'ties':ties,'net':wins-losses,'two_sided_exact_mcnemar':exact_binomial_two_sided(wins,losses)}
    adjusted=holm({k:v['two_sided_exact_mcnemar'] for k,v in summary['primary_comparisons'].items()})
    for k,v in adjusted.items():summary['primary_comparisons'][k]['holm_adjusted_p']=v
    # Actual experimental cost counts the shared base fit and baseline training score once.
    known_solver=sum(d.get('solver_cpu') or 0 for d in decisions)
    shared_score=sum(d.get('shared_original_score',{}).get('cpu',0) for d in decisions)
    proposal_cpu={arm:sum(c.get('cpu',0) for d in decisions for c in d.get('arms',{}).get(arm,{}).get('candidates',[])) for arm in 'ZRD'}
    standalone={arm:known_solver+shared_score+(proposal_cpu.get(arm,0)) for arm in 'AZRD'}
    summary['cpu_accounting']={'known_solver_cpu':known_solver,'unknown_solver_cpu_calls':sum(d.get('solver_cpu') is None for d in decisions),
        'shared_original_training_evaluation_cpu':shared_score,'proposal_evaluation_cpu':proposal_cpu,
        'standalone_base_plus_policy_cpu_known':standalone,'excluded_postfreeze_assessment_cpu':cpu}
    summary['baseline_retention']={}
    for arm in 'ZRD':
        lost_identity=[]; lost_strict={'1e-24':[],'1e-12':[]}; outside_regressions=[]
        for r in rows:
            a,b=r['arms']['A'],r['arms'][arm]
            if a['identity']['status']=='proved_restricted_canonical_identity' and b['identity']['status']!='proved_restricted_canonical_identity':lost_identity.append(r['id'])
            aa=a.get('assessment');bb=b.get('assessment')
            if aa and bb and 'train_mse' in aa and 'train_mse' in bb:
                for label,t in [('1e-24',1e-24),('1e-12',1e-12)]:
                    if all(aa[k] is not None and aa[k]<=t for k in ('train_mse','interpolation_mse','outside_mse')) and not all(bb[k] is not None and bb[k]<=t for k in ('train_mse','interpolation_mse','outside_mse')):lost_strict[label].append(r['id'])
                if r['regime'] in ('continuous','near_grid') and b.get('training_policy',{}).get('changed') and aa['outside_mse'] is not None and bb['outside_mse'] is not None and bb['outside_mse']>aa['outside_mse']:outside_regressions.append({'id':r['id'],'from':aa['outside_mse'],'to':bb['outside_mse']})
        summary['baseline_retention'][arm]={'lost_proved_A_identity_ids':lost_identity,'lost_A_strict_hits':lost_strict,'changed_continuous_or_near_grid_outside_mse_regressions':outside_regressions}
    summary['all_pairwise_exact_identity']={}
    for left,right in [('D','R'),('R','D'),('Z','A'),('R','A')]:
        wins=losses=ties=0
        for r in rows:
            x=r['arms'][left]['identity']['status']=='proved_restricted_canonical_identity';y=r['arms'][right]['identity']['status']=='proved_restricted_canonical_identity'
            if x and not y:wins+=1
            elif y and not x:losses+=1
            else:ties+=1
        summary['all_pairwise_exact_identity'][f'{left}_vs_{right}']={'n':len(rows),'wins':wins,'losses':losses,'ties':ties,'net':wins-losses}
    controls=[
      ('one_step_coefficient','0.5*sin(x0)','0.5000000000000001*sin(x0)',[[-1.44,1.44]]*3),
      ('missing_term','0.5*sin(x0)+0.25*cos(x1)','0.5*sin(x0)',[[-1.44,1.44]]*3),
      ('wrong_product_argument','0.5*sin(x0*x1)','0.5*sin(x0+x1)',[[-1.44,1.44]]*3),
      ('partial_function_shift','log(x0+1.1)','log(x0+1.1000000000000003)',[[.02,2.5]]*2)]
    for name,target,candidate,box in controls:
        summary['negative_controls'].append({'name':name,'canonical_equal':form(target)==form(candidate),
          'witness':witness.check({'id':name,'target':target,'expression':candidate,'box':box})})
    (OUT/'summary.json').write_text(json.dumps(summary,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(json.dumps(summary,sort_keys=True,indent=2,allow_nan=False))
if __name__=='__main__':main()
