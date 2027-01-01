#!/usr/bin/env python3
"""Four benchmark-only stages; no stage contains a solver implementation."""
from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import struct
from typing import Any


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def same_json(left: Any, right: Any) -> bool:
    """Compare JSON values without Python's bool/int/float coercions."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return (left.keys() == right.keys()
                and all(same_json(left[key], right[key]) for key in left))
    if isinstance(left, list):
        return (len(left) == len(right)
                and all(same_json(a, b) for a, b in zip(left, right)))
    return left == right


def finite_json_number(value: Any) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


def adapter_export_matches(parsed: dict[str, Any], run: dict[str, Any],
                           training_digest: str, cpu: int | None) -> bool:
    """Validate the native C++ adapter's complete JSON export contract."""
    expected_method = run.get("method", run.get("solver"))
    expected_seed = run.get("seed", run.get("protocol_seed", 0))
    expected_dimensions = run.get("dimensions", 3)
    expected_rows = run.get("training_rows", 128)
    expected_fixture = run.get("dataset_id", run.get("fixture_id"))
    expected_config_id = run.get("configuration_id")
    expected_config = run.get("adapter_effective_configuration")
    mandatory = {
        "schema", "run_id", "solver", "configuration_id", "effective_configuration",
        "fixture_id", "training_sha256", "seed", "dimensions", "training_rows",
        "eligible", "attempted", "execution_completed", "effective_cpu_affinity",
        "eligibility_reason", "native_status", "native_detail", "native_admitted",
        "candidate_returned", "candidate_grammar_valid", "resource_refusal",
        "failure_class", "cancellation_contract", "native_training_mse",
        "export_consistent", "common_rescore_valid", "common_training_mse",
        "nodes", "depth", "expression", "native_work", "process_cpu_seconds",
        "elapsed_seconds",
    }
    if not mandatory.issubset(parsed):
        return False
    identity = (("schema", 2), ("run_id", run["run_id"]), ("solver", expected_method),
                ("configuration_id", expected_config_id), ("fixture_id", expected_fixture),
                ("training_sha256", training_digest), ("seed", expected_seed),
                ("dimensions", expected_dimensions), ("training_rows", expected_rows))
    if not all(same_json(parsed[key], expected) for key, expected in identity):
        return False
    if type(expected_config) is not dict or not same_json(parsed["effective_configuration"], expected_config):
        return False
    expected_config_digest = run.get("adapter_effective_configuration_sha256")
    if (expected_config_digest is not None
            and expected_config_digest != digest(canonical(parsed["effective_configuration"]))):
        return False
    if cpu is not None and not same_json(parsed["effective_cpu_affinity"], [cpu]):
        return False
    for key in ("eligible", "attempted", "execution_completed", "candidate_grammar_valid",
                "resource_refusal", "export_consistent", "common_rescore_valid", "candidate_returned"):
        if type(parsed[key]) is not bool:
            return False
    if parsed["native_admitted"] is not None and type(parsed["native_admitted"]) is not bool:
        return False
    for key in ("eligibility_reason", "native_status", "native_detail", "failure_class",
                "cancellation_contract"):
        if type(parsed[key]) is not str:
            return False
    for key in ("native_training_mse", "common_training_mse"):
        if parsed[key] is not None and not finite_json_number(parsed[key]):
            return False
    if (type(parsed["nodes"]) is not int or parsed["nodes"] < 0
            or type(parsed["depth"]) is not int or parsed["depth"] < 0):
        return False
    if not isinstance(parsed["native_work"], dict) or any(
            type(key) is not str or type(value) is not int or value < 0
            for key, value in parsed["native_work"].items()):
        return False
    if not finite_json_number(parsed["process_cpu_seconds"]) or parsed["process_cpu_seconds"] < 0:
        return False
    if not finite_json_number(parsed["elapsed_seconds"]) or parsed["elapsed_seconds"] < 0:
        return False
    if parsed["candidate_returned"]:
        return type(parsed["expression"]) is str
    return parsed["expression"] is None


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def load(path: Path) -> Any:
    return json.loads(path.read_bytes())


def write_new(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = canonical(value) + b"\n"
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o444)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def bindings(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{key: row[key] for key in ("run_id", "control_id", "method", "seed")} for row in runs]


def keyed_records(rows: object, label: str, expected_ids: set[str]) -> dict[str, dict[str, Any]]:
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"{label} must be an array of objects")
    result = {row.get("run_id"): row for row in rows}
    if len(result) != len(rows) or set(result) != expected_ids:
        raise ValueError(f"{label} run identity set is missing, duplicated or unexpected")
    return result


def read_record_files(paths: list[Path], label: str) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for path in paths:
        value = load(path)
        rows = value if isinstance(value, list) else [value]
        if not all(isinstance(row, dict) for row in rows):
            raise ValueError(f"{label} file must contain an object or array of objects")
        result.extend(rows)
    return result


