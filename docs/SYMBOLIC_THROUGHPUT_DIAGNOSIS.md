# Symbolic throughput diagnosis

## Decision and scope

This is a read-only reconciliation of two retained baseline archives. No search, benchmark, campaign, solver call, held-out read, scientific execution, or change to frozen evidence was made. Both archive protocols and their six task runs were checked independently from their frozen program, per-run receipts, and captures. The archive comparison does **not** establish a causal or normalized 4.37× throughput regression: the counts are now verified as population totals, but the per-run resource limits, runtime path, capture behavior, and executable provenance differ, and PR #123 lineage traces are incomplete.

For PR #114, 297 means **observed committed populations including generation zero across six runs**: 60, 41, 44, 52, 48, 52. Each observed population has 128 slots. For PR #123, 8,704 is the sum of **committed candidate-slot records**, exactly 68 populations × 128 slots; those records correspond to 68 observed populations: 10, 9, 11, 14, 12, 12. This corrects the earlier diagnosis that treated the figures as unverified. It does not turn them into equal-work throughput measures. In particular, PR #123's captured prefix should not be read as a complete candidate/lineage history.

## Evidence and reproducible reconciliation

Paths below are relative to the repository root. Program SHA-256 values are over the exact frozen JSON bytes. Protocol `source_commit` is read from the frozen program, not inferred from a worktree or receipt. Receipts bind each run ID to that protocol hash and provide runner, resource, and output fields.

| Archive | Frozen program | SHA-256 | Protocol `source_commit` |
| --- | --- | --- | --- |
| PR #114 baseline archive, `research/successor_campaign_results_20261209/evidence/successor-r01/` | `program.json` | `8b58a85640f382a8d81d926ff84d3ef94a551367b830bdf3d628ddc412bf2246` | `a877a41b9ec34dc8c2e8d7509f2283c1545a569f` |
| PR #123 baseline arms, `research/expression_subtree_donor_successor_results_20261212/evidence/` | `package/frozen-program.json` | `5c90b8d1f64d25795f933db563aba959668f3171083bb96fc55f956468d7ebed` | `fa0de4bb396bbf113dd1f160a91293baca554997` |

The following bounded Python audit reproduces archive hashes, run IDs and protocol hashes, population counts, generation continuity, output hashes, PR #123 lineage digest/committed-record totals, and both executable hash chains. It streams gzip JSONL and prints summaries, not rows. It exits nonzero on each asserted invariant; snapshot commits can only be joined by run/generation because the frozen commit schema contains no snapshot hash or slot IDs.

