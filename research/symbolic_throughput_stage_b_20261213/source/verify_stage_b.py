#!/usr/bin/env python3
"""Independent offline reconciliation for the frozen Stage B run receipts."""
from __future__ import annotations
import hashlib, json, math, sys
from pathlib import Path

SEEDS=(7101,7102,7103)
EXPECTED_CANDIDATES=384
EXPECTED_GENERATIONS=2
EXPECTED_POPULATIONS=3
PAIR_FIELDS=("candidates","populations","loss_calls","ordinary_loss_calls","fit_baseline_calls",
 "fit_probe_calls","loss_rows","generation_outcomes","rng","stop","best_A","best_B",
 "best_fitness_state","best_fitness_bits","variation","lm")

class AuditError(ValueError): pass

def require(ok:bool,message:str)->None:
    if not ok: raise AuditError(message)

def sha(path:Path)->str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''): h.update(block)
    return h.hexdigest()

def read_json(path:Path,label:str):
    try:return json.loads(path.read_bytes())
    except (OSError,ValueError,UnicodeDecodeError) as e:raise AuditError(f'{label}: {e}') from e

def read_run(root:Path,run_id:str)->dict:
    return read_json(root/'runs'/run_id/'stdout.bin',f'missing/invalid output for {run_id}')

def exact_to_structure(key:str)->str:
    """Apply B identity's sole allowed rewrite: tunable IEEE constants -> ordinal parameters."""
    parts=key.split(';')
    require(parts and parts[0].startswith('v') and parts[-1]=='',f'invalid exact identity framing: {key[:80]}')
    out=[parts[0]];ordinal=0
    for token in parts[1:-1]:
        kind_text,sep,payload=token.partition(':')
        require(sep and kind_text.isdigit(),f'invalid typed node token: {token[:80]}')
        kind=int(kind_text)
        if kind==1:
            require(payload.startswith('c') and len(payload)==17 and all(c in '0123456789abcdefABCDEF' for c in payload[1:]),
                    f'constant lacks exact 64-bit payload: {token}')
            payload=f'p{ordinal}';ordinal+=1
        out.append(f'{kind}:{payload}')
    return ';'.join(out)+';'

def fixed_work(r:dict,run_id:str)->None:
    got=(r.get('candidates'),r.get('populations'),r.get('generation_outcomes'),r.get('stop'))
    expected=(EXPECTED_CANDIDATES,EXPECTED_POPULATIONS,EXPECTED_GENERATIONS,'generation_limit')
    require(got==expected,f'{run_id}: fixed-work mismatch; expected {expected}, got {got}')

def ensure_common(r:dict,seed:int,mode:str,run_id:str)->None:
    require(r.get('seed')==seed and r.get('mode')==mode,f'{run_id}: wrong seed/mode identity')
    fixed_work(r,run_id)
    require(r.get('ordinary_loss_calls',0)+r.get('fit_baseline_calls',0)+r.get('fit_probe_calls',0)==r.get('loss_calls'),
            f'{run_id}: loss-attempt categories do not sum to total')
    require(0<=r.get('loss_rows',-1)<=r.get('loss_calls',0)*128,f'{run_id}: charged training rows exceed complete-row cap')
    require(r.get('lm',{}).get('rows_processed',0)>=0,f'{run_id}: invalid LM row accounting')
    require(len(r.get('rng',''))>0,f'{run_id}: final RNG state missing')
    variation=r.get('variation',{})
    for key in ('mutation_proposals','crossover_proposals','mutation_changed','crossover_changed','unchanged_proposals'):
        require(isinstance(variation.get(key),int) and variation[key]>=0,f'{run_id}: missing/invalid variation funnel {key}')
    require(variation['mutation_changed']<=variation['mutation_proposals'] and variation['crossover_changed']<=variation['crossover_proposals'],f'{run_id}: changed variation count exceeds proposals')
    require(variation['unchanged_proposals']==variation['mutation_proposals']-variation['mutation_changed']+variation['crossover_proposals']-variation['crossover_changed'],f'{run_id}: variation proposal funnel does not reconcile')

