# Frozen analytic-intercept experiment

## Question and scope

Compare the archived first-eight-start policy N with policy P on exactly the 241 `ninth` cases from the pinned coefficient-ambiguity audit. No equations, datasets, starts, targets, family labels, archive winners, attribution labels, or assessment rows are provided to either native training worker. Policy P changes only the treatment of the root additive intercept for the eight ordinary starts. The optional ninth start is the original unprofiled fit.

The 241 rows are separated into the 192 `ordinary` cases, 32 `stress` cases, 13 `regression` cases, and four `legacy` cases. No later confirmation records are included.

## P mathematical specification

For each fixed ordinary start, write its model as `g(x; theta) + b` and fit only `theta` with the existing bounded LM implementation. On each training residual evaluation, compute

```
b(theta) = clamp(mean(y - g(x; theta)), -2, 2)
r_i(theta) = g(x_i; theta) + b(theta) - y_i
```

For an interior bias, each Jacobian column is centered over the 128 training rows: `J_ij = dg_i/dtheta_j - mean_i(dg_i/dtheta_j)`. When the bias is at or outside either bound, including exact equality at a bound, the bias is clipped and the Jacobian is uncentered. All remaining parameters use the original bounds, initial values, public checked expression derivatives, objective, gradient tolerance, solver and loss-attempt ceiling. Restore the root additive constant at the last accepted LM point, re-evaluate with the normal Genetik expression evaluator, and run the same coefficient reconstruction/admission step as N. The final model is selected only by the unchanged training `L2` ordering, preserving the first candidate on exact ties.

P checks the allowance before each extra profile pass. Work charged includes the training residual sum, division and negation, adding the bias to every residual, and—only for an interior Jacobian—the per-column sums/divisions and per-row centering. If the remaining callback allowance cannot cover the next pass, P stops before performing that pass and returns the ordinary start as the fit fallback. Counter and size arithmetic is checked.

After eight refusals, both arms independently apply N's conditional retry: the first capped pair among slots 3--7, with 128 attempts and the existing 1,152 aggregate per-arm ceiling. This ninth fit uses the original fitter and omits the intercept in both arms. No baseline rescue or extra start is added.

## Frozen measurements and criteria

- 241 paired archived datasets, sorted by case ID.
- The run order alternates by sorted index: N/P for even, P/N for odd.
- The saved per-case seed and exact training bytes are validated against the pinned archive before the worker receives only the 128-row training input.
- Each ordinary fit has at most 128 LM objective/loss attempts. Each policy has at most 1,152 attempts per case, including a conditional ninth fit.
- One CPU child at a time; each child has 3 CPU seconds, 10 elapsed seconds, and a 512 MiB address-space cap. Scheduled fit workers have a 600 CPU-second and 900 elapsed-second ceiling. No fit retries.
- The native worker records its own `getrusage(RUSAGE_SELF).ru_maxrss` at exit so per-case peak RSS is not inferred from the Python parent's cumulative child high-water mark.
- Strict compilation: C++20, `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic -Werror`.
- Decisions are frozen before assessment. Assessment uses the saved training, interpolation, outside-box and boundary rows. A strict numerical hit is finite on all four splits and has train, interpolation, and outside MSE at most `1e-24`.
- Mathematical identity uses the pinned restricted exact-rational checker. Nonidentical outputs are passed to the pinned interval counterexample checker. A counterexample disproves identity; failure to find one is unresolved. Numerical agreement never proves identity.
- Suggested feasibility gate, unchanged from the handoff: at least four net additional strict hits on genuine nonzero-offset targets within the 192 ordinary cases; positive net restricted proofs there; no N proof or strict hit lost across all 241; no newly invalid output or budget breach; and total P/N process CPU no greater than 1.15. Results remain exploratory even if the gate passes.

## Frozen sources

- Production headers: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- N implementation/archive: `b32cf3ec94bef77b3789f8ce1feb47e22462dcb8`.
- Attribution and audit inputs: `51d63717bf90852e37ee81333d1177252eb7b746`.
- Restricted checker and audit inputs: `75a1887baa50634879120dc8383cfa5177c00b47`.
- Independent witness implementation and split inputs: the pinned N source plus the audit `inputs.json` source bindings.

The target-to-training-row loader, native training worker and scorer are separate commands. `train.py` reads only the frozen schedule and generated training-row files. `score.py` runs only after the fit JSONL is closed and hashes the training artifact before regenerating assessment splits.