```sh
python3 -B - <<'PY'
import gzip, hashlib, json, pathlib, subprocess, tarfile

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()
def obj(path): return json.loads(path.read_text())
root = pathlib.Path('.')
checks = [
 ('research/successor_campaign_results_20261209/evidence/successor-r01/program.json',
  '8b58a85640f382a8d81d926ff84d3ef94a551367b830bdf3d628ddc412bf2246',
  'a877a41b9ec34dc8c2e8d7509f2283c1545a569f'),
 ('research/expression_subtree_donor_successor_results_20261212/evidence/package/frozen-program.json',
  '5c90b8d1f64d25795f933db563aba959668f3171083bb96fc55f956468d7ebed',
  'fa0de4bb396bbf113dd1f160a91293baca554997')]
for rel, expected, commit in checks:
    p = root / rel; d = obj(p)
    assert sha(p) == expected and d['source_commit'] == commit, rel
    print('PROGRAM', rel, expected, commit)

a = root/'research/successor_campaign_results_20261209/evidence/successor-r01'
gate_expected='920a16394810f245fcdb768d8b30148b52d2a4d3f6b10191d165894edaba0908'
gate_revision='ecdccfd8ea0cfa857e9278c959d7cfac4427bfd3'
protocol_revision='a877a41b9ec34dc8c2e8d7509f2283c1545a569f'
gate_artifacts=[x for x in obj(a/'program.json')['artifacts'] if x.get('id')=='execution-gate']
assert len(gate_artifacts)==1
gate=gate_artifacts[0]
assert gate['role']=='execution-gate'
assert gate['path'].endswith('/scripts/research_execution.py')
assert gate['sha256']==gate_expected
gate_bytes=subprocess.run(['git','cat-file','blob',gate_revision+':scripts/research_execution.py'],
                          check=True,stdout=subprocess.PIPE).stdout
protocol_gate_bytes=subprocess.run(['git','cat-file','blob',protocol_revision+':scripts/research_execution.py'],
                                   check=True,stdout=subprocess.PIPE).stdout
gate_actual=hashlib.sha256(gate_bytes).hexdigest()
protocol_gate_actual=hashlib.sha256(protocol_gate_bytes).hexdigest()
assert gate_actual==gate['sha256']==gate_expected
assert protocol_gate_actual=='db9a9f10e15be497bf81269f0d4db8cb0732536b39f86b62cb3e25b19620ffd2'
assert protocol_gate_actual!=gate_expected
print('GATE artifact-count',len(gate_artifacts),'id',gate['id'],'role',gate['role'],
      'path_suffix',gate['path'].split('/')[-2:],'admission_revision',gate_revision,
      'sha256',gate_actual,'protocol-source-negative-control',protocol_revision,
      'sha256',protocol_gate_actual)
expect_a = {'feynman_I_13_12-202612061':60,'feynman_I_13_12-202612062':41,
 'feynman_I_13_12-202612063':44,'feynman_I_12_11-202612061':52,
 'feynman_I_12_11-202612062':48,'feynman_I_12_11-202612063':52}
for name, n in expect_a.items():
    r=a/'runs'/name; receipt=obj(r/'receipt.json')
    assert receipt['run_id']==name and receipt['protocol_sha256']==checks[0][1]
    snaps=[json.loads(x) for x in (r/'capture/snapshots.jsonl').read_text().splitlines()]
    commits=[json.loads(x) for x in (r/'capture/snapshot-commits.jsonl').read_text().splitlines()]
    assert len(snaps)==len(commits)==n and [x['generation'] for x in snaps]==list(range(n))
    assert [x['generation'] for x in commits]==list(range(n))
    assert all(x['run_id']==name for x in snaps+commits)
    # Commit records contain run/generation and durable-time metadata, not snapshot digests.
    assert all(c['run_id']==s['run_id'] and c['generation']==s['generation'] for s,c in zip(snaps,commits))
    assert all(len(x['candidates'])==128 for x in snaps)
    out=obj(r/'outputs/candidate_outputs.json')[0]
    assert out['run_id']==name and receipt['output_slots']['candidate_outputs']['sha256']==sha(r/'outputs/candidate_outputs.json')
    assert out['work']['published_generations']==n-1
    assert out['trace_dropped']==0 and out['trace_records']==out['work']['candidate_evaluations']
    assert out['trace_records'] > 0
    assert receipt['returncode']==0 and receipt['status']=='completed' and not receipt['timed_out']
    assert not receipt['cpu_limit_reached'] and not receipt['memory_limit_reached'] and not receipt['output_limit_reached']
    assert receipt['limits']['max_cpu_seconds']==117 and receipt['limits']['max_wall_seconds']==180
    assert receipt['limits']['max_total_cpu_seconds']==971 and receipt['limits']['max_total_wall_seconds']==1029
    assert receipt['command'][:4]==['/usr/bin/taskset','-c','0','/usr/bin/python3.12']
    assert any(x['path'].endswith('/search_adapter-qualified-r02') and x['sha256']=='66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f' for x in receipt['runtime_files'])
    assert receipt['supervisor_cpu_seconds'] >= 0 and receipt['charged_cpu_seconds'] >= receipt['cpu_seconds']
    print('A',name,'populations',n,'slots',n*128,'trace_records',out['trace_records'],
          'published',out['work']['published_generations'],'cpu',receipt['cpu_seconds'],
          'charged_cpu',receipt['charged_cpu_seconds'],'wall',receipt['charged_wall_seconds'],
          'output_sha256',receipt['output_slots']['candidate_outputs']['sha256'])

b=root/'research/expression_subtree_donor_successor_results_20261212/evidence'
expect_b={'feynman_I_13_12-202612061':10,'feynman_I_13_12-202612062':9,
 'feynman_I_13_12-202612063':11,'feynman_I_12_11-202612061':14,
 'feynman_I_12_11-202612062':12,'feynman_I_12_11-202612063':12}
total=0
for task,n in expect_b.items():
    name='successor-20261212-'+task+'-baseline'; r=b/'gate-runs'/name/'receipt.json'
    receipt=obj(r); s=obj(b/'captures'/name/'selection.json'); h=hashlib.sha256(); count=0; committed=0; by_generation={}
    with gzip.open(b/'captures'/name/'lineage.jsonl.gz','rb') as f:
        for line in f:
            h.update(line)
            row=json.loads(line)
            assert row['sequence']==count
            count+=1
            if row['stage']=='committed':
                committed+=1
                by_generation.setdefault(row['generation'], []).append(row['candidate_id'])
    assert receipt['run_id']==s['run_id']==name and receipt['protocol_sha256']==checks[1][1]
    assert count==s['trace_complete_lines'] and h.hexdigest()==s['trace_sha256']
    assert s['trace_complete'] is False and s['termination_status']=='runner_cpu_handoff'
    assert s['runner_cpu_cap_seconds']==104 and s['outer_worker_cpu_cap_seconds']==109
    assert receipt['returncode']==0 and receipt['status']=='completed' and not receipt['timed_out']
    assert not receipt['cpu_limit_reached'] and not receipt['memory_limit_reached'] and not receipt['output_limit_reached']
    assert receipt['limits']['max_cpu_seconds']==160 and receipt['limits']['max_wall_seconds']==200
    assert receipt['limits']['max_total_cpu_seconds']==1607 and receipt['limits']['max_total_wall_seconds']==1725
    assert receipt['target_cpu_seconds'] <= receipt['limits']['max_cpu_seconds']
    assert receipt['command'][:3]==['/usr/bin/python3.12','-B',receipt['command'][2]] and receipt['command'][2].endswith('/successor_stage.py')
    assert any(x['path'].endswith('/campaign_runner') and x['sha256']=='4f4ae0be93dea7efe9375895db2fd748a54c719a414dc04d547da1b29cfebb03' for x in receipt['runtime_files'])
    assert receipt['supervisor_cpu_seconds'] >= 0 and receipt['charged_cpu_seconds'] >= receipt['cpu_seconds']
    assert s['process_returncode']==-15
    assert committed==n*128 and sorted(by_generation)==list(range(n))
    assert all(len(ids)==len(set(ids))==128 for ids in by_generation.values())
    total+=committed
    print('B',task,'populations',n,'committed_slots',committed,'trace_lines',count,
          'distinct_committed_ids_per_generation',128,'trace_sha256',h.hexdigest(),'cpu',receipt['cpu_seconds'],
          'charged_cpu',receipt['charged_cpu_seconds'],'wall',receipt['charged_wall_seconds'])
assert total==8704
runtime=root/'research/expression_subtree_donor_pilot_results_20261211/evidence/runtime'
build=obj(runtime/'BUILD-INFO.json')
assert build['binary_sha256']=='4f4ae0be93dea7efe9375895db2fd748a54c719a414dc04d547da1b29cfebb03'
with tarfile.open(runtime/'campaign_runner.tar') as archive:
    assert hashlib.sha256(archive.extractfile('campaign_runner').read()).hexdigest()==build['binary_sha256']
assert sha(runtime/'campaign_runner.cpp')=='cbc3a57ea31657eb324e50f1590354000d8e9b773aba4a717451c8c6910adf86'
assert sha(runtime/'genetik-fa0.tar')==build['source_archive_sha256']=='6029c8f35c20a92307230412693d5265c65958425b70f6fccdb222f71af985b1'
assert sha(runtime/'DEPENDENCIES.SHA256')=='ad6bb5e0ccf7af9961901fd0c661658868394dd1896a1f497a901013a24240c2'
assert build['flags']==['-std=c++20','-O0','-DNDEBUG','-fno-fast-math','-ffp-contract=off','-pthread']
assert build['compiler']=='g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0'
assert build['source_revision']==checks[1][2]
assert build['translation_unit']=='campaign_runner.cpp'
search_stage=root/'research/expression_subtree_donor_successor_results_20261212/source/successor_search_stage.py'
assert 'subprocess.Popen' in search_stage.read_text()
runner_files={
    'campaign_runner':build['binary_sha256'],
    'campaign_runner.cpp':sha(runtime/'campaign_runner.cpp'),
    'genetik-fa0.tar':build['source_archive_sha256'],
    'DEPENDENCIES.SHA256':sha(runtime/'DEPENDENCIES.SHA256'),
    'successor_search_stage.py':sha(search_stage),
}
for p in sorted((b/'gate-runs').glob('*-baseline/receipt.json')):
    r=obj(p)
    receipt_files={pathlib.Path(x['path']).name:x['sha256'] for x in r['runtime_files']}
    assert all(receipt_files.get(name)==digest for name,digest in runner_files.items()), p
    assert r['executable_sha256']=='a7d56a8a764faf7bbf5c164055a48fd072be52287bdeb523a9e07b2042f4e7e1'
historical=subprocess.run(['git','show','eed30b677f707a24e75127323fa462a1693bbbe7:research/missed_law_search_diagnosis_20261206/revision_02/binaries/search_adapter'],check=True,stdout=subprocess.PIPE).stdout
assert hashlib.sha256(historical).hexdigest()=='66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f'
for p in sorted((a/'runs').glob('feynman_I_*/receipt.json')):
    assert any(x['sha256']=='66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f' for x in obj(p)['runtime_files'])
print('EXECUTABLES #114 historical blob and six receipts; #123 build info, archived runner/source/dependencies and six receipts: PASS')
print('TOTAL A populations',sum(expect_a.values()),'slots',sum(expect_a.values())*128)
print('TOTAL B populations',sum(expect_b.values()),'committed_slots',total)
PY
```

