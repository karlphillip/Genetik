# Reproduction

Use an isolated checkout of each revision from karlphillip/Genetik. Set E to this directory, B to an empty scratch directory and the other variables to the corresponding absolute checkout roots.

| Root | Branch | Commit |
|---|---|---|
| V | investigation/nonlinear-domain-selection-results-20261225 | 99590a81a35dcda978ef552615bf811536f96e1a |
| G | investigation/nonlinear-gradient-confirmation-results-20261225 | 5dee970c27ec0b82751a8c4c743ec1e52aca0c78 |
| C | investigation/nonlinear-full-pool-continuation-results-20261224 | 518dbb1853c9598e67c26af2b73f223f7b995955 |
| T | investigation/nonlinear-coefficient-tolerance-results-20261225 | eacb10ba445b04a2463d6d200517d5722959c8cb |
| H | investigation/nonlinear-structure-audit-results-20261224 | fec7d48342e081314035a360cc64a17eaf7210b6 |

The audit reads the exact two compressed archives and the V per-run table. It checks hashes and computes conditional outcomes using native training MSE. It reuses recorded independent scores, boundary labels and witness dispositions. It does not recompute the interval witnesses.

~~~bash
set -euo pipefail
v="$V/benchmarks/engineering/nonlinear_domain_selection_20261225"
g="$G/benchmarks/engineering/nonlinear_gradient_confirmation_20261225"
c="$C/benchmarks/engineering/nonlinear_full_pool_replay_20261224"
t="$T/benchmarks/engineering/nonlinear_coefficient_tolerance_20261225"
archive="$g/results/fresh-screen-20261225.tar.gz"
python3 -B "$E/audit.py" "$v/results" "$archive" "$B/replay"
diff -ru "$E/results" "$B/replay"
python3 -B "$E/test_policy.py"
python3 -B "$g/prepare.py" "$c" "$t" "$B/src"
python3 -B "$v/stage.py" "$B/src" "$B/variants"
python3 -B "$E/prepare.py" "$B/variants" "$B/shared"
python3 -B "$E/fresh.py" "$B/src" "$B/variants" "$B/fresh"
cmp "$E/schedule.tsv" "$B/fresh/schedule.tsv"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread)
inc="-I$G/genetik"
g++ "${flags[@]}" "$E/contracts.cpp" -o "$B/contracts"
"$B/contracts"
g++ "${flags[@]}" "$inc" -I"$B/fresh" "$E/seed_contract.cpp" -o "$B/check_ids"
"$B/check_ids"
g++ "${flags[@]}" "$inc" "$B/src/fresh_pair_screen.cpp" -o "$B/original"
for unit in product random; do
    for folder in variants shared; do
        g++ "${flags[@]}" "$inc" "$B/$folder/$unit.cpp" -o "$B/$folder/$unit"
    done
done
for unit in guard domain_batch; do
    g++ "${flags[@]}" "$inc" "$B/fresh/$unit.cpp" -o "$B/fresh/$unit"
done
mkdir "$B/archive"
tar -xzf "$archive" -C "$B/archive"
python3 -B "$E/verify_slots.py" "$B/original" "$B/variants" "$B/shared" "$B/archive/fresh-screen-20261225" "$B/slots"
~~~

The last command checks four archived traces by running 20 screening processes. It runs no evolutionary search or nonlinear refit. The remaining command builds the trace driver for an explicitly authorized new comparison only.

~~~bash
g++ "${flags[@]}" -I"$H/genetik" -DGENETIK_ENABLE_BENCHMARK_TRACE "$B/src/trace_driver.cpp" -o "$B/trace_driver"
~~~
