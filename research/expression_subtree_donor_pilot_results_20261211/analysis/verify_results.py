#!/usr/bin/env python3
"""Read-only verification for the archived subtree-donor pilot results."""
import collections, hashlib, json, pathlib, subprocess, sys, tempfile, tarfile
def math_close(a,b): return abs(float(a)-float(b)) <= 1e-8 * max(1.0,abs(float(a)),abs(float(b)))
ROOT=pathlib.Path(__file__).resolve().parents[1]
E=ROOT/'evidence'; REPO=ROOT.parents[1]
def fail(msg): raise SystemExit('FAIL: '+msg)
def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def sha(p): return sha_bytes(pathlib.Path(p).read_bytes())
def load(p): return json.loads(pathlib.Path(p).read_text(encoding='utf-8'))
# Complete tracked evidence manifest; no unlisted payloads are silently accepted.
manifest=ROOT/'EVIDENCE.SHA256'
if not manifest.is_file(): fail('EVIDENCE.SHA256 missing')
listed={}
for line in manifest.read_text().splitlines():
 parts=line.split('  ',1)
 if len(parts)!=2: fail('malformed manifest line')
 digest,rel=parts; path=ROOT/rel
 if not path.is_file() or sha(path)!=digest: fail(f'manifest mismatch: {rel}')
 listed[rel]=digest
actual={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and p.name!='EVIDENCE.SHA256' and '__pycache__' not in p.parts and p.suffix!='.pyc'}
if actual!=set(listed): fail(f'manifest file set differs: unlisted={sorted(actual-set(listed))[:5]} missing={sorted(set(listed)-actual)[:5]}')
program=load(E/'program/program.json'); result=load(ROOT/'RESULTS.json'); plan=load(E/'runtime/assessment_plan.json')
if program.get('source_commit')!='fa0de4bb396bbf113dd1f160a91293baca554997': fail('source commit mismatch')
program_digest=(E/'program/PROGRAM.sha256').read_text().split()[0]
if sha(E/'program/program.json')!=program_digest: fail('PROGRAM.sha256 does not match frozen program bytes')
if result['execution_package']['protocol_sha256']!=program_digest: fail('results protocol digest mismatch')
try:
 with tarfile.open(E/'runtime/campaign_runner.tar','r') as archive:
  stream=archive.extractfile('campaign_runner'); runner_payload=stream.read() if stream else b''
except Exception as exc: fail(f'cannot read pinned executable archive: {exc}')
if sha_bytes(runner_payload)!=result['execution_package']['campaign_runner_sha256']: fail('tested executable digest mismatch')
if sha(E/'program/PACKAGE.SHA256')!=result['execution_package']['package_manifest_sha256']: fail('package manifest digest mismatch')
# Validate static artifact bytes against the original frozen protocol, resolving datasets from main.
artifact_map={
 'stage-dispatch':E/'runtime/stage.py','search-stage':E/'runtime/search_stage.py','assessment-stage':E/'runtime/assessment_stage.py',
 'study-config':E/'runtime/study.json','assessment-plan':E/'runtime/assessment_plan.json',
 'campaign-runner-source':E/'runtime/campaign_runner.cpp','campaign-runner-build-info':E/'runtime/BUILD-INFO.json',
 'campaign-runner-archive':E/'runtime/campaign_runner.tar','genetik-source-snapshot':E/'runtime/genetik-fa0.tar',
 'python-dependency-manifest':E/'runtime/DEPENDENCIES.SHA256','qualification-generator':E/'runtime/make_package.py',
 'qualification-data':E/'qualification/qualification.csv','historical-ledger-seed':E/'program/historical-evidence.json',
 'feynman_I_13_12-training':REPO/'research/pysr_deadline_screen_20261210/revision_07/inputs/training/feynman_I_13_12-training.csv',
 'feynman_I_12_11-training':REPO/'research/pysr_deadline_screen_20261210/revision_07/inputs/training/feynman_I_12_11-training.csv',
 'feynman_I_13_12-heldout':REPO/'research/pysr_deadline_screen_20261210/revision_07/inputs/heldout/feynman_I_13_12-heldout.csv',
 'feynman_I_12_11-heldout':REPO/'research/pysr_deadline_screen_20261210/revision_07/inputs/heldout/feynman_I_12_11-heldout.csv'}