Per-run counts and timer readings (CPU and elapsed seconds) are the values printed by that script. PR #114 snapshot generations are contiguous from 0; `published_generations` is one less than snapshot/population rows because generation zero is the initialization population. Its `snapshot-commits.jsonl` has one matching durable commit per snapshot. Candidate-output SHA-256 is checked against the receipt output slot. The report's 297 was not a count of best-equation observations in this archive: those are separate diagnostic observations and must not be substituted for population records.

PR #123 lineage has 8,704 rows whose `stage` is `committed`, with 128 committed rows and 128 distinct candidate IDs in every observed population; generations start at zero and the committed population generations are contiguous. The *entire* lineage files contain 26,738 rows across `before_fit`, `scored`, and `committed` stages, but are only captured prefixes. They include additional incomplete terminal-generation events: they are not a complete count of proposals, evaluations, invalids, duplicates, or survivors. The six `selection.json` entries each report `trace_complete=false`, `trace_coverage=captured_committed_prefix_or_incomplete`, `termination_status=runner_cpu_handoff`, `runner_cpu_cap_seconds=104`, and `outer_worker_cpu_cap_seconds=109`; `trace_partial_bytes=0` means the saved prefix ends at a whole-line boundary, not that the trace is complete. Per-run lineage SHA-256 equals `selection.json`'s `trace_sha256`; `trace_complete_lines` equals decompressed line count. The runner was handed off before clean completion (selection process return `-15`). These records establish committed population-slot totals and selected outputs, but not complete within-run lineage or novelty rates.

