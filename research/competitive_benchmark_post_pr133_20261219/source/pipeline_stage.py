#!/usr/bin/env python3
"""Pinned stages used by both synthetic admission and the benchmark program."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value):
    p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def flatten(paths):
    output = []
    for path in paths or []:
        value = read(path)
        output.extend(value if isinstance(value, list) else [value])
    return output


def _synthetic_rows(path: str | Path) -> list[dict]:
    value = read(path)
    rows = value.get("rows") if isinstance(value, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("synthetic fixture must contain nonempty rows")
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get("inputs"), list)
                or not row["inputs"] or not all(type(x) in (int, float) and math.isfinite(x)
                                                  for x in row["inputs"])
                or type(row.get("expected")) not in (int, float)
                or not math.isfinite(row["expected"])):
            raise ValueError("malformed synthetic fixture row")
    return rows


def _synthetic_csv(path: Path, rows: list[dict]) -> None:
    import csv
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow([*(f"x{i}" for i in range(len(rows[0]["inputs"]))), "y"])
        for row in rows:
            if len(row["inputs"]) != len(rows[0]["inputs"]):
                raise ValueError("synthetic fixture input dimensions differ")
            writer.writerow([*row["inputs"], row["expected"]])


def _validate_constructive_initializer_record(candidate: dict) -> str:
    """Accept success or the provider's explicit deterministic resource fallback."""
    if not candidate.get("initializer_called"):
        raise ValueError("production initializer was not called")
    status = candidate.get("initializer_status")
    count, work = candidate.get("constructed_expressions"), candidate.get("initializer_work_units")
    if type(count) is not int or count < 0 or type(work) is not int or work < 0:
        raise ValueError("initializer work/count accounting is malformed")
    if status == "success":
        if count < 1 or candidate.get("initializer_fallback"):
            raise ValueError("successful initializer has no constructed expression or reports fallback")
    elif status == "resource_limit":
        if count != 0 or not candidate.get("initializer_fallback"):
            raise ValueError("resource-limit initializer did not report its deterministic fallback")
    else:
        raise ValueError(f"initializer returned unsupported status {status!r}")
    return status


def _validate_candidate_binding(candidate: dict, run: dict, *, qualification: bool) -> None:
    """Fail closed on identity claims; a timeout may omit adapter claims only outside qualification."""
    framework = run.get("framework")
    if framework is None:
        method = run.get("method", run.get("configuration"))
        framework = "Genetik" if method in {"A", "B", "C"} else method
    configuration = run.get("configuration", run.get("method"))
    framework_seed = run.get("framework_seed")
    if framework_seed is None:
        framework_seed = int(run["seed"]) if framework == "Genetik" else int(run["seed"]) % (2**32)
    seed_mapping = ("protocol_seed modulo 2**32" if framework in {"PySR", "PyOperon"}
                    else "protocol_seed unchanged")
    expected = {"run_id": run["run_id"], "task": run.get("task", run.get("control_id")),
                "framework": framework, "configuration": configuration,
                "protocol_seed": run["seed"], "framework_seed": framework_seed,
                "framework_seed_mapping": seed_mapping,
                "training_artifact": run.get("training_artifact"),
                "training_sha256": run.get("training_sha256")}
    protocol_binding = candidate.get("protocol_binding")
    if qualification and protocol_binding != expected:
        raise ValueError("candidate protocol binding differs from the frozen run")
    if protocol_binding is not None and protocol_binding != expected:
        raise ValueError("candidate protocol binding differs from the frozen run")
    claims = {"run_id": candidate.get("run_id"), "task": candidate.get("task"),
              "framework": candidate.get("framework"), "seed": candidate.get("seed")}
    for key, actual in claims.items():
        expected_value = run["seed"] if key == "seed" else expected.get(key)
        if actual is not None and actual != expected_value:
            raise ValueError(f"candidate {key} claim differs from the frozen run")
        if qualification and actual is None:
            raise ValueError(f"qualification candidate is missing its {key} claim")
    # Adapters historically use either public field name.  At least one
    # non-null claim is required for qualification; when both are present both
    # must agree.  This preserves strict identity binding without requiring
    # every adapter to duplicate the same value under two names.
    configuration_claims = [candidate[key] for key in ("configuration", "config")
                             if candidate.get(key) is not None]
    if any(value != configuration for value in configuration_claims):
        raise ValueError("candidate configuration claim differs from the frozen run")
    if qualification and not configuration_claims:
        raise ValueError("qualification candidate is missing its configuration claim")
    if candidate.get("framework_seed") is not None and candidate.get("framework_seed") != framework_seed:
        raise ValueError("candidate framework seed differs from the protocol mapping")
    if candidate.get("framework_seed_mapping") is not None and candidate.get("framework_seed_mapping") != seed_mapping:
        raise ValueError("candidate framework seed mapping differs from the protocol")
    if qualification and (candidate.get("framework_seed") != framework_seed or
                          candidate.get("framework_seed_mapping") != seed_mapping):
        raise ValueError("qualification candidate is missing its deterministic framework seed mapping")
    for key in ("training_artifact", "training_sha256"):
        if candidate.get(key) is not None and candidate[key] != expected.get(key):
            raise ValueError(f"candidate {key} differs from the frozen run")
        if qualification and candidate.get(key) != expected.get(key):
            raise ValueError(f"qualification candidate {key} differs from the frozen run")


