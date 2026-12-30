# Executed commands (one scheduled pass)

The frozen Release worker was built from `frozen/stage/build.sh` and `frozen/build-source/`. After verifying both frozen SHA-256 manifests, the one scheduled fitting invocation was:

```bash
python3 -B "$stage/run_training.py" "$build/worker" "$build/fixtures.py" \
  "$stage/schedule.json" "$RUN/confirmation/training.jsonl"
```

It ran once and recorded 2,304 policy calls. The resulting file was hashed once, scored once, independently audited, and checked by `decision.py`. Exact resource measurements are in `results/training.jsonl`, `results/summary.json`, `results/verification.json`, `results/postprocess.json` and `results/decision.json`. No scheduled fit was repeated.