## Per-run provenance and comparability

| Archive / runs | Protocol source | Execution gate | Archive and run binding | Executable/build provenance | Observed population / trace coverage |
| --- | --- | --- | --- | --- | --- |
| #114 six baseline runs listed above | Protocol source `a877a41…`; `program.json` SHA above | Frozen `execution-gate` artifact hash is verified against `git cat-file blob ecdccfd8…:scripts/research_execution.py` (admission revision), SHA `920a1639…`; `a877a41…` is a negative control with distinct SHA `db9a9f10…` | Individual `runs/<run-id>/receipt.json`, `outputs/candidate_outputs.json`, `capture/snapshots.jsonl`, and `capture/snapshot-commits.jsonl`; each receipt protocol hash matches frozen program | Receipt command uses `taskset -c 0`, Python 3.12 and `bounded_stage.py`; frozen artifact records search adapter SHA `66a84703…` and adapter source SHA `776cfccf…`. Receipt's executable hash is taskset, not the C++ adapter. The archived program/artifact inventory identifies inputs, but does not establish a compiler command line/flags for the actual adapter binary; no flags are inferred. | 297 committed populations / 38,016 slots total, generation zero included; all snapshots/commit rows contiguous and complete for these recorded runs. |
| #123 six baseline arms listed above | `fa0de4b…`; `frozen-program.json` SHA above | Gate receipts bind protocol hash, run ID and gate invocation. Unlike #114, the frozen-program artifact list does not separately identify an execution-gate executable/revision; that provenance is unavailable in this archive and is not inferred from archive date or protocol commit. | Individual `gate-runs/<run-id>/receipt.json`, `captures/<run-id>/selection.json`, and `lineage.jsonl.gz`; receipt protocol hash matches frozen program; decompressed lineage digest matches selection digest. | Receipt command uses Python 3.12 `-B` and frozen `successor_stage.py`; frozen inventory pins `campaign_runner` SHA `4f4ae0be…`, Genetik source tar SHA `6029c8f3…`, and dependency sources. Receipt `executable_sha256` is Python, not the C++ campaign runner. `BUILD-INFO.json`, archived binary bytes, source/dependency hashes and all six receipt runtime-file records establish the runner's recorded build provenance and `-O0` flags; this is not a signed build attestation. | 68 committed populations / 8,704 committed slots total; saved lineage prefixes are incomplete for all six runs. |

