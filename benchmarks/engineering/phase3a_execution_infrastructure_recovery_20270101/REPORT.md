# Phase 3A execution infrastructure recovery

## Scope and disposition

This is a local engineering correction on top of production main at
`c7783e0a72c19cd7e24ed5de3fe98644dc598429`. It does not alter a frozen
program, canonical ledger, historical evidence, solver implementation, or
search default. No scientific invocation, scoring, assessment, retry, or
aggregation was run. The fixes were tested only with disposable synthetic
fixtures.

## Root cause

The campaign package pins `scripts/bounded_process.py` at
`edf7603fa6c385c303e49270334f589656e68ce069570a3ea2b5cdd63ae31bf8`.
The frozen runtime copy independently hashes to that same value. The
production source at the base revision is the same implementation.

The execution topology is nested:

```text
storage_guard -> research_execution.py run-program
              -> campaign stage_pipeline.py runner
              -> bounded_process.run_bounded_process
              -> solver adapter
```

The outer bounded invocation gives the runner stage a finite CPU hard
limit. The nested supervisor's `_enable_child_subreaper()` attempted to set
its CPU soft limit to the supervisor allocation while setting its hard limit
to infinity. An unprivileged process cannot raise that inherited hard limit.
The nested supervisor therefore failed at `setrlimit()` before reaching the
target `Popen()` call. This is the independently confirmed cause of the
synthetic reproduction and is consistent with the retained campaign records.

The original reproduction used a disposable nested call with a finite outer
CPU hard limit, a target that reads stdin, and a 262,144-byte input. Before
the change it returned `harness_error` with
`supervisor_error: ValueError: not allowed to raise maximum limit`, no inner
return code, zero stdin bytes sent, incomplete input delivery, and no target
output. This was rerun on Jetson from the exact base-commit module: wrapper
exit 0; nested status `harness_error`; exact diagnostic above; `returncode`
null; `stdin_bytes_sent=0`, `stdin_bytes_total=262144`; target CPU 0; no
stdout. The corrected implementation's nested test succeeds with full
262,144-byte delivery under an inherited finite CPU hard limit. Separate
tests verify explicit prelaunch refusal when a request does not fit.

The corrected supervisor keeps the inherited CPU hard limit and changes only
the soft limit after checking that the requested allowance fits. Before
launch, target CPU, address-space, and file-size requests are checked against
the inherited hard limits. The child setup repeats the checks and never
raises those hard limits. Target CPU grace is capped by the inherited hard
ceiling. `RLIMIT_CORE` is lowered to zero. Other inherited resource limits
are left unchanged; this patch does not attempt to enlarge them.

## PR #150 review corrections

The follow-up review identified a final-target fail-stop gap, an adapter
configuration-object mismatch, JSON type coercion, and ambiguous launch
evidence. The corrections are in this existing draft PR. The gate now checks
all authenticated target-runner outputs before admitting the next target and
before admitting verification, scoring, or aggregation. A fatal harness,
unknown runner status, incomplete stdin, unconfirmed target launch, malformed
export, nonzero completed return code, or unbound completed export prevents
the next stage reservation. The campaign verifier independently rejects those
fatal conditions before it can read assessment artifacts; the aggregator
refuses any non-qualified per-run disposition. A genuine target timeout,
target CPU/memory/output limit, or valid native solver refusal remains an
accountable non-recovery outcome.

The runner binds against the C++ adapter's actual schema. `solver` and
`fixture_id` correspond to scheduled method and dataset identity;
`control_id` is bound through the exact training-bundle association and copied
to a separately verified scheduled field; `seed`, configuration identifier,
configuration object, and its canonical digest are checked without coercing
JSON types. The adapter exports `effective_configuration` as an object, which
is now compared directly. The runner consumes the exact authenticated
training-bundle bytes and verifies the digest rather than echoing a supplied
claim. Strict recursive JSON comparison is shared with the research gate's
type-preserving semantics.

The production pipeline and engineering qualifier execute the adapter
directly through `bounded_process` with CPU affinity applied in the child
pre-exec setup. They no longer launch `taskset` as a proxy and label that
launcher as the adapter. Missing executable and invalid affinity are
confirmed prelaunch refusals; a startup interruption stays `unknown` unless
the target PID witness or completed `Popen` path establishes launch. The
qualifier's valid-JSON-then-exit-9 and valid-JSON-then-timeout controls are
rejected for defaults, rescore, repeated-search, and other positive controls.

