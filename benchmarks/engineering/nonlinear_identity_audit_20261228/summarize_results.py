"""Summarize already-frozen per-ID assessment; makes no scoring calls."""
import importlib.util, json, math, statistics, sys
from pathlib import Path
from canonical import form

HERE=Path(__file__).resolve().parent
PER=Path(sys.argv[1]); DEC=Path(sys.argv[2]); OUT=Path(sys.argv[3]); WITNESS=Path(sys.argv[4])
spec=importlib.util.spec_from_file_location('identity_witness',WITNESS)
witness=importlib.util.module_from_spec(spec);spec.loader.exec_module(witness)
def exact_p(w,l):
    n=w+l
    if not n:return 1.
    return min(1.,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n)
def holm(pairs):
    ordered=sorted(pairs.items(),key=lambda x:x[1]); adj={}; running=0.;m=len(ordered)
    for rank,(name,p) in enumerate(ordered):running=max(running,min(1.,(m-rank)*p));adj[name]=running
    return adj
rows=[json.loads(x) for x in PER.read_text().splitlines()]
dec=[json.loads(x) for x in DEC.read_text().splitlines()]
if len(rows)!=240 or len(dec)!=240:raise ValueError('incomplete schedule')
summary={'datasets':240,'completed_fit_records':238,'pipeline_failure_ids':[0,1],
 'primary_denominator':96,'by_arm':{},'by_family':{},'by_regime':{},'primary_comparisons':{},
 'baseline_retention':{},'negative_controls':[]}
for arm in 'AZRD':
    allx=[r['arms'][arm] for r in rows]; present=[x for x in allx if x['candidate_present']]
    metric=[x['assessment'] for x in present if x.get('assessment') and 'train_mse' in x['assessment']]
    summary['by_arm'][arm]={
      'candidates':len(present),'missing':240-len(present),
      'identity':{k:sum(x['identity']['status']==k for x in present) for k in ('proved_restricted_canonical_identity','disproved','unresolved')},
      'three_split_hits':{str(t):sum(all(x[k] is not None and x[k]<=t for k in ('train_mse','interpolation_mse','outside_mse')) for x in metric) for t in (1e-24,1e-12)},
      'bitwise_training_equal':sum(x['bitwise_equal_rows'][0]==128 for x in metric),
      'invalid_selected':sum(bool(x.get('assessment') and (x['assessment'].get('assessment_error') or any(x['assessment'].get('invalid_counts',[])))) for x in present),
      'median_mse':{k:(statistics.median(x[k] for x in metric if x[k] is not None) if any(x[k] is not None for x in metric) else None) for k in ('train_mse','interpolation_mse','outside_mse')},
      'median_nodes':statistics.median(x['nodes'] for x in metric) if metric else None,
      'median_depth':statistics.median(x['depth'] for x in metric) if metric else None,
      'proposals_generated':sum(r.get('training_policy',{}).get('attempted',0) for r in present),
      'proposals_admitted':(0 if arm=='A' else sum(r.get('training_policy',{}).get('admitted',0) for r in present)),
      'base_candidate_training_admitted':sum(r.get('training_policy',{}).get('selected_score',{}).get('status')=='admitted' for r in present) if arm=='A' else None,
      'selected_changes':sum(r.get('training_policy',{}).get('changed',False) for r in present)}
for family in sorted({r['family'] for r in rows}):
    part=[r for r in rows if r['family']==family];summary['by_family'][family]={}
    for arm in 'AZRD':
        z=[r['arms'][arm] for r in part];m=[x['assessment'] for x in z if x.get('assessment') and 'train_mse' in x['assessment']]
        summary['by_family'][family][arm]={'n':len(z),'candidates':sum(x['candidate_present'] for x in z),
          'proved':sum(x['identity']['status']=='proved_restricted_canonical_identity' for x in z),
          'disproved':sum(x['identity']['status']=='disproved' for x in z),'unresolved':sum(x['identity']['status']=='unresolved' for x in z),
          'hits_1e-24':sum(all(x[k] is not None and x[k]<=1e-24 for k in ('train_mse','interpolation_mse','outside_mse')) for x in m),
          'hits_1e-12':sum(all(x[k] is not None and x[k]<=1e-12 for k in ('train_mse','interpolation_mse','outside_mse')) for x in m)}