Run-level reconciliation below uses receipt `target_cpu_seconds` / charged CPU, target wall, and supervisor CPU. The distinct receipt `cpu_seconds` child-process field is also reported by the audit; it is 85.62–96.30s for #114 and 112.42–113.30s for #123, and must not be conflated with `target_cpu_seconds` (79.37–90.29s and 108.26–108.64s respectively). “Trace” means #114's candidate-output trace record count or #123's decompressed captured lineage line count; these are different event schemas and are not compared as equal work. The archive, protocol and gate provenance for each row are the corresponding frozen records above. Every receipt returned 0 and did not hit its invocation timeout. For #123, that gate-receipt success coexists with the selection record's runner handoff and `process_returncode=-15`. The audit asserts the #114 execution-gate artifact by id, role, path suffix, frozen digest, and historical Git blob at the admission revision; the protocol source revision's gate file is a different digest and serves as a negative control. It also asserts #114 trace dropped count, candidate evaluation trace coverage, snapshot generation continuity, and matching run/generation metadata between snapshots and commit records. The commit schema has no snapshot digest or candidate IDs, so it cannot prove byte-for-byte snapshot-to-commit content correspondence; that specific association remains a provenance limitation. For #123 it asserts each prefix digest/line count, the incomplete/handoff state, runner versus outer caps, successful outer receipt, and that target CPU is within its invocation cap; it does not treat the outer process success as successful search completion.

The following matrix makes the per-run binding explicit. Shared values are repeated via the `shared archive row` reference above; individual receipts/captures provide the run-specific values. For #114, the frozen `execution-gate` artifact is independently verified against its historical Git blob at admission revision `ecdccfd8…`; the frozen protocol's source revision `a877a41…` yields the distinct negative-control digest. They answer different questions: the admission revision identifies the gate implementation that accepted and supervised the protocol, while `source_commit` identifies the Genetik source being investigated. They must not be substituted. PR #123 has a separate runner chain: each baseline receipt `runtime_files` contains the campaign-runner hash, matching archived binary bytes and `BUILD-INFO`; the stage launcher constructs its invocation and uses `subprocess.Popen`. `BUILD-INFO` identifies compiler, translation unit, source archive, dependency manifest and flags. This establishes recorded build provenance, though not a signed compiler attestation or every ambient build input. For #114, exact executable bytes are linked from historical Git blob to all six receipts, but the compile recipe's `-O2` is not proof those externally supplied bytes were built with it.
| Run ID | Protocol source / program SHA | Gate provenance | Archive binding | Executable/build evidence | CPU limit; target_cpu_seconds / charged CPU | Wall limit; target / charged wall | Trace / population |
| --- | --- | --- | --- | --- | --- | --- |
| #114 I.13.12 / 202612061 | a877a41… / 8b58a85… | shared #114 gate 920a163… | successor-r01; receipt/output/snapshot/commit paths | Receipt runtime_files binds adapter SHA 66a84703…; exact compiler flags unknown (the `-O2` CLI test can accept an external binary) | 117s; 88.44 / 96.44 CPU-s | 180s; 110.240 / 113.240 wall-s | 7,684 candidate trace records, zero dropped; 60 populations |
| #114 I.13.12 / 202612062 | same | same | same; run-specific files keyed by run ID | same | 117s; 87.76 / 95.76 CPU-s | 180s; 110.301 / 113.301 wall-s | 5,356; zero dropped; 41 |
| #114 I.13.12 / 202612063 | same | same | same | same | 117s; 87.39 / 95.39 CPU-s | 180s; 110.250 / 113.250 wall-s | 5,701; zero dropped; 44 |
| #114 I.12.11 / 202612061 | same | same | same | same | 117s; 82.94 / 90.94 CPU-s | 180s; 110.234 / 113.234 wall-s | 6,739; zero dropped; 52 |
| #114 I.12.11 / 202612062 | same | same | same | same | 117s; 79.37 / 87.37 CPU-s | 180s; 110.309 / 113.309 wall-s | 6,151; zero dropped; 48 |
| #114 I.12.11 / 202612063 | same | same | same | same | 117s; 90.29 / 98.29 CPU-s | 180s; 110.276 / 113.276 wall-s | 6,771; zero dropped; 52 |
| #123 I.13.12 / 202612061 | fa0de4b… / 5c90b8d… | gate revision unavailable | subtree-donor archive; gate-runs/selection/lineage keyed by run ID | Receipt runtime_files + launcher bind runner 4f4ae0be…; BUILD-INFO says g++13.3, `-O0`, strict-FP flags; source archive and deps hashed | 160s; runner 104s/outer 109s; 108.49 / 116.49 CPU-s | 200s; 104.567 / 107.567 wall-s | 4,005 prefix lines; incomplete handoff; 10 |
| #123 I.13.12 / 202612062 | same | unavailable | same | same | 160s; runner 104s/outer 109s; 108.26 / 116.26 CPU-s | 200s; 104.547 / 107.547 wall-s | 3,645; incomplete handoff; 9 |
| #123 I.13.12 / 202612063 | same | unavailable | same | same | 160s; runner 104s/outer 109s; 108.53 / 116.53 CPU-s | 200s; 104.494 / 107.494 wall-s | 4,227; incomplete handoff; 11 |
| #123 I.12.11 / 202612061 | same | unavailable | same | same | 160s; runner 104s/outer 109s; 108.64 / 116.64 CPU-s | 200s; 104.548 / 107.548 wall-s | 5,445; incomplete handoff; 14 |
| #123 I.12.11 / 202612062 | same | unavailable | same | same | 160s; runner 104s/outer 109s; 108.52 / 116.52 CPU-s | 200s; 104.454 / 107.454 wall-s | 4,697; incomplete handoff; 12 |
| #123 I.12.11 / 202612063 | same | unavailable | same | same | 160s; runner 104s/outer 109s; 108.35 / 116.35 CPU-s | 200s; 104.512 / 107.512 wall-s | 4,719; incomplete handoff; 12 |

