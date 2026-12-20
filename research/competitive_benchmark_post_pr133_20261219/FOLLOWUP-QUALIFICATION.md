# PR #136 follow-up qualification

This engineering qualification uses synthetic training and assessment data
only. No competitive searches or assessment rows were accessed. Raw outputs
are preserved outside the checkout under
`Genetik-data/research-runs/competitive-benchmark-post-pr133-20261219/`.

## Corrected pipeline

The production stage entrypoints were replayed against a disposable copy of
the retained predecessor fixtures. The result is `255/255` exact run bindings
through `runner -> verifier -> scorer -> aggregator`; training and assessment
fixtures are distinct. The replay verifies the predecessor package was
unchanged. Its report is in `engineering-preflight-replay-12/`.

The corrected assessment path binds candidate and receipt identity, protocol
seed, mapped framework seed, configuration, framework, training artifact and
hash. Receipt output hashes and assessment hashes are integrity checks, not
mathematical-failure classifications. Process-tree CPU, charged CPU, elapsed
time, adapter CPU, startup/search/export timings and initializer fallback
reach the production aggregate. It includes direct B/C comparisons with
PySR and PyOperon. Missing, timed-out, invalid, inconsistent, infrastructure,
and integrity outcomes remain separate.

Regression coverage exercises the actual `pipeline_stage.py` CLI and
production aggregation path, including missing exports, timeout without an
expression, incorrect identity/seed/configuration, unexpected identities,
assessment hash mismatch, receipt/output binding, and timing aggregation.
All 35 source tests pass, including the outer-supervisor timeout regression.

## Actual bounded adapter qualification

The production runner, verifier, scorer and aggregator ran via
`scripts/bounded_process.py`, with one allowed CPU, the production adapter
environment, child process-group supervision, output capture and resource
accounting. The qualification exercised real stochastic searches using
synthetic 128-row historical and recent inputs and 512-row, five-variable
Feynman-shaped inputs. Assessment fixtures were separate. All 15 adapter
searches exported equations, passed independent training evaluation and were
scored; all 21 bounded pipeline stages completed. Three known-equation
controls also scored exactly. Total measured process-tree CPU was 507.245 s
and elapsed time was 612.007 s. Full run records are in
`engineering-qualification-11/qualification-report.json`.

| Fixture schema | Genetik A | Genetik B | Genetik C | PySR | PyOperon |
| --- | --- | --- | --- | --- | --- |
| Historical, 1 variable, 128 rows | verified | verified | verified; construction succeeded, 2 expressions | verified | verified |
| Recent, 2 variables, 128 rows | verified | verified | verified; resource fallback, 0 expressions | verified | verified |
| Feynman-shaped, 5 variables, 512 rows | verified | verified | verified; resource fallback, 0 expressions | verified | verified |

Observed per-search costs were 0.63–5.04 CPU seconds and 0.83–5.96 elapsed
seconds for Genetik; 42.07–47.08 CPU seconds and 55.20–55.85 elapsed seconds
for PyOperon; and 103.55–109.33 CPU seconds and 127.40–146.94 elapsed seconds
for PySR. Julia/PySR startup and compilation are included in these outer
measurements; the adapter's own search/fitting and export phases are retained
separately. The 52-second search setting was unchanged. These observations
support the proposed 30/40, 65/90 and 135/205 per-search CPU/wall reservations,
with nested adapter deadlines 36, 83 and 198 seconds respectively.

### Memory blocker

The frozen 512 MiB `RLIMIT_AS` was tested first and fails PySR before search:
Julia cannot map `lib/julia/sys.so`. PySR succeeds under the same bounded
executor with a 4 GiB address-space cap and the qualified 8-second supervisor
CPU allowance; 4 GiB with the lower 3-second supervisor allowance still
fails. This demonstrates that 512 MiB is incompatible with the pinned
Python/Julia runtime. The outer coordinator's
effective ceiling is also hard-coded to 512 MiB in
`scripts/scientific_pipeline_preflight.py`; a protocol alone cannot raise it.
The 4 GiB qualification is diagnostic evidence, not authority to change the
frozen gate or campaign memory policy. The campaign therefore remains blocked
until a narrowly reviewed memory-policy continuation is approved and qualified.

## Constructive initializer fallback

PR #133's initializer remains unchanged. Its default preflight cap is
64 MiB (`maximumFeatureBytes`); it rejects larger estimates before feature
allocation, returning the normal bounded fallback. With the production six
node/four depth enumeration and actual grammar families:

