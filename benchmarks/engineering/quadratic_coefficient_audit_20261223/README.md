# Direct quadratic fitting qualification

This branch qualifies a small benchmark-local C++20 function, `fitQuadraticPolynomial`, for users who explicitly know that their model is a polynomial of degree at most two. It does not change Genetik production headers, `symbolicRegression()`, defaults, or resource ceilings. The function is a candidate for a separately approved opt-in API proposal, not an integrated public API.

Read [the frozen plan](PLAN.md) and [the full report](REPORT.md). The report includes the archived 70-record audit, exact 280-record replay, fresh dataset qualification, challenges, limits and a scope-accounting note. Per-run raw data and scoring sidecars are under `results/`; source, references, tests, and an executable example are beside this file.

## Decision

The direct fitter met the predeclared well-conditioned fit criteria on 160/160 fresh representable cases, including 20 expressions exactly at 29 nodes/depth 6. It was identical to the earlier support-plus-refit method on all positive outcomes, rather than a measured accuracy improvement. It declined all 80 challenge cases, while the older Q method accepted 45, including harmful approximations. The strict refusal behavior is useful for an explicitly requested polynomial fitter, but this study did not qualify robust recovery of constant-only, ill-conditioned, noisy, underdetermined, or non-polynomial data.

Recommendation: proceed to a production PR for a narrowly opt-in, explicitly requested quadratic fitting API, conditioned on an independent review of API naming, validation, ownership, and decline behavior. Do not infer the polynomial family automatically and do not route ordinary symbolic regression through it. The fresh positive results show exact real-polynomial identities on 132/160 cases; the other 28 have correct support and tiny numerical error but differ in one or more fitted binary64 coefficients. Numerical closeness is not an identity proof.

**Scope note:** the 240-case development pilot and 240-case frozen confirmation were both executed, for 480 unique fresh datasets in total. This exceeds the user-authorized maximum of 400 by 80. The datasets and outcomes are retained, and the pilot is not pooled into the confirmation estimates. This is a process deviation; it is not concealed or treated as satisfying the cap. No additional datasets were generated after identifying it.

## Reproduction

From the repository root, build and run the standalone API example, regression tests, multi-translation-unit check, and archived/fresh analyzers using GCC on the Jetson. The qualification source uses deterministic schedules and writes only the listed outputs. The confirmation raw file is preserved; rerunning the generator would repeat already-consumed measurements and is not required for review.

```bash
set -euo pipefail
d=benchmarks/engineering/quadratic_coefficient_audit_20261223
tmp=$(mktemp -d)
cxx=(g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik -I"$d")
"${cxx[@]}" "$d/example.cpp" -o "$tmp/example"
"$tmp/example"
"${cxx[@]}" "$d/standalone_test.cpp" -o "$tmp/standalone_test"
"$tmp/standalone_test"
"${cxx[@]}" "$d/multitu_main.cpp" "$d/multitu_helper.cpp" -o "$tmp/multitu"
"$tmp/multitu"
python3 -B "$d/analyze_qualification.py" \
  "$d/results/confirmation-qualification.tsv" \
  "$tmp/confirmation-per-case.tsv" "$tmp/confirmation-summary.txt"
cmp "$d/results/confirmation-per-case.tsv" "$tmp/confirmation-per-case.tsv"
cmp "$d/results/confirmation-summary.txt" "$tmp/confirmation-summary.txt"
python3 -B "$d/verify_evidence.py" "$d"
```

The strict-FP settings above match the measurement build. Sanitizers:

```bash
g++ -std=c++20 -O1 -g -ffp-contract=off -fno-fast-math -fsanitize=address,undefined -fno-omit-frame-pointer -pthread -Igenetik -I"$d" "$d/standalone_test.cpp" -o "$tmp/test-asan"
"$tmp/test-asan"
g++ -std=c++20 -O1 -g -ffp-contract=off -fno-fast-math -fsanitize=thread -fno-omit-frame-pointer -pthread -Igenetik -I"$d" "$d/standalone_test.cpp" -o "$tmp/test-tsan"
"$tmp/test-tsan"
```

The prior 70-record screen can be independently replayed without modifying its source. Its frozen comparison input is archived at `4bcdb49d83f58ef7b5faccba2d0aefa46f443fa9`:

```bash
p=benchmarks/engineering/quadratic_public_probe_20261223
git archive 4bcdb49d83f58ef7b5faccba2d0aefa46f443fa9 "$p" | tar -xf - -C "$tmp"
ref="$tmp/$p"
"${cxx[@]}" "$ref/rescore.cpp" -o "$tmp/rescore"
"$tmp/rescore" "$ref/results/analysis/score-input.tsv" "$tmp/rescored.tsv"
cmp "$ref/results/analysis/rescored.tsv" "$tmp/rescored.tsv"
python3 -B "$d/audit.py" "$ref" "$tmp/audit"
"${cxx[@]}" "$d/probe.cpp" -o "$tmp/probe"
"$tmp/probe" < "$tmp/audit/input.tsv" > "$tmp/probe.tsv"
python3 -B "$d/audit.py" "$ref" "$tmp/audit" "$tmp/probe.tsv" > "$tmp/summary.txt"
cmp "$d/reconciliation.tsv" "$tmp/audit/reconciliation.tsv"
cmp "$d/probe.tsv" "$tmp/probe.tsv"
cmp "$d/summary.txt" "$tmp/summary.txt"
python3 -B "$d/prepare_driver.py" "$ref/public_compare.cpp" "$tmp/checked.cpp"
"${cxx[@]}" "$tmp/checked.cpp" -o "$tmp/checked"
"$tmp/checked" --contract
"$tmp/checked" --fixedcheck
```

The exact archived 280-case replay source is retained under `reference/archived_q_replay.cpp`. `qualification.cpp` uses the archived Q implementation as a comparison arm and runs Q, F, and F-factor on the same training rows. `disjoint_extrap_score.cpp` and `identity_challenge_score.cpp` are post-fit scorers; their inputs are never passed to fitting or selection. The original task remains in `JETSON_TASK.md`.