for artifact in program['artifacts']:
 if artifact['id']=='campaign-runner-binary':
  try:
   with tarfile.open(E/'runtime/campaign_runner.tar','r') as archive:
    stream=archive.extractfile('campaign_runner'); payload=stream.read() if stream else b''
  except Exception as exc: fail(f'cannot read pinned executable archive: {exc}')
  if sha_bytes(payload)!=artifact['sha256']: fail('pinned campaign runner bytes mismatch')
  continue
 p=artifact_map.get(artifact['id'])
 if p is None or not p.is_file() or sha(p)!=artifact['sha256']:
  fail(f"pinned artifact mismatch: {artifact['id']}")
runs=program['runs']; run_ids=[r['run_id'] for r in runs]
expected=['synthetic-qualification']
for task in ('feynman_I_13_12','feynman_I_12_11'):
 for seed in (202612061,202612062,202612063):
  for arm in ('baseline','subtree-donor'): expected.append(f'{task}-{seed}-{arm}')
expected += ['campaign-verifier','campaign-numeric-scorer','campaign-symbolic-assessor','campaign-aggregator']
if run_ids!=expected or len(runs)!=17: fail('frozen run order/count mismatch')
if len(plan['slots'])!=12 or len(result['slots'])!=12 or len(result['paired_outcomes'])!=6: fail('assessment slot/scorecard count mismatch')
# Validate immutable ledger chain and receipt bindings.
state=load(E/'ledger/process-budget.json'); events=[]
for line in (E/'ledger/process-events.jsonl').read_text().splitlines(): events.append(json.loads(line))
previous='0'*64
for row in events:
 if row.get('previous_hash')!=previous: fail('ledger previous_hash chain break')
 payload={k:v for k,v in row.items() if k!='event_sha256'}
 observed=sha_bytes(json.dumps(payload,sort_keys=True,separators=(',',':')).encode())
 if row.get('event_sha256')!=observed: fail('ledger event digest mismatch')
 previous=observed
if len(events)!=state['event_count'] or previous!=state['ledger_head']: fail('ledger state/head mismatch')
reserved=[e for e in events if e['event']=='reserved']; completed=[e for e in events if e['event']=='completed']
if [e['run_id'] for e in reserved]!=expected: fail('ledger reservation order mismatch')
if len(completed)!=17 or len(reserved)!=17 or state['pending'] is not None: fail('receipts incomplete or reservation pending')
if not math_close(sum(e['charged_cpu_seconds'] for e in completed),state['cpu_seconds_charged']): fail('CPU ledger sum mismatch')
if not math_close(sum(e['charged_wall_seconds'] for e in completed),state['wall_seconds_charged']): fail('elapsed ledger sum mismatch')
completion={e['run_id']:e for e in completed}
for rid in expected:
 receipt_path=E/'receipts'/rid/'receipt.json'; reservation_path=E/'receipts'/rid/'reservation.json'
 if not receipt_path.is_file() or not reservation_path.is_file(): fail(f'missing receipt/reservation {rid}')
 receipt=load(receipt_path); reservation=load(reservation_path); event=completion[rid]
 if sha(receipt_path)!=event['receipt_sha256'] or receipt['status']!=event['status'] or receipt['run_id']!=rid: fail(f'receipt binding mismatch {rid}')
 if reservation.get('run_id')!=rid or reservation.get('protocol_sha256')!=program_digest: fail(f'reservation binding mismatch {rid}')
