# Coefficient reconstruction resource contracts

[Results](REPORT.md) · [C++20 prototype](CoefficientReconstruction.hpp) ·
[ARM64 review task](JETSON_TASK.md)

This benchmark-local revision addresses the
[ARM64 source review](https://github.com/karlphillip/Genetik/blob/de26d3da83a215ea636a5f70c283df9c2b68259f/benchmarks/engineering/native_coefficient_portability_results_20261228/SOURCE_REVIEW.md).
The [previous implementation](https://github.com/karlphillip/Genetik/blob/bda31ad0357468ffa5529dd1e2f1eff5be47a441/benchmarks/engineering/native_coefficient_reconstruction_20261228/CoefficientReconstruction.hpp)
and both original schedules remain frozen. No production changes are required.

## Call and ownership

```cpp
#include "CoefficientReconstruction.hpp"

using namespace reconstruction;
Config config{Policy::combined, grammar};
config.maxProposals = 8;
config.maxEvaluations = 100000;
config.maxWorkUnits = 4'000'000;
config.maxEstimatedScratchBytes = 65536;

const auto result = reconstructCoefficients(training, incumbent, config);
const Expression& best = result.replacement
    ? *result.trials[*result.replacement].expression : incumbent;
```

Keep the caller's grammar alive for the lifetime of the configuration.
Constructing a configuration from a temporary grammar is disabled. The
optional cancellation context, problem and expression must remain alive
and unchanged for the synchronous call, except for a concurrent stop
request. The returned trials own their expressions. Keep the result and
original alive while borrowing the chosen expression. If the upstream fit
declines, skip this call.

Only native unweighted MSE problems are supported. The envelope is 1–3
variables, 1–4096 rows, at most 31 nodes, depth 8 and absolute literal
value at most 2. Stricter problem limits apply. Use the grammar's built-in
addition, subtraction, multiplication, sine, cosine, exponential, log and
square root operators. Operator membership is checked. Constant generation
seeds do not restrict fitted values. Custom operators, subclasses and
other objectives are unsupported. The prototype bounds the input grammar
lists before traversal and invokes the native grammar validator.

Each radius (1e-14, 1e-12, 1e-10, 1e-8) starts from the original expression.
Rational proposals have denominators up to 32. Decimal proposals use
hundredths. The combined policy tries rational before decimal. Equal trees
are skipped within each family. Candidates are reparsed and checked against
typed nodes, training rows and finite probes. A replacement must satisfy
the configured relative L2 bound and strictly improve training L2. An exact
tie keeps the earlier choice. Zero tolerance requires zero residual, even
if the sum of squared residuals rounds to zero. A zero target norm admits
only zero residual. The native MSE is recorded for the selected expression.

## Limits and interruption

- `maxProposals` limits retained distinct trials. Zero stops before any
  training work. Values over eight return `invalidConfig`. Smaller limits
  can stop after generating an additional distinct proposal, before storing
  or scoring it. Both proposal attempts and materialization still cost work.
- `maxEvaluations` limits the sum of individually attempted training rows,
  finite probes and native MSE rows. One row can be evaluated twice.
  The native pass reserves its whole row allowance before entry. The counter
  records the actual rows attempted if the pass rejects a prediction early.
- `maxWorkUnits` is a deterministic charge for algorithmic steps, including
  preprocessing. The units are independent of node FLOPs, elapsed time,
  allocator behavior and CPU. Every charged block checks both remaining
  budgets before entry. A failed operation retains its charge. A denied
  block never starts. Fixed-size shape checks and result construction are
  unmetered. The small shape limits bound all arithmetic independently of
  caller allowances.
- `maxEstimatedScratchBytes` gates an estimate. It is not a hard cap on
  total allocation. The payload model includes fixed scratch, four logical
  token buffers, subtree sizes and validation stack, 32 text bytes per node
  and two evaluation stacks. It excludes parser internals, excess capacity,
  allocation headers, stack frames, exception storage and library overhead.
  Retained result payload is reported separately as `retainedNodeBytes`
  for nodes and subtree sizes. The fixed result object and caller inputs
  are separate. See the [allocation probe](allocations.cpp) for empirical
  payload measurements.
- The API polls the cancellation context at each work charge, after the
  native MSE pass and before successful completion. An in-progress native
  `measure()` can finish up to 4096 rows. There is no mid-pass preemption.
  Cancellation and exhaustion discard a provisional replacement and restore
  the original score if available. The final retained trial can have an
  empty score on interruption. Only inspect populated optionals. Allocation
  failures propagate as exceptions.

For the work model let n be incumbent nodes, m the current trial's nodes
and d the input dimension. A symbol in the grammar row refers to its list
size. See [boundary tests](boundaries.cpp) for independent charge arithmetic.

| Operation | Units charged before the operation |
|---|---|
| Grammar validation | 1 + constants + 2 × operators + real exponents + exponents² + negative exponents² |
| Copy and validate incumbent | 1 + n × (2 + operators) |
| Initialize bounds and compute center | 1 + d for each |
| Scan each training row | 1 + 2d |
| Generate one proposal | 1 + n × (1 + n + denominator count), with 32 or 1 denominators |
| Construct, print, reparse and compare | 1 + 68m |
| Each deduplication comparison | 1 + m |
| Predict one row or probe | 1 + d + evaluated node count |
| Native MSE call | 1 + training row count × prediction units, charged in full |

## Reproduce from Git

Start at the new branch's root. The inputs come from pinned Git objects.
Fetching is only needed if those objects are missing locally.

```bash
set -euo pipefail
git fetch origin investigation/nonlinear-pooled-confirmation-20261228 \
    investigation/native-coefficient-reconstruction-20261228 \
    investigation/native-coefficient-portability-results-20261228
cd benchmarks/engineering/coefficient_resource_contracts_20261228
sha256sum --strict -c SHA256SUMS --quiet
timeout 900 bash verify.sh
ASAN_OPTIONS=detect_leaks=0 timeout 480 bash instrumentation.sh "$PWD/../../../build/benchmarks/sanitized"
```

The Release command checks the archived manifests, compiles both headers
against the same tests and replays the reference and native decisions.
It uses a new directory below the worktree's ignored build tree. With a
sparse mirror, an absolute path to the exact ARM64 gzip blob may be passed
to `verify.sh` instead of reading it from the commit. The same SHA-256
check applies. No verification stage dispatches a scheduled fit.
The instrumentation command runs ASan/UBSan and TSan separately. The
allocation probe overrides ordinary C++ allocation functions for testing
and runs only in Release. Standard tools are Bash, GNU core utilities,
Git, Python 3.12 and a strict-FP C++20 compiler on Linux.