| Archive run ID suffix | Populations | Trace records/lines | Target CPU / charged CPU | Target wall / charged wall | Supervisor CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| #114 I.12.11 seed 202612061 | 52 | 6,739 | 82.94 / 90.94 | 110.234 / 113.234 | 5.19 |
| #114 I.12.11 seed 202612062 | 48 | 6,151 | 79.37 / 87.37 | 110.309 / 113.309 | 6.25 |
| #114 I.12.11 seed 202612063 | 52 | 6,771 | 90.29 / 98.29 | 110.276 / 113.276 | 6.01 |
| #114 I.13.12 seed 202612061 | 60 | 7,684 | 88.44 / 96.44 | 110.240 / 113.240 | 5.46 |
| #114 I.13.12 seed 202612062 | 41 | 5,356 | 87.76 / 95.76 | 110.301 / 113.301 | 6.13 |
| #114 I.13.12 seed 202612063 | 44 | 5,701 | 87.39 / 95.39 | 110.250 / 113.250 | 5.69 |
| #123 I.12.11 seed 202612061 | 14 | 5,445 | 108.64 / 116.64 | 104.548 / 107.548 | 4.65 |
| #123 I.12.11 seed 202612062 | 12 | 4,697 | 108.52 / 116.52 | 104.454 / 107.454 | 4.78 |
| #123 I.12.11 seed 202612063 | 12 | 4,719 | 108.35 / 116.35 | 104.512 / 107.512 | 4.73 |
| #123 I.13.12 seed 202612061 | 10 | 4,005 | 108.49 / 116.49 | 104.567 / 107.567 | 4.80 |
| #123 I.13.12 seed 202612062 | 9 | 3,645 | 108.26 / 116.26 | 104.547 / 107.547 | 4.16 |
| #123 I.13.12 seed 202612063 | 11 | 4,227 | 108.53 / 116.53 | 104.494 / 107.494 | 4.77 |