for regime in sorted({r['regime'] for r in rows}):
    part=[r for r in rows if r['regime']==regime];summary['by_regime'][regime]={}
    for arm in 'AZRD':
        z=[r['arms'][arm] for r in part];m=[x['assessment'] for x in z if x.get('assessment') and 'train_mse' in x['assessment']]
        summary['by_regime'][regime][arm]={'n':len(z),'candidates':sum(x['candidate_present'] for x in z),
          'proved':sum(x['identity']['status']=='proved_restricted_canonical_identity' for x in z),
          'disproved':sum(x['identity']['status']=='disproved' for x in z),'unresolved':sum(x['identity']['status']=='unresolved' for x in z),
          'hits_1e-24':sum(all(x[k] is not None and x[k]<=1e-24 for k in ('train_mse','interpolation_mse','outside_mse')) for x in m),
          'hits_1e-12':sum(all(x[k] is not None and x[k]<=1e-12 for k in ('train_mse','interpolation_mse','outside_mse')) for x in m)}
primary=[r for r in rows if r['regime'] in ('dyadic','simple_fraction')]
for comp in ('A','Z'):
    w=l=t=0
    for r in primary:
        a=r['arms']['R']['identity']['status']=='proved_restricted_canonical_identity';b=r['arms'][comp]['identity']['status']=='proved_restricted_canonical_identity'
        if a and not b:w+=1
        elif b and not a:l+=1
        else:t+=1
    summary['primary_comparisons']['R_vs_'+comp]={'n':96,'wins':w,'losses':l,'ties':t,'net':w-l,'p_two_sided_exact':exact_p(w,l)}
for k,v in holm({k:v['p_two_sided_exact'] for k,v in summary['primary_comparisons'].items()}).items():summary['primary_comparisons'][k]['p_holm']=v
summary['baseline_retention']={}
for arm in 'ZRD':
    lostid=[];lost={'1e-24':[],'1e-12':[]};outside=[]
    for r in rows:
        a,b=r['arms']['A'],r['arms'][arm]
        if a['identity']['status']=='proved_restricted_canonical_identity' and b['identity']['status']!='proved_restricted_canonical_identity':lostid.append(r['id'])
        aa=a.get('assessment');bb=b.get('assessment')
        if aa and bb and 'train_mse' in aa and 'train_mse' in bb:
            for name,tol in [('1e-24',1e-24),('1e-12',1e-12)]:
                if all(aa[k] is not None and aa[k]<=tol for k in ('train_mse','interpolation_mse','outside_mse')) and not all(bb[k] is not None and bb[k]<=tol for k in ('train_mse','interpolation_mse','outside_mse')):lost[name].append(r['id'])
            if r['regime'] in ('continuous','near_grid') and b.get('training_policy',{}).get('changed') and aa['outside_mse'] is not None and bb['outside_mse'] is not None and bb['outside_mse']>aa['outside_mse']:outside.append(r['id'])
    summary['baseline_retention'][arm]={'lost_A_proved_identity_ids':lostid,'lost_A_strict_hits':lost,'continuous_or_near_grid_outside_mse_increase_ids':outside}
solver=sum(x.get('solver_cpu') or 0 for x in dec);shared=sum(x.get('shared_original_score',{}).get('cpu',0) for x in dec)
proposal={a:sum(c.get('cpu',0) for d in dec for c in d.get('arms',{}).get(a,{}).get('candidates',[])) for a in 'ZRD'}
base=solver+shared
summary['cpu_seconds_recorded']={'fit':solver,'shared_base_train_evaluation':shared,'proposal_evaluations':proposal,
 'standalone_known':{a:base+proposal.get(a,0) for a in 'AZRD'},'unknown_fit_cost_ids':[0,1],
 'policy_overhead_vs_A_known':{a:proposal.get(a,0)/base for a in 'ZRD'}}
controls=[('one_step_coefficient','0.5*sin(x0)','0.5000000000000001*sin(x0)',[[-1.44,1.44]]*3),
 ('missing_term','0.5*sin(x0)+0.25*cos(x1)','0.5*sin(x0)',[[-1.44,1.44]]*3),
 ('wrong_product_argument','0.5*sin(x0*x1)','0.5*sin(x0+x1)',[[-1.44,1.44]]*3),
 ('partial_function_shift','log(x0+1.1)','log(x0+1.1000000000000003)',[[.02,2.5]]*2)]
for n,t,c,b in controls:summary['negative_controls'].append({'name':n,'canonical_equal':form(t)==form(c),'witness':witness.check({'id':n,'target':t,'expression':c,'box':b})})
OUT.write_text(json.dumps(summary,sort_keys=True,indent=2,allow_nan=False)+'\n')
print(OUT)