def _fixture_run_manifest(manifest: dict, workdir: Path, *, include_assessment=False) -> dict:
    """Adapt frozen JSON fixtures to the same run shape consumed by normal stages."""
    controls = {row["id"]: row for row in manifest.get("controls", [])}
    if not controls or len(controls) != len(manifest["controls"]):
        raise ValueError("synthetic fixture controls are empty or duplicated")
    runs = []
    task_paths = {}
    for task, control in controls.items():
        if sha(Path(control["training"]["path"])) != control["training"].get("sha256"):
            raise ValueError(f"synthetic training fixture hash mismatch for {task}")
        train_rows = _synthetic_rows(control["training"]["path"])
        train_path = workdir / "fixtures" / f"{task}-training.csv"
        _synthetic_csv(train_path, train_rows)
        task_paths[task] = {"training": {"id": control["training"]["id"],
                                         "path": str(train_path),
                                         "sha256": sha(Path(control["training"]["path"])),
                                         "evaluation_path": str(train_path)}}
        if include_assessment:
            if sha(Path(control["assessment"]["path"])) != control["assessment"].get("sha256"):
                raise ValueError(f"synthetic assessment fixture hash mismatch for {task}")
            assess_rows = _synthetic_rows(control["assessment"]["path"])
            assess_path = workdir / "fixtures" / f"{task}-assessment.csv"
            _synthetic_csv(assess_path, assess_rows)
            task_paths[task]["assessment"] = {"id": control["assessment"]["id"],
                                              "path": control["assessment"]["path"],
                                              "sha256": sha(Path(control["assessment"]["path"])),
                                              "evaluation_path": str(assess_path)}
    for row in manifest.get("runs", []):
        control_id = row["control_id"]
        if control_id not in controls:
            raise ValueError(f"unknown synthetic control for run {row.get('run_id')}")
        control = controls[control_id]
        training_ids = {control["training"]["id"], control.get("protocol_training_artifact")}
        assessment_ids = {control.get("assessment", {}).get("id"),
                          control.get("protocol_assessment_artifact")}
        if (row.get("training_artifact") not in training_ids
                or (include_assessment and row.get("assessment_artifact") not in assessment_ids)):
            raise ValueError(f"synthetic run artifact association is invalid for {row.get('run_id')}")
        run = {"run_id": row["run_id"], "control_id": control_id, "method": row["method"],
                     "task": control_id, "task_family": "recent",
                     "configuration": row["method"], "seed": row["seed"],
                     "training_path": task_paths[control_id]["training"]["path"],
                     "training_artifact": controls[control_id]["training"]["id"],
                     "training_sha256": task_paths[control_id]["training"]["sha256"]}
        run["framework"] = "Genetik" if row["method"] in {"A", "B", "C"} else row["method"]
        run["framework_seed"] = int(row["seed"]) if run["framework"] == "Genetik" else int(row["seed"]) % (2**32)
        if include_assessment:
            run.update({"assessment_artifact": controls[control_id]["assessment"]["id"],
                        "assessment_sha256": task_paths[control_id]["assessment"]["sha256"]})
        runs.append(run)
    if len(runs) != manifest.get("expected_run_count") or len({r["run_id"] for r in runs}) != len(runs):
        raise ValueError("synthetic fixture run identities/count do not match frozen manifest")
    return {"runs": runs, "tasks": [{"task": task, **paths} for task, paths in task_paths.items()],
            "preflight_id": manifest["preflight_id"],
            "qualification": bool(manifest.get("qualification"))}