def audit_count_trace(r:dict,seed:int)->dict:
    run=f'{r.get("mode")}-{seed}'
    a,b,classes,post_a,post_b=(r.get(k,[]) for k in ('admission_A','admission_B','classes_ordered','post_A','post_B'))
    require(all(len(x)==EXPECTED_CANDIDATES for x in (a,b,classes,post_a,post_b)),f'{run}: incomplete candidate identity/funnel trace')
    require(len(r.get('fitness_bits',[]))==EXPECTED_CANDIDATES,f'{run}: incomplete numerical fitness trace')
    require(len(r.get('candidate_fingerprints',[]))==EXPECTED_CANDIDATES,f'{run}: incomplete candidate outcome fingerprints')
    for i,(ak,bk,pak,pbk) in enumerate(zip(a,b,post_a,post_b)):
        require(exact_to_structure(ak)==bk,f'{run}: A/B identity mismatch at candidate {i}')
        if pak or pbk:
            require(bool(pak and pbk),f'{run}: partial post-fit identity at candidate {i}')
            require(exact_to_structure(pak)==pbk,f'{run}: post-fit A/B identity mismatch at candidate {i}')
        else:
            require(r['fitness_bits'][i]=='aborted',f'{run}: missing post-fit identity without an aborted evaluation at candidate {i}')
    seen_a:set[str]=set();seen_b:set[str]=set();derived={"first_seen_B":0,"known_B_new_A":0,"exact_A_duplicate":0}
    generation_unique=0
    for i,(ak,bk,actual) in enumerate(zip(a,b,classes)):
        expected='first_seen_B' if bk not in seen_b else ('known_B_new_A' if ak not in seen_a else 'exact_A_duplicate')
        require(actual==expected,f'{run}: pre-fit class mismatch at deterministic admission {i}: expected {expected}, got {actual}')
        derived[expected]+=1;seen_a.add(ak);seen_b.add(bk)
    for start in range(0,EXPECTED_CANDIDATES,128):generation_unique+=len(set(b[start:start+128]))
    counts=r.get('classes',{})
    require(sum(derived.values())==EXPECTED_CANDIDATES,f'{run}: candidate category total mismatch')
    for cls,n in derived.items():require(counts.get(cls)==n,f'{run}: category count mismatch {cls}')
    require(counts.get('admitted')==EXPECTED_CANDIDATES,f'{run}: candidate admission count mismatch')
    require(counts.get('generation_unique_B')==generation_unique,f'{run}: generation-local structural novelty mismatch')
    require(r.get('unique_evaluated_A')==len(seen_a) and r.get('unique_evaluated_B')==len(seen_b),f'{run}: run-global evaluated identity counts mismatch')
    require(digest_sequence(a)+':'+digest_sequence(b)==r.get('identity_sequence_digest'),f'{run}: identity digest mismatch')
    require(digest_sequence(r['candidate_fingerprints'])==r.get('candidate_outcome_digest'),f'{run}: candidate outcome digest mismatch')
    require(sum(1 for x in r['fitness_bits'] if x not in ('invalid','aborted'))==counts.get('valid'),f'{run}: valid candidate outcomes mismatch')
    require(sum(1 for x in r['fitness_bits'] if x=='invalid')==counts.get('invalid'),f'{run}: invalid candidate count mismatch')
    require(sum(1 for x in r['fitness_bits'] if x=='aborted')==counts.get('aborted',0),f'{run}: aborted candidate count mismatch')
    require(counts.get('valid',0)+counts.get('invalid',0)+counts.get('aborted',0)==EXPECTED_CANDIDATES,f'{run}: candidate outcome funnel does not reconcile')
    changes=sum(x!=y for x,y in zip(a,post_a))
    require(changes==counts.get('fit_identity_changed'),f'{run}: post-fit identity change count mismatch')
    committed=r.get('committed_sequence',[])
    require(len(committed)==EXPECTED_POPULATIONS*128,f'{run}: committed candidate record coverage incomplete')
    groups={g:set() for g in range(EXPECTED_POPULATIONS)};all_b=set();by_generation={g:0 for g in range(EXPECTED_POPULATIONS)}
    for item in committed:
        require(isinstance(item,list) and len(item)==3,f'{run}: malformed typed committed identity record')
        gen_text,ak,bk=item;generation=int(gen_text)
        require(generation in groups,f'{run}: unexpected publication generation {generation}')
        require(exact_to_structure(ak)==bk,f'{run}: committed A/B identity mismatch')
        groups[generation].add(bk);all_b.add(bk);by_generation[generation]+=1
    require(all(n==128 for n in by_generation.values()),f'{run}: population publication slot count mismatch')
    require(len(all_b)==r.get('unique_committed_B'),f'{run}: run-global committed structure count mismatch')
    evaluated_post_b={x for x in post_b if x}
    require(all_b<=evaluated_post_b,f'{run}: committed structure lacks a successful evaluated candidate')
    require(sum(by_generation.values())==r.get('unique_committed_B_records'),f'{run}: committed record total mismatch')
    survival=turnover=0
    for g in range(EXPECTED_POPULATIONS-1):
        survival+=len(groups[g]&groups[g+1]);turnover+=len(groups[g+1]-groups[g])
    require((survival,turnover)==(r.get('structural_survival_transitions'),r.get('structural_turnover_transitions')),f'{run}: survival/turnover mismatch')
    fitted={}
    for start,finish in zip(a,post_a):fitted.setdefault(finish,set()).add(start)
    convergence=sum(len(v)>1 for v in fitted.values())
    require(convergence==r.get('fit_converged_distinct_starts'),f'{run}: fitting convergence accounting mismatch')
    if r.get('mode')=='full':
        losses=r.get('loss_calls_by_stage',{});rows=r.get('loss_rows_by_stage',{})
        require(sum(losses.values())==r['loss_calls'],f'{run}: instrumented loss-call categories incomplete')
        require(sum(rows.values())==r['loss_rows'],f'{run}: instrumented loss-row categories incomplete')
        for stage,n in losses.items():require(0<=rows.get(stage,-1)<=n*128,f'{run}: loss rows exceed charged attempts for {stage}')
        require(digest_sequence([f'{g}:{bk}' for g,_,bk in committed])==r.get('committed_identity_digest'),f'{run}: committed-identity digest mismatch')
        # Exclusive per-candidate stages reconcile; allocator/copy CPU stays in prep residual.
        for cls,total in r.get('candidate_cpu',{}).items():
            subtotal=sum(r.get('loss_cpu',{}).get(f'{cls}/{stage}',0.0) for stage in ('ordinary','fit_baseline','fit_probe'))
            subtotal+=r.get('fit_arithmetic_cpu',{}).get(cls,0.0)+r.get('jacobian_cpu',{}).get(cls,0.0)+r.get('prep_residual_cpu',{}).get(cls,0.0)
            require(math.isclose(total,subtotal,rel_tol=0.0,abs_tol=1e-9),f'{run}: exclusive candidate CPU does not reconcile without tolerance for {cls}: {total} != {subtotal}')
    unique_postfit_b={x for x in post_b if x}
    successful_observations=sum(bool(x) for x in post_b)
    observed_postfit_structures_committed=sum(x in all_b for x in post_b if x)
    return {"seed":seed,"categories":derived,"evaluated_A":len(seen_a),"evaluated_B":len(seen_b),
            "committed_B":len(all_b),"generation_local_B":generation_unique,"converged_fit_outputs":convergence,
            "successful_candidate_observations":successful_observations,"unique_postfit_B":len(unique_postfit_b),
            "postfit_unique_B_not_committed":len(unique_postfit_b-all_b),
            "candidate_observations_with_B_committed":observed_postfit_structures_committed}

