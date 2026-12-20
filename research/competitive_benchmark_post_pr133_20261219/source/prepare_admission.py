#!/usr/bin/env python3
"""Bind and finalize external synthetic admission for the frozen pipeline."""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "research/competitive_benchmark_post_pr133_20261219"
PROGRAM_ID = "three-framework-after-pr133-20261219-v1"
PROGRAM = STUDY / "plan/bounded-program.json"
SPEC = STUDY / "plan/synthetic-pipeline-preflight.json"
PROTO = STUDY / "plan/admission-protocol.json"
RECEIPT = STUDY / "outputs/admission-preflight-receipt.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def binding(protocol):
    value = dict(protocol)
    value.pop("admission_preflight", None)
    value["frozen_artifacts"] = [a for a in value["frozen_artifacts"]
        if a.get("role") not in {"admission_preflight_spec", "admission_preflight_receipt"}]
    return hashlib.sha256(canonical(value)).hexdigest()


def write(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def persistent_program_dir(raw: str | None = None) -> Path:
    raw = raw if raw is not None else os.environ.get("GENETIK_RESEARCH_DATA_ROOT")
    if not raw:
        raise RuntimeError("set GENETIK_RESEARCH_DATA_ROOT to durable Genetik-data/research-runs storage")
    root = Path(raw)
    if not root.is_absolute():
        raise RuntimeError("GENETIK_RESEARCH_DATA_ROOT must be an absolute persistent path")
    root = root.resolve()
    if root.name != "research-runs" or "Genetik-data" not in root.parts:
        raise RuntimeError("GENETIK_RESEARCH_DATA_ROOT must name persistent Genetik-data/research-runs")
    return root / PROGRAM_ID / "frozen-program"


def prepare():
    program = json.loads(PROGRAM.read_text(encoding="utf-8"))
    identity = json.loads((STUDY / "plan/admission-identity.json").read_text(encoding="utf-8"))
    frozen = [dict(a) for a in program["artifacts"]]
    spec_artifact = next(a for a in frozen if a["id"] == "synthetic-preflight-spec")
    spec_artifact["role"] = "admission_preflight_spec"
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    frozen_program_dir = persistent_program_dir()
    protocol = {"schema": 1, "protocol_id": PROGRAM_ID,
        "source_commit": identity["source_commit"],
        "scope": "Genetik PR132/PR133 versus pinned PySR and PyOperon on paired synthetic and retained public Feynman datasets.",
        "hypothesis": "Extended fitting and production constructive initialization affect recovery differently by equation family; cross-framework gaps are interpreted only after common-grammar and export-parity qualification.",
        "acceptance_criteria": ["Keep scheduled failures, timeouts, missing and inconsistent exports in denominators.",
            "Select and freeze candidate equations using training data only.",
            "Report numerical threshold recovery separately from symbolic equivalence.",
            "Report process CPU, elapsed time, memory, complexity, and initializer status."],
        "controls": identity["controls"], "run_matrix": identity["run_matrix"],
        "pipeline_descriptor": program["pipeline_descriptor"],
        "pipeline_identity": program["pipeline_identity"], "frozen_artifacts": frozen,
        "execution_program_dir": str(frozen_program_dir),
        "grammar": "Historical/Feynman +,-,*,/,sin; recent +,-,*,/,sin,cos,exp,log,sqrt. Operator/domain availability qualified by pinned adapters; incomparable unsupported cases are not search failures.",
        "selection": "Within each fixed seed, framework output is the native training-selected result. Held-out values are read only by scorer after all runner outputs are frozen."}
    spec["protocol_binding_sha256"] = binding(protocol)
    write(SPEC, spec)
    spec_artifact["sha256"] = sha(SPEC)
    # Keep the bounded program's separately pinned copy of the exact spec.
    program_artifact = next(a for a in program["artifacts"] if a["id"] == "synthetic-preflight-spec")
    program_artifact["sha256"] = spec_artifact["sha256"]
    write(PROGRAM, program)
    write(PROTO, protocol)
    print(json.dumps({"mode":"prepare", "spec_sha256":sha(SPEC),
        "protocol_binding_sha256":spec["protocol_binding_sha256"],
        "program_artifact_updated":True,"assessment_rows_opened":False}, sort_keys=True))


def finalize():
    protocol = json.loads(PROTO.read_text(encoding="utf-8"))
    if not RECEIPT.is_file():
        raise FileNotFoundError("synthetic admission receipt has not been produced")
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    if receipt.get("status") != "passed":
        raise RuntimeError("synthetic admission receipt is not passing")
    spec_hash = sha(SPEC); receipt_hash = sha(RECEIPT)
    protocol["frozen_artifacts"].append({"id":"admission-preflight-receipt",
        "path":str(RECEIPT.resolve()),"sha256":receipt_hash,"role":"admission_preflight_receipt"})
    protocol["admission_preflight"] = {"preflight_id":receipt["preflight_id"],
        "spec_path":str(SPEC.resolve()),"spec_sha256":spec_hash,
        "receipt_path":str(RECEIPT.resolve()),"receipt_sha256":receipt_hash,
        "protocol_binding_sha256":binding(protocol)}
    if protocol["admission_preflight"]["protocol_binding_sha256"] != receipt["protocol_binding_sha256"]:
        raise RuntimeError("final protocol binding differs from the preflight receipt")
    write(PROTO, protocol)
    print(json.dumps({"mode":"finalize", "receipt_sha256":receipt_hash,
        "protocol_binding_sha256":protocol["admission_preflight"]["protocol_binding_sha256"],
        "status":"passed"}, sort_keys=True))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "prepare"
    prepare() if mode == "prepare" else finalize() if mode == "finalize" else (_ for _ in ()).throw(ValueError("mode must be prepare or finalize"))
