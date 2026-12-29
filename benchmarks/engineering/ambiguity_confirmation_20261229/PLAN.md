# Prospective engineering check of coefficient ambiguity

Pin this document, the generator, training code and decision rule before
creating any scheduled inputs. Isolated synthetic, noiseless regression
fixtures at `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. No change to
library code or defaults. This is a feasibility decision for a possible
native prototype. No cross-framework or general symbolic claim.

## What is new

The guard was developed after two wrong replacements in a reused panel,
then checked on 513 previously studied inputs. Here we retain the unchanged
structural fitter from [the ninth-start study](https://github.com/karlphillip/Genetik/commit/b32cf3ec94bef77b3789f8ce1feb47e22462dcb8)
and the unchanged `polish.py` and `guard.py` from
[the ambiguity audit](https://github.com/karlphillip/Genetik/commit/75a1887baa50634879120dc8383cfa5177c00b47).
New draws, laws and coordinates are fixed by `generate.py` and `dataset.py`.
No law or model selected from this run will tune a subsequent run on
these inputs.

For each of eight families use 32 independent designs. The first four
revisit sine-cosine products, sine-exponential products, cosine contrast
and square-exponential sums. The other four change the compositions within
the solver dictionary. They combine a sine of a sum with an exponential,
a cosine of a mixed argument with an exponential, a cosine-sine product
with another sine, and a sine-exponential product with a squared variable.
See `laws` for exact syntax and evaluation order.

- IDs 138900000 + 100 times the zero-based family index + index 0..31,
  shuffled once with seed 29120673. Require unseen IDs and training-row
  hashes against `prior.json` covering 1,681 distinct earlier records.
- Primary cases 0..15 draw continuous coefficients. Four families in each
  stratum give 64 familiar and 64 transfer cases. Some familiar equations
  share a slope. Transfer equations use independent parameter draws.
- Controls 16..23 use a fixed grid of simple dyadic coefficients. Cases
  24..31 move coefficient c by one representable step from that grid,
  down on even IDs and up on odd IDs. Evaluate the unchanged-grid law
  on the same inputs only as an offline negative control. Count training
  collisions and selections of this wrong law, including original fits.
- Uniform training box [-0.9,0.9]^3, 128 rows. Independent 256-row
  interpolation, 256 outside that box in [-1.4,1.4]^3 and 27 boundary
  and zero probes. Keep all response bits fixed for portability. The
  stored IDs 82000..82007 belong only to disposable rehearsal.
  Generate once per scheduled panel. Do not retry failed fits.

## Shared policy trace

Fit once with the released nonlinear-pair and reconstruction APIs (B).
Only a residual refusal routes to N, using two single starts and six
pair starts, 128 attempts each. After eight refusals the first of pairs
one to five that exhausted its budget gets up to 128 attempts without
a root bias. N allows 1,152 LM attempts after B. A constant seed of zero
is valid because N has no random draw. Never pass an ID, family, target
expression, assessment or grid flag to either worker.

- O is the resulting incumbent or refusal.
- U uses the existing independent and tied high-precision post-fit search.
  Its unique local coefficient vector must reproduce the 128 training
  outputs including signed zeros. An exact training-bit incumbent stays.
- G (primary) vetoes this change if moving any one proposed literal by
  one binary64 step in the same expression also matches all training bits.
- H (secondary) vetoes for any simultaneous combination of one-step
  changes and any supported multiplication layout. A veto retains O,
  never the alternative. Keep all refusals.

Bind the entire training log before any evaluation. Check selected
expressions with the native Genetik parser and evaluator and crosscheck
the literal algebra with SymPy and interval counterexamples. A restricted
proof means the prior exact-rational canonical forms agree. It does not
require bitwise equality across assessment points. Strict numerical
recovery requires all four split scores finite and each of the first
three MSEs <=1e-24. Report refusals as misses.

## Decision fixed before scheduled fitting

G qualifies for consideration of a native research prototype only if
every condition holds.

1. Complete valid records, input and resource checks, independently
   replayed scan and veto counts. No invalid selected output.
2. At least 16 net additional restricted proofs over O across the 128
   continuous cases, with at least six net in each stratum. For each
   stratum compare G to O using exact two-sided McNemar tests, Holm
   adjusted over the two primary tests, both adjusted p < 0.05.
3. No proof loss or strict-hit loss against O in any of the 256 cases.
   Every changed expression must have a restricted proof, including
   near-grid cases. Report any prior wrong-grid outputs separately.
4. Report H and U on the same endpoints as descriptive checks only.
   Neither can rescue a failed primary decision. No advancement on a
   host replay alone. Report the cost and which cases the veto sacrifices.

## Resource envelope

Run serially with 600 process-tree CPU and 900 elapsed seconds for training.
Each native fit worker allows 3 CPU / 10 elapsed seconds, each postprocessor
8 / 15, with 512 MiB address space per worker. Sum of measured worker
costs per case <=10 CPU seconds. Keep the prior 5 million row checks per
neighborhood, six literals, 27 layouts, 256 stored hits and 19,656 guard
trial ceilings. Separate offline scoring and audit limits of 360 CPU
and 540 elapsed seconds. Builds, disposable tests and validation replay
are separate. Preserve every failure. No sealed data or system changes.