def preflight_runner(args, manifest):
    """Use fixed adapter exports; all later stages use production evaluators."""
    workdir = Path(args.output).parent
    normalized = _fixture_run_manifest(manifest, workdir)
    from independent_eval import evaluate, read_csv
    result = []
    for run in normalized["runs"]:
        x, _ = read_csv(run["training_path"])
        candidate = {key: run[key] for key in ("run_id", "control_id", "method", "task",
                                                "task_family", "configuration", "seed")}
        candidate.update({"framework": run["framework"], "config": run["configuration"],
                          "framework_seed": run["framework_seed"],
                          "framework_seed_mapping": ("protocol_seed modulo 2**32"
                              if run["framework"] in {"PySR", "PyOperon"}
                              else "protocol_seed unchanged"),
                          "training_artifact": run["training_artifact"],
                          "training_sha256": run["training_sha256"],
                          "protocol_binding": {key: run[key] for key in (
                              "run_id", "task", "framework", "configuration",
                              "framework_seed", "training_artifact", "training_sha256")}})
        candidate["protocol_binding"]["protocol_seed"] = run["seed"]
        candidate["protocol_binding"]["framework_seed_mapping"] = (
            "protocol_seed modulo 2**32" if run["framework"] in {"PySR", "PyOperon"}
            else "protocol_seed unchanged")
        predictions = evaluate("0", x).tolist()
        candidate.update({"expression": "0", "public_training_predictions": predictions,
                          "predictions": predictions, "training_artifact": run["training_artifact"],
                          "training_sha256": run["training_sha256"],
                          "candidate_status": "available", "dispatch_status": "completed",
                          "fixture_adapter": "deterministic-synthetic-v1"})
        result.append(candidate)
    write(args.output, result)


def runner(args, manifest):
    if manifest.get("preflight_id"):
        return preflight_runner(args, manifest)
    from dispatch import search
    config = read(args.manifest)
    # The allowlisted run manifest is the single source of truth for the
    # training artifact.  The descriptor supplies that manifest, not a second
    # independently bound --training-bundle path.  Requiring the explicit
    # path and digest here prevents a fallback to any ambient/default dataset.
    training = config.get("training_path")
    training_digest = config.get("training_sha256")
    if not isinstance(training, str) or not training or not isinstance(training_digest, str):
        raise ValueError("runner manifest must bind training_path and training_sha256")
    training_path = Path(training).resolve(strict=True)
    if not training_path.is_file() or sha(training_path) != training_digest:
        raise ValueError("runner training artifact hash mismatch")
    from independent_eval import read_csv
    train_x, train_y = read_csv(training_path)
    if config.get("dimensions") is not None and config["dimensions"] != train_x.shape[1]:
        raise ValueError("runner training dimensions differ from the frozen schema")
    if config.get("training_rows") is not None and config["training_rows"] != train_x.shape[0]:
        raise ValueError("runner training row count differs from the frozen schema")
    if not all(math.isfinite(float(value)) for value in train_y):
        raise ValueError("runner training targets must be finite")
    config["training_path"] = str(training_path)
    search(config)
    candidate_path = Path(config["output_directory"]) / "candidate.json"
    candidate = read(candidate_path)
    write(args.output, candidate)


