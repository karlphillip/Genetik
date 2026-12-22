# Genetik compact constructor diagnostic

Exploratory C++20 microbenchmark against Genetik af87452c95fe24a72ca93553be9a0dd29b75bac8. GCC 14.2, x86-64 Linux, optimized strict floating point. No evolutionary search or final refinement. This does not reproduce local Jetson commit a18283de. Existing merged internal APIs are used directly.

## Question

Can Genetik assemble sparse quadratic models if every variable, square and pairwise product is available to the first beam step? With d variables the basis has d + d(d+1)/2 entries. The existing beam fitter supplies an intercept, considers up to three features and uses the training data to rank legal models. Only the first model is scored on independent interpolation and wider-domain rows.

## Results

The published driver fixture is used for four families at seeds 2026127201–2026127203. The compact arm passes the full quadratic basis to constructBeamModels with width four. The three and four arms call buildJointCandidates with maximumFeatureNodes 3 or 4 and its other default settings. The arms differ in feature sets and search work. No wall-time comparison with the Jetson is implied.

* On polynomial3 all nine compact basis functions were available. All three top expressions had the correct monomials, and one matched the coefficients exactly. All three had training, interpolation and extrapolation MSE at most 1e-12. The three-node arm passed this numerical criterion twice and the four-node arm never passed it. Median local constructor CPU across these three cases was about 4, 57 and 136 milliseconds respectively. These timings are illustrative.
* On nested3 all arms missed joint training and interpolation 1e-4. The compact arm had the largest median interpolation error on this family. See summary.txt for exp_product3 and feynman5. Several numerical passes are poor extrapolators.
* The interval checker separated 35/36 candidates from their targets. For the remaining compact polynomial, exact rational expansion verified the identity under real arithmetic on binary64 literals.
* An additional diagnostic covers all 84 three-term subsets of the nine available nonconstant terms, each with a fitted intercept, a single randomized set of signed coefficients and one dataset. The compact model matched the monomials in 84/84 and all coefficients exactly in 70/84. It reached 1e-12 on all three sets in 84/84. This is a deliberately matched, noiseless model class. Terms were drawn from precisely the basis offered to the solver. No competing arm was tested on these 84 cases. The three-term limit is built into the beam fitter. The counts do not estimate general discovery probability.
* Coefficients and expression trees are compared as real polynomials using the exact rational values of parsed binary64 literals. This does not imply equality of floating-point execution. audit.py implements this comparison using fractions. On the original x86-64 records the separate SymPy check confirmed all 84 coefficient decisions. The interval checker found witnesses for all 14 remaining coverage cases.

The coverage generator uses signed coefficient magnitudes from 0.3 to 0.9 and uniform inputs on [-0.8,0.8] for training (128 rows) and interpolation (256). The wider test (256) uses [-1.44,1.44]. It generates targets as trees in the same expression engine. The published fixtures compute their targets in C++ with potentially different multiplication order. As a result, last-bit coefficient agreement may differ between the two experiments.

## Replay from the repository root

The [Jetson assignment](JETSON_TASK.md) describes the follow-up investigation. This branch includes all reference files. No downloads or manually copied files are required.

```bash
bash benchmarks/engineering/compact_constructor_probe_20261222/replay.sh
```

The runner verifies SHA256SUMS, builds with GCC by default, runs the two diagnostics and audits both tables. Set CXX to a compiler path if needed. The SymPy cross-check runs when available. The runner prints a new output directory and leaves the reference data untouched. To keep the outputs on persistent storage, pass an existing writable parent directory as its sole argument.

The x86-64 reference records are [compact_probe.tsv](compact_probe.tsv) and [support.tsv](support.tsv). See [summary.txt](summary.txt) and [witnesses.jsonl](witnesses.jsonl) for the corresponding audit. A nonzero difference in timing alone is expected. Review any differences in inputs, fits, support or coefficient equality before drawing conclusions.

The published fixture probe was repeated with matching non-timing columns, and the 84-case support table repeated byte for byte. Compiler, library and CPU differences can change outputs. Each row timing covers construction only. Internal screening work counters are partial. No independent memory or complete work audit was performed. No public API or production resource-limit qualification is implied. Any future integration needs end-to-end trials against the released baseline, independent guardrails and explicit accounting.
