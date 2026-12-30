# Confirm the conditional intercept retry on ARM64

Use this document as the pre-run protocol for one synthetic engineering comparison. Start only when Karl assigns this confirmation. Keep all source and data branches, worktrees, prior failures and historical measurements intact. Use an isolated worktree based on fetched `origin/main` for the new results branch. Record the current production SHA separately if it has advanced. Fetch the exact handoff into a separate read-only checkout. All benchmark inputs come from GitHub. No service, privilege change, private assessment data, competitive campaign or production edit is involved.

## Fixed question and policies

Does residual ranking add restricted identity proofs compared with both leaving the original fit alone and choosing a random eligible start? Use the same binary for all arms, one worker at a time, with no concurrent build, test suite or benchmark.

- N completes the first eight starts and the original conditional ninth. Preserve every trial and the final admission decision.
- S and U return N unchanged whenever N admits an expression. Only after refusal and with at least 128 attempts left may they retry one of the first eight starts that exhausted its 128 attempts and has a finite nonnegative post-reconstruction relative training residual.
- S chooses the smallest such residual, then original slot. U uses the scheduled draw modulo the eligible count in slot order. All possible counts divide 840. Both use the same clipped original seed for the chosen slot and the same profiled-intercept LM procedure. Preserve the existing fitting, reconstruction, tie, grammar and work rules.
- Caps are 128 loss attempts per fit, 1,152 per arm and case, up to nine N starts and ten S/U starts. A worker sees the 128 training rows, policy and control draw only. The appended fit is part of the defined algorithm. Never repeat a scheduled call.

## Schedule and decision

Freeze the handoff SHA, prepared source and executable hashes, schedule, exclusions, prior training digests, environment, commands, budgets and criteria before the first scheduled fit. The earlier exploration remains separate. No interim tuning, new draws, ID substitutions, reduced denominators or pooled historical results.

- 768 datasets across eight families, each with 72 grid and 24 continuous cases. The six NSU permutations occur 128 times each. SHA-256 of `schedule.json` is `e834481c3bcc1948ee3fa23d270b36898471dc5770c8252d1c23e461c1074a62`. All 2,304 policy calls are paired by dataset. The generator and runner check collisions against the 769 earlier cases plus the 256-case screen.
- The primary outcome is restricted exact-rational identity after reconstruction. Count every refusal and every unproved result as a miss. Separately report interval counterexamples on the pinned box, unresolved cases, binary64 prediction equality and invalid predictions. Finite MSE must be at most `1e-24` on each of training, interpolation and outside-box rows for a strict numerical hit. Require finite boundary scores and report them separately. Score all four splits with 128, 256, 256 and 27 rows respectively, including the diagnostic eight-start winner. Assessment begins only after fitting ends.
- S must add at least 12 net proofs against N and at least 9 against U over all 768 cases. Both two-sided exact paired McNemar tests on proofs must pass Holm correction at familywise 0.05. Report paired wins, losses, ties and the pinned 10,000-resample stratified bootstrap intervals within family and coefficient class, seed 140900. Subgroups remain descriptive.
- S must gain at least 12 net strict hits over N on the entire nonzero-root-offset subgroup, including refusals. The scorer derives membership from the target after training. Aggregate worker CPU S/N must be at most 1.15.
- S and U must preserve every N prefix and admission, proof and strict hit. Require identical retry eligibility, zero invalid rows, no cap violations, no reused training hashes and a complete verified schedule. Missing evidence, failed execution or failed audit precludes a pass. Report an unmet performance criterion as a failure. No result authorizes production integration.

Training has a separate allowance of 900 process-tree CPU seconds and 1,350 elapsed seconds. Each worker has 3 CPU seconds, 10 elapsed seconds and 512 MiB address space. Scoring through analysis and independent audit has 360 process-tree CPU seconds and 540 elapsed seconds. The scorer reserves 150 CPU seconds and 210 elapsed seconds for the later steps. Watch the aggregate limits as well as the per-worker checks. Record compilation, disposable validation and subsequent reporting separately. Never infer CPU from attempts.

## Prepare and test

Run this section from the pinned handoff repository root with Bash, Git, GNU patch, GCC, Python 3 and SymPy. Use a fresh persistent run directory under the existing sibling Genetik-data tree. Set `RUN` to its new absolute path. Keep executables and build intermediates in the isolated worktree's ignored build area. Never use a previous run directory.

