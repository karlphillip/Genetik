# Bounded synthetic integration qualification

This is engineering qualification on synthetic substitutes. It does not
contain competitive runs or real assessment observations.

## Corrections exercised

- The real `prepare_program.py` qualification manifest sets
  `qualification=true`. The verifier now accepts the single exact
  `configuration` claim emitted by PySR and PyOperon; if an adapter also emits
  `config`, both values must match. The generated manifest digest was
  `b1b5858ad81db260ab43c2af708225d6b5022d54dda09fdda94bea0b44fa1d4b`.
- The production scorer validates run, training, assessment and receipt
  bindings before mathematical evaluation. The stale assessment loop binding
  is fixed: each score uses the assessment artifact belonging to its run.
- The scorer accepts outer CPU and wall measurements only from completed
  bounded receipts whose candidate output slot hash matches the actual
  candidate file. Adapter timings and initializer status pass through the
  verified receipt into scored rows and aggregation.
- The production preflight scorer intentionally has an empty execution
  receipt list. The execution gate now accepts that empty list only for this
  slot and only with a matching empty hash list. Other empty or malformed
  receipt evidence remains rejected.

## End-to-end results

Disposable protocols exercised the production runner, verifier, scorer and
aggregator under the bounded executor. They ran all five configurations on
historical, recent and Feynman-shaped synthetic data. The historical/recent
miniature report had 10 scored records and 16 direct paired comparisons. The
Feynman-shaped report had 5 scored records and 8 direct paired comparisons.
All 15 candidate exports were verified and independently scored; both reports
completed. Each scored outer CPU value matches its completed execution receipt,
and each receipt hash matches the candidate output artifact. The production
qualification sequence also passed all 255 of 255 exact synthetic bindings.

PySR ran under its scoped 4 GiB per-run address-space cap; the protocol-wide
default remains 512 MiB. Its observed adapter process RSS was approximately
0.9 GiB and its historical/recent/feynman outer elapsed times were within the
198-second nested deadline. PyOperon and Genetik retained the 512 MiB per-run
limit. Genetik configuration C reported a successful initializer on the
historical and Feynman-shaped fixtures and the documented `resource_limit`
fallback on the recent fixture. This is recorded as fallback, not as successful
construction.

The synthetic datasets were distinct between training and assessment, with
nonconstant targets. Stochastic results were treated as successful execution
and correctly scored outputs; their recovery results are not scientific
evidence. The Feynman-shaped engineering target used `x0*x1 + 0.25` only as a
synthetic control. No scientific targets or assessment rows were accessed.

Per-run synthetic measurements are in
[`outputs/bounded-integration-summary.json`](outputs/bounded-integration-summary.json).
The raw temporary executor receipts remain in disposable `/tmp` packages and
are intentionally not published because they contain machine-specific paths.
Across all disposable gate rehearsals for this correction, including the
run-8 adapter replay whose verifier rejected a missing PySR qualification
export, failed fixture and package-layout attempts, the charged engineering
total was 83 invocations, 1,325.056509 CPU seconds, and 1,346.453662 elapsed
seconds. The machine-readable attempt rows sum exactly to these totals. The
first Feynman fixture used CRLF CSV rows; Genetik rejected its header and the
production verifier correctly rejected the missing exports. The corrected LF
fixture then passed the full production path. All of these costs are within
the separate 7,200 CPU-second / 14,400 elapsed-second engineering allowance.

## Qualification limits

The production-generated adapter qualification manifest covers historical and
recent adapters. The separate Feynman-shaped protocol used the same production
stage implementations and generated report but was an engineering runtime
control, not an addition to the scientific matrix. No scientific search was
launched.

This qualification does not activate or replace the canonical continuation.
The existing canonical successor still names its original temporary directory;
its durable append-only relocation and 282-invocation continuation remain
separate work required before campaign activation.