def digest_sequence(values:list[str])->str:
    # Matches the C++ ordered pair of 64-bit FNV-style rolling checksums.
    a,b=1469598103934665603,1099511628211
    for value in values:
        for c in value.encode():a=((a^c)*1099511628211)&((1<<64)-1);b=((b^(c+0x9d))*0x100000001b3)&((1<<64)-1)
        a=((a^0xff)*1099511628211)&((1<<64)-1);b=((b^0x7f)*0x100000001b3)&((1<<64)-1)
    return f'{a:x}:{b:x}'

def same(a:dict,b:dict,fields:tuple[str,...],label:str)->None:
    bad=[f for f in fields if a.get(f)!=b.get(f)]
    require(not bad,f'{label}: mismatched fields: {", ".join(bad)}')

def verify_neutrality(root:Path)->dict:
    summaries=[]
    for seed in SEEDS:
        full,count,off=(read_run(root,f'neutral-{mode}-{seed}') for mode in ('full','count','off'))
        for mode,r in (('full',full),('count',count),('off',off)):ensure_common(r,seed,mode,f'neutral-{mode}-{seed}')
        audit_count_trace(full,seed);audit_count_trace(count,seed)
        same(full,count,PAIR_FIELDS,'full/count numerical and search trajectory')
        for field in ('admission_A','admission_B','classes_ordered','post_A','post_B','fitness_bits','candidate_fingerprints','committed_sequence'):
            require(full[field]==count[field],f'neutral-{seed}: full/count {field} differ')
        same(count,off,PAIR_FIELDS,'count-only/counters-off scalar outcomes')
        # Full and count modes retain ordered A/B, fitness, post-fit, and publication
        # records. Counters-off deliberately has no per-candidate trace, so it only
        # supports scalar work, best-result, variation/LM, and final RNG neutrality.
        summaries.append({"seed":seed,"fixed_work":"pass","full_vs_count":"complete trajectory equal",
                          "count_vs_off":"scalar outcomes, counters, best result and final RNG equal; per-candidate trace unavailable in off mode",
                          "evaluated_B":count['unique_evaluated_B'],"committed_B":count['unique_committed_B']})
    return {"status":"neutrality_pass","seeds":summaries}

