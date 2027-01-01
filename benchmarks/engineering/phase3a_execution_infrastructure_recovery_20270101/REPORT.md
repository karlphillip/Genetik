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
2. The benchmark-local copy of the frozen stage implementation classifies
   failed/incomplete execution and missing or malformed stdout into
   structured verifier dispositions before attempting JSON parsing.
   Completed exports still require digest and identity verification;
   integrity mismatch remains fatal. A valid completed native refusal
   remains a non-candidate result.
3. `scripts/research_execution.py` checks authenticated outputs from prior
   campaign runner stages while holding the same ledger lock used for
   reservation. Unknown, incomplete, unbound, or infrastructure-failed
   runner output prevents the next runner reservation. Completed native
   refusals and target-level timeout/resource outcomes remain outcomes and
   are not mislabeled as infrastructure failures.

## Qualification

The bounded-process regressions cover direct execution, nested execution
under a finite inherited CPU hard limit, full stdin delivery, and
incompatible supervisor CPU, target CPU, address-space, and file-size
ceilings. Verifier CLI tests cover valid rescore, supervisor failure,
incomplete input, missing output, malformed JSON, native refusal, and stdout
digest mismatch. Fail-fast tests cover authenticated fatal output, missing
receipt, malformed or missing output, valid refusal, target timeout, and
non-campaign calls. The production `run_program()` test creates a
receipt-bound prior fatal runner output, calls the real gate entry point,
and asserts the next reservation count is unchanged.

Validation run on ARM64:

```text
python3 -m unittest -v \
  tests/test_bounded_process_nested_limits.py \
  tests/test_phase3a_runtime_verifier_failures.py \
  tests/test_research_pipeline_fail_fast.py
  20 tests passed in 2.706 seconds

python3 -m unittest -v \
  tests/test_research_execution.py \
  tests/test_research_program_execution.py \
  tests/test_bounded_process_nested_limits.py \
  tests/test_phase3a_runtime_verifier_failures.py \
  tests/test_research_pipeline_fail_fast.py
  160 tests passed, 1 skipped (before the final production-boundary
  regression was added)

python3 scripts/test_branch_lifecycle.py
  10 tests passed

git diff --check
  passed
```

The combined execution-gate suite reported 303.635 seconds of test elapsed
time and completed before the final test-only admission regression was
added. The final focused three-file regression run reported 2.706 seconds.
The earlier `test_research_program_execution.py` run reported 102.463
seconds and is a subset of the combined suite, so timings are not summed.
The branch-lifecycle checks took 2.079 seconds. The test runner did not
capture aggregate process-tree CPU, so this report does not present a
fabricated CPU total. No C++ compilation or scientific process occurred.
The authorized engineering ceilings were 600 CPU seconds and 1,200 elapsed
seconds; observed elapsed duration was well below the elapsed ceiling.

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

- The historical target executable-start event is not explicitly recorded.
- The nested diagnostic string was dropped from the historical candidate
  output, preventing exact per-run exception attribution.
- Full recovery of the original 120-case matrix requires a separately
  governed decision; the existing frozen protocol has no permission to
  retry consumed calls.
- Unit qualification was performed on the Jetson Linux ARM64 environment;
  the independently reproduced failure was Linux x86-64. No new hosted CI
  or cross-platform test was run.
