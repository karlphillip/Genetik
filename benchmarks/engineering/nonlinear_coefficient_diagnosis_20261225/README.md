# What separates a nonlinear fit from an equation?

This offline analysis uses the [published continuation](https://github.com/karlphillip/Genetik/tree/518dbb1853c9598e67c26af2b73f223f7b995955/benchmarks/engineering/nonlinear_confirmation_continuation_20261224) and the original settings on main at 28e9be6b5f930e6ea876e6fa4800df934cc769fb. It leaves the frozen study and its inconclusive formal disposition intact.

## Findings

The archive contains 79 primary pairs. Full-pool SdivScale wins 46, loses zero and ties 33. The scheduled count adds the retained 2026129401 operational failure as one further tie. The 60 full-pool and 14 top-32 numerical hits all also pass **1e-18** on all three recorded splits. The stricter thresholds below are descriptive, chosen after the experiment.

| Full-pool family | Observed | Joint hits at 1e-12 | All three at 1e-20 | All three at 1e-24 | All three at 1e-28 |
|---|---:|---:|---:|---:|---:|
| Log/radical | 39 | 38 | 35 | 4 | 0 |
| Exponential product | 40 | 22 | 16 | 0 | 0 |

All 158 primary expressions have stored disjoint enclosures. Low error on samples coexists with a concrete discrepancy from the generating law. The fixed-work and capped primary expressions match for each arm on every observed ID.

**38 log/radical hits** fit the template a log(x0 + u) + b sqrt(x1 + v) + c after real-arithmetic normalization. All 38 have their largest absolute parameter error in v, the square-root shift. The median of that maximum error is 2.54e-9. Even the smallest maximum error is 4.51e-11. The eight successful top-32 expressions show the same pattern. A plausible explanation is partial compensation among shift, weight and intercept on the observed domain. The archive cannot separate conditioning from early termination.

**21 exponential-product hits** fit the template a exp(b x0 x1) + c sin(d x2) + e with an extra free bias. All 21 retain a nonzero e where the target has zero. Median absolute bias is 2.95e-10. The median largest parameter error is 4.02e-10. The largest error is the exponential rate in 13 cases, exponential weight in seven and sine weight in one. Never force the bias to zero from knowledge of the target.

**One further exponential-product hit has a domain defect.** In 2026129513 the exponential argument contains (-1.4476115656453814 * x0) / ((-2.0) / x1). Its worst recorded split MSE is 6.28e-23. At the origin, the target evaluates to 0.77056355150161271 and Genetik rejects the inner division. The included C++ regression checks both signs of zero and a regular point. Replacing the quotient by a product extends the domain and changes floating-point operations. It cannot certify the returned tree. The same zero-denominator check flagged two misses, one per arm. This finding does not change the original sampled scores.

**Next test.** Of 158 attempted full-pool fits, 114 stopped at the gradient tolerance, including 71 of 78 log/radical fits. Those are aggregate stops including unsuccessful starts. We cannot assign all of them to winners. The pinned probe uses the LM defaults of 1e-10 on the maximum absolute component of the gradient vector J-transpose times residual and 1e-12 on relative step size. Test these separately on frozen inputs before considering changes to model selection. See [the Jetson task](JETSON_TASK.md).

## Scope

The diagnostic parses the printed binary64 literals into exact rationals. It reduces polynomial arguments, retaining variable divisions as unsupported. It handles positive log and root scales, commutative products and odd sine signs. It uses 70 decimal digits to evaluate transformed weights and biases involving square roots and logarithms. The parameter comparisons are diagnostic estimates. They concern real functional forms on the wider boxes. This is a restricted recognizer, with no general equivalence claim and no binary64 rewrite permission. A failure to classify a formula leaves its family unresolved.

For each classified hit, max_abs_error includes the bias. max_ulp_units measures the largest error divided by the binary64 spacing at the corresponding nonzero target parameter. It excludes exact-zero targets and is a scale diagnostic. Printed expression sizes and parameterizations may differ. No coefficient or candidate was fitted here.

The archive SHA-256 is checked before reading the four analysis members. The script binds IDs against the witness inputs, checks the recorded disjoint endpoint inequalities and recomputes counts from saved scores. It does not recompute the interval enclosures, rerun the Jetson scoring executables or validate the earlier 19 MB raw archive. The stop histogram uses the stored summary. The interval checker supplies counterexamples only. The one unresolved record among 1,187 belongs to ordinary evolution.

## Reproduce

Use the pinned results checkout as R and this directory as D. All output paths below must be fresh. The Python scripts require only the standard library. The probe builds use the original include tree, serial C++20 and strict floating-point settings.

```sh
P="$R/benchmarks/engineering/nonlinear_full_pool_replay_20261224"
C="$R/benchmarks/engineering/nonlinear_confirmation_continuation_20261224"
python3 -B "$D/test_diagnosis.py"
python3 -B "$D/diagnose.py" "$C/continuation-raw.tar.gz" build/check
diff -ru "$D/results" build/check
python3 -B "$D/stage_probes.py" "$P" build/probes
cmp build/probes/base.cpp "$P/probe_fresh.cpp"
for variant in base gradient step both; do
    g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
        -I"$R/genetik" -I"$P" "build/probes/$variant.cpp" -o "build/probes/$variant"
done
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
    -I"$R/genetik" "$D/domain_contract.cpp" -o build/domain_contract
build/domain_contract
```

Local validation used GCC 14.2 on Linux x86-64. All four replay variants compiled and linked. The native domain contract and eight diagnostic tests passed. No Jetson timing, solver replay, search or production change is included here.
