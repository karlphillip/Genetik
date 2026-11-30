#!/usr/bin/env python3
"""Synthetic-only regression for trace transparency, control export and bounded stages."""
import argparse, base64, hashlib, json, math, os, pathlib, subprocess, sys, tempfile, zlib

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
DEFAULT_OUT = REPO.parents[3] / "Genetik-data/research-runs/synthetic-rational-pipeline-qualification-20261130/package-output"
OUT = pathlib.Path(os.environ.get("GENETIK_QUALIFICATION_OUTPUT", DEFAULT_OUT)).resolve()
BIN = OUT / "genetik-rational-search-v4"
os.environ["GENETIK_RATIONAL_BENCHMARK"] = str(BIN)
sys.path.insert(0, str(HERE))
from pipeline_stage import execute_search, expression_value, read, write

EXPECTED_STAGE_PAIRS = {(task, method) for task in ("A", "B")
                        for method in ("ordinary_lm", "rational_control")}


def validate_stage_results(manifest, candidates, verified, scores, training_files):
    """Validate real method evidence without trusting the manifest's method list."""
    expected = EXPECTED_STAGE_PAIRS
    def pairs(rows):
        return [(row.get("control_id"), row.get("method")) for row in rows]
    for label, rows in (("candidate", candidates), ("verified", verified), ("score", scores)):
        actual = pairs(rows)
        if len(actual) != 4 or set(actual) != expected or len(set(actual)) != 4:
            raise AssertionError(f"{label} results must contain exactly one row for each expected task/method pair; got {actual}")
    by_pair = {(row["control_id"], row["method"]): row for row in candidates}
    for task, method in expected:
        row = by_pair[(task, method)]
        if method == "ordinary_lm":
            if row.get("process_status") != "completed" or row.get("work", {}).get("candidate_evaluations") != 48 or row.get("trace_record_count", 0) <= 0:
                raise AssertionError(f"{task}/{method} lacks configured evaluations or real search execution evidence")
        elif method == "rational_control":
            public = row.get("public_model_predictions")
            if not public or len(public) != 9:
                raise AssertionError(f"{task}/{method} lacks public-model predictions")
            rows = read(training_files[task])["rows"]
            xs = [r["x"] if "x" in r else r["inputs"][0] for r in rows]
            independent = [expression_value(row["equation"], x) for x in xs]
            if len(public) != len(independent) or not all(math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12) for a, b in zip(public, independent)):
                raise AssertionError(f"{task}/{method} exported quotient disagrees with public-model predictions")


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def invoke(argv, env=None):
    return subprocess.run(argv, cwd=REPO, env=env, text=True, capture_output=True, check=True)