The comparison also has material nonmatching controls. #114 runs use a 117-second per-run worker CPU ceiling and 180-second wall ceiling, taskset CPU 0, and a 971-second campaign CPU / 1,029-second wall budget; receipts show 85.62–96.30 child CPU seconds, 87.37–98.29 charged CPU seconds, and about 113.23–113.31 charged wall seconds per run. #123 baseline arms declare a 104-second runner CPU cap, 109-second outer worker cap, 160-second per-invocation CPU ceiling and 200-second wall ceiling, with 1,607-second campaign CPU / 1,725-second wall budget; receipts show 112.42–113.30 process CPU seconds, 116.26–116.64 charged CPU seconds, and 107.45–107.57 charged wall seconds. Thus #123's runner CPU handoff occurs inside a larger outer allowance. #123 is explicitly `-O0`; #114's exact native executable optimization level is unknown. The runner/adapter commands, trace formats, instrumentation, serialization, and stop semantics differ. Both archives pin Python 3.12 and taskset in their artifact inventories; that commonality does not equalize the search executables or their work.

The paired work differs in reported candidate-call, fitting and loss work as well as commits. #114 per-run outputs report 5,356–7,684 candidate evaluations, 112,703–124,594 fitting-loss attempts, and 49,608–58,186 LM Jacobian evaluations. This indicates fitting is substantial work in those runs; it is not an exclusive CPU attribution. The #123 incomplete prefix cannot supply comparable total call/fitting counts. Neither archive supplies common exclusive stage CPU attribution. #123 has a receipt-to-runtime-file-to-archived-byte-to-build-record chain for the runner and explicit `-O0` flags; #114's exact adapter bytes are linked to receipts, but its actual build flags remain unknown. The chains do not establish equivalent compiler/runtime conditions. Population counts per second would therefore mix different amounts and kinds of work and different capture/stop policies.

## What can and cannot be concluded

The arithmetic `297 / 68 = 4.3676…` compares total observed populations across two six-run groups. It is not a per-run or per-CPU-second throughput ratio. Per-run counts differ substantially; archive B has a smaller population total and shorter elapsed time, but also different worker CPU, fitting/candidate execution details, terminal handoff, executable provenance and instrumentation. A population count measures committed population events, not useful structure exploration, candidate throughput, or equal CPU work. No causal claim that a code change caused a 4.37× regression is supported.

| Uncertainty | Consequence for diagnosis | Discriminating measurement |
| --- | --- | --- |
| Different protocol source commits and executables; #123 explicitly `-O0`, #114 exact binary flags unknown | Optimization is a leading testable explanation for lower observed #123 population count, but cannot explain all of it because work, stops, captures and populations differ | Same-source `-O0` versus `-O2` public-path fixed-work comparison with identical compiler/dependencies and strict FP, then separately compare source revisions if still needed |
| Different worker CPU/wall ceilings and a #123 runner handoff | Work was not run to a common completion boundary | Run equal fixed computational work under the same per-run CPU/wall policy; report worker, supervisor and total process CPU separately |
| #123 trace incomplete for all six arms | Prefixes cannot establish complete proposal, duplicate, novelty, invalidity or survival denominators | Add bounded trace-completeness counters, emit final counters before handoff, and verify exact expected event coverage |
| Capture/serialization paths and instrumentation differ | Trace overhead may alter available search time and observed rates | Paired fixed-work instrumentation-on/off neutrality check, then profiling-disabled throughput comparison |
| Different fitting/candidate work; no common exclusive CPU ledger | Populations per second can reward less work or hide expensive fitting | Measure candidate funnel, rows, fitting/Jacobian/loss attempts, and non-overlapping stage CPU on fixed public-path workloads |
| PR reports' meanings of “population”, “candidate” and “commit” are not a shared counter schema | Labels alone risk denominator mismatch | Reconcile event IDs and generation-zero semantics against one shared schema before calculating any cross-run rate |

## Preserved configuration and mechanism context

The archived #114 plan describes ordinary Genetik settings of population 128, two elites, crossover 0.9, mutation 0.35, grammar `+,-,*,/,sin`, continuous constants on `[-8,8)`, node/depth limits 25/8, ordinary serial LM, and best-seen `PredictionLoss` selection. Its documented fitter limits are 64 objective evaluations, 64 Jacobian evaluations, 64 fitter loss calls, 32 sweeps, 2,048 proposals, and `1e-24` loss tolerance. Candidate-call and training-loss integer limits are effectively unbounded; outer resource caps bind. These are protocol/plan settings, not proof of compiler flags or stage timings.

