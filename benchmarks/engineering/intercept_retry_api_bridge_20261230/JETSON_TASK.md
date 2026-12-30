# ARM64 engineering qualification of the optional composition fitter

Determine whether the isolated header reproduces its benchmark worker on this host. This is a compatibility task. The prior 768-case study is complete. Never invoke its training schedule, score its held-out data again or treat engineering fixtures as additional scientific evidence.

## Source and separation

1. Read the [prototype notes](README.md), repository instructions and the published ARM64 report. Fetch `origin/main`, the assigned handoff and `investigation/intercept-retry-confirmation-arm64-20261230`. Verify the handoff against the exact SHA in the assignment. Keep it read-only apart from its ignored build directory. Use a fresh, task-owned worktree based on current main for the results branch.
2. Keep the comparison bound to production headers `7f9e845780d1c9442822dccf1d1a2b0dedd38aab` and reference archive `f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93`. Report any newer main revision separately. No dependency on PR #146 or its branch. Preserve all earlier evidence, branches, worktrees and local changes.
3. Record the exact source revision, compiler, host, flags, input IDs, comparison fields, limits and output destination before executing the comparison. No external service, install, privilege change, private data or download by Karl is necessary.

## Commands

From the exact handoff worktree, use the existing system GCC and Python. Pick a fresh durable directory under the sibling Genetik-data tree for the resulting artifacts. Set `RUN` yourself to that new directory's absolute path. All sources come from Git.

```bash
set -euo pipefail
export LC_ALL=C
unset PYTHONOPTIMIZE
git fetch --no-tags origin main
git fetch --no-tags origin investigation/intercept-retry-confirmation-arm64-20261230
ref=f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93
old=benchmarks/engineering/intercept_retry_confirmation_arm64_20261230
d=benchmarks/engineering/intercept_retry_api_bridge_20261230
git cat-file -e "$ref^{commit}"
: "${RUN:?select fresh absolute results path}"
[[ $RUN == /* ]]
mkdir "$RUN"
mkdir -p build/benchmarks
scratch=$(mktemp -d "$PWD/build/benchmarks/archived-records.XXXXXXXX")
for f in training.jsonl scores.jsonl; do
    git cat-file blob "$ref:$old/results/$f" > "$scratch/$f"
done
python3 -B "$d/inspect_panel.py" "$scratch" > "$RUN/attribution.json"
timeout 1200 bash "$d/qualify.sh" "$RUN/parity" > "$RUN/local-run.log" 2>&1
(cd "$RUN/parity" && sha256sum --strict -c SHA256SUMS)
```

Check the offline attribution first. It should find 213 attempted rescues, 58 short of budget, 30 without an eligible start, and 54 additional returns (45 grid proofs and 9 counterexample-disproved continuous approximations). The triple-sine targets all require a cubic sine argument. The 880 S trials have 1,617 sine arguments of degree one or two. The offline inspection reads only saved records and verifies their digests.

The script extracts the pinned worker and builds the prototype separately, verifies the published x86-64 logs offline, then runs the same-host comparisons and sanitizer contracts. Do not run other builds or benchmarks concurrently. Each differential suite allows 180 process-tree CPU seconds and 300 elapsed seconds including controller overhead. The 18 disposable and 64 additional inputs use four Release calls per input, totaling 328. Each Release worker receives 3 CPU seconds, 10 elapsed seconds and 512 MiB of address space. The 64 additional inputs are deterministic engineering IDs `141900000 + 100*i + j` with i and j from 0 to 7, already used in x86-64 qualification. They provide no independent statistical confirmation.

The two suites have separate timing records. Report build, contract, sanitizer and analysis usage separately as available. Instrumented tests have their own timeouts. Do not impose the Release address-space cap on ASan. If leak detection cannot operate under the host tracer, record the limitation and qualify the affected sanitizer binaries separately with leak detection disabled. Keep partial artifacts. Do not rerun completed comparisons to clear a failing test.

## Verification and disposition

- Require exact reference-to-candidate equality on the same host for all 36 and 128 policy outputs, including every field compared by `compare.py`. Preserve the reference N admission and trial sequence. Require at least one successful profiled retry in the extra suite, plus Release, multi-translation-unit and sanitizer contract passes. Capture the first differing field on any failure. A failed completion or missing coverage is inconclusive.
- Compare ARM64 to the bundled x86-64 records by input, training digest, policy, selected source slots, admissions, expressions, attempts and retry counters. Report diagnostic drift independently. Investigate any cross-host outcome change. Same-host parity is the primary engineering test. Do not require identical binary or wall time across architectures.
- Review the isolated source for numerical edge cases, selection ties, resource accounting, cancellation, ownership, header dependencies and out-of-scope inputs. Identify prerequisites for a future public proposal. Verify that neither the worker nor the header changes default search, installation or any published API.
- Publish sanitized evidence, commands, summaries, per-call records and checksums to a separate investigation branch. Remove local paths from published build logs. Return the full commit SHA, clean-state checks, resource use and limitations. Leave all production files and previous branches unchanged. Open no PR and merge nothing.
