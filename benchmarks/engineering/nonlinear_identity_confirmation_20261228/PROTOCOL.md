# Prospective nonlinear identity confirmation

This routine synthetic correctness benchmark uses the public C++ fitter in
Genetik 64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8. It changes no production code.
Freeze the study directory and this protocol in Git before any scheduled calls.
The primary execution is local x86-64. An ARM execution of this revision is a
separate portability check. Do not pool hosts or choose one after seeing results.

## Fixed panel

Follow ca5a936766a6b514632fe6f6138c2a64ef62eb9f with fresh streams.
The 240 integer IDs are 96000000 + 40*family + 8*regime + replicate.
In order, families are log/radical, exponential product, sine product,
cosine product, exponential sum and nested. Regimes are dyadic, simple
fraction, decimal, continuous and near-grid. Each has replicates 0 through 7.
The primary panel comprises all 96 dyadic and simple-fraction cases.
The other 144 remain in every retention and cost test. Disjoint 97000000-series
fixtures are for disposable runner tests only. Never refit old IDs 0 and 1.

The C++ fixture source fixes the formulas, variable permutations, draws and
ranges. It replaces the prior stream nonce with 0x829b2da328dcc937. SplitMix64
mixes each new ID with this nonce and distinct tags. The sampling value in
metadata is an intermediate tag. Training, interpolation and exterior points use
streamSeed(id, samplingSeed + offset) with offsets 0, 65536 and 131072.
The other streams specify coefficients and the sign and location of the
near-grid perturbation. See the disjointness test for the five actual stream
inputs per ID. The distribution implementation can vary between C++ libraries.

Use 128 training and 256 points on each assessment split. The log family uses
[0.15,1.6] and the other families use [-0.8,0.8] for training and interpolation.
Exterior samples use [0.02,2.5] and [-1.44,1.44] respectively, excluding the
entire interpolation box. Evaluate boundary probes separately. Generated
coefficients are round-trip doubles. The simple fraction regime uses reduced
denominators through 31 excluding powers of two. Dyadics use sixteenths.
The near-grid regime changes one dyadic by 1e-10.

## Paired decisions and failure rules

Use the strict optimized build in build.sh, serial, one fitNonlinearPair call
per ID, limits {31,8,2}, native unweighted MSE and default fitter options.
The synthetic CLI receives only training rows for solving and scoring proposals.
A returns the original fitted candidate. Z removes negligible offsets.
R proposes the nearest simple fractions with denominators at most 32.
D proposes rounding to hundredths. All use the unchanged proposals.py,
including neutral literal simplifications and radii 1e-14, 1e-12, 1e-10 and
1e-8. Reparse and enforce grammar and limits, training probes, corners and a
relative L2 threshold of 1e-12. Replace on strict improvement in the training
residual norm computed by iterative hypot. Keep the earliest exact tie.
Refusals count as misses in every arm. Never retry or replace an ID.

Record input and executable digests before each fit. Write raw output, error
bytes, exit and times to an exclusive file and sync it before decoding.
Any missing or malformed receipt, unaccounted fit, unexpected status, partial
decision, unscorable output or failed check makes the execution incomplete.
Stop and retain failures. A rejected proposal is an expected decision. No
score stage until all 240 decisions are fixed and replayed from raw responses.
The verification path checks decisions and recomputes assessment without
fitting. A power loss before output persistence may leave only a request.

Each solve has a hard six CPU-second and ten elapsed-second subprocess limit.
Training, scoring and verification each have an outer 600-second elapsed
timeout. Check cumulative parent and reaped child CPU using a 480-second
stop threshold per stage between IDs, with a six-second per-child bound for
solves. Retain all costs including refusals. Project standalone cost as fit
plus A scoring plus the arm's incremental proposal generation, parsing,
selection and child execution, including process launch CPU. Exclude fixture
generation, durability I/O, post-decision replay and assessment from this
specific comparison and report whole-stage timing separately. Also give
child-only CPU for comparison to the earlier screen. Do not sum standalone
arms to measure physical consumption.

## Endpoints

Use the archived restricted canonical forms with exact rational values of
the binary64 literals. Complete key equality is sufficient for real-function
identity within this grammar. On a mismatch seek an interval counterexample.
Keep unresolved cases separate. A match does not establish a unique law or
bitwise arithmetic equivalence. Report all three split errors and bit counts,
boundary validity, complexity, all D losses, R versus D, and every exterior
MSE increase on continuous and near-grid cases. Run four wrong-law controls.

A complete R result qualifies for **further API design only** if all hold.

* At least 16 paired net primary proof wins each against A and Z. Both
  two-sided exact McNemar tests must pass Holm correction at 0.05.
* No A identity lost anywhere, no newly invalid sampled or boundary result,
  and no lost three-split MSE hits at either 1e-24 or 1e-12. Both cutoffs
  must hold separately on each split for their respective hit definitions.
* Aggregate standalone R process CPU at most 1.15 times A, including
  controller work. D is descriptive and cannot rescue a failed criterion.

Keep the previous partial screen separate. No claims of general discovery,
performance against other frameworks or continuous-domain safety follow.