`fitEveryGenerations` defaults to 1; initialization is generation 0 and is fitted, then positive intervals schedule fits on prospective committed-generation multiples. The [cadence evidence](FITTING_CADENCE_RESULTS.md) reports mixed interval-1 versus interval-4 runtime, work and recovery results and keeps interval 1 as default. Its measured workloads also show why objective/fitting shares cannot be transported across tasks: the 1,000-row prime case attributed about 97.5% of search wall to objective evaluation and about 2.3% to fitting overhead, while a 25-row arithmetic case attributed about 52.3% to objective and 44.5% to fitting. Neither is attribution for these archived runs.

For the pinned #118 PySR path, the archived qualification source, environment lock, and config bind PySR 2.7.2 / SymbolicRegression.jl 2.7.2, Julia 1.10.3, one serial CPU, population 64, `+,-,*,/` and unary `sin`, up to 1,000,000 iterations, size 25/depth 8, BFGS with two restarts, 10,000 optimizer calls and optimization probability 0.14, parsimony zero, precision 64, and `L2DistLoss()` scaled linearly. Constant optimization is enabled. The adapter selects from completed equations by native training loss, then complexity, then lexical equation; requests public predictions and durably writes the export. Candidate counts are not exposed by that adapter. HOF CSV capture with a deadline is distinct from completed `fit()` return/export. A later deadline screen used an internal/outer 110/120-second cap and 104 worker CPU seconds plus supervisor allowance versus archived Genetik's 117 worker CPU seconds; this is a capped screen, not equal-CPU throughput evidence. These claims describe the pinned archived path only, not every PR #118 invocation.

## Cost model and ranked hypotheses

Use the elapsed-time identity `T = startup + variation/selection + candidate preparation + fitting + loss + publication + tracing/diagnostics + other`. Fitting includes its baseline/probe loss calls; ordinary candidate loss includes checked full-row expression evaluation. Keep exclusive CPU attribution separate from inclusive timers to avoid double counting. Count candidate calls, prepared candidates by origin, ordinary/baseline/probe loss attempts and rows, fitter proposals/Jacobians, invalid/throwing calls, changed/unchanged offspring, commits/unpublished attempts, and output work. Per-candidate cost is preparation plus loss-call cost and rows × expression-evaluation cost plus fitting arithmetic; variation and publication add population-boundary work.

Before ranking bottlenecks, reconcile denominator, resource limits and stop boundaries; a population count mistaken for candidate throughput is a unit error, not a bottleneck. The following three are ranked **testable bottleneck hypotheses, not causal findings**:

1. **Optimization level / executable cost.** #123's native runner is recorded as `-O0`; #114's exact executable bytes are verified, but its optimization flags cannot be derived from the CLI test source because it accepts an externally supplied binary. This makes optimization a leading testable explanation for the lower observed #123 population count, with potentially high impact and low-to-medium test complexity. It does not explain the whole population difference: stop boundaries, fitter/workload details, event capture, and incomplete traces differ. Mathematical risk is controlled by fixed-work output/trajectory comparison under strict FP; if trajectories diverge, causal claims narrow to measured fixed-work runtime and the divergence point. Priority: same-source `-O0` / `-O2` comparison.
2. **Candidate evaluation and fitting/Jacobian/loss burden.** Potential impact is high when rows, expression size or fit work are large. Isolation complexity is medium. Mathematical risk arises if cadence or fitting behavior changes search work/trajectory. Measure exclusive stage CPU, rows and fitting attempts at fixed work.
3. **Variation, structure duplicates, allocation/copy, publication and trace I/O.** Impact may matter when objective work is cheap, but current archives do not attribute any observed difference to these costs. Complexity is medium/high because detailed per-event tracing can distort the path. Do not change grammar, deduplicate, cache, or alter population policy before measuring neutral counters and proposal/turnover rates.

## Review challenge and next action

An independent review should challenge the stated hashes and counts against raw bytes; whether generation zero and committed rows are interpreted correctly; whether PR #123's incomplete prefixes are overread; whether protocol, gate, archive and executable provenance remain distinct; whether candidate/fitting/trace costs are omitted or double-counted; whether PySR claims match the pinned path; and whether any causal or normalized conclusion is asserted without equal work and equal resource limits. The next step proposed is the same-source `-O0` versus `-O2` public-path synthetic comparison followed by optimized-build profiling in [SYMBOLIC_THROUGHPUT_PROFILING_PLAN.md](SYMBOLIC_THROUGHPUT_PROFILING_PLAN.md). It was not run and requires normal admission; this diagnosis does not authorize it.