def verifier(args, manifest):
    preflight_mode = bool(manifest.get("preflight_id"))
    if preflight_mode:
        manifest = _fixture_run_manifest(manifest, Path(args.output).parent)
    from independent_eval import complexity, evaluate, read_csv, validate_expression
    candidate_rows = flatten(args.candidate_output)
    candidates = {row["run_id"]: row for row in candidate_rows if isinstance(row, dict) and "run_id" in row}
    expected_ids = {row["run_id"] for row in manifest["runs"]}
    if len(candidates) != len(candidate_rows):
        raise ValueError("candidate output contains malformed or duplicate run identities")
    if set(candidates) != expected_ids:
        raise ValueError("synthetic candidate identities differ from the frozen run matrix")
    receipts = []
    for run in manifest["runs"]:
        candidate = candidates.get(run["run_id"])
        if preflight_mode and candidate is not None:
            if any(candidate.get(key) != run.get(source) for key, source in (
                    ("run_id", "run_id"), ("control_id", "control_id"), ("method", "method"),
                    ("seed", "seed"), ("training_artifact", "training_artifact"),
                    ("training_sha256", "training_sha256"))):
                raise ValueError(f"synthetic candidate association/training binding is invalid for {run['run_id']}")
        status = "missing_export"
        record = {key: run[key] for key in ("run_id", "task", "task_family", "configuration", "seed")}
        for key in ("control_id", "method"):
            if key in run:
                record[key] = run[key]
        if candidate and candidate.get("expression"):
            try:
                _validate_candidate_binding(candidate, run, qualification=bool(manifest.get("qualification")))
                x, y = read_csv(run["training_path"])
                validate_expression(candidate["expression"], run["task_family"])
                pred = evaluate(candidate["expression"], x)
                mse = float(((pred - y) ** 2).mean())
                nodes, depth, ops = complexity(candidate["expression"])
                status = "verified" if math.isfinite(mse) and nodes <= 25 and depth <= 8 else "invalid_export"
                native = candidate.get("native_training_predictions") or candidate.get("public_training_predictions")
                parity = "unavailable"
                if native is not None:
                    import numpy as np
                    n = np.asarray(native, dtype=float)
                    parity = "match" if n.shape == pred.shape and np.all(np.abs(n-pred) <= 2e-7 + 2e-7*np.abs(n)) else "mismatch"
                    if parity == "mismatch": status = "inconsistent_export"
                record.update({"expression": candidate["expression"], "training_mse": mse,
                    "training_target_rms": float((y*y).mean() ** 0.5), "nodes": nodes,
                    "depth": depth, "operators": ops, "native_parity": parity,
                    "candidate_status": candidate.get("candidate_status"),
                    "dispatch_status": candidate.get("dispatch_status"),
                    "candidate_sha256": hashlib.sha256(json.dumps(candidate, sort_keys=True,
                        separators=(",", ":")).encode()).hexdigest()})
                # Preserve adapter-level phase measurements in the verified
                # receipt; the scorer carries them into the final row.
                for source, target in (("adapter_cpu_seconds", "adapter_cpu_seconds"),
                    ("adapter_elapsed_seconds", "adapter_elapsed_seconds"),
                    ("import_startup_seconds", "startup_seconds"),
                    ("search_and_fit_seconds", "search_and_fit_seconds"),
                    ("export_seconds", "export_seconds"),
                    ("initializer_called", "initializer_called"),
                    ("initializer_status", "initializer_status"),
                    ("constructed_expressions", "constructed_expressions"),
                    ("initializer_work_units", "initializer_work_units"),
                    ("initializer_fallback", "initializer_fallback")):
                    if source in candidate:
                        record[target] = candidate[source]
                if manifest.get("qualification"):
                    if status != "verified" or parity != "match":
                        raise ValueError(f"adapter export qualification failed for {run['run_id']}: status={status}, parity={parity}")
                    if run.get("configuration") == "C":
                        _validate_constructive_initializer_record(candidate)
            except Exception as error:
                status = "invalid_export"
                record["verification_error"] = f"{type(error).__name__}: {error}"
                if manifest.get("qualification"):
                    raise
        elif manifest.get("qualification"):
            raise ValueError(f"qualification candidate is missing an export for {run['run_id']}")
        if manifest.get("qualification") and candidate:
            _validate_candidate_binding(candidate, run, qualification=True)
        record["status"] = status
        receipts.append(record)
    write(args.output, receipts)