Strict tests cover JSON boolean/integer/float substitutions, missing
mandatory exports, malformed `candidate_returned`, and boolean/floating-point
return codes. The end-to-end synthetic runner/verifier/scorer/aggregator
regression uses authenticated training-bundle bytes and the native C++ export
shape with object-valued configuration. It includes a mismatched control
association, a fatal final target, a resource-limited target, and an adapter
wrapper that emits valid JSON before exiting 9. The wrapper result has a
valid export and confirmed launch but is rejected by campaign verification
before any assessment stage can be admitted.

The original engineering authorization was 600 process-CPU seconds. The
previous qualification record acknowledges at least 1,048.346 seconds of
measured process-tree CPU across its retained runs, and the total cumulative
CPU remains unknown. This is retained as an overrun and is not retroactively
changed. This follow-up has a separate additional 900 CPU / 1,800 elapsed
second allowance. Its commands, failed attempts, supervisor and monitor CPU,
wall times, and results are recorded in the newly named
`results/qualification-review-corrections-20270101.json`. It does not
include or replace the earlier accounting record.

## Retained operational evidence audit

Read-only inspection of the 120 frozen campaign `candidate_outputs.json`
files found:

| Field | Retained distribution |
| --- | ---: |
| Inner runner disposition `status` | `harness_error`: 120 |
| Inner runner return code | null: 120 |
| Inner stdin complete | false: 120 |
| Inner stdin bytes sent | 0: 120 |
| Inner stdin bytes expected | 10,260–10,559 bytes; 1,255,530 total |
| Adapter stdout | empty: 120 |
| Adapter stderr | empty: 120 |
| `export_parse_error` | `missing_output`: 120 |
| `binding_status` | `not_parseable`: 120 |
| Process-group CPU / sampled RSS | unavailable: 120 |
| Waited child CPU | 0: 120 |
| Inner `harness_diagnostic` field | absent: 120 |

Each outer gate receipt records `status=completed`, `returncode=0`,
`harness_diagnostic=null`, and a completely delivered outer stdin. This is
the pipeline wrapper's successful exit, not a successful nested target.
The aggregate outer runner charge is 395.713499 CPU seconds and
403.65346263116226 elapsed seconds, as recorded in the existing stop report.
The candidate records' inner measurements sum to 10.571378 CPU seconds and
13.485460327 seconds elapsed, but they have no child CPU/RSS evidence.

The retained export omits the nested `harness_diagnostic`, so the exact
`ValueError` is not present per-run for all 120. It is not valid to claim
that the stored records themselves prove that exact exception on every run.
They do prove that all 120 nested calls failed before producing an adapter
export or completing stdin. The original source and independent reproduction
establish why the observed topology fails. The frozen verifier receipt has
empty stdout and a retained `JSONDecodeError` traceback because it parsed
that empty export before classifying the runner failure.

The absence of explicit `target_started` telemetry is another evidence
limitation. In the reproduced failure, source order and zero stdin delivery
show the target `Popen()` was not reached. The historical per-run record has
no such explicit boolean; it must not be reconstructed as a directly
recorded field.

## Corrections

1. `scripts/bounded_process.py` now preserves finite inherited CPU hard
   ceilings, checks supervisor and target requests before launch, and
   rejects incompatible AS/CPU/FSIZE requests with a clear harness error.
   Every result reports `target_launch_status` as `confirmed_not_launched`,
   `confirmed_launched`, or `unknown`. An explicit inherited-limit refusal
   before `Popen` is confirmed not launched. A failed `Popen` attempt is
   conservatively unknown. Outer supervisor failure preserves this status
   from its worker result or PID witness, and uses unknown when launch cannot
   be established.
2. The benchmark-local copy of the frozen stage implementation classifies
   failed/incomplete execution and missing or malformed stdout into
   structured verifier dispositions before attempting JSON parsing.
   Completed exports still require digest and identity verification;
   integrity mismatch remains fatal. Future runner records preserve the
   nested bounded-process `harness_diagnostic` and launch status inside the
   immutable `runner_disposition`. Synthetic adapter records use the same
   fields. A valid completed native refusal remains a non-candidate result.
