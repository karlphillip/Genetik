"""Reviewed research inputs for the missed-law charged-preflight continuation."""
import copy
import hashlib
import json
from pathlib import Path

from research_pipeline import canonical, descriptor_digest, pipeline_identity

STUDY = Path(__file__).resolve().parents[1] / "research/missed_law_search_diagnosis_20261206"
PROGRAM = "missed-law-search-diagnosis-20261206-v1"
PREDECESSOR = "91d653d29f70fb38e276f5d2ba247d10bc2b459083b4d7d399131644d764eb59"
HEAD = "af96ca87081e5831c054eb24c8788d2eb441d1ac912331cb806b6fab5f65bbc1"
RECEIPT = "61555147a48479b2eeecdd64d6a755a2c03779c721b871244f981c086e6b7914"
OUTPUTS = "c17e1d446d529fc0819977e50b33a8e35326ff359bd9e4029c3e1969d57c7e8a"
ADAPTER = "66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f"
SLOTS = [f"feynman_{law}-{seed}" for law in ("I_13_12", "I_12_11")
         for seed in (202612061, 202612062, 202612063)] + [
             "campaign-verifier", "campaign-scorer-all", "campaign-aggregator"]


def read_pinned(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"charged continuation checksum mismatch: {path}")
    return data


def qualification(study):
    """Authenticate the retained witnesses without opening target assessment rows."""
    revision = study / "revision_02"
    manifest = read_pinned(revision / "outputs/SHA256SUMS", OUTPUTS).decode()
    for line in manifest.splitlines():
        digest, name = line.split("  ", 1)
        if name.startswith("outputs/synthetic-qualification-02/") or name == "outputs/cli-regression.json":
            read_pinned(revision / name, digest)
    outputs = revision / "outputs"
    pipeline = outputs / "synthetic-qualification-02"
    capture = pipeline / "runner-work/capture-qualification"
    cli = json.loads((outputs / "cli-regression.json").read_bytes())
    parity = json.loads((capture.parent / "capture-qualification.json").read_bytes())
    if (cli["status"] != "passed" or not cli["compiled_by_test"] or not cli["paths_distinct"]
            or cli["config_path"] == cli["training_csv_path"] or cli["adapter_binary_sha256"] != ADAPTER
            or cli["candidate_evaluations"] != 128):
        raise ValueError("adapter CLI evidence failed")
    if (parity["trace_on_work"] != parity["trace_off_work"] or parity["trace_on_records"] != 128
            or parity["trace_on_work"]["candidate_evaluations"] != 128 or parity["trace_dropped"] != 0
            or parity["trace_off_records"] != 0 or not parity["trace_off_file_absent"]):
        raise ValueError("fixed-work trace parity failed")
    timeout = capture / "forced-timeout"
    commits = [json.loads(line) for line in (timeout / "snapshot-commits.jsonl").read_bytes().splitlines()]
    snapshot = json.loads((timeout / "latest.json").read_bytes())
    last = commits[-1]
    if (last["run_id"] != snapshot["run_id"] or snapshot["run_id"] != "forced-timeout"
            or last["generation"] != snapshot["generation"]
            or not 0 <= last["snapshot_durable_by_elapsed_seconds"] < 20 <= parity["forced_timeout_seconds"]
            or hashlib.sha256(canonical(snapshot)).hexdigest() != parity["forced_timeout_snapshot_sha256"]):
        raise ValueError("forced-timeout committed snapshot failed")
    independent = json.loads((pipeline / "independent-recomputation.json").read_bytes())
    aggregate = json.loads((pipeline / "aggregate.json").read_bytes())
    checks = independent["independent_recomputations"]
    if (independent["status"] != "passed" or aggregate["status"] != "passed"
            or aggregate["scored_run_count"] != 4 or len(set(aggregate["run_ids"])) != 4
            or [row["run_id"] for row in checks] != aggregate["run_ids"]
            or any(row["adapter_candidate_evaluations"] != 128 or row["equation"] != "x0"
                   or row["assessment_mse"] != 0 or row["training_mse"] != 0
                   or row["zero_model_assessment_mse"] <= 0 for row in checks)):
        raise ValueError("synthetic pipeline or independent score evidence failed")
    for name, digest in independent["pipeline_artifacts"].items():
        read_pinned(pipeline / name, digest)
    return {"predecessor_sha256": PREDECESSOR, "ledger_head": HEAD,
            "receipt_sha256": RECEIPT, "qualification_outputs_sha256": OUTPUTS,
            "completed_synthetic_evaluations": 896, "timeout_evaluations": None, "timeout_cpu_seconds": None}