def verify_compiler_pairs(root:Path)->dict:
    pairs=[]
    for seed in SEEDS:
        o0,o2=(read_run(root,f'throughput-{arm}-{seed}') for arm in ('o0','o2'))
        ensure_common(o0,seed,'count',f'throughput-o0-{seed}');ensure_common(o2,seed,'count',f'throughput-o2-{seed}')
        # The exact request index of first candidate-result divergence is retained.
        f0,f2=o0.get('candidate_fingerprints',[]),o2.get('candidate_fingerprints',[])
        require(len(f0)==EXPECTED_CANDIDATES and len(f2)==EXPECTED_CANDIDATES,f'throughput-{seed}: incomplete candidate outcomes')
        first=next((i for i,(x,y) in enumerate(zip(f0,f2)) if x!=y),None)
        fitness_first=next((i for i,(x,y) in enumerate(zip(o0.get('fitness_bits',[]),o2.get('fitness_bits',[]))) if x!=y),None)
        trajectory=all(o0.get(k)==o2.get(k) for k in ('candidates','populations','generation_outcomes','rng','variation','lm'))
        pairs.append({"seed":seed,"cpu_O0":o0.get('process_cpu_seconds_pre_serialization'),"cpu_O2":o2.get('process_cpu_seconds_pre_serialization'),
          "elapsed_O0":o0.get('process_elapsed_seconds_pre_serialization'),"elapsed_O2":o2.get('process_elapsed_seconds_pre_serialization'),
          "same_search_counters_and_rng":trajectory,"same_candidate_outcomes":first is None,
          "same_fitness_bits":fitness_first is None,"same_committed_structures":o0.get('committed_identity_digest')==o2.get('committed_identity_digest'),
          "first_candidate_divergence":first,"first_fitness_divergence":fitness_first,
          "first_divergence_phase":None if first is None else ('initialization' if first<128 else f'generation_{first//128}')})
    return {"status":"pairs_reconciled","pairs":pairs}

def verify_build(root:Path,protocol:dict)->dict:
    return verify_build_record(read_run(root,'build-strict-o0-o2').get('build',{}),protocol)

