# Prospective native coefficient reconstruction comparison

## Native port and frozen decision

The original U comparison was already prospective. Its x86-64 results and
ARM64 portability replay serve only as development references. Test on a
new, disjoint schedule. Preserve the A/R/D/U comparison and all thresholds
below. No trial or class tuning after the first scheduled fit. No production
code, external solver, competitive data or scientific campaign is involved.

N is a separate C++20 postprocessor that takes only training rows and the
original expression. It generates both proposal families anew. It receives
no Python policy decisions, case number, target or held-out rows. The
controller launches N before assessment, stores its typed trials and
selected result in the training ledger, then replays it from the frozen fit.
No fitter output means no N call. N and the Python policies share the same
base fit. Neither the old panel nor any smoke case counts in this decision.

Require all U gates and all three N gates for a positive result.

* N must match every U trial in order, typed operator tree, variable index,
  binary64 literals including sign, radius, source, admission and training
  L2, MSE and relative residual on the same host. Require the same chosen
  tree, source, L2, MSE and fallback decision. Formatting alone is immaterial.
* Require matching independent assessments of N and U on each saved winner,
  including MSE, sample bits, complexity, probes and identity disposition.
* Standalone N process CPU must be at most 1.15 times A, using the same
  measured fit cost plus the directly timed Python call, serialization,
  subprocess and native decision. Report internal C++ CPU separately.
  The child also verifies selected fitness after the timed C++ call.
  No native speedup is required or inferred from CLI costs.

A disagreement is a failed port comparison. A malformed record, failed
native command or incomplete measurement makes the study inconclusive.
Positive results support a separate opt-in API proposal only.

## Scope and threshold for further work

Does a fixed combination of the two training-only coefficient proposals recover
more real-function identities than either alone, without hurting the original
model's numerical fit? This is one serial synthetic engineering benchmark on
x86-64 of the public fitNonlinearPair API from
64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8. The earlier panels and all host replays are excluded. Freeze this directory in Git before any scheduled
fit. Any subsequent platform replay is a portability check only.

U must satisfy **every** condition below to advance to API design.

1. On the 144 primary datasets, at least 16 net additional exact identities
   against each of A, R and D. Count wins, losses and ties on all scheduled
   pairs. Require each two-sided exact McNemar p-value to be ≤ 0.05 after
   Holm correction of the three tests. Use twice the lower binomial tail on
   discordant pairs, capped at 1, with p = 1 for zero discordances.
2. On all 240 datasets, preserve every proved identity from A, R and D.
   Introduce no new sampled or boundary-invalid output versus A. Preserve
   every A numerical hit at 1e-12 and at 1e-24. Each cutoff applies separately
   to MSE on each of training, interpolation and outside-box data.
3. Validate all 48 perturbed targets against the dyadic grid. Require at
   least 32 with a returned fit and at least 32 with an actual unperturbed
   wrong-law proposal in U's trial list. U must never select the corresponding
   unperturbed law under the restricted equality test.
4. Controller-inclusive standalone U CPU must be ≤ 1.15 times A. Publish
   raw costs, observations, all exterior-error increases, invalid cases,
   single-policy comparisons, bitwise results, expression complexity and
   losses. A failure anywhere rules out an integration recommendation.
   A missing fit, failed invocation, incomplete verification, protocol mismatch
   or absent cost makes the comparison inconclusive. A legitimate refusal
   is a miss for every arm.

## Data

IDs are 116000000 + 40*family + 8*regime + replicate. Families in order
are log/radical, exponential product, sine product, cosine product, exponential
sum and nested. Regimes are dyadics, simple fractions, hundredths, continuous
and true near-grid. Eight replicates occupy each cell. The first three
regimes form the primary panel. No earlier training outcomes enter this panel.
Training uses 128 observations. Interpolation and exterior evaluation each
use 256. The log family uses [0.15,1.6] and exterior [0.02,2.5]. The others
use [-0.8,0.8] and exterior [-1.44,1.44]. Reject exterior rows contained
in the inner box. Retain all original sampling modes, operator families,
input permutations and the fixed log/radical shifts.

fixtures.cpp specifies the generator byte for byte. Coefficients and samples
use distinct SplitMix-derived mt19937_64 streams and nonce 0x2abd6163c8302ad3.
The point generator mixes the sampling tag a second time with the case ID
and offsets 0, 65536, 131072. The test suite checks all 1,200 streams for
collisions with earlier schedules and the new 117000000-series smoke fixtures.
Library distribution implementations may differ across hosts.

Draw dyadics as integers 5 through 14 over 16. The near-grid branch starts
from those same allowable values, then shifts exactly one free coefficient
by either +1e-10 or -1e-10. Check the actual round-trip target literals after
decision freeze. Simple fractions are reduced, in [0.3,0.9], with denominators
3 through 31 excluding powers of two. Hundredths span 0.31 to 0.89.
Continuous values span 0.3 to 0.9.

## Algorithm and accounting

One strict-FP optimized public fit per new ID on training data, limits {31,8,2},
native MSE and default fitter options. Save the raw response and timings
before parsing. No retries, substitutions or removal of failed IDs.

* A retains the fitted expression.
* R generates nearby rational approximations with denominators ≤ 32.
* D rounds to two decimal places.
* U starts from A and tests all R proposals followed by all D proposals.
  Each sequence is independently generated from the same unaltered A.
  No chaining, reuse of control scores, target access, or cross-policy
  deduplication. Use the archived proposals.py exactly, including within-policy
  deduplication, removal of literal zero offsets and increasing radii 1e-14,
  1e-12, 1e-10, 1e-8.

Reparse every candidate. Check allowed grammar, limits, valid finite
training predictions and training-derived boundary probes. Require relative
L2 residual ≤ 1e-12 and strictly lower training L2 than the incumbent, with
iterative hypot and no tie tolerance. Preserve the earliest exact tie.
Do not score targets, intervals or held-out rows until all 240 decisions
are frozen and replayed from their original receipts. A second verification
must reproduce the assessments and summary byte for byte without refitting.

Each policy runs its own baseline evaluation, proposal generation, selection
and native validation. Measure each complete policy call directly, including
Python controller and subprocess CPU. Standalone cost is actual shared fit
CPU plus that arm's live CPU. Physical CPU charges the common fit only once.
Fixture generation, persistent logging and later verification are outside
the standalone comparison. Report whole-stage times separately. Bound each
fit to six CPU seconds and ten elapsed seconds. Check a 480 process-tree
CPU-second stop between IDs in each stage and apply a 600-second outer
elapsed timeout per stage.

## Meaning of a proof

Complete canonical key equality for the supported grammar proves equality as
real functions on the common domain, with each parsed double representing
its exact rational value. Disprove a mismatch only with a disjoint interval
witness, otherwise label it unresolved. Independently cross-check positive
cases with a smaller algebraic rule set. Record binary64 agreement separately.
Finite samples do not establish uniqueness, equivalence in binary64, behavior
on noisy data, general discovery or comparative framework performance.