# Verify captured traces and recompute all lineage-derived pilot measures.
score=load(E/'assessment/selected-equation-scores.json')
if len(score['slots'])!=12 or any(row['score_status']!='missing' for row in score['slots']): fail('numeric scorer output mismatch')
export=load(E/'assessment/export-freeze.json')
if len(export['slots'])!=12 or any(row['export_status']!='missing' for row in export['slots']): fail('export inventory mismatch')
by_result={r['run_id']:r for r in result['slots']};
for slot in plan['slots']:
 rid=slot['run_id']; trace=E/'captures'/rid/'lineage.jsonl';
 rows=[];malformed=0
 for line in trace.read_bytes().splitlines():
  try: rows.append(json.loads(line))
  except Exception: malformed+=1
 if malformed: fail(f'malformed trace line in {rid}')
 counts=collections.Counter(r.get('stage') for r in rows)
 if sha(trace)!=by_result[rid]['lineage']['sha256'] or len(rows)!=by_result[rid]['lineage']['events_durable']: fail(f'trace count/hash mismatch {rid}')
 legal={str(r.get('candidate_id')) for r in rows if r.get('stage')=='donor_child_proposed'}
 valid={str(r.get('candidate_id')) for r in rows if r.get('stage')=='scored' and r.get('fitness_state')=='valid'}
 committed={str(r.get('candidate_id')) for r in rows if r.get('stage')=='committed'}
 ar=sum(r.get('stage')=='donor_archived' for r in rows)
 if counts!=collections.Counter(by_result[rid]['lineage']['stage_counts']): fail(f'lineage stage count mismatch {rid}')
 if len(legal)!=by_result[rid]['donor']['legal_donor_child_candidate_ids'] or len(legal&valid)!=by_result[rid]['donor']['valid_scored_candidate_ids'] or len(legal&committed)!=by_result[rid]['donor']['committed_candidate_ids']:
  fail(f'donor identity-link mismatch {rid}')
 if ar!=by_result[rid]['archive']['insertions_observed']: fail(f'archive insertion event mismatch {rid}')
 if (E/'captures'/rid/'candidate.json').exists(): fail(f'unexpected target candidate export {rid}')
# Exact assessment is only a trace-prefix screen; verify checkpoint content/counts and no fabricated recovery.
trace_results=load(E/'assessment/supplemental-trace-exact-results.json');
if len(trace_results['slots'])!=12 or any(s['proved'] for s in trace_results['slots']): fail('unexpected exact witness or missing symbolic slot')
checkpoint_rows=[json.loads(line) for line in (E/'assessment/supplemental-trace-exact-checkpoint.jsonl').read_text().splitlines()]
if len(checkpoint_rows)!=trace_results['new_symbolic_checks']: fail('symbolic checkpoint count mismatch')
historical_checkpoint=E/'assessment/supplemental-trace-exact-checkpoint.jsonl'
if sha(historical_checkpoint)!='8d99169046bd23d264587c9cf389771648606e21db6a4970314406cb54e15c52': fail('historical symbolic checkpoint changed')
reanalysis=load(E/'assessment/supplemental-reanalysis-r01/RESULTS.json')
reanalysis_checkpoint=[json.loads(line) for line in (E/'assessment/supplemental-reanalysis-r01/checkpoint.jsonl').read_text().splitlines()]
if len(reanalysis['pools'])!=12 or len(reanalysis_checkpoint)!=result['trace_assessment_aggregate']['unique_task_expression_checkpoint_rows']:
 fail('supplemental trace reassessment coverage mismatch')
for pool in reanalysis['pools']:
 classified=sum(pool[k] for k in ('proved','disproved','checker_error','timeout','unresolved'))
 if classified+pool['uninspected']!=pool['unique_equations']: fail(f"supplemental classifications do not sum: {pool['run_id']}")
 if pool['inspected']+pool['uninspected']!=pool['unique_equations']: fail(f"supplemental inspection count mismatch: {pool['run_id']}")
aggregate=result['trace_assessment_aggregate']
if aggregate['per_pool_expression_observations_including_repeats']!=20054 or sum(aggregate[k] for k in ('per_pool_proved','per_pool_disproved','per_pool_checker_errors','per_pool_timeouts','per_pool_unresolved','per_pool_uninspected'))!=aggregate['per_pool_expression_observations_including_repeats']:
 fail('supplemental pooled aggregate mismatch')
if (aggregate['unique_task_expression_checkpoint_rows']!=18857 or
    sum(aggregate[k] for k in ('unique_task_expression_proved','unique_task_expression_disproved','unique_task_expression_unresolved'))!=aggregate['unique_task_expression_checkpoint_rows']):
 fail('supplemental unique-expression aggregate mismatch')