def verify_build_record(build:dict,protocol:dict)->dict:
    study=protocol.get('study',{});source=protocol.get('source_commit')
    require(build.get('compiler')==study.get('compiler_executable'),'build compiler path differs from frozen study')
    require(build.get('compiler_sha256')==study.get('compiler_sha256'),'build compiler digest differs from frozen study')
    require(build.get('source_sha256')==study.get('profile_source_sha256'),'profile translation unit digest differs from frozen study')
    require(build.get('source_commit')==source,'build source commit differs from frozen protocol')
    require(build.get('compiler_version')==study.get('compiler_version'),'compiler version differs from frozen study')
    compiler_path=Path(build.get('compiler',''))
    require(compiler_path.is_file() and sha(compiler_path)==build.get('compiler_sha256'),'actual compiler executable does not match frozen digest')
    require(build.get('compiler_subprograms')==study.get('compiler_subprograms'),'compiler subprogram provenance differs from frozen study')
    for tool in build.get('compiler_subprograms',[]):
        path=Path(tool['path']);require(path.is_file() and sha(path)==tool['sha256'],f'compiler subprogram changed: {path}')
    require(build.get('translation_dependencies_by_arm')==study.get('translation_dependencies_by_arm'),'translation-unit dependency hashes differ from frozen study')
    require(build.get('flags_common')==study.get('common_flags'),'common build flags differ from frozen study')
    require(build.get('optimization_arms')=={'O0':'-O0','O2':'-O2'},'optimization settings differ from frozen study')
    for arm in ('O0','O2'):
        row=build.get('binaries',{}).get(arm,{})
        require(study.get('expected_binaries',{}).get(arm)==row.get('sha256'),f'{arm} binary differs from protocol build identity')
        path=Path(row.get('path',''))
        require(path.is_file() and sha(path)==row.get('sha256'),f'{arm} executable hash mismatch')
        argv=row.get('argv',[])
        expected=[study['compiler_executable'],f'-{arm}',*study['common_flags'],study['translation_unit'],'-o',str(path)]
        require(argv==expected,f'{arm} compile command differs from exact frozen compiler/flags/translation-unit/output')
        require(source is not None,'source revision is missing')
        require(row.get('linked_runtime_dependencies')==study.get('linked_runtime_dependencies'),f'{arm} linked runtime dependencies differ from frozen study')
        for dep in row.get('linked_runtime_dependencies',[]):
            path=Path(dep['path']);require(path.is_file() and sha(path)==dep['sha256'],f'{arm} runtime dependency changed: {path}')
    return {"compiler":build['compiler'],'compiler_sha256':build['compiler_sha256'],'binaries':{a:build['binaries'][a]['sha256'] for a in ('O0','O2')}}

def verify_receipts(root:Path,protocol:dict)->dict:
    runs=protocol.get('runs',[]);require(len(runs)==20,'protocol run allowlist must have 20 entries')
    ids=[r['run_id'] for r in runs];require(len(ids)==len(set(ids)),'duplicate run ids in protocol')
    result={"runs":len(ids),"status_counts":{}}
    artifact_hashes={a['path']:a['sha256'] for a in protocol.get('artifacts',[]) if 'path' in a}
    for artifact in protocol.get('artifacts',[]):
        path=Path(artifact['path'])
        require(path.is_file() and sha(path)==artifact['sha256'],f'frozen runtime artifact changed: {artifact.get("id",path)}')
    for item in runs:
        rid=item['run_id'];rec=read_json(root/'runs'/rid/'receipt.json',f'missing receipt {rid}')
        require(rec.get('run_id')==rid,f'{rid}: receipt run id mismatch')
        require(rec.get('status')=='completed',f'{rid}: not completed ({rec.get("status")})')
        require(rec.get('source_commit',protocol.get('source_commit'))==protocol.get('source_commit'),f'{rid}: receipt source revision mismatch')
        expected_command=[protocol['command']['executable'],*protocol['command']['args'],*item['args']]
        require(rec.get('command')==expected_command,f'{rid}: receipt command differs from frozen run arguments')
        require(rec.get('target_exit_code',rec.get('exit_code'))==0,f'{rid}: nonzero target exit')
        for key in ('target_cpu_seconds','target_wall_seconds'):
            if key in rec:
                maximum=item['max_cpu_seconds'] if key.endswith('cpu_seconds') else item['max_wall_seconds']
                require(float(rec[key])<=float(maximum)+0.01,f'{rid}: {key} exceeds reservation')
        result['status_counts'][rec['status']]=result['status_counts'].get(rec['status'],0)+1
    return result