def create_fixture_data(data):
    """Create synthetic CSVs before any executable or diagnostic reads them."""
    data.mkdir(parents=True, exist_ok=True)
    targets = {
        "A": lambda x: (0.7 + 1.1*x) / (1.6 + 0.3*x),
        "B": lambda x: (1.3 - 0.6*x) / (1.4 + 0.5*x*x),
    }
    grid = (-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0)
    for task, target in targets.items():
        path = data / f"{task}-training.csv"
        path.write_text("x0,y\n" + "".join(f"{x:.17g},{target(x):.17g}\n" for x in grid), encoding="utf-8")
    return targets


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=pathlib.Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    global OUT, BIN
    OUT = args.output.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    BIN = OUT / "genetik-rational-search-v4"
    os.environ["GENETIK_RATIONAL_BENCHMARK"] = str(BIN)
    data = OUT / "data"
    targets = create_fixture_data(data)
    # Fixed-work ordinary search: trace off/on must not affect search semantics.
    training_csv = data / "A-training.csv"
    cmd = [str(BIN), "ordinary_lm", "121", str(training_csv), "30", "12", "48"]
    off_env = dict(os.environ); off_env.pop("GENETIK_TRACE_SEARCH", None)
    off_proc = invoke(cmd, off_env)
    off = json.loads(off_proc.stdout)
    on_proc = invoke(cmd, {**os.environ, "GENETIK_TRACE_SEARCH": "1"})
    on = json.loads(on_proc.stdout)
    trace = on_proc.stderr
    off_trace_records = [line for line in off_proc.stderr.splitlines() if line.startswith("TRACE_")]
    on_trace_records = [line for line in trace.splitlines() if line.startswith("TRACE_")]
    keys = ("equation", "training_mse", "candidate_evaluations", "training_loss_attempts",
            "fitting_loss_attempts", "lm_objective_evaluations", "lm_jacobian_evaluations",
            "lm_arithmetic", "stop")
    assert all(on[key] == off[key] for key in keys)
    assert on["candidate_evaluations"] == 48 and "loss=invalid" in trace
    assert "TRACE_POP generation=" in trace and "adapter_error=" not in trace
    assert off_proc.returncode == on_proc.returncode == 0
    assert on.get("process_status", "completed") == "completed" and on.get("equation")
    assert not off_trace_records
    assert on_trace_records and any("loss=invalid" in line for line in on_trace_records)
    assert any(line.startswith("TRACE_POP generation=") for line in on_trace_records)

    # Exercise the actual live collector at byte boundaries; each case is
    # streamed from a child process so pipes, selectors and cap handling match.
    boundary_results = {}
    for size in (500, 512, 513):
        payload = bytes((i * 37) % 256 for i in range(size))
        import pipeline_stage
        original_command = pipeline_stage.BENCHMARK
        try:
            # Execute via the same Popen/selector drain implementation using a
            # tiny temporary executable shim understood by execute_search.
            with tempfile.TemporaryDirectory(dir=OUT) as temp:
                shim = pathlib.Path(temp) / "emitter"
                shim.write_text("#!/usr/bin/env python3\nimport os,sys\nos.write(2, bytes.fromhex(sys.argv[1]))\n", encoding="utf-8")
                shim.chmod(0o755)
                pipeline_stage.BENCHMARK = shim
                row = execute_search(payload.hex(), 1, training_csv, wall_seconds=5, capture_limit=512)
        finally:
            pipeline_stage.BENCHMARK = original_command
        got = zlib.decompress(base64.b64decode(row["trace_compressed_b64"]))
        if size <= 512:
            assert row["trace_complete"] and row["trace_bytes_observed"] == size
            assert row["trace_bytes_retained"] == size and got == payload
        else:
            assert not row["trace_complete"] and row["trace_bytes_observed"] == size
            assert row["trace_bytes_retained"] <= 512 and b"TRACE_CAPTURE_TRUNCATED" in got
        boundary_results[str(size)] = {"observed":row["trace_bytes_observed"],"retained":row["trace_bytes_retained"],"complete":row["trace_complete"],"byte_equal":got==payload}

    # Capture is capped while draining the live process; truncation is explicit.
    os.environ["GENETIK_TRACE_SEARCH"] = "1"
    env = {**os.environ, "GENETIK_RATIONAL_BENCHMARK": str(BIN), "GENETIK_TRACE_SEARCH": "1"}
    truncated = execute_search("ordinary_lm", 121, training_csv, 30, 12,
                               max_evaluations=48, capture_limit=512)
    retained = zlib.decompress(base64.b64decode(truncated["trace_compressed_b64"]))
    assert truncated["process_status"] == "completed" and truncated["equation"]
    assert truncated["trace_complete"] is False
    assert truncated["trace_bytes_retained"] <= 512 and b"TRACE_CAPTURE_TRUNCATED" in retained

    # Real rational control executable; compare public Model::predict with the
    # once-exported complete expression. The old extra-division text must fail.
    control_records = {}
    for task in ("A", "B"):
        training = data / f"{task}-training.csv"
        raw = invoke([str(BIN), "rational_control", "7", str(training), "30"]).stdout
        model = json.loads(raw)
        assert model["equation"] and "x0" in model["denominator_expression"]
        rows = [line.strip().split(",") for line in training.read_text().splitlines()[1:]]
        xs, ys = [float(row[0]) for row in rows], [float(row[1]) for row in rows]
        exported = [expression_value(model["equation"], x) for x in xs]
        public = model["public_model_predictions"]
        assert len(public) == len(exported)
        assert all(math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12) for a,b in zip(exported,public))
        mse = sum((a-b)**2 for a,b in zip(exported,ys))/len(xs)
        assert math.isclose(mse, model["training_mse"], rel_tol=1e-10, abs_tol=1e-18)
        old_double_division = f"({model['equation']}) / ({model['denominator_expression']})"
        old = [expression_value(old_double_division,x) for x in xs]
        old_mse = sum((a-b)**2 for a,b in zip(old,ys))/len(xs)
        assert not math.isclose(old_mse, model["training_mse"], rel_tol=1e-8, abs_tol=1e-12)
        control_records[task] = model

    # Exercise actual bounded-stage CLI commands with both methods and both tasks.
    controls, runs = [], []
    for task in ("A", "B"):
        target = targets[task]
        train_path, assess_path = data/f"{task}-training.json", data/f"{task}-assessment.json"
        train_rows = [{"x":x,"expected":target(x)} for x in (-1,-.75,-.5,-.25,0,.25,.5,.75,1)]
        assess_rows = [{"x":x,"expected":target(x)} for x in (-.875,-.625,-.375,-.125,.125,.375,.625,.875)]
        write(train_path,{"id":f"synthetic-{task}-training","rows":train_rows})
        write(assess_path,{"id":f"synthetic-{task}-assessment","rows":assess_rows})
        controls.append({"id":task,"training":{"id":f"synthetic-{task}-training","path":str(train_path)},
                         "assessment":{"id":f"synthetic-{task}-assessment","path":str(assess_path),"sha256":digest(assess_path)}})
        for method in ("ordinary_lm","rational_control"):
            runs.append({"run_id":f"synthetic-{task}-{method}","control_id":task,"method":method,
                         "seed":121,"training_artifact":f"synthetic-{task}-training",
                         "training_sha256":digest(train_path),"assessment_artifact":f"synthetic-{task}-assessment",
                         "assessment_sha256":digest(assess_path),"internal_wall_seconds":30,
                         "population":12,"max_evaluations":48 if method=="ordinary_lm" else None,
                         "trace_capture_limit_bytes":1024})
    bundle = {"controls":{c["id"]:c["assessment"] for c in controls}}
    manifest = data/"manifest.json"; assessment_bundle=data/"assessment-bundle.json"
    write(manifest,{"preflight_id":"synthetic-rational-stage-qualification","controls":controls,"runs":runs})
    write(assessment_bundle,bundle)
    env.update({"GENETIK_TRACE_SEARCH":"1"})
    runner_out, verifier_out, scorer_out, aggregate_out = [data/name for name in
        ("candidates.json","verified.json","scores.json","aggregate.json")]
    stage = str(HERE/"bounded_stage.py")
    invoke([sys.executable,stage,"runner","--manifest",str(manifest),"--output",str(runner_out)],env)
    invoke([sys.executable,stage,"verifier","--manifest",str(manifest),"--candidate-output",str(runner_out),"--output",str(verifier_out)],env)
    invoke([sys.executable,stage,"scorer","--manifest",str(manifest),"--candidate-output",str(runner_out),"--verified-output",str(verifier_out),"--assessment-bundle",str(assessment_bundle),"--output",str(scorer_out)],env)
    invoke([sys.executable,stage,"aggregator","--manifest",str(manifest),"--scores-input",str(scorer_out),"--output",str(aggregate_out)],env)
    candidates, verified, scores, aggregate = map(read,(runner_out,verifier_out,scorer_out,aggregate_out))
    assert aggregate["complete"] is True
    assert all(row["status"]=="verified" for row in verified)
    training_files = {task: data/f"{task}-training.json" for task in ("A", "B")}
    validate_stage_results(read(manifest), candidates, verified, scores, training_files)
    # Negative regressions: a staged candidate substituted by a stub method
    # must be rejected even if ordinary package stages can verify and score it.
    stub_rejections = {}
    for method in ("ordinary_lm", "rational_control"):
        mutated = [dict(row) for row in candidates]
        target = next(row for row in mutated if row["control_id"] == "A" and row["method"] == method)
        target["method"] = "preflight_stub"
        try:
            validate_stage_results(read(manifest), mutated, verified, scores, training_files)
        except AssertionError as exc:
            stub_rejections[method] = str(exc)
        else:
            raise AssertionError(f"{method} preflight_stub substitution unexpectedly passed")
    print(json.dumps({"status":"passed","fixed_work_trace_transparent":True,
        "fixed_work":{k:on[k] for k in keys},"invalid_fit_records":trace.count("loss=invalid"),
        "off_trace_record_count":len(off_trace_records),"on_trace_record_count":len(on_trace_records),
        "trace_byte_boundaries":boundary_results,
        "trace_truncation":{"observed":truncated["trace_bytes_observed"],"retained":truncated["trace_bytes_retained"],"complete":truncated["trace_complete"]},
        "control_exports":{t:{"equation":m["equation"],"denominator":m["denominator_expression"],"training_mse":m["training_mse"]} for t,m in control_records.items()},
        "bounded_stages":{"runs":len(runs),"verified":len(verified),"scored":len(scores),"aggregate_complete":aggregate["complete"],"stub_rejection_reasons":stub_rejections}},sort_keys=True))

if __name__=="__main__": main()