| Schema | Feature templates | Estimated feature workspace | Estimated work | Outcome |
| --- | ---: | ---: | ---: | --- |
| Historical, 1 variable | 1,752 | 12,558,336 bytes | 1,133,544 | within count, memory and work limits |
| Recent, 2 variables | 42,408 | 303,980,544 bytes | 27,437,976 | exceeds 64 MiB feature-memory cap |
| Feynman-shaped, 5 variables | 43,368 | 710,541,312 bytes | 61,365,720 | exceeds 64 MiB feature-memory cap |

The latter feature counts are below the 100,000 enumeration cap and the work
estimates are below 100,000,000; the 64 MiB memory estimate is the binding
limit. Thus C construction was active only for the historical fixture in
this qualification. This was diagnosed without changing its reviewed
scientific settings.

## Proposed reservation arithmetic

The full matrix remains 255 scientific searches, 15 existing preflight
reservations, and 3 final verification/scoring/aggregation reservations:
273 prospective invocations plus 9 already reserved/charged equals the
authorized lifetime ceiling of 282. No search is removed.

Using the proposed outer bounds and measured supervisor allowances (3 CPU
seconds for Genetik; 8 for PySR and PyOperon), plus 3 seconds of wall
supervision per invocation:

| Accounting | CPU seconds | Elapsed seconds | Invocations |
| --- | ---: | ---: | ---: |
| Full planned reservations, including required per-framework preflight | 17,556 | 23,891 | 273 |
| Historical charges already in ledger | 29.462596 | 31.128899 | 9 |
| Cumulative | **17,585.462596** | **23,922.128899** | **282** |
| Ceiling | 18,000 | 25,200 | 282 |
| Remaining margin | 414.537404 | 1,277.871101 | 0 |

Using the default 3-second supervisor CPU allowance for the long PySR and
PyOperon runs would save 530 CPU-seconds but failed qualification. The
8-second allowance is required by observed startup/import and monitoring cost.
No additional 230 wall seconds are needed beyond the per-run outer envelope;
the 23,922.128899 total includes the longer preflight adapter reservations
and the nine prior actual charges. This is feasible on CPU, wall time and
invocation arithmetic, subject to the unresolved 512 MiB address-space gate.

## Evidence custody and execution readiness

The canonical `/tmp/dry-recovery-check` package and its persistent
`activated-recovery-r1-snapshot` are byte-identical for the protocol digest,
program and successor record. The successor remains bound to protocol digest
`85c976c33c7f73da77fcbeb7248ad9cf6f2702187fb8c2458bc39bd9d1db4005`; the
canonical process ledger head is
`153cd3ab79f5b120354a7dc883c8294e8c5167f1d57370f8569ad05ba37a62d0`.
The process ledger remains unchanged at 9 reservations, 29.462596 CPU seconds
and 31.128899 elapsed seconds, with no pending reservation. It has no active
monotonic deadline (`overall_start_monotonic_ns` is unset).

The live ledger capacity is still 277, leaving 268 invocations after the nine
prior reservations. The unchanged matrix needs 273 future invocations, so the
exact continuation requires the already-authorized one-shot append-only
capacity extension from 277 to 282; that extension has not been applied. The
prospective deadline must be opened only by the approved continuation after
its storage and protocol identities are fixed; there is no prior active
deadline to reset.

The durable snapshot is byte-identical but the approved successor still
points to `/tmp/dry-recovery-check`. The execution gate has no general
package-path reconciliation transition for this active state. A narrowly
reviewed append-only successor must bind the persistent snapshot under
`Genetik-data/research-runs/competitive-benchmark-post-pr133-20261219/`, all
current receipt/output evidence, the exact ledger head, unchanged nine
charges, and the revised protocol digest. Do not edit the live package or
ledger to make that relocation.

No canonical recovery, capacity extension, activation, campaign reservation
or assessment access occurred.

This is not yet execution-ready: the live gate requires the exact 512 MiB
address-space cap and the actual PySR qualification proves it insufficient.
The current execution-gate policy also fixes the effective coordinator
address-space ceiling at 512 MiB. A durable successor directory and ledger
reconciliation cannot be activated by editing the old package; they require
an independently reviewed append-only transition binding the durable
snapshot, current ledger head, unchanged nine charges, revised protocol hash,
and the exact 273-run plan. Keep the canonical package and temporary evidence
untouched until that transition is available.