# Independently check all disposable normal-gate synthetic qualification ledgers.
gate_root=E/'qualification'
for revision in ('r01','r02','r03'):
 folder=gate_root/f'export-handoff-gate-{revision}'; package=folder/'package'
 protocol=load(package/'program.json'); digest=(package/'PROGRAM.sha256').read_text().split()[0]
 if sha(package/'program.json')!=digest: fail(f'{revision} frozen protocol digest mismatch')
 local_artifacts={'worker-script':folder/'pinned/gate_export_worker.py',
                  'runner-archive':E/'runtime/campaign_runner.tar',
                  'synthetic-training':folder/'synthetic-training.csv',
                  'historical-ledger-seed':folder/'historical-ledger.json'}
 for artifact in protocol.get('artifacts',[]):
  local=local_artifacts.get(artifact.get('id'))
  if local is None or not local.is_file() or sha(local)!=artifact.get('sha256'):
   fail(f'{revision} archived synthetic gate artifact mismatch: {artifact.get("id")}')
 for runtime in protocol['command']['runtime_files']:
  matching=[a for a in protocol['artifacts'] if a['sha256']==runtime['sha256']]
  if not matching or not any(sha(local_artifacts[a['id']])==runtime['sha256'] for a in matching if a['id'] in local_artifacts):
   fail(f'{revision} synthetic gate runtime pin cannot be resolved from archived bytes')
 state=load(folder/'ledger-snapshot/process-budget.json'); event_path=folder/'ledger-snapshot/process-events.jsonl'
 if not event_path.is_file(): fail(f'{revision} archived synthetic gate event chain missing')
 prior='0'*64; events=[]
 for line in event_path.read_text().splitlines():
  event=json.loads(line); payload={k:v for k,v in event.items() if k!='event_sha256'}
  observed=sha_bytes(json.dumps(payload,sort_keys=True,separators=(',',':')).encode())
  if event.get('previous_hash')!=prior or event.get('event_sha256')!=observed: fail(f'{revision} synthetic gate chain invalid')
  prior=observed;events.append(event)
 if prior!=state.get('ledger_head') or len(events)!=state.get('event_count') or state.get('pending') is not None:
  fail(f'{revision} synthetic gate ledger state mismatch')
 if state.get('frozen_protocol_sha256')!=digest: fail(f'{revision} synthetic gate protocol binding mismatch')
 if revision=='r03':
  verified=load(folder/'VERIFY.json')
  if verified.get('status')!='valid' or verified.get('invocations_reserved')!=2 or len(verified.get('receipts',[]))!=2:
   fail('successful export-handoff bounded gate verification failed')
  arms=[]
  for arm in ('baseline','subtree-donor'):
   receipt=load(folder/'results'/arm/'receipt.json'); candidate=load(folder/'results'/arm/'candidate.json')
   if not receipt.get('candidate_durably_acknowledged_before_worker_cutoff') or not receipt.get('candidate_available'):
    fail(f'{arm} candidate was not durably exported before cutoff')
   if sha(folder/'results'/arm/'candidate.json')!=receipt.get('candidate_sha256') or candidate.get('training_sha256')!=sha(folder/'synthetic-training.csv'):
    fail(f'{arm} synthetic export binding mismatch')
   if candidate.get('candidate_id') not in {row.get('candidate_id') for row in [json.loads(x) for x in (folder/'results'/arm/'lineage.jsonl').read_text().splitlines()] if row.get('stage')=='committed'}:
    fail(f'{arm} synthetic export was not selected from a committed candidate')
   arms.append(arm)
  if arms!=['baseline','subtree-donor']:fail('synthetic gate arms incomplete')
if sum(r['whole_law_exact_discovery']=='proved' for r in result['slots']): fail('scorecard contains an unbacked exact success')
# Regenerate in /tmp and compare byte-for-byte; never rewrite the committed scorecard.
subprocess.run([sys.executable,'-B',str(ROOT/'analysis/verify_export_repair.py')],check=True,capture_output=True,text=True)
with tempfile.TemporaryDirectory(prefix='subtree-results-verify-') as td:
 candidate=pathlib.Path(td)/'RESULTS.json'
 subprocess.run([sys.executable,'-B',str(ROOT/'analysis/build_results.py'),str(candidate)],check=True,capture_output=True,text=True)
 if candidate.read_bytes()!=(ROOT/'RESULTS.json').read_bytes(): fail('generated RESULTS.json differs byte-for-byte')
print(json.dumps({'status':'verified','source_revision':program['source_commit'],'runs':17,'target_slots':12,'exports':0,'cpu_limit_stops':sum(completion[r]['status']=='cpu_limit' for r in expected),'supplemental_trace_pool_checks':aggregate['per_pool_expression_observations_including_repeats'],'normal_gate_synthetic_exports':2,'pending':state['pending'],'ledger_head':state['ledger_head'],'manifest_files':len(listed),'result_sha256':sha(ROOT/'RESULTS.json')},sort_keys=True))
