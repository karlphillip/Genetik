# Retain the incumbent and profile one failed start

This is a post-hoc engineering audit of the published [ARM64 intercept study](https://github.com/karlphillip/Genetik/tree/96f52b6b03299b4dd7035abe90a74f471785b77e/benchmarks/engineering/guarded_intercept_20261230) and a benchmark-only worker for a future test. **The original acceptance failure stands.** The proposed worker has run only on disposable controls. The 241-case results below reuse recorded trials. No new scheduled fit, training set or assessment was generated.

## What failed in the original comparison

Profiling the root intercept everywhere (P) gave more strict hits than the original policy (N) and used less measured CPU. Two genuine-offset identities recovered by N, 135900410 and 135900614, became refusals. For 135900019 and 135900047, P returned models with outside-box MSE of 2.087e-24 and 1.993e-24, respectively. All four N winners came from the first eight fits. Changing the ninth start alone would leave these losses unexplained.

## A bounded alternative

Run N unchanged, including its conditional ninth start. **Always keep an admitted N expression.** After a refusal, require at least 128 remaining loss attempts. Among the original eight starts that consumed 128 attempts, take the smallest finite post-reconstruction relative training residual, breaking ties by original slot. Use the original affine seed for one profiled fit, never the coefficients at the stalled endpoint. Apply the same reconstruction and admission tests. This is S. The matched control U chooses uniformly among the same eligible starts with the same allowance.

The policy can execute a tenth fit. The maximum stays at 128 attempts per fit and 1,152 attempts per case. The extra fit has its own reconstruction, derivative and arithmetic costs. This is a new allocation of starts and work. A naive full P run after every N refusal would exceed 1,152 attempts in 71 of 75 refusals.

| Historical outcome | N observed | P observed | S offline replay |
|---|---:|---:|---:|
| Returned | 166 | 184 | 178 |
| Strict numerical hits | 166 | 182 | 178 |
| Restricted identity proofs | 129 | 146 | 140 |
| Lost N strict hits / proofs | 0 / 0 | 4 / 2 | 0 / 0 |
| Strict hits on 64 ordinary genuine-offset cases | 36 | 44 | 43 |
| Total LM attempts | 181,399 | 173,022 | 187,464 |
| Total fit starts | 2,059 | 2,010 | 2,111 |
| ARM64 process CPU, seconds | 58.48 | 39.92 | unmeasured |

Of the 75 refusals, 14 had insufficient headroom. Nine more had no eligible start. S tries one fit on the remaining 52 cases and uses another 6,065 attempts (+3.34%). In 48 of the 52, this would be the tenth fit. **The CPU cost of S remains unknown.** P's observed CPU reduction cannot be transferred to S.

All 12 extra hits are in the 192 ordinary cases. They comprise five nonlinear products, three biased products and four sine-offset models. Eleven have restricted proofs. The exception, 135900415, has an interval counterexample. There were no gains in the enriched stress set, regression controls or legacy cases. S also keeps N's approximate incumbent on 135900142, where P alone produced a proof. This policy deliberately gives up opportunities to improve already accepted fits.

Enumerating the uniform choice over the recorded eligible slots gives an expected 89/30 (2.97) additional strict hits and 163/60 (2.72) additional proofs. These are exact conditional expectations under a uniform draw on this archive. There was no live U comparison. S captured every available strict success among these eligible trials. That optimistic result is especially susceptible to selection bias. The audit explored alternatives including original order, pair-first order, affine or tangent ranking, uncapped residual ranking, and longer retries. A disjoint test should decide whether the pattern holds up.

## Evidence and limits

- [Per-case reconstruction](derived/cases.csv) and [totals](derived/summary.json). The CSV uses one-based source slots. Worker route records use zero-based slots. No held-out score or family enters the selection rule.
- The script verifies source digests, training and scoring associations, identical start expressions and order, attempt accounting and winner binding. It chooses the slot using N alone. A successful P trial is reused only when its expression matches an independently scored archived P winner. For the uniform expectation all eligible admitted alternatives must have this binding too.
- Strict success requires finite scores on four splits and MSE at most 1e-24 for training, interpolation and outside-box inputs. The restricted checker compares exact rational interpretations of parsed constants within its supported algebra. It makes no claim of bitwise execution equality.
- Independently replaying the source analysis in this workspace reproduced the published per-case and witness files byte-for-byte. The only differing summary field was analysis resource usage. The 12 new hits in S are hypothetical changes relative to N on those same observations. The analysis provides no fresh generalization estimate.
- Genetik source and public behavior are unchanged. The guard proposed in PR #146 is outside this comparison. The N policy and the added fit use the previously released `reconstructCoefficients()`.

## Reproduce from Git

Use a separate checkout of this branch with Git, Bash, GNU patch, a C++20 compiler, Python 3.12 and SymPy. All inputs are published. The two fetches make the corresponding Git objects available. The scripts use the exact revisions even if a branch moves. Start at the repository root.

```bash
set -euo pipefail
git fetch --no-tags origin refs/heads/investigation/guarded-upstream-intercept-20261230
git fetch --no-tags origin refs/heads/investigation/coefficient-ambiguity-20261229
d=benchmarks/engineering/intercept_preservation_20261230
tmp=$(mktemp -d)
bash "$d/build.sh" "$tmp/build"
python3 -B "$d/smoke.py" "$tmp/build"
python3 -B "$d/replay.py" "$tmp/build/selector_test" "$tmp/replay"
diff -r "$d/derived" "$tmp/replay"
python3 -B "$d/schedule.py" > "$tmp/proposed.json"
echo "a12465744f9075d2e33ef9e0eadcc4add0ae1b8f9b3d468bcc343e8ce5fa2b4d  $tmp/proposed.json" | sha256sum --strict -c -
```

The build extracts the 98 Genetik files at `7f9e845780d1c9442822dccf1d1a2b0dedd38aab` and applies [the worker patch](worker.patch) in scratch. The released search and both archived sources remain untouched. The audit uses the archived algebra and labels from the intercept and [ambiguity](https://github.com/karlphillip/Genetik/tree/75a1887baa50634879120dc8383cfa5177c00b47/benchmarks/engineering/coefficient_ambiguity_20261229) studies. No archiving of private paths or training rows is required.

On x86-64 GCC 14.2 the Release worker contracts and selector tests passed, including every eligibility mask and all 840 draws. All 241 C++ ranked choices matched the independent Python calculation. The separate smoke test used only the original 18 disposable IDs 72000–72017. Across 72 N/P/S/U calls, the 36 hybrid calls preserved their baseline prefixes. They exercised 24 keeps, eight extra fits and four skips. Every extra trial matched its corresponding P trial. ASan/UBSan selector and native worker contracts passed with leak detection disabled. LeakSanitizer could not operate under the traced environment. The full historical hybrid was never run.

See [the proposed Jetson comparison](JETSON_TASK.md) before considering any integration.