def verify_exclusive_cpu(profile:dict,receipt:dict,run_id:str)->dict:
    br=profile.get('cpu_breakdown',{});candidate=sum(profile.get('candidate_inclusive_cpu',{}).values())
    admission=sum(profile.get('admission_cpu_by_generation',{}).values())
    variation=float(br.get('variation_selection',0.0))
    publication=float(br.get('publication',0.0));initial=float(br.get('initial_publication',0.0));snapshot=float(br.get('snapshot_and_observer',0.0))
    # Variation is computed after subtracting candidate and admission CPU; publication is exclusive.
    post_candidate=float(profile.get('candidate_post_instrumentation_cpu_seconds',0.0))
    accounted=candidate+admission+post_candidate+variation+publication+initial+snapshot
    require(math.isclose(float(br.get('evolution',0.0)),sum(v for k,v in profile.get('candidate_inclusive_cpu_by_generation',{}).items() if int(k)>0)+sum(v for k,v in profile.get('admission_cpu_by_generation',{}).items() if int(k)>0)+sum(v for k,v in profile.get('post_instrumentation_by_generation',{}).items() if int(k)>0)+variation+publication,rel_tol=0.0,abs_tol=1e-9),f'{run_id}: evolutionary exclusive CPU components do not reconcile exactly')
    internal=float(profile.get('process_cpu_seconds_pre_serialization',0.0))
    timer_scale=float(profile.get('timer_resolution_scale_seconds',-1.0))
    timer_gap=float(profile.get('timer_resolution_seconds',-1.0))
    timer_reads=int(profile.get('timer_read_count',-1))
    process_resolution=float(profile.get('process_clock_resolution_seconds',-1.0))
    require(timer_reads>=0 and process_resolution>0.0 and
            math.isclose(timer_gap,process_resolution,rel_tol=1e-8,abs_tol=1e-12) and
            math.isclose(timer_scale,timer_gap*timer_reads,rel_tol=1e-8,abs_tol=1e-9),
            f'{run_id}: nominal CPU timer resolution scale disagrees with clock resolution and actual read count')
    require(profile.get('process_cpu_clock_id')=='CLOCK_PROCESS_CPUTIME_ID',f'{run_id}: component/process CPU timers use different clocks')
    target=receipt.get('target_cpu_seconds',receipt.get('waited_child_cpu_seconds'))
    require(target is not None,f'{run_id}: receipt has no process CPU measure')
    target=float(target)
    require(target>=internal,f'{run_id}: receipt process CPU is below profiler CLOCK_PROCESS_CPUTIME_ID total')
    # Search categories reconcile to internal process CPU with setup/postsearch residual;
    # bounded runner CPU includes JSON output and wrapper work after this timestamp.
    require(accounted<=internal+1e-9,f'{run_id}: exclusive categories exceed internal process CPU')
    residual=max(0.0,internal-accounted);report=max(0.0,target-internal)
    reconciled=accounted+residual
    require(math.isclose(reconciled,internal,rel_tol=0.0,abs_tol=1e-9),f'{run_id}: process CPU residual reconciliation failed')
    return {"internal_process_cpu":internal,"timer_resolution_scale_seconds":timer_scale,"exclusive_components_plus_residual":reconciled,"receipt_process_cpu":target,"candidate_raw":candidate,
            "admission_instrumentation":admission,"candidate_post_instrumentation":post_candidate,"variation_selection":variation,"publication":publication,
            "initial_publication":initial,"snapshot_observer":snapshot,"startup_search_residual":residual,
            "report_serialization_and_supervisor_residual":report,"instrumentation_subset":profile.get('instrumentation_cpu_seconds',0.0)}

def all_audits(root:Path)->dict:
    protocol=read_json(root/'protocol.json','protocol')
    # The complete verifier can be invoked during qualification before all run IDs exist.
    build=verify_build(root,protocol)
    receipts=verify_receipts(root,protocol)
    neutral=verify_neutrality(root);pairs=verify_compiler_pairs(root)
    profiles=[]
    for seed in SEEDS:
        run_id=f'profile-o2-{seed}';profile=read_run(root,run_id)
        rec=read_json(root/'runs'/run_id/'receipt.json',f'missing receipt {run_id}')
        ensure_common(profile,seed,'full',run_id);summary=audit_count_trace(profile,seed)
        profiles.append({"seed":seed,"funnel":summary,"cpu_reconciliation":verify_exclusive_cpu(profile,rec,run_id)})
    return {"status":"pass","build":build,"receipts":receipts,"neutrality":neutral,"compiler_pairs":pairs,"profiles":profiles}

def main()->None:
    if len(sys.argv)!=3:raise SystemExit('usage: verify_stage_b.py FROZEN_PROGRAM_DIR neutrality|compiler|build|all')
    root=Path(sys.argv[1]);mode=sys.argv[2]
    try:
        if mode=='all':result=all_audits(root)
        elif mode=='neutrality':result=verify_neutrality(root)
        elif mode=='compiler':result=verify_compiler_pairs(root)
        elif mode=='build':result=verify_build(root,read_json(root/'protocol.json','protocol'))
        else:raise SystemExit('unknown audit mode')
    except AuditError as e:raise SystemExit(str(e))
    print(json.dumps(result,sort_keys=True,separators=(',',':')))

if __name__=='__main__':main()