def scorer(args, manifest):
    preflight_mode = bool(manifest.get("preflight_id"))
    if preflight_mode:
        manifest = _fixture_run_manifest(manifest, Path(args.output).parent, include_assessment=True)
        manifest["datasets"] = {row["task"]: {**row["assessment"]}
                                for row in manifest["tasks"]}
        manifest["tasks"] = [{"task": row["task"], "training_path": row["training"]["path"]}
                             for row in manifest["tasks"]]
    from independent_eval import evaluate, read_csv
    candidate_rows = flatten(args.candidate_output)
    receipt_rows = flatten(args.verified_receipts)
    candidates = {row["run_id"]: row for row in candidate_rows}
    receipts = {row["run_id"]: row for row in receipt_rows}
    if len(candidates) != len(candidate_rows) or len(receipts) != len(receipt_rows):
        raise ValueError("candidate or verified receipt output contains duplicate run identities")
    if set(candidates) != {run["run_id"] for run in manifest["runs"]}:
        raise ValueError("candidate output identities differ from the run manifest")
    if set(receipts) != {run["run_id"] for run in manifest["runs"]}:
        raise ValueError("verified receipt identities differ from the run manifest")
    execution_receipts = {}
    candidate_source_hashes = {}
    for source_path in args.candidate_output:
        source = read(source_path)
        source_rows = source if isinstance(source, list) else [source]
        for source_row in source_rows:
            if not isinstance(source_row, dict) or not isinstance(source_row.get("run_id"), str):
                raise ValueError("candidate output contains a malformed run identity")
            if source_row["run_id"] in candidate_source_hashes:
                raise ValueError("candidate output contains duplicate source run identities")
            candidate_source_hashes[source_row["run_id"]] = sha(Path(source_path))
    for path in getattr(args, "execution_receipts", None) or []:
        value = read(path)
        if not isinstance(value, dict) or not isinstance(value.get("run_id"), str):
            raise ValueError("execution receipt is malformed")
        if value["run_id"] in execution_receipts:
            raise ValueError("execution receipts contain duplicate run identities")
        if value.get("status") != "completed":
            raise ValueError(f"execution receipt is not a completed search: {value['run_id']}")
        execution_receipts[value["run_id"]] = (value, Path(path))
    if execution_receipts and set(execution_receipts) != {run["run_id"] for run in manifest["runs"]}:
        raise ValueError("execution receipt identities differ from the frozen run set")
    bundle = read(args.assessment_bundle)
    if manifest.get("preflight_id"):
        bundled = {row["id"]: row for row in bundle.get("controls", [])}
        if set(bundled) != set(manifest["datasets"]):
            raise ValueError("synthetic assessment bundle control identities differ")
        for task, dataset in manifest["datasets"].items():
            fixture = bundled[task].get("assessment", {})
            if (fixture.get("id") != dataset["id"] or fixture.get("path") != dataset["path"]
                    or fixture.get("sha256") != dataset["sha256"]):
                raise ValueError(f"synthetic assessment bundle is misassociated for {task}")
        datasets = manifest["datasets"]
    else:
        datasets = bundle.get("datasets", {})
    # Validate evidence identity before mathematical evaluation.  Corrupt or
    # misbound artifacts are campaign failures; only an otherwise valid
    # expression that cannot be evaluated on the assessment domain is a
    # mathematical outcome.
    datasets = datasets if isinstance(datasets, dict) else {}
    assessment_rows = {}
    for run in manifest["runs"]:
        if run["task"] not in datasets:
            raise ValueError(f"assessment dataset is missing for task {run['task']}")
        dataset = datasets[run["task"]]
        if (dataset.get("id") != run.get("assessment_artifact")
                or dataset.get("sha256") != run.get("assessment_sha256")):
            raise ValueError(f"assessment binding differs from the frozen run for {run['run_id']}")
        assessment_path = Path(dataset["path"]).resolve(strict=True)
        if sha(assessment_path) != dataset["sha256"]:
            raise ValueError(f"assessment artifact integrity mismatch for {run['task']}")
        # Parse once outside the candidate-error handler: malformed data is
        # infrastructure/evidence failure, never an invalid equation.
        assessment_rows[run["task"]] = read_csv(dataset.get("evaluation_path", assessment_path))
        if not preflight_mode and sha(Path(run["training_path"])) != run["training_sha256"]:
            raise ValueError(f"training artifact integrity mismatch for {run['task']}")
    scored = []
    for run in manifest["runs"]:
        # The validation loop above leaves its final `dataset` binding in
        # local scope. Select the matching assessment for every run here;
        # otherwise all scored rows can silently inherit the last workload's
        # artifact identity despite using task-specific prediction rows.
        dataset = datasets[run["task"]]
        candidate = candidates.get(run["run_id"], {})
        receipt = receipts.get(run["run_id"], {})
        row = {key: run[key] for key in ("run_id", "task", "task_family", "configuration", "seed")}
        for key in ("control_id", "method"):
            if key in run:
                row[key] = run[key]
        row["verification_status"] = receipt.get("status", "missing_receipt")
        row.update({"expression": candidate.get("expression"), "training_mse": receipt.get("training_mse"),
                    "candidate_status": candidate.get("candidate_status", "missing_export"),
                    "dispatch_status": candidate.get("dispatch_status", "missing_process_record"),
                    "primary_recovery": False})
        # Preserve adapter timings from the actual dispatcher record and the
        # independently verified runner-execution receipt when supplied by
        # the frozen supervisor.  None means unavailable, never zero.
        for key in ("adapter_cpu_seconds", "adapter_elapsed_seconds",
                    "startup_seconds", "search_and_fit_seconds", "export_seconds",
                    "process_tree_cpu_seconds", "charged_cpu_seconds",
                    "elapsed_seconds", "charged_elapsed_seconds",
                    "initializer_called", "initializer_status",
                    "constructed_expressions", "initializer_work_units",
                    "initializer_fallback"):
            if key in receipt:
                row[key] = receipt[key]
            elif key in candidate:
                row[key] = candidate[key]
        if receipt.get("status") == "verified":
            candidate_sha = hashlib.sha256(json.dumps(candidate, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest()
            if receipt.get("candidate_sha256") != candidate_sha:
                raise ValueError("verified receipt does not bind the submitted candidate")
            if any(receipt.get(key) != run.get(key) for key in
                   ("run_id", "task", "task_family", "configuration", "seed")):
                raise ValueError("verified receipt is associated with a different run")
            if (candidate.get("run_id") != run["run_id"]
                    or candidate.get("task") != run["task"]
                    or candidate.get("seed") != run["seed"]
                    or any(candidate.get(key) is not None and candidate[key] != run["configuration"]
                           for key in ("configuration", "config"))):
                raise ValueError("candidate identity is associated with a different run")
            execution_record = execution_receipts.get(run["run_id"])
            if execution_receipts:
                execution_receipt, execution_path = execution_record
                protocol_digest = execution_receipt.get("protocol_sha256")
                if (not isinstance(protocol_digest, str) or len(protocol_digest) != 64
                        or any(ch not in "0123456789abcdef" for ch in protocol_digest)
                        or execution_receipt.get("run_id") != run["run_id"]
                        or execution_receipt.get("status") != "completed"):
                    raise ValueError("execution receipt is not bound to the verified search")
                output_slot = execution_receipt.get("output_slots", {}).get("candidate_outputs")
                if (not isinstance(output_slot, dict)
                        or output_slot.get("sha256") != candidate_source_hashes.get(run["run_id"])):
                    raise ValueError("execution receipt does not bind the candidate output artifact")
                row.update({"process_tree_cpu_seconds": execution_receipt.get("worker_process_tree_cpu_seconds",
                            execution_receipt.get("cpu_seconds")),
                    "charged_cpu_seconds": execution_receipt.get("charged_cpu_seconds"),
                    "elapsed_seconds": execution_receipt.get("target_wall_seconds",
                            execution_receipt.get("wall_seconds")),
                    "charged_elapsed_seconds": execution_receipt.get("charged_wall_seconds"),
                    "peak_rss_bytes_lower_bound": execution_receipt.get("peak_process_group_rss_bytes"),
                    "execution_receipt_sha256": sha(execution_path)})
            try:
                x, y = assessment_rows[run["task"]]
                pred = evaluate(candidate["expression"], x)
                mse = float(((pred-y) ** 2).mean())
                exact = bool((pred == y).all())
                scale = max(1.0, float((y*y).mean() ** 0.5))
                train_x, train_y = read_csv(run["training_path"])
                tr_scale = max(1.0, float((train_y*train_y).mean() ** 0.5))
                nrmse = mse ** 0.5 / tr_scale
                row.update({"heldout_mse": mse, "heldout_rmse": mse ** 0.5,
                    "normalized_rmse": nrmse, "heldout_scale": scale,
                    "recovered_historical_nrmse": nrmse <= 1e-6,
                    "recovered_recent_mse": mse <= 1e-4,
                    "exact_assessment_match": exact, "exact": exact,
                    "checked_observations": int(len(y)),
                    "assessment_artifact": dataset["id"],
                    "assessment_sha256": dataset["sha256"],
                    "predictions": pred.tolist(),
                    "primary_recovery": nrmse <= 1e-6 if run["task_family"] in ("historical", "feynman") else mse <= 1e-4,
                    "heldout_status": "scored"})
            except Exception as error:
                row.update({"heldout_status": "invalid_on_assessment",
                            "assessment_error": f"{type(error).__name__}: {error}"})
        else:
            row.update({"heldout_mse": None, "normalized_rmse": None,
                        "recovered_historical_nrmse": False, "recovered_recent_mse": False,
                        "primary_recovery": False,
                        "heldout_status": "unavailable"})
        scored.append(row)
    write(args.output, scored)


def aggregator(args, manifest):
    if manifest.get("preflight_id"):
        scores = flatten(args.scores_input)
        expected = manifest.get("runs", [])
        by_id = {row.get("run_id"): row for row in scores if isinstance(row, dict)}
        if len(by_id) != len(scores) or set(by_id) != {row["run_id"] for row in expected}:
            raise ValueError("synthetic aggregate score identities differ from the frozen run set")
        for run in expected:
            score = by_id[run["run_id"]]
            if any(score.get(key) != run.get(key)
                   for key in ("run_id", "control_id", "method", "seed")):
                raise ValueError(f"synthetic aggregate score binding differs for {run['run_id']}")
            if score.get("task") != run.get("task", run.get("control_id")):
                raise ValueError(f"synthetic aggregate score binding differs for {run['run_id']}")
        exact = sum(row.get("exact_assessment_match") is True for row in scores)
        if len(scores) != manifest.get("expected_run_count"):
            raise ValueError("synthetic aggregate row count differs from the frozen run set")
        report = {"preflight_id": manifest["preflight_id"], "assessment_source": "synthetic",
                  "run_count": len(expected), "scored_run_count": len(scores),
                  "exact_run_count": exact, "status": "passed" if exact == len(expected) else "failed",
                  "run_ids": [row["run_id"] for row in expected],
                  "run_bindings": [{key: row[key] for key in ("run_id", "control_id", "method", "seed")}
                                   for row in expected],
                  "per_control": {}}
        for row in expected:
            bucket = report["per_control"].setdefault(row["control_id"], {"run_count": 0, "exact_run_count": 0})
            bucket["run_count"] += 1
            bucket["exact_run_count"] += int(by_id[row["run_id"]].get("exact_assessment_match") is True)
        if any(row.get("heldout_status") != "scored"
               or row.get("checked_observations") != len(row.get("predictions", []))
               for row in scores):
            raise ValueError("synthetic score has an invalid assessment observation count/status")
        write(args.output, report)
        if report["status"] != "passed":
            raise ValueError("synthetic aggregate contains inexact assessments")
        return
    from assess import aggregate_rows
    aggregate_rows(flatten(args.scores_input), args.output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("runner", "verifier", "scorer", "aggregator"))
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--candidate-output", nargs="*"); parser.add_argument("--verified-receipts", nargs="*")
    parser.add_argument("--assessment-bundle"); parser.add_argument("--scores-input", nargs="*")
    parser.add_argument("--execution-receipts", nargs="*", default=[])
    parser.add_argument("--output", required=True)
    args = parser.parse_args(); manifest = read(args.manifest)
    {"runner": runner, "verifier": verifier, "scorer": scorer, "aggregator": aggregator}[args.stage](args, manifest)


if __name__ == "__main__":
    main()