```bash
set -euo pipefail
unset PYTHONOPTIMIZE
export LC_ALL=C
for branch in \
  investigation/intercept-preservation-arm64-20261230 \
  investigation/guarded-upstream-intercept-20261230 \
  investigation/coefficient-ambiguity-20261229 \
  investigation/ambiguity-confirmation-20261229; do
  git fetch --no-tags origin "refs/heads/$branch"
done
git fetch --no-tags origin main
git rev-parse HEAD
git cat-file -e '7f9e845780d1c9442822dccf1d1a2b0dedd38aab^{commit}'
d="$PWD/benchmarks/engineering/intercept_retry_confirmation_20261230"
: "${RUN:?set a new absolute run directory}"
[[ $RUN == /* ]]
mkdir "$RUN"
mkdir -p build/benchmarks
work=$(mktemp -d "$PWD/build/benchmarks/intercept-confirmation.XXXXXXXX")
stage="$work/stage"
build="$work/release"
python3 -B "$d/prepare.py" "$stage"
python3 -B "$d/test_decision.py"
bash "$stage/build.sh" "$build"
python3 -B "$stage/tests.py"
python3 -B "$stage/verify_binary64.py" "$build/worker"
python3 -B "$stage/disposable_schedule.py" "$build/fixtures.py" > "$stage/disposable.json"
g++ -std=c++20 -O0 -g0 -fno-omit-frame-pointer -fno-fast-math -ffp-contract=off -pthread \
  -fsanitize=address,undefined -fno-sanitize-recover=all -I"$stage" -I"$build/genetik" \
  "$build/screen.cpp" -o "$work/sanitized"
"$work/sanitized" contracts
mkdir "$RUN/disposable"
python3 -B "$stage/run_training.py" "$build/worker" "$build/fixtures.py" \
  "$stage/disposable.json" "$RUN/disposable/training.jsonl" --disposable
python3 -B "$d/postprocess.py" "$stage" "$build" "$RUN/disposable" --disposable
(cd "$stage" && sha256sum * > "$RUN/stage.sha256")
(cd "$build" && sha256sum worker screen.cpp fixtures.py controls.json > "$RUN/build.sha256")
```

Require 18 disposable cases, 54 successful calls and 72 scored or refused records. Check the digest, contracts, negative control, routing and training-only data flow. Keep ASan/UBSan on the disposable contracts. If LeakSanitizer cannot operate under the host tracer, record the failure and qualify those contracts with leak detection disabled, explicitly reporting the limitation. Keep sanitizer timings out of the comparison. If a check fails, preserve the failure and resolve it before any scheduled fit. Record and commit the exact pre-run plan and hashes on the results branch before proceeding. No changes to the fitter, prepared inputs, schedule, scoring or criteria.

## One scheduled pass

Continue in the same shell after preflight and freeze. Do not pipe training through a retry loop. Preserve partial files and report any failure. A stopped scheduled invocation is terminal for this panel. The fixed schedule is the only confirmation input.

```bash
(cd "$stage" && sha256sum --strict -c "$RUN/stage.sha256")
(cd "$build" && sha256sum --strict -c "$RUN/build.sha256")
out="$RUN/confirmation"
mkdir "$out"
python3 -B "$stage/run_training.py" "$build/worker" "$build/fixtures.py" \
  "$stage/schedule.json" "$out/training.jsonl"
(cd "$out" && sha256sum training.jsonl > training.sha256)
python3 -B "$d/postprocess.py" "$stage" "$build" "$out"
(cd "$out" && sha256sum --strict -c training.sha256)
python3 -B "$d/decision.py" "$stage" "$out"
```

The postprocessor invokes scoring, analysis and the independent proof, witness, prefix and workload audit. The final script checks the paired decision and writes `decision.json`. Read its status even on exit zero. The guard checks and run-level accounting remain mandatory. A failed verification cannot be replaced with a manual pass.

## Delivery

Report proof and strict counts by family and coefficient class, including zero and genuine-offset controls. Report how often S and U selected the same slot and which differing slots account for each proof win or loss. Keep the 768-case denominator for both tests. Include CPU ratios S/N, U/N, S/U, proof gains per incremental CPU second when defined, sizes, attempts, peak RSS and all limits. Preserve disproofs and refusals. Publish the exact sanitized pre-run plan, source references, checksums, raw logs, scores, per-case results, verification, decision and reproducible commands to a new investigation branch. Use compression for large logs as needed. Verify the remote SHA and leave the handoff unchanged. No PR, merge or production update.