def make_protocol(predecessor_dir, adapter):
    """Derive the successor; callers cannot supply replacement rows, limits or commands."""
    archived = STUDY / "outputs/qualification/failed-admission"
    raw = read_pinned(predecessor_dir / "program.json", PREDECESSOR)
    read_pinned(STUDY / "plan/bounded-program-protocol.json", PREDECESSOR)
    if (predecessor_dir / "PROGRAM.sha256").read_text().split() != [PREDECESSOR, "program.json"]:
        raise ValueError("predecessor checksum marker mismatch")
    old = json.loads(raw)
    protocol = copy.deepcopy(old)
    artifacts = {a["id"]: a for a in protocol["artifacts"]}
    read_pinned(archived / "ConstantFitting.hpp.preformat", artifacts["genetik-header-009"]["sha256"])
    receipt = json.loads(read_pinned(archived / "runs/preflight-runner/receipt.json", RECEIPT))
    live_run = predecessor_dir / "runs/preflight-runner"
    read_pinned(live_run / "receipt.json", RECEIPT)
    for stream in ("stdout", "stderr"):
        read_pinned(live_run / f"{stream}.bin", receipt[f"{stream}_sha256"])
    for key in ("bounded-stage", "search-adapter-source", "protocol-preparer"):
        old_source = Path(artifacts[key]["path"])
        read_pinned(STUDY / "source" / old_source.name, artifacts[key]["sha256"])
    binding = qualification(STUDY)
    bind_runtime(protocol, adapter)
    protocol["runs"] = [r for r in protocol["runs"] if r["phase_id"] != "preflight"]
    if [r["run_id"] for r in protocol["runs"]] != SLOTS:
        raise ValueError("frozen campaign slot mismatch")
    protocol["phase_plan"][0]["run_ids"] = []
    protocol["limits"].update(max_invocations=9, max_total_cpu_seconds=926, max_total_wall_seconds=1029)
    protocol["protocol_id"] = PROGRAM + "-qualified-r02"
    del protocol["preflight_qualification"]
    protocol["charged_preflight_continuation"] = binding
    return protocol


def bind_runtime(protocol, adapter):
    """Replace only the revised software and preserve the original host and data pins."""
    artifacts = {a["id"]: a for a in protocol["artifacts"]}
    revision = STUDY / "revision_02/source"
    scripts = Path(__file__).resolve().parent
    original_stage = artifacts["bounded-stage"]["path"]
    old_adapter = artifacts["search-adapter"]["sha256"]
    changes = {
        "search-adapter": (adapter.resolve(), ADAPTER),
        "bounded-stage": (revision / "bounded_stage.py", "d976be3427203a6ec53aa734091e4c8013335425bff683071519c93d3dbdd924"),
        "search-adapter-source": (revision / "search_adapter.cpp", "776cfccfb58475132c0e92c949b9e24677a751fd2bc895b5cf3eee620902ed68"),
        "genetik-header-009": (scripts.parent / "genetik/ConstantFitting.hpp", "63c2f5c05b844607447ccdf8e7b9774493b81621e3db34f3fc7fd9f6009062d2"),
        "execution-gate": (scripts / "research_execution.py", hashlib.sha256((scripts / "research_execution.py").read_bytes()).hexdigest()),
    }
    for key, (path, digest) in changes.items():
        read_pinned(path, digest)
        artifacts[key].update(path=str(path), sha256=digest)
    protocol["artifacts"].append({"id": "charged-admission-policy", "role": "execution-gate",
                                  "path": __file__, "sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    descriptor = protocol["pipeline_descriptor"]
    for stage in descriptor["stages"].values():
        stage["argv"] = [artifacts["bounded-stage"]["path"] if token == original_stage else token for token in stage["argv"]]
        stage["environment"]["GENETIK_SEARCH_ADAPTER"] = str(adapter.resolve())
        stage["runtime_identity"] = stage["runtime_identity"].replace(old_adapter, ADAPTER)
    descriptor["sha256"] = descriptor_digest(descriptor)
    protocol["pipeline_identity"] = pipeline_identity(descriptor)