def status(work: Path, stage: str, manifest: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    identifier = ("preflight_id", manifest["preflight_id"]) if "preflight_id" in manifest else (
        "protocol_id", manifest["protocol_id"])
    write_new(work / f"{stage}.status.json", {"status": "passed", identifier[0]: identifier[1],
                                                    "run_bindings": bindings(rows)})


def train_bytes(run: dict[str, Any], controls: dict[str, Any]) -> bytes:
    artifact = controls[run["control_id"]]["training"]
    path = Path(artifact["path"])
    raw = path.read_bytes()
    expected = run.get("training_sha256", artifact.get("sha256"))
    if digest(raw) != expected:
        raise ValueError(f"training artifact identity mismatch for {run['run_id']}")
    return raw


def decode_training_bundle(raw: bytes, runs: list[dict[str, Any]],
                           controls: dict[str, Any] | None = None) -> dict[str, bytes]:
    value = json.loads(raw)
    if not isinstance(value, dict) or value.get("schema") != "genetik-fdi-training-bundle-v1":
        raise ValueError("runner training bundle has an unknown schema")
    artifacts = value.get("artifacts")
    if not isinstance(artifacts, list):
        raise ValueError("runner training bundle artifact list is malformed")
    required = {run.get("training_artifact", run.get("training_artifact_id")) for run in runs}
    decoded: dict[str, bytes] = {}
    for artifact in artifacts:
        if not isinstance(artifact, dict) or not isinstance(artifact.get("id"), str):
            raise ValueError("runner training bundle has a malformed artifact identity")
        artifact_id = artifact["id"]
        if artifact_id in decoded:
            raise ValueError("runner training bundle has duplicate artifact identities")
        try:
            content = base64.b64decode(artifact.get("content_base64", ""), validate=True)
        except (ValueError, TypeError) as error:
            raise ValueError("runner training bundle has invalid base64 content") from error
        if digest(content) != artifact.get("sha256"):
            raise ValueError("runner training bundle content hash mismatch")
        decoded[artifact_id] = content
    if set(decoded) != required:
        raise ValueError("runner training bundle artifact identity set differs from scheduled runs")
    for run in runs:
        artifact_id = run.get("training_artifact", run.get("training_artifact_id"))
        if "control_id" in run:
            control = controls.get(run["control_id"]) if controls is not None else None
            training = control.get("training") if isinstance(control, dict) else None
            if not isinstance(training, dict):
                raise ValueError(f"run {run['run_id']} has no authenticated training control")
            if (not same_json(artifact_id, training.get("id"))
                    or not same_json(run.get("training_sha256"), training.get("sha256"))):
                raise ValueError(f"run {run['run_id']} training artifact differs from its control association")
        expected = run.get("training_sha256")
        if expected is not None and digest(decoded[artifact_id]) != expected:
            raise ValueError("runner training bundle differs from scheduled training digest")
    return decoded


def training_bundle_bytes(path: Path, runs: list[dict[str, Any]],
                          controls: dict[str, Any] | None = None) -> dict[str, bytes]:
    return decode_training_bundle(path.read_bytes(), runs, controls)


def runner(manifest: dict[str, Any], work: Path, fake: Path | None,
           adapter: Path | None = None, cpu: int | None = None,
           training_input: bytes | None = None, candidate_output: Path | None = None,
           training_bundle: Path | None = None,
           synthetic_preflight_adapter: Path | None = None) -> None:
    runs = manifest["runs"]
    controls = {row["id"]: row for row in manifest.get("controls", [])}
    output_rows, receipts = [], []
    if training_input is not None and len(runs) != 1:
        raise ValueError("stdin-bound target runner requires exactly one scheduled run")
    bundled_training = training_bundle_bytes(training_bundle, runs, controls) if training_bundle is not None else None
    for run in runs:
        artifact_id = run.get("training_artifact", run.get("training_artifact_id"))
        if bundled_training is not None:
            raw = bundled_training[artifact_id]
        elif training_input is not None:
            raw = training_input
            if digest(raw) != run.get("training_sha256"):
                raise ValueError(f"stdin training identity mismatch for {run['run_id']}")
        elif "training_path" in run:
            raw = Path(run["training_path"]).read_bytes()
            if digest(raw) != run.get("training_sha256"):
                raise ValueError(f"training artifact identity mismatch for {run['run_id']}")
        else:
            raw = train_bytes(run, controls)
        training_digest = digest(raw)
        synthetic_preflight = (manifest.get("execution_mode") == "synthetic-preflight"
                               or "preflight_id" in manifest)
        if synthetic_preflight:
            if synthetic_preflight_adapter is None:
                raise ValueError("synthetic-preflight manifest requires a pinned synthetic adapter")
            selected_fake = synthetic_preflight_adapter
        else:
            if fake is not None:
                raise ValueError("legacy fake adapter is not allowed outside synthetic preflight")
            selected_fake = None
        if selected_fake is not None:
            if "training_artifact" not in run:
                artifact_id = run["run_id"] + "-training"
            else:
                artifact_id = run["training_artifact"]
            command = [sys.executable, str(selected_fake), run["run_id"], run.get("method", run.get("solver")),
                       str(run.get("seed", run.get("protocol_seed", 0))), training_digest, artifact_id]
            proc = subprocess.run(command, input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  cwd=work, env={"PATH": os.defpath, "LANG": "C", "LC_ALL": "C", "PYTHONHASHSEED": "0"},
                                  timeout=3, check=False)
            rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
            child_receipt = {"status": "completed" if rc == 0 else "nonzero_exit", "returncode": rc,
                             "wall_seconds": None, "cpu_seconds": None, "peak_process_group_rss_bytes": None,
                             "stdin_delivery_complete": True,
                             "harness_diagnostic": None,
                             "target_launch_status": "confirmed_launched"}
        else:
            if adapter is None or cpu is None:
                raise ValueError("production runner requires adapter and assigned CPU")
            from bounded_process import run_bounded_process
            solver = run["method"]
            command = [str(Path(adapter).resolve()), solver, run["dataset_id"],
                       str(run["protocol_seed"]), training_digest, run["solver_mode"], run["run_id"]]
            limits = run["process_limits"]
            measured = run_bounded_process(command, raw,
                {"PATH": os.defpath, "LANG": "C", "LC_ALL": "C", "TZ": "UTC", "PYTHONHASHSEED": "0"},
                work, limits, cpu_affinity=cpu)
            rc, stdout, stderr = measured.get("returncode"), measured.get("stdout", b""), measured.get("stderr", b"")
            child_receipt = {key: measured.get(key) for key in (
                "status", "returncode", "wall_seconds", "cpu_seconds", "waited_child_cpu_seconds",
                "process_group_cpu_seconds", "peak_process_group_rss_bytes", "process_group_rss_available",
                "timed_out", "cpu_limit_reached", "memory_limit_reached", "output_limit_reached",
                "orphaned_process_group", "stdin_bytes_sent", "stdin_bytes_total", "stdin_delivery_complete",
                # Preserve the nested supervisor's explanation and its
                # evidence-based adapter-launch classification in the immutable row.
                "harness_diagnostic", "target_launch_status")}
        parsed, parse_error = None, None
        try:
            value = json.loads(stdout)
            parsed = value if isinstance(value, dict) else None
            if parsed is None: parse_error = "output_not_object"
        except (json.JSONDecodeError, UnicodeDecodeError):
            parse_error = "missing_output" if not stdout else "malformed_output"
        binding_status = "not_parseable"
        if parsed is not None:
            binding_status = ("verified" if adapter_export_matches(parsed, run, training_digest, cpu)
                              else "malformed_or_mismatched_adapter_export")
            if not synthetic_preflight and "control_id" in run:
                binding_status = (binding_status if run.get("control_id") in controls
                                  else "malformed_or_mismatched_adapter_export")
        row = dict(parsed or {})
        row.update({"run_id": run["run_id"],
                    "scheduled_method": run.get("method", run.get("solver")),
                    "scheduled_control_id": run.get("control_id"),
                    "scheduled_seed": run.get("seed", run.get("protocol_seed", 0)),
                    "scheduled_dataset_id": run.get("dataset_id", ""),
                    "scheduled_training_artifact": run.get("training_artifact", run.get("training_artifact_id", "")),
                    "scheduled_configuration_sha256": run.get("adapter_effective_configuration_sha256", ""),
                    "training_sha256": training_digest, "runner_disposition": child_receipt,
                    "binding_status": binding_status,
                    "export_parse_error": parse_error,
                    "stdout_sha256": digest(stdout), "stdout_base64": base64.b64encode(stdout).decode("ascii"),
                    "stderr_sha256": digest(stderr), "stderr_base64": base64.b64encode(stderr).decode("ascii")})
        receipt = {"run_id": run["run_id"], "method": run.get("method", run.get("solver")),
                   "seed": run.get("seed", run.get("protocol_seed", 0)), "status": child_receipt.get("status"),
                   "returncode": rc, "training_sha256": training_digest, "stdout_sha256": digest(stdout),
                   "candidate_sha256": digest(canonical(row))}
        output_rows.append(row)
        receipts.append(receipt)
    write_new(candidate_output or work / "candidate-outputs.json", output_rows)
    # These sidecars are only a disposable preflight convenience. Campaign
    # stages rely on gate-authenticated output slots and outer receipts.
    if "preflight_id" in manifest:
        write_new(work / "runner-receipts.json", receipts)
        status(work, "runner", manifest, runs)


def rescore_input(raw: bytes) -> bytes:
    # Campaign training artifacts already use the native strict evaluator's
    # dimension/count text format. Synthetic preflight fixtures use JSON and
    # are converted below; do not reinterpret or reserialize production bytes.
    if raw.lstrip() and raw.lstrip()[:1] not in {b"{", b"["}:
        return raw
    obj = json.loads(raw)
    rows = obj.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("training fixture rows missing")
    coordinates = rows[0].get("inputs", [rows[0].get("x")])
    dims = len(coordinates)
    lines = [f"{dims} {len(rows)}"]
    for row in rows:
        values = row.get("inputs", [row.get("x")])
        if len(values) != dims:
            raise ValueError("ragged training fixture")
        lines.append(" ".join(format(float(v), ".17g") for v in [*values, row["expected"]]))
    return ("\n".join(lines) + "\n").encode("ascii")


def verifier(manifest: dict[str, Any], work: Path, rescorer: Path,
             candidate_paths: list[Path] | None = None,
             verified_output: Path | None = None) -> None:
    runs = manifest["runs"]
    controls = {row["id"]: row for row in manifest.get("controls", [])}
    outputs = (read_record_files(candidate_paths, "candidate output") if candidate_paths is not None
               else load(work / "candidate-outputs.json"))
    # This file is only a disposable/preflight convenience. Production
    # qualification is performed later by scorer() against the immutable gate
    # receipt bundle; a pipeline stage cannot authenticate its own sidecar.
    receipt_path = work / "runner-receipts.json"
    receipts = load(receipt_path) if "preflight_id" in manifest and receipt_path.is_file() else []
    expected_ids = {row["run_id"] for row in runs}
    by_id = keyed_records(outputs, "candidate outputs", expected_ids)
    receipt_by_id = (keyed_records(receipts, "runner sidecars", expected_ids)
                     if "preflight_id" in manifest and receipt_path.is_file() else {})
    verified = []
    for run in runs:
        candidate = by_id[run["run_id"]]
        receipt = receipt_by_id.get(run["run_id"])
        raw = (Path(run["training_path"]).read_bytes() if "training_path" in run
               else train_bytes(run, controls))
        if receipt is not None and (not same_json(receipt.get("candidate_sha256"), digest(canonical(candidate))) or
                                    receipt.get("status") != "completed"):
            raise ValueError("stale or mismatched execution receipt")
        expected_train = controls[run["control_id"]]["training"]["sha256"] if run.get("control_id") in controls else run.get("training_sha256")
        if (digest(raw) != expected_train
                or not same_json(candidate.get("training_sha256"), digest(raw))):
            raise ValueError("training identity is not bound to staged bytes")
        disposition = candidate.get("runner_disposition", {})
        # A scientific campaign may proceed past a target's mathematical
        # refusal or declared target resource outcome, but never past a
        # broken execution harness. The execution gate also enforces this at
        # reservation time; keeping the stage fail-closed protects direct
        # qualification/replay callers and prevents assessment bytes from
        # being opened after an infrastructure failure.
        if manifest.get("require_execution_receipts") is True:
            allowed_target_statuses = {"completed", "timed_out", "cpu_limit", "memory_limit", "output_limit"}
            status_value = disposition.get("status") if isinstance(disposition, dict) else None
            if type(status_value) is not str or status_value not in allowed_target_statuses:
                diagnostic = disposition.get("harness_diagnostic") if isinstance(disposition, dict) else None
                raise ValueError(f"campaign target has fatal or unknown runner disposition: {status_value!r}; {diagnostic or 'no diagnostic'}")
            if (type(disposition.get("returncode")) is not int
                    or disposition.get("stdin_delivery_complete") is not True
                    or disposition.get("target_launch_status") != "confirmed_launched"):
                raise ValueError("campaign target has incomplete launch, exit, or input-delivery evidence")
            if status_value == "completed":
                if disposition.get("returncode") != 0:
                    raise ValueError("campaign target has inconsistent completed runner disposition")
                if candidate.get("export_parse_error") is not None:
                    raise ValueError("campaign target has missing or malformed adapter export")
                if candidate.get("binding_status") != "verified":
                    raise ValueError("campaign target has an unbound adapter export")
        if (not isinstance(disposition, dict) or disposition.get("status") != "completed"
                or type(disposition.get("returncode")) is not int or disposition.get("returncode") != 0
                or disposition.get("stdin_delivery_complete") is not True):
            resource_statuses = {"timed_out", "cpu_limit", "memory_limit", "output_limit"}
            runner_status = disposition.get("status") if isinstance(disposition, dict) else None
            classified = "target_resource_limit" if runner_status in resource_statuses else "execution_failed"
            verified.append({"run_id": run["run_id"], "status": classified,
                             "native_status": candidate.get("native_status"),
                             "runner_disposition": disposition if isinstance(disposition, dict) else {}})
            continue
        if candidate.get("export_parse_error") is not None:
            verified.append({"run_id": run["run_id"], "status": "malformed_or_missing_export",
                             "export_parse_error": candidate["export_parse_error"]})
            continue
        encoded_stdout = candidate.get("stdout_base64")
        if not isinstance(encoded_stdout, str) or not encoded_stdout:
            verified.append({"run_id": run["run_id"], "status": "malformed_or_missing_export",
                             "export_parse_error": "missing_output"})
            continue
        try:
            child_raw = base64.b64decode(encoded_stdout, validate=True)
        except (ValueError, TypeError) as error:
            verified.append({"run_id": run["run_id"], "status": "malformed_or_missing_export",
                             "export_parse_error": "malformed_base64"})
            continue
        if digest(child_raw) != candidate.get("stdout_sha256"):
            raise ValueError("raw stdout digest differs from runner record")
        try:
            parsed_stdout = json.loads(child_raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            verified.append({"run_id": run["run_id"], "status": "malformed_or_missing_export",
                             "export_parse_error": "malformed_json"})
            continue
        internals = {"stdout_sha256", "stdout_base64", "stderr_sha256", "stderr_base64",
                     "runner_disposition", "export_parse_error", "binding_status", "scheduled_method",
                     "scheduled_control_id", "scheduled_seed", "scheduled_dataset_id", "scheduled_training_artifact",
                     "scheduled_configuration_sha256"}
        if not same_json(parsed_stdout, {key: value for key, value in candidate.items() if key not in internals}):
            raise ValueError("raw stdout and parsed adapter record differ")
        if candidate.get("binding_status") != "verified":
            verified.append({"run_id": run["run_id"], "status": "identity_or_configuration_failure",
                             "binding_status": candidate.get("binding_status")})
            continue
        scheduled_binding = {
            "scheduled_control_id": run.get("control_id"),
            "scheduled_method": run.get("method", run.get("solver")),
            "scheduled_seed": run.get("seed", run.get("protocol_seed", 0)),
            "scheduled_dataset_id": run.get("dataset_id", ""),
            "scheduled_training_artifact": run.get("training_artifact", run.get("training_artifact_id", "")),
            "scheduled_configuration_sha256": run.get("adapter_effective_configuration_sha256", ""),
        }
        if any(not same_json(candidate.get(field), expected) for field, expected in scheduled_binding.items()):
            verified.append({"run_id": run["run_id"], "status": "identity_or_configuration_failure",
                             "binding_status": "scheduled_association_mismatch"})
            continue
        if type(candidate.get("candidate_returned")) is not bool:
            verified.append({"run_id": run["run_id"], "status": "malformed_candidate_export",
                             "failure": "candidate_returned must be a JSON boolean"})
            continue
        if candidate.get("candidate_returned") is False:
            verified.append({"run_id": run["run_id"], "status": "verified_no_candidate",
                             "native_status": candidate.get("native_status"),
                             "native_admitted": candidate.get("native_admitted"),
                             "native_work": candidate.get("native_work", {})})
            continue
        if not isinstance(candidate.get("expression"), str):
            verified.append({"run_id": run["run_id"], "status": "malformed_candidate_export"})
            continue
        try:
            common_input = rescore_input(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            common_input = raw
        rec = subprocess.run([str(rescorer), candidate["expression"]], input=common_input,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5, check=False)
        if rec.returncode != 0:
            raise RuntimeError("common rescorer failed")
        scored = json.loads(rec.stdout)
        if not scored.get("valid") or not scored.get("round_trip") or not scored.get("grammar_valid"):
            verified.append({"run_id": run["run_id"], "status": "common_rescore_invalid",
                "training_sha256": digest(raw), "candidate_sha256": digest(canonical(candidate)),
                "rescore_disposition": scored.get("disposition", "invalid"),
                "invalid_training_predictions": len(json.loads(raw).get("rows", [])) - len(scored.get("predictions", []))
                    if raw.lstrip().startswith(b"{") else None})
            continue
        adapter_predictions_exported = "predictions" in candidate
        if adapter_predictions_exported and scored["predictions"] != candidate["predictions"]:
            raise ValueError("adapter and independent training predictions differ")
        verified.append({"run_id": run["run_id"], "control_id": run["control_id"], "method": run["method"],
                         "seed": run["seed"], "training_sha256": digest(raw),
                         "candidate_sha256": digest(canonical(candidate)), "common_training_mse": scored["mse"],
                         "expression": scored["expression"], "nodes": scored["nodes"], "depth": scored["depth"],
                         "common_training_predictions": scored["predictions"],
                         "adapter_predictions_exported": adapter_predictions_exported,
                         "status": "verified"})
    write_new(verified_output or work / "verified-receipts.json", verified)
    if "preflight_id" in manifest:
        status(work, "verifier", manifest, runs)


def scoring_input(rows: list[dict[str, Any]]) -> bytes:
    if not rows:
        raise ValueError("empty assessment split")
    first_coordinates = rows[0].get("inputs", [rows[0].get("x")])
    dims = len(first_coordinates)
    lines = [f"{dims} {len(rows)}"]
    for row in rows:
        coordinates = row.get("inputs", [row.get("x")])
        if len(coordinates) != dims:
            raise ValueError("ragged assessment split")
        lines.append(" ".join(format(float(v), ".17g") for v in [*coordinates, row["expected"]]))
    return ("\n".join(lines) + "\n").encode("ascii")


def mean_square(values: list[float]) -> float:
    return sum(value * value for value in values) / len(values) if values else 0.0


def receipt_metrics(receipt: dict[str, Any] | None) -> dict[str, Any]:
    keys = {"process_tree_cpu_seconds": None, "charged_cpu_seconds": None,
            "elapsed_seconds": None, "peak_process_group_rss_bytes": None,
            "supervisor_cpu_seconds": None, "target_cpu_seconds": None}
    if receipt is None:
        return keys
    process_cpu = receipt.get("worker_process_tree_cpu_seconds", receipt.get("process_group_cpu_seconds"))
    charged_cpu = receipt.get("charged_cpu_seconds")
    elapsed = receipt.get("charged_wall_seconds", receipt.get("wall_seconds"))
    for label, value in (("process-tree CPU", process_cpu), ("charged CPU", charged_cpu), ("elapsed", elapsed)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0:
            raise ValueError(f"execution receipt lacks valid {label} accounting")
    return {"process_tree_cpu_seconds": float(process_cpu), "charged_cpu_seconds": float(charged_cpu),
            "elapsed_seconds": float(elapsed), "peak_process_group_rss_bytes": receipt.get("peak_process_group_rss_bytes"),
            "supervisor_cpu_seconds": receipt.get("supervisor_cpu_seconds"),
            "target_cpu_seconds": receipt.get("target_cpu_seconds")}


def authenticate_execution_receipts(manifest: dict[str, Any],
                                    outputs: dict[str, dict[str, Any]],
                                    execution_receipts: list[Path] | None) -> dict[str, dict[str, Any]]:
    """Validate outer gate receipts; nested runner metadata is never authority."""
    runs = manifest["runs"]
    if manifest.get("require_execution_receipts") is True and execution_receipts is None:
        raise ValueError("campaign scoring requires authenticated execution receipts")
    if execution_receipts is None:
        return {}
    receipt_rows = read_record_files(execution_receipts, "execution receipt")
    receipt_by_id = {row.get("run_id"): row for row in receipt_rows}
    expected_ids = {row["run_id"] for row in runs}
    if set(receipt_by_id) != expected_ids or len(receipt_by_id) != len(receipt_rows):
        raise ValueError("execution receipt identity set is incomplete, extra or duplicated")
    protocol_hashes: set[str] = set()
    invocation_ids: set[str] = set()
    for run in runs:
        receipt = receipt_by_id[run["run_id"]]
        output = outputs[run["run_id"]]
        receipt_protocol_sha = receipt.get("protocol_sha256")
        if (not isinstance(receipt_protocol_sha, str) or len(receipt_protocol_sha) != 64 or
                any(ch not in "0123456789abcdef" for ch in receipt_protocol_sha)):
            raise ValueError("execution receipt has malformed protocol identity")
        protocol_hashes.add(receipt_protocol_sha)
        # Descriptor pipeline mode has no stdin artifact; its top-level stdin
        # is deliberately empty. Bind the actual target bytes through the
        # gate-authenticated run_manifest and training_bundle input slots.
        if (not same_json(receipt.get("run_id"), run["run_id"]) or receipt.get("stage_id") != "runner" or
                not same_json(receipt.get("stdin_sha256"), digest(b"")) or
                receipt.get("stdin_delivery_complete") is not True):
            raise ValueError("pipeline execution receipt has invalid empty-stdin accounting")
        slot_hashes = receipt.get("input_slot_hashes")
        slot_paths = receipt.get("input_slot_paths")
        if not isinstance(slot_hashes, dict) or not isinstance(slot_paths, dict):
            raise ValueError("execution receipt lacks authenticated pipeline input-slot evidence")
        for slot in ("run_manifest", "training_bundle"):
            expected_hash = slot_hashes.get(slot)
            path_value = slot_paths.get(slot)
            if (not isinstance(expected_hash, str) or len(expected_hash) != 64 or
                    not isinstance(path_value, str)):
                raise ValueError(f"execution receipt lacks authenticated {slot} input slot")
            path = Path(path_value)
            try:
                input_bytes = path.read_bytes()
            except OSError as error:
                raise ValueError(f"authenticated {slot} input slot is unavailable") from error
            if digest(input_bytes) != expected_hash:
                raise ValueError(f"authenticated {slot} input slot hash mismatch")
            if slot == "run_manifest":
                try:
                    bound_manifest = json.loads(input_bytes)
                except (json.JSONDecodeError, UnicodeDecodeError) as error:
                    raise ValueError("authenticated runner manifest is malformed") from error
                if (not isinstance(bound_manifest, dict) or
                        not same_json(bound_manifest.get("protocol_id"), manifest.get("protocol_id")) or
                        not isinstance(bound_manifest.get("runs"), list) or
                        len(bound_manifest["runs"]) != 1):
                    raise ValueError("authenticated runner manifest does not bind exactly one campaign run")
                bound_run = bound_manifest["runs"][0]
                for field in ("run_id", "control_id", "dataset_id", "method", "protocol_seed", "solver_mode",
                              "configuration_id", "configuration_sha256",
                              "adapter_effective_configuration_sha256", "training_artifact_id",
                              "training_sha256"):
                    if not same_json(bound_run.get(field), run.get(field)):
                        raise ValueError(f"authenticated runner manifest {field} differs from scorer binding")
            else:
                try:
                    bundle_obj = json.loads(input_bytes)
                except (json.JSONDecodeError, UnicodeDecodeError) as error:
                    raise ValueError("authenticated runner training bundle is malformed") from error
                # The same strict decoder used by the runner validates exact
                # artifact IDs, content hashes and run-specific training SHA.
                one_run = {"training_artifact_id": run.get("training_artifact_id"),
                           "training_sha256": run.get("training_sha256")}
                decoded = decode_training_bundle(input_bytes, [one_run])
                if bundle_obj.get("schema") != "genetik-fdi-training-bundle-v1" or len(decoded) != 1:
                    raise ValueError("authenticated training bundle is not the exact single-run artifact")
        output_slot = receipt.get("output_slots", {}).get("candidate_outputs")
        if not isinstance(output_slot, dict):
            raise ValueError("execution receipt lacks the candidate output slot")
        output_path = Path(output_slot.get("path", ""))
        try:
            output_bytes = output_path.read_bytes()
        except OSError as error:
            raise ValueError("authenticated candidate output slot is unavailable") from error
        if not same_json(digest(output_bytes), output_slot.get("sha256")):
            raise ValueError("authenticated candidate output slot hash mismatch")
        try:
            bound_output = json.loads(output_bytes)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError("authenticated candidate output slot is malformed") from error
        if not same_json(bound_output, [output]):
            raise ValueError("authenticated candidate output slot differs from the scored run record")
        # The authenticated outer stage must complete to publish its output
        # slot. A nested target timeout/refusal is a scored outcome carried by
        # runner_disposition, not an outer infrastructure failure.
        if (receipt.get("status") != "completed"
                or type(receipt.get("returncode")) is not int or receipt.get("returncode") != 0):
            raise ValueError("campaign pipeline stage did not complete successfully")
        if not isinstance(receipt.get("invocation_id"), str) or not receipt["invocation_id"]:
            raise ValueError("execution receipt lacks authenticated invocation identity")
        if receipt["invocation_id"] in invocation_ids:
            raise ValueError("execution receipt invocation identity is duplicated")
        invocation_ids.add(receipt["invocation_id"])
        if receipt.get("phase_id") != run.get("execution_phase_id"):
            raise ValueError("execution receipt phase differs from the frozen run binding")
        # Failure receipts are valid evidence and remain scored as failed
        # outcomes. They must still carry complete resource accounting.
        receipt_metrics(receipt)
    if len(protocol_hashes) != 1:
        raise ValueError("execution receipt set mixes protocol identities")
    return receipt_by_id


def training_targets(run: dict[str, Any], control: dict[str, Any]) -> list[float]:
    if "training_path" in run:
        raw = Path(run["training_path"]).read_bytes()
        if digest(raw) != run["training_sha256"]:
            raise ValueError("training bytes changed before score stage")
        tokens = raw.decode("ascii").split()
        dimensions, count = int(tokens[0]), int(tokens[1])
        width = dimensions + 1
        if len(tokens) != 2 + count * width:
            raise ValueError("malformed staged training artifact")
        return [float(tokens[2 + i * width + dimensions]) for i in range(count)]
    rows = json.loads(Path(control["training"]["path"]).read_bytes())["rows"]
    return [float(row["expected"]) for row in rows]


def scorer(manifest: dict[str, Any], work: Path, rescorer: Path,
           execution_receipts: list[Path] | None = None,
           candidate_paths: list[Path] | None = None,
           verified_paths: list[Path] | None = None,
           assessment_paths: list[Path] | None = None,
           scores_output: Path | None = None,
           witness_checker: Path | None = None) -> None:
    runs, controls = manifest["runs"], {row["id"]: row for row in manifest.get("controls", [])}
    if manifest.get("require_execution_receipts") is True:
        # Validate all manifest-to-artifact associations before training
        # selection begins. Assessment bytes remain unopened until after the
        # selection lock is durably written below.
        for run in runs:
            control = controls.get(run.get("control_id"))
            if not isinstance(control, dict):
                raise ValueError("campaign run references an unknown dataset control")
            training = control.get("training", {})
            assessment = control.get("assessment", {})
            if (run.get("training_sha256") != training.get("sha256") or
                    run.get("training_artifact_id") != training.get("id")):
                raise ValueError("campaign training artifact association differs from dataset control")
            if (run.get("assessment_artifact_id") != assessment.get("id") or
                    run.get("assessment_sha256") != assessment.get("sha256") or
                    run.get("assessment_path") != assessment.get("path")):
                raise ValueError("campaign assessment artifact association differs from dataset control")
        if assessment_paths is None or len(assessment_paths) != 1:
            raise ValueError("campaign scoring requires exactly one authenticated assessment bundle")
    expected_ids = {row["run_id"] for row in runs}
    candidate_rows = (read_record_files(candidate_paths, "candidate output") if candidate_paths is not None
                      else load(work / "candidate-outputs.json"))
    verified_rows = (read_record_files(verified_paths, "verified receipt") if verified_paths is not None
                     else load(work / "verified-receipts.json"))
    outputs = keyed_records(candidate_rows, "candidate outputs", expected_ids)
    verified = keyed_records(verified_rows, "verified receipts", expected_ids)
    receipt_by_id = authenticate_execution_receipts(manifest, outputs, execution_receipts)
    if (manifest.get("require_execution_receipts") is True and
            (witness_checker is None or not witness_checker.is_file())):
        raise ValueError("campaign scoring requires the pinned mathematical witness checker")
    # Freeze all training-only choices in an exclusive immutable record before
    # this stage opens any assessment artifact.
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for run in runs:
        candidate, check = outputs[run["run_id"]], verified[run["run_id"]]
        dataset_id = run.get("dataset_id", run["control_id"])
        if check["status"] == "verified" and candidate.get("candidate_returned") is True:
            key = [check["common_training_mse"], check["nodes"], check["expression"],
                   run.get("configuration_id", ""), run["run_id"]]
            grouped.setdefault(dataset_id, {}).setdefault(run["method"], []).append({"run_id": run["run_id"],
                "candidate_sha256": check["candidate_sha256"], "training_sha256": check["training_sha256"],
                "selection_key": key})
        else:
            grouped.setdefault(dataset_id, {}).setdefault(run["method"], [])
    decisions = []
    for dataset_id in sorted(grouped):
        by_method = {}
        all_candidates = []
        for method in sorted(grouped[dataset_id]):
            candidates = sorted(grouped[dataset_id][method], key=lambda row: row["selection_key"])
            by_method[method] = candidates[0] if candidates else None
            all_candidates.extend(candidates)
        all_candidates.sort(key=lambda row: row["selection_key"])
        decisions.append({"dataset_id": dataset_id,
            "selected_by_method": by_method,
            "selected_global": all_candidates[0] if all_candidates else None,
            "eligible_training_candidates": all_candidates})
    selection_lock = {"schema": "phase3a-training-selection-lock-v1", "decisions": decisions}
    write_new(work / "selection-lock.json", selection_lock)
    selected_by_dataset = {row["dataset_id"]: row for row in decisions}
    # Do not even read assessment bundle bytes until the complete training-only
    # selection record has been durably created.
    assessment_by_dataset: dict[str, tuple[bytes, dict[str, Any]]] = {}
    if assessment_paths is not None:
        expected_datasets = {row.get("dataset_id", row.get("control_id")) for row in runs}
        if "preflight_id" in manifest:
            # The disposable gate-bound preflight uses one authenticated
            # assessment bundle for two synthetic controls. Decode it here
            # only after the training-selection lock has been written, and
            # validate each artifact against the control-specific staged
            # bytes before scoring.
            if len(assessment_paths) != 1:
                raise ValueError("synthetic preflight requires exactly one assessment bundle")
            bundle = load(assessment_paths[0])
            if (not isinstance(bundle, dict) or
                    bundle.get("schema") != "genetik-fdi-assessment-bundle-v1" or
                    not isinstance(bundle.get("artifacts"), list)):
                raise ValueError("synthetic preflight assessment bundle schema is malformed")
            expected_artifacts = {control["assessment"]["id"]: control
                                  for control in controls.values()}
            decoded_ids: set[str] = set()
            for artifact in bundle["artifacts"]:
                if not isinstance(artifact, dict) or not isinstance(artifact.get("id"), str):
                    raise ValueError("synthetic preflight assessment identity is malformed")
                artifact_id = artifact["id"]
                if artifact_id in decoded_ids or artifact_id not in expected_artifacts:
                    raise ValueError("synthetic preflight assessment identity is duplicate or unexpected")
                try:
                    raw = base64.b64decode(artifact.get("content_base64", ""), validate=True)
                    value = json.loads(raw)
                except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError) as error:
                    raise ValueError("synthetic preflight assessment content is malformed") from error
                control = expected_artifacts[artifact_id]
                dataset_id = control["id"]
                expected_bytes = (canonical({"control_id": dataset_id, "role": "assessment",
                                             "rows": control["assessment"]["synthetic_rows"]}) + b"\n")
                if (raw != expected_bytes or digest(raw) != artifact.get("sha256") or
                        digest(raw) != control["assessment"].get("sha256") or
                        value.get("control_id") != dataset_id or value.get("role") != "assessment"):
                    raise ValueError("synthetic preflight assessment bytes/hash association mismatch")
                decoded_ids.add(artifact_id)
                assessment_by_dataset[dataset_id] = (raw, value)
            if decoded_ids != set(expected_artifacts):
                raise ValueError("synthetic preflight assessment identity set is incomplete")
        elif manifest.get("require_execution_receipts") is True:
            bundle = load(assessment_paths[0])
            if (not isinstance(bundle, dict) or
                    bundle.get("schema") != "genetik-fdi-assessment-bundle-v1" or
                    not isinstance(bundle.get("artifacts"), list)):
                raise ValueError("campaign assessment bundle schema is malformed")
            expected_artifacts = {control["assessment"]["id"]: control
                                  for control in controls.values()}
            decoded_ids: set[str] = set()
            for artifact in bundle["artifacts"]:
                if not isinstance(artifact, dict) or not isinstance(artifact.get("id"), str):
                    raise ValueError("campaign assessment bundle artifact identity is malformed")
                artifact_id = artifact["id"]
                if artifact_id in decoded_ids or artifact_id not in expected_artifacts:
                    raise ValueError("campaign assessment bundle has duplicate or unexpected artifact identity")
                decoded_ids.add(artifact_id)
                try:
                    raw = base64.b64decode(artifact.get("content_base64", ""), validate=True)
                    value = json.loads(raw)
                except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError) as error:
                    raise ValueError("campaign assessment bundle content is malformed") from error
                control = expected_artifacts[artifact_id]
                dataset_id = control["id"]
                if (not isinstance(value, dict) or
                        digest(raw) != artifact.get("sha256") or
                        digest(raw) != control["assessment"].get("sha256") or
                        value.get("dataset_id") != dataset_id):
                    raise ValueError("campaign assessment artifact identity/hash association mismatch")
                assessment_by_dataset[dataset_id] = (raw, value)
            if decoded_ids != set(expected_artifacts):
                raise ValueError("campaign assessment bundle artifact identity set is incomplete")
        else:
            for path in assessment_paths:
                raw = path.read_bytes()
                value = json.loads(raw)
                dataset_id = value.get("dataset_id")
                if not isinstance(dataset_id, str) or dataset_id in assessment_by_dataset:
                    raise ValueError("assessment bundle has missing or duplicate dataset identity")
                assessment_by_dataset[dataset_id] = (raw, value)
        if set(assessment_by_dataset) != expected_datasets:
            raise ValueError("assessment bundle identity set differs from campaign dataset set")
    scores = []
    for run in runs:
        control = controls[run["control_id"]]
        candidate, verification = outputs[run["run_id"]], verified[run["run_id"]]
        dataset_choice = selected_by_dataset[run.get("dataset_id", run["control_id"])]
        method_choice = dataset_choice["selected_by_method"].get(run["method"])
        method_selected = method_choice is not None and method_choice["run_id"] == run["run_id"]
        global_choice = dataset_choice["selected_global"]
        global_selected = global_choice is not None and global_choice["run_id"] == run["run_id"]
        if verification.get("status") != "verified":
            scores.append({"run_id": run["run_id"], "dataset_id": run.get("dataset_id", run["control_id"]), "control_id": run["control_id"],
                "method": run["method"], "seed": run["seed"], "status": verification.get("status"),
                "assessment_artifact": control["assessment"]["id"],
                "assessment_sha256": control["assessment"]["sha256"], "exact": False,
                "mathematical_identity": "unresolved", "checked_observations": 0,
                "native_status": candidate.get("native_status"),
                "native_admitted": candidate.get("native_admitted"),
                "runner_disposition": candidate.get("runner_disposition"),
                **receipt_metrics(receipt_by_id.get(run["run_id"])),
                "training_selected_by_method": method_selected,
                "global_training_selected": global_selected})
            continue
        if assessment_paths is not None:
            assessment_bytes, assessment = assessment_by_dataset[run.get("dataset_id", run["control_id"])]
        else:
            assessment_path = Path(control["assessment"]["path"])
            assessment_bytes = assessment_path.read_bytes()
            assessment = json.loads(assessment_bytes)
        if digest(assessment_bytes) != control["assessment"]["sha256"]:
            raise ValueError("assessment artifact digest mismatch")
        target = assessment.get("target_expression")
        split_results = {}
        for split in ("interpolation", "extrapolation", "probes"):
            split_rows = assessment[split] if split in assessment else assessment["rows"]
            rec = subprocess.run([str(rescorer), candidate["expression"]],
                                 input=scoring_input(split_rows), stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, timeout=5, check=False)
            if rec.returncode != 0:
                raise RuntimeError(f"independent assessment rescore failed on {split}")
            split_results[split] = json.loads(rec.stdout)
        predictions = split_results["interpolation"]["predictions"]
        interpolation_rows = assessment.get("interpolation", assessment.get("rows"))
        expected = [float(row["expected"]) for row in interpolation_rows]
        if len(predictions) != len(expected):
            raise ValueError("synthetic assessment prediction count mismatch")
        identity = "unresolved"
        if target is not None:
            if outputs[run["run_id"]]["expression"] == target:
                identity = "proved_same_serialized_expression"
            else:
                checker_path = witness_checker or (Path(__file__).resolve().parents[1] /
                    "equation_discovery_20261221" / "equation_witness" / "witness.py")
                spec = importlib.util.spec_from_file_location("phase3a_witness", checker_path)
                if spec is None or spec.loader is None:
                    raise RuntimeError("independent identity witness checker unavailable")
                checker = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = checker
                spec.loader.exec_module(checker)
                verdict = checker.check({"id": run["run_id"], "target": target,
                    "expression": outputs[run["run_id"]]["expression"], "box": [[-1.5, 1.5]] * 3})
                identity = "disproved" if verdict.get("status") == "disproved" else "unresolved"
        interpolation_valid = split_results["interpolation"].get("valid") is True
        extrapolation_valid = split_results["extrapolation"].get("valid") is True
        probes_finite = split_results["probes"].get("valid") is True
        train_mse = verified[run["run_id"]]["common_training_mse"]
        train_rms = math.sqrt(mean_square(training_targets(run, control)))
        metric_valid = (interpolation_valid and extrapolation_valid and probes_finite and
                        split_results["interpolation"].get("mse") is not None and
                        split_results["extrapolation"].get("mse") is not None)
        def threshold_hit(threshold: float) -> bool:
            return (metric_valid and train_mse <= threshold and
                    split_results["interpolation"]["mse"] <= threshold and
                    split_results["extrapolation"]["mse"] <= threshold)
        scores.append({"run_id": run["run_id"], "dataset_id": run.get("dataset_id", run["control_id"]), "control_id": run["control_id"],
                       "method": run["method"], "seed": run["seed"],
                       "assessment_artifact": control["assessment"]["id"],
                       "assessment_sha256": digest(assessment_bytes), "predictions": predictions,
                       "expected": expected, "exact": predictions == expected,
                       "binary64_execution_equal": (len(predictions) == len(expected) and all(
                           struct.pack(">d", float(a)) == struct.pack(">d", float(b))
                           for a, b in zip(predictions, expected))),
                       "checked_observations": len(expected),
                       "status": "scored" if interpolation_valid and extrapolation_valid and probes_finite else "invalid_prediction",
                       "mse": split_results["interpolation"].get("mse"),
                       "training_mse": train_mse,
                       "training_nrmse": math.sqrt(train_mse) / max(train_rms, 1e-300),
                       "interpolation_mse": split_results["interpolation"].get("mse"),
                       "extrapolation_mse": split_results["extrapolation"].get("mse"),
                       "interpolation_nrmse": (math.sqrt(split_results["interpolation"]["mse"]) /
                           max(math.sqrt(mean_square(expected)), 1e-300)) if interpolation_valid else None,
                       "extrapolation_nrmse": (math.sqrt(split_results["extrapolation"]["mse"]) /
                           max(math.sqrt(mean_square([float(row["expected"]) for row in assessment.get("extrapolation", assessment.get("rows"))])), 1e-300)) if extrapolation_valid else None,
                       "interpolation_invalid_count": len(interpolation_rows) - len(predictions),
                       "extrapolation_invalid_count": len(assessment.get("extrapolation", assessment.get("rows"))) - len(split_results["extrapolation"].get("predictions", [])),
                       "probe_finite": probes_finite,
                       **receipt_metrics(receipt_by_id.get(run["run_id"])),
                       "training_selected_by_method": method_selected,
                       "global_training_selected": global_selected,
                       "strict_joint_recovery": threshold_hit(1e-24),
                       "joint_recovery_1e_12": threshold_hit(1e-12),
                       "joint_recovery_1e_8": threshold_hit(1e-8),
                       "mathematical_identity": identity})
    if manifest.get("require_execution_receipts") is True:
        # The gate authenticates scores_output as one immutable artifact. Keep
        # the training-only selection decisions inside that same artifact so
        # they cannot be lost or swapped as an unbound sidecar.
        output = {"schema": "phase3a-campaign-scoring-output-v1",
                  "selection_lock": selection_lock, "scores": scores}
    else:
        output = scores
    write_new(scores_output or work / "independent-scores.json", output)
    if "preflight_id" in manifest:
        status(work, "scorer", manifest, runs)


def aggregator(manifest: dict[str, Any], work: Path, scores_input: Path | None = None,
              report_output: Path | None = None) -> None:
    runs = manifest["runs"]
    if scores_input is None:
        scores_input = work / "independent-scores.json"
    score_payload = load(scores_input)
    selection_lock = None
    if isinstance(score_payload, dict):
        if score_payload.get("schema") != "phase3a-campaign-scoring-output-v1":
            raise ValueError("aggregate received an unknown scoring artifact schema")
        scores = score_payload.get("scores")
        selection_lock = score_payload.get("selection_lock")
        if not isinstance(selection_lock, dict) or selection_lock.get("schema") != "phase3a-training-selection-lock-v1":
            raise ValueError("aggregate scoring artifact lacks the training selection lock")
    else:
        scores = score_payload
    expected_ids = {row["run_id"] for row in runs}
    score_by_run = keyed_records(scores, "aggregate scores", expected_ids)
    if manifest.get("require_execution_receipts") is True:
        qualified_statuses = {"scored", "invalid_prediction", "verified_no_candidate",
                              "common_rescore_invalid", "target_resource_limit"}
        for score in scores:
            if type(score.get("status")) is not str or score.get("status") not in qualified_statuses:
                raise ValueError("campaign aggregate refuses an infrastructure or evidence-integrity failure")
    if selection_lock is not None:
        expected_datasets = {row.get("dataset_id", row.get("control_id")) for row in runs}
        decisions = selection_lock.get("decisions")
        if not isinstance(decisions, list):
            raise ValueError("selection lock decisions are malformed")
        decision_by_dataset = {row.get("dataset_id"): row for row in decisions if isinstance(row, dict)}
        if len(decision_by_dataset) != len(decisions) or set(decision_by_dataset) != expected_datasets:
            raise ValueError("selection lock dataset identity set differs from campaign")
        run_by_id = {row["run_id"]: row for row in runs}
        for dataset_id, decision in decision_by_dataset.items():
            selected = decision.get("selected_by_method")
            if not isinstance(selected, dict):
                raise ValueError("selection lock method decisions are malformed")
            referenced = [*decision.get("eligible_training_candidates", [])]
            referenced.extend(item for item in selected.values() if item is not None)
            if decision.get("selected_global") is not None:
                referenced.append(decision["selected_global"])
            if any(not isinstance(item, dict) or item.get("run_id") not in run_by_id or
                   run_by_id[item["run_id"]].get("dataset_id", run_by_id[item["run_id"]].get("control_id")) != dataset_id
                   for item in referenced):
                raise ValueError("selection lock references an unknown or mismatched run")
    per_control: dict[str, dict[str, int]] = {}
    for row in runs:
        item = per_control.setdefault(row["control_id"], {"run_count": 0, "exact_run_count": 0})
        item["run_count"] += 1
        item["exact_run_count"] += int(next(s for s in scores if s["run_id"] == row["run_id"])["exact"] is True)
    datasets = sorted({row.get("dataset_id", row.get("control_id")) for row in runs})
    methods = sorted({row.get("method") for row in runs})
    by_dataset_method: dict[str, dict[str, bool]] = {dataset: {} for dataset in datasets}
    individual = {method: [] for method in methods}
    for method in methods:
        for dataset in datasets:
            candidates = [score_by_run[row["run_id"]] for row in runs
                          if row.get("method") == method and row.get("dataset_id", row.get("control_id")) == dataset]
            if not candidates:
                continue
            for candidate in candidates:
                individual[method].append(candidate)
            if method == "evolution":
                selected = [candidate for candidate in candidates if candidate.get("training_selected_by_method") is True]
                recovered = bool(selected and selected[0].get("strict_joint_recovery") is True)
            else:
                recovered = any(candidate.get("strict_joint_recovery") is True for candidate in candidates)
            by_dataset_method[dataset][method] = recovered
    per_solver = {}
    for method in methods:
        values = [by_dataset_method[dataset].get(method, False) for dataset in datasets]
        scheduled = [row for row in runs if row.get("method") == method]
        cpu_rows = [score_by_run[row["run_id"]].get("process_tree_cpu_seconds") for row in scheduled]
        complete_cpu = len(cpu_rows) == len(scheduled) and all(
            isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value)) and value >= 0
            for value in cpu_rows)
        total_cpu = sum(float(value) for value in cpu_rows) if complete_cpu else None
        per_solver[method] = {"dataset_recovery_count": sum(values), "dataset_count": len(datasets),
            "dataset_recovery_rate": sum(values) / len(datasets),
            "individual_invocation_strict_hits": sum(x.get("strict_joint_recovery") is True for x in individual[method]),
            "individual_seed_or_invocation_count": len(individual[method]),
            "total_process_tree_cpu_seconds": total_cpu,
            "recovery_per_cpu_second": (sum(values) / total_cpu) if complete_cpu and total_cpu > 0 else None,
            "failure_status_counts": {status: sum(x.get("status") == status for x in individual[method])
                for status in sorted({str(x.get("status")) for x in individual[method]})},
            "mathematical_identity": {state: sum(x.get("mathematical_identity") == state for x in individual[method])
                for state in ("proved_same_serialized_expression", "disproved", "unresolved")}}
        if method == "evolution":
            per_solver[method]["per_seed"] = {seed: {
                "strict_hits": sum(x.get("strict_joint_recovery") is True for x in individual[method]
                                    if str(x.get("seed")) == seed),
                "calls": sum(str(x.get("seed")) == seed for x in individual[method])}
                for seed in sorted({str(x.get("seed")) for x in individual[method]})}
    pairwise = {}
    for i, a in enumerate(methods):
        for b in methods[i + 1:]:
            both = only_a = only_b = neither = 0
            for dataset in datasets:
                av, bv = by_dataset_method[dataset].get(a, False), by_dataset_method[dataset].get(b, False)
                both += int(av and bv); only_a += int(av and not bv)
                only_b += int(bv and not av); neither += int(not av and not bv)
            pairwise[f"{a}__{b}"] = {"both": both, "only_a": only_a, "only_b": only_b, "neither": neither,
                                      "union": both + only_a + only_b}
    union = sum(any(by_dataset_method[d].values()) for d in datasets)
    unique = {method: sum(by_dataset_method[d].get(method, False) and
                          not any(v for other, v in by_dataset_method[d].items() if other != method)
                          for d in datasets) for method in methods}
    heldout_oracle = sum(any(score_by_run[row["run_id"]].get("strict_joint_recovery") is True
                             for row in runs if row.get("dataset_id", row.get("control_id")) == dataset)
                         for dataset in datasets)
    identity_oracle = sum(any(score_by_run[row["run_id"]].get("mathematical_identity") ==
                              "proved_same_serialized_expression" for row in runs
                              if row.get("dataset_id", row.get("control_id")) == dataset) for dataset in datasets)
    leave_one_out = {method: sum(any(success for other, success in by_dataset_method[d].items() if other != method)
                                 for d in datasets) for method in methods}
    bindings_rows = bindings(runs)
    protocol_key = "preflight_id" if "preflight_id" in manifest else "protocol_id"
    report = {"status": "passed", protocol_key: manifest[protocol_key],
              "assessment_source": "synthetic" if "preflight_id" in manifest else
                  manifest.get("assessment_source", "campaign"),
              "run_count": len(runs), "scored_run_count": len(scores),
              "exact_run_count": sum(x["exact_run_count"] for x in per_control.values()),
              "per_control": per_control, "per_solver": per_solver, "pairwise": pairwise,
              "union_recovery_count": union, "unique_solver_contributions": unique,
              "leave_one_solver_out_union": leave_one_out,
              "datasets_with_no_strict_candidate": len(datasets) - heldout_oracle,
              "training_selected_winner_count": sum(x.get("global_training_selected") is True and
                                                       x.get("strict_joint_recovery") is True for x in scores),
              "retrospective_heldout_oracle_count": heldout_oracle,
              "retrospective_proved_identity_oracle_count": identity_oracle,
              "selection_lock_sha256": digest(canonical(selection_lock)) if selection_lock is not None else None,
              "run_ids": [r["run_id"] for r in runs],
              "run_bindings": bindings_rows}
    write_new(report_output or work / "scientific-report.json", report)
    if "preflight_id" in manifest:
        status(work, "aggregator", manifest, runs)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("runner", "verifier", "scorer", "aggregator"), required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--training-stdin", action="store_true")
    parser.add_argument("--training-bundle", type=Path)
    parser.add_argument("--candidate-output", type=Path)
    parser.add_argument("--candidate-outputs", type=Path, nargs="+")
    parser.add_argument("--verified-output", type=Path)
    parser.add_argument("--verified-receipts", type=Path, nargs="+")
    parser.add_argument("--assessment-bundle", type=Path, nargs="+")
    parser.add_argument("--scores-output", type=Path)
    parser.add_argument("--report-output", type=Path)
    parser.add_argument("--fake-adapter", type=Path)
    parser.add_argument("--synthetic-preflight-adapter", type=Path)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--rescorer", type=Path)
    parser.add_argument("--witness-checker", type=Path)
    parser.add_argument("--execution-receipts", type=Path, nargs="*")
    parser.add_argument("--scores-input", type=Path)
    args = parser.parse_args()
    manifest = load(args.manifest)
    stage_output = (args.candidate_output if args.stage == "runner" else
                    args.verified_output if args.stage == "verifier" else
                    args.scores_output if args.stage == "scorer" else args.report_output)
    work = args.workdir or (stage_output.resolve().parent if stage_output is not None
                            else args.manifest.resolve().parent)
    if args.stage == "runner":
        training_input = sys.stdin.buffer.read() if args.training_stdin else None
        runner(manifest, work, args.fake_adapter, args.adapter, args.cpu,
               training_input, args.candidate_output, args.training_bundle,
               args.synthetic_preflight_adapter)
    elif args.stage == "verifier":
        if args.rescorer is None:
            raise ValueError("verifier requires independent C++ rescorer")
        verifier(manifest, work, args.rescorer, args.candidate_outputs, args.verified_output)
    elif args.stage == "scorer":
        if args.rescorer is None:
            raise ValueError("scorer requires independent C++ rescorer")
        scorer(manifest, work, args.rescorer, args.execution_receipts or None,
               args.candidate_outputs, args.verified_receipts, args.assessment_bundle,
               args.scores_output, args.witness_checker)
    else:
        aggregator(manifest, work, args.scores_input, args.report_output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