3. `scripts/research_execution.py` checks authenticated outputs from prior
   campaign runner stages while holding the same ledger lock used for
   reservation. This fail-fast check applies only when both the previous and
   current runner bind a `training_bundle`, which is the Phase 3A per-target
   runner contract. Unknown, incomplete, unbound, or infrastructure-failed
   runner output prevents the next target reservation. Other runner schemas
   retain their previous admission contract. Completed native refusals and
   target-level timeout/resource outcomes remain outcomes and are not
   mislabeled as infrastructure failures.

## Qualification

The bounded-process regressions cover direct and nested execution under
finite inherited CPU hard limits, complete stdin delivery, incompatible
supervisor CPU, target CPU, address-space, and file-size limits, and the
three launch classifications. A disposable synthetic runner executes the
outer bounded stage CLI, production stage runner, and inner bounded harmless
adapter. It checks a successful launch and a nested prelaunch refusal with
the exact diagnostic preserved in candidate output. Verifier CLI tests cover
valid rescore, supervisor failure, incomplete input, missing output,
malformed JSON, native refusal, and stdout digest mismatch. Fail-fast tests
cover authenticated fatal output, missing receipt, malformed or missing
output, valid refusal, target timeout, mixed-schema compatibility, and the
production `run_program()` reservation boundary.

Final applicable suite on ARM64:

```text
python3 -m unittest -v \
  tests/test_bounded_interactive_session.py \
  tests/test_bounded_process_nested_limits.py \
  tests/test_charged_preflight.py \
  tests/test_completed_synthetic_preflight_recovery.py \
  tests/test_phase3a_runtime_verifier_failures.py \
  tests/test_research_execution.py \
  tests/test_research_pipeline_fail_fast.py \
  tests/test_research_program_execution.py \
  tests/test_scientific_pipeline_preflight.py
  239 tests, 2 skips, all non-skipped tests passed

python3 -m unittest -v \
  tests.test_research_program_execution.BoundedProgramExecutionTests.test_pinned_native_cpp_process_uses_the_same_bounded_contract
  1 passed (fixture built with CMake target genetik_research_process_fixture)

python3 scripts/test_branch_lifecycle.py
  10 passed

git diff --check
  passed
```

The native C++ fixture was skipped in the Python-only suite because CTest
normally injects its executable path. It was built locally and that test
passed directly. The remaining skipped test requires a retained predecessor
package for an older three-framework completed-preflight recovery. Pointing
it at the current Phase 3A package stops at the expected predecessor
source-identity check before copying or activating a ledger; these are
different programs. This recovery test is relevant to that older transition,
not the nested runner telemetry. The separate disposable outer-stage/inner-
adapter test exercises the nested topology. No canonical files were changed.

The final full suite test runner reported 382.962 seconds. A separate `/proc`
sampler (100 ms interval) measured 300.600 seconds aggregate process-tree CPU
and 383.945 seconds elapsed. The sampler itself consumed 95.727 CPU seconds;
suite plus sampler therefore used 396.327 CPU seconds as observed. The first
full attempt took 366.172 seconds and had one failure from the over-broad
generic-runner check. Its sampler did not traverse descendants; its aggregate
process-tree CPU remains unknown. Earlier focused runs and the native fixture
build/check also did not capture process-tree CPU. This uncertainty is
retained rather than backfilled. The final passing suite alone fits the
900 CPU-second and 1,800 elapsed-second limits; exact cumulative CPU across
every attempt cannot be certified from the earlier measurements. No C++
solver or scientific process ran.

## Evidence and recovery path

The canonical program remains stopped and unchanged. Its stop report records
125/127 lifetime invocations consumed, 408.502519 charged CPU seconds,
416.741109819 elapsed seconds, and two invocation slots remaining. The
120 failed targets and failed verifier remain charged. No canonical command
was invoked during this task.

Because the frozen scientific package has already started and its exact
ordered target matrix is consumed, this correction cannot be applied in
place and no retry is admissible under its zero-retry protocol. The smallest
governed path is a separate recovery proposal and authorization: preserve
the failed ledger and artifacts, bind corrected runtime source and verifier
as a new immutable successor/continuation only if the existing gate permits
that exact transition, otherwise request an explicit separate program or
recovery protocol decision. The new proposal must retain all prior charges,
record the 120 failed attempts, use fresh run identities for any authorized
replacement work, and re-reconcile cumulative CPU, elapsed, invocation,
storage, and monotonic deadline limits. No authorization or recovery
transition is created by this engineering branch.

