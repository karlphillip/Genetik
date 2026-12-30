# Deterministic output folding, engineering comparison

Base: `8d8663226691bac7a8eb14a7d633790ad85178b2`. This study reuses synthetic outputs. It performs no fitting, evolution, candidate selection, or competitive assessment. No production files or GitHub Actions are needed.

## Question

Do constant-only regions of selected scalar expressions contain enough repeated evaluation work to justify a separate, optional output pass? Removing nodes might not save time if evaluation overhead dominates, or if one-time folding costs more than it saves. Changing a rounded literal can change the real function being represented.

## Fixed inputs

Use all 170 dataset keys in the PR #140 V2 archive, each with its A and B records and **only the corrected C replay**. Recover all 510 selected expressions, grouped by the eight original workloads. Keep the archived input seeds and generator, 128 training rows (512 for Feynman), 512 test rows at seed + 100000, original variable counts, grammar and limits (31 nodes, depth 6, magnitude 2). Separate the previous review's 176 examples from this panel. Test data must never influence folding. Also check the Cartesian product of both domain endpoints, +0 and −0 on each axis as stress probes, including out-of-range zeros. Report failures, never replace outputs.

## Policies

* Original selected expression, unchanged.
* Exact arithmetic only. Replace constant-only +, −, ×, ÷ operations if every nested step is exactly representable and the new literal is admissible. Independently check each collapsed subtree with rational arithmetic over parsed binary64 literals.
* Checked floating point. Fold any valid constant-only operation in the panel grammar using Genetik's native binary64 operation order. This includes elementary functions. Do not equate this with real-function preservation.

All rewrites run once in postfix order after final selection. Do not reorder operators, touch custom callbacks, refit, re-score for selection, mutate inputs, or update RNG, archives or accounting. Use the same literal and expression limits. Map error positions back to the original input. Require matching validity, first failing source node, valid prediction bits, local native training and test MSE, deterministic output, exact serialization round trip and idempotence. Report any difference from saved scores separately.

## Cost comparison

Serial x86-64 strict-FP GCC C++20 with -O3 -DNDEBUG -fno-fast-math -ffp-contract=off, no concurrent builds. Measure process CPU using the native batch loss path on 512-row sets, with a warmup and nine timed rounds, eight full passes per round and cyclic order of the three variants. Keep all 510 expressions, including unchanged ones, equally weighted. Time one-time folding separately in nine alternating rounds of 32 passes over the panel. Report median CPU, paired speedups and ranges. Include an approximate amortization point based on aggregate savings, where positive. Include per-record and per-family node and arithmetic counts. These are evaluation costs only.

Engineering signals of practical interest are zero correctness discrepancies, at least 10% fewer total nodes and at least 1.05× median batch speedup. They guide interpretation on this panel only. The broader floating-point policy remains numerical even if it meets these thresholds. No power analysis or independent discovery claim.

Bound each build to 150 CPU and 200 wall seconds, each ordinary execution to 100 CPU and 130 wall seconds, sanitizer checks to 180 CPU and 240 wall seconds. Limit validation to deterministic synthetic fixtures, the archived inputs and the specified probes. Keep all output isolated.
