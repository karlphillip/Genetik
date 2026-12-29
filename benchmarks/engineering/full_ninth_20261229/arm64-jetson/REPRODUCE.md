# Reproduction (ARM64 Jetson)

Use a clean worktree at the evidence commit `b32cf3ec94bef77b3789f8ce1feb47e22462dcb8`.
The source is based on implementation `bdb6b9bbff73a5045335d53aa5bb522c5649a7d6`
and production base `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
Run from the checkout root with Bash, Python 3.12 and GCC; SymPy is needed for
`crosscheck.py` only.

## Frozen input and offline replay

```bash
set -euo pipefail
d=benchmarks/engineering/full_ninth_20261229
b="$PWD/build/benchmarks/ninth"
mkdir -p "$b"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
w=$(mktemp -d "$b/verify.XXXXXXXX")
timeout 240 python3 -B "$d/portable.py" audit "$d/evidence" "$w/replay"
for f in per_case.csv summary.json witnesses.json; do cmp "$d/evidence/$f" "$w/replay/$f"; done
timeout 120 python3 -B "$d/decision.py" "$d/evidence" "$w/replay" > "$w/decision.json"
cmp "$d/evidence/decision.json" "$w/decision.json"
python3 -B "$d/diagnostics.py" "$d/evidence" "$w/replay" > "$w/diagnostics.json"
cmp "$d/evidence/diagnostics.json" "$w/diagnostics.json"
timeout 240 python3 -B "$d/portable.py" crosscheck "$d/evidence" "$w/replay" > "$w/cross.json"
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
```

When both earlier worktrees are available, verify the historical selector and
trial comparison:

```bash
python3 -B "$d/historical.py" \
  /path/to/deferred-single/benchmarks/engineering/deferred_single_20261229/evidence \
  /path/to/adaptive-retry/benchmarks/engineering/adaptive_retry_20261229/evidence \
  | cmp - "$d/controls.json"
python3 -B "$d/match.py" "$d/evidence" \
  /path/to/deferred-single/benchmarks/engineering/deferred_single_20261229/evidence \
  /path/to/adaptive-retry/benchmarks/engineering/adaptive_retry_20261229/evidence
```

## Build and contracts

```bash
bash "$d/build.sh"
"$b/screen" contracts
rehearsal=$(mktemp -d "$b/disposable.XXXXXXXX"); rmdir "$rehearsal"
timeout 180 python3 -B "$d/run.py" "$b/screen" "$rehearsal" test
(cd "$d" && DEV_OUTPUT="$rehearsal" timeout 180 python3 -B -m unittest -v test_screen test_decision)
bash "$d/checks.sh" release
bash "$d/checks.sh" sanitize
```

The sanitizer script uses ASan/UBSan, disables leak detection, and limits each
smoke child to 300 seconds. It does not impose the portable panel's address
space restriction on the disposable smoke.

## Single fixed portable replay

```bash
w=$(mktemp -d "$b/arm64.XXXXXXXX")
(ulimit -t 800; timeout -k 3 1200 python3 -B "$d/portable.py" run "$b/screen" "$w/panel")
timeout 240 python3 -B "$d/portable.py" audit "$w/panel" "$w/audit"
timeout 120 python3 -B "$d/decision.py" "$w/panel" "$w/audit" > "$w/decision.json"
python3 -B "$d/diagnostics.py" "$w/panel" "$w/audit" > "$w/diagnostics.json"
timeout 120 python3 -B "$d/compare.py" "$d/evidence" "$w/panel" > "$w/comparison.json"
timeout 240 python3 -B "$d/portable.py" crosscheck "$w/panel" "$w/audit" > "$w/cross.json"
```

Do not invoke `run.py` separately for scheduled cases. The `portable.py run`
command performs the single 497-case fit replay using the saved target bits,
training-only selection and the frozen shuffle/order. The follow-up commands
score and audit those saved returns; they do not fit or retry any case. The
child constraints are encoded by the portable runner: 3 CPU seconds, 10
elapsed seconds, 512 MiB address space and six CPU seconds for B plus one
alternative. Keep the output directory so partial records survive a failure.

The produced `runs.jsonl.gz`, `scores.jsonl.gz`, `library.tsv.gz`, `meta.json`,
`per_case.csv`, `summary.json`, `witnesses.json`, decision and comparison
files are the sanitized outputs published beside this file.