## Remaining limitations

- Historical records do not contain the new explicit target launch state or
  nested diagnostic. The retained per-run values must stay absent/unknown;
  this change preserves those values only for future runs. Do not edit
  historical records to backfill them.
- Full recovery of the original 120-case matrix requires a separately
  governed decision; the existing frozen protocol has no permission to
  retry consumed calls.
- Unit qualification was performed on the Jetson Linux ARM64 environment;
  the independently reproduced failure was Linux x86-64. No new hosted CI
  or cross-platform test was run.

## PR #150 review-correction qualification addendum

With GENETIK_BUILD_TESTS=ON and GENETIK_BUILD_EXAMPLES=ON, CMake configured and ctest --show-only=json-v1 generated 177 tests; scripts/check_ci_manifest.py passed. The nested process, verifier, fail-fast, and hardening suites all appear in the portable manifest with explicit labels, so the existing portable CI job will execute them. The first generation correctly exposed four registered tests without category metadata and refused configuration. A separate intentionally incomplete manifest with examples disabled was rejected and was not treated as qualification.

The previously completed final applicable Python suite reported 257 tests: 255 passed, zero failed, and two skipped. The skips are the retained completed-preflight recovery check requiring unavailable predecessor evidence and a native fixture test requiring CTest-injected executable path; the native fixture was separately built and its direct test passed. The suite was not repeated for this addendum because source behavior did not change after it; only CTest category metadata and retained evidence/report text changed.

The final adapter qualification is retained at results/qualification-review-corrections-20270101.jsonl (104 records, 98 bounded invocations; hashes and accounting are in results/qualification-review-corrections-20270101.json). It is bound to the compiled adapter SHA and records target process-tree CPU, supervisor lower-bound, coordinator, elapsed, address-space, and sampled-RSS semantics. It covers the production C++ export shape, with effective_configuration as an object, and the authenticated training-bundle topology. Sampled process-group RSS is not represented as a hard memory limit.

Accounting is preserved without retroactive adjustment. The first 600-CPU-second engineering allowance had a measured minimum of 1,048.346 CPU seconds and unknown cumulative total. The subsequent 900-second allowance measured 902.247272 CPU seconds, an overrun of 2.247272 seconds. For this separately authorized 600 CPU / 1,200 elapsed allowance, the machine-readable summary records tracked command CPU and elapsed consumption, including process-tree and runner-monitor CPU. Orchestration outside the runner was not independently sampled; earlier uncertainties remain. Tracked use is below the 480-second stop threshold and the 600-second ceiling. No canonical package, ledger, scientific invocation, or assessment was touched.

The CMake/CTest commands for this addendum were configuration and manifest-only; no unrelated C++ target was rebuilt. Previously compiled Release adapter and fixture binaries were reused and their identities are included in the qualification evidence.


### Hosted sanitizer follow-up

Both hosted workflow runs for head `bd489104337477da58be15301540896ac25a68b2` completed 176 of 177 CTest tests in each applicable native job. In the GCC 13 minimum and Clang 18 sanitizer jobs, `genetik_repository_hygiene` failed because the nested synthetic runner imported `scripts/bounded_process.py` and wrote `scripts/__pycache__/bounded_process.cpython-312.pyc` into the checkout. The failure appears in both workflow runs `53206976170` and `53206981043`; all other tests in those jobs passed. The adapter test supplied a sanitized environment but omitted `PYTHONDONTWRITEBYTECODE`. The correction is confined to `tests/test_phase3a_runtime_verifier_failures.py`: the fixture now sets `PYTHONDONTWRITEBYTECODE=1` for the nested runner. No production code or execution behavior changed.

After removing only generated local Python cache directories, the affected runtime verifier and repository hygiene tests passed together (2/2); the test also confirmed that no source-tree cache remained. The previous hosted failure is preserved as a failure, not reclassified or retried. The follow-up commit is subject to fresh hosted checks. The old runs are recorded as failed and were not retried. The CTest JSON manifest contains 177 tests and `scripts/check_ci_manifest.py` accepts it; all four Phase 3A regression suites have explicit portable labels.
