#!/usr/bin/env python3
"""Bounded deterministic adapter contracts; this does not execute the pilot."""
from __future__ import annotations

import hashlib
import json
import math
import os
import pathlib
import shutil
import sys
import tempfile
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts.bounded_process import run_bounded_process  # noqa: E402

ACCOUNTING: list[dict[str, float | str]] = []


def supervised(argv: list[str], payload: bytes, env: dict[str, str], cwd: pathlib.Path,
               limits: dict[str, Any]) -> dict[str, Any]:
    result = run_bounded_process(argv, payload, env, cwd, limits)
    ACCOUNTING.append({"status": str(result.get("status")),
                       "target_tree_cpu": float(result.get("cpu_seconds") or 0),
                       "supervisor_cpu_lower_bound": float(result.get("supervisor_cpu_seconds") or 0),
                       "worker_wall": float(result.get("wall_seconds") or 0)})
    return result


def unit(k: int, multiplier: int, modulus: int = 127) -> float:
    return ((k * multiplier) % modulus - (modulus - 1) / 2) / ((modulus - 1) / 2)


def rows(name: str) -> tuple[int, list[tuple[tuple[float, ...], float]]]:
    out: list[tuple[tuple[float, ...], float]] = []
    if name == "quadratic3":
        for i in range(128):
            x = tuple(unit(i, m) for m in (37, 53, 71))
            a, b, c = x
            out.append((x, 0.25 + 0.4 * a - 0.2 * b + 0.3 * c * c + 0.2 * a * b))
        return 3, out
    if name == "pair3":
        for i in range(128):
            x = ((i % 16) - 7.5) / 10.0
            y = ((i // 16) - 3.5) / 5.0
            z = ((i * 43) % 127 - 63) / 88.0
            out.append(((x, y, z), 0.625 * math.cos(0.5 * (x * y)) + 0.75 * math.sin(0.5 * z)))
        return 3, out
    if name == "composition3":
        for i in range(128):
            x = ((i * 17) % 137 - 68) / 80.0
            y = ((i * 29) % 139 - 69) / 80.0
            z = ((i * 37) % 149 - 74) / 80.0
            out.append(((x, y, z), 0.75 * math.sin(0.625 * x + 0.625 * y) + 0.375))
        return 3, out
    if name == "rational1":
        for i in range(128):
            x = ((i * 43) % 127 - 63) / 64.0
            out.append(((x,), (0.5 + 0.4 * x) / (1.0 + 0.2 * x)))
        return 1, out
    if name in {"rational2", "separable2"}:
        nx, ny = (16, 8)
        for ix in range(nx):
            x = -0.9 + 1.8 * ix / (nx - 1)
            for iy in range(ny):
                y = -0.85 + 1.7 * iy / (ny - 1)
                value = ((0.5 + 0.3 * x - 0.2 * y + 0.1 * x * y) /
                         (1.0 + 0.1 * x - 0.05 * y)) if name == "rational2" else math.sin(x) + 0.4 * y
                out.append(((x, y), value))
        return 2, out
    if name == "constant3":
        for i in range(128):
            out.append((tuple(unit(i, m) for m in (37, 53, 71)), 0.5))
        return 3, out
    if name == "rankdef3":
        for i in range(128):
            x = unit(i, 37)
            out.append(((x, x, x), 0.3 + 0.2 * x))
        return 3, out
    if name == "domain1":
        for i, x in enumerate((-1.0, -0.5, 0.25, 0.75)):
            out.append(((x,), float(i)))
        return 1, out
    raise ValueError(f"unknown engineering fixture: {name}")


def encode(dims: int, observations: list[tuple[tuple[float, ...], float]]) -> bytes:
    lines = [f"{dims} {len(observations)}"]
    for coordinates, target in observations:
        if len(coordinates) != dims or not all(math.isfinite(x) for x in coordinates + (target,)):
            raise ValueError("fixture is not finite and rectangular")
        lines.append(" ".join(format(x, ".17g") for x in (*coordinates, target)))
    return ("\n".join(lines) + "\n").encode("ascii")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_hash(value: Any) -> str:
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def parse_child_output(raw: bytes) -> tuple[dict[str, Any] | None, str | None]:
    if not raw:
        return None, "missing_output"
    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, "malformed_output"
    if not isinstance(value, dict):
        return None, "malformed_output"
    return value, None


def expected_configuration(solver: str, mode: str, dims: int, count: int) -> dict[str, Any]:
    nodes, depth, stack = (255, 16, 4096) if solver == "rational2" else (31, 8, 2048)
    operators = ["add", "subtract", "multiply", "divide", "sin", "cos", "exp"]
    if mode == "no-multiply":
        operators.remove("multiply")
    result: dict[str, Any] = {
        "schema": 2, "solver": solver, "mode": mode, "objective": "unweighted_mse",
        "dimensions": dims, "training_rows": count,
        "expression_limits": {"nodes": nodes, "depth": depth, "max_abs_constant": 2, "max_stack": stack},
        "grammar": {"operators": operators, "constants": [-2, -1, 0, 1, 2],
                    "initial_depth": 4, "mutation_depth": 3},
    }
    if solver == "quadratic":
        result["fit"] = {"max_work_units": 1 if mode == "low-work" else 100000000,
                         "max_workspace_bytes": 67108864, "max_rows": 10000,
                         "max_dimensions": 8, "minimum_pivot_ratio": 1e-10,
                         "max_normalized_training_sse": 1e-12}
    elif solver == "pair":
        result["fit"] = {"max_pair_visits": 1 if mode == "low-work" else 599352,
                         "max_fit_loss_attempts": 1536, "max_relative_residual": 1e-12}
    elif solver == "composition":
        result["fit"] = {"policy": "residual_ranked_profiled_retry",
                         "max_screen_visits": 1 if mode == "low-work" else 52992,
                         "max_fit_loss_attempts": 1152, "max_estimated_screen_bytes": 2097152,
                         "max_reconstruction_units": 40000000, "max_reconstruction_evaluations": 1000000}
    elif solver == "rational1":
        result["fit"] = {"max_numerator_degree": 3, "max_denominator_degree": 3, "max_rows": 10000,
                         "max_parameters": 8, "max_workspace_bytes": 33554432,
                         "max_arithmetic_operations": 1 if mode == "low-work" else 1000000,
                         "max_linear_algebra_operations": 50000000, "max_abs_coefficient": 2,
                         "minimum_abs_denominator": 1e-10, "complexity_weight": 1,
                         "operators": ["add", "multiply", "divide", "powi"], "refine_with_lm": False,
                         "expression_limits": [31, 8, 2, 2048]}
    elif solver == "rational2":
        result["fit"] = {"max_numerator_degree": 2, "max_denominator_degree": 2, "max_rows": 10000,
                         "max_parameters": 11, "max_workspace_bytes": 33554432,
                         "max_arithmetic_operations": 1 if mode == "low-work" else 10000000,
                         "max_linear_algebra_operations": 100000000, "max_abs_coefficient": 2,
                         "minimum_abs_denominator": 1e-10, "minimum_pivot_ratio": 1e-12,
                         "complexity_weight": 1, "refine_with_lm": False,
                         "operators": ["add", "multiply", "divide", "powi"],
                         "expression_limits": [255, 16, 2, 4096]}
    elif solver == "evolution":
        fit = mode == "fit-calibration"
        result["search"] = {"population": 32 if fit else 20, "generation_attempts": 80 if fit else 2,
                            "candidate_ceiling": 2048 if fit else 60,
                            "training_loss_ceiling": 2000 if fit else 1000, "seed": "argv:uint32",
                            "elites": 2, "crossover_rate": 0.9, "mutation_rate": 0.35,
                            "selection": "prediction_loss", "initial_expression_slots": 0,
                            "max_initializer_work_units": 0, "training_loss_threshold": 0,
                            "final_refinement": False, "fit_every_generations": 4 if fit else 1,
                            "constant_fit": ({"method": "coordinate", "lower": -2, "upper": 2,
                                              "initial_step": 0.25, "minimum_step": 0.0001,
                                              "max_loss_attempts_per_fit": 24, "max_sweeps": 4,
                                              "max_proposals": 256, "rank_aware": False,
                                              "rank_aware_fallback": False} if fit else None)}
    elif solver == "separable":
        result["detector"] = {"shape": "complete_two_variable_rectangular_grid",
                              "max_observations": 4096, "max_operations": 1000000,
                              "max_estimated_memory_bytes": 1048576, "absolute_tolerance": 1e-10,
                              "relative_tolerance": 1e-8, "minimum_pivot_magnitude": 1e-12}
        result["model_limits"] = [31, 8, 2, 2048]
        result["component_limits"] = [[15, 5, 2, 128], [15, 5, 2, 128]]
        result["component_grammar_depth"] = [2, 2]
        result["search_population"] = 20
        result["generation_attempts"] = 2
        result["candidate_ceiling"] = 60
        result["training_loss_ceiling"] = 1000
        result["search_elites"] = 2
        result["crossover_rate"] = 0.9
        result["mutation_rate"] = 0.35
        result["search_initial_expression_slots"] = 0
        result["search_final_refinement"] = False
    return result


def verify_binding(record: dict[str, Any], receipt: dict[str, Any], expected: dict[str, Any],
                   payload: bytes) -> None:
    actual_digest = digest(payload)
    if expected.get("training_sha256") != actual_digest:
        raise ValueError("expected training digest does not match staged bytes")
    if receipt.get("stdin_sha256") != actual_digest or receipt.get("stdin_bytes") != len(payload):
        raise ValueError("execution receipt is not bound to exact staged input bytes")
    if receipt.get("stdin_delivery_complete") is not True:
        raise ValueError("execution receipt does not prove complete delivery of staged training bytes")
    if receipt.get("run_id") != expected.get("run_id") or record.get("run_id") != expected.get("run_id"):
        raise ValueError("run identity mismatch or stale receipt")
    if record.get("training_sha256") != actual_digest:
        raise ValueError("adapter output training identity differs from staged bytes")
    for field in ("solver", "fixture_id", "seed", "dimensions", "training_rows"):
        if record.get(field) != expected.get(field):
            raise ValueError(f"adapter output {field} differs from scheduled identity")
    if record.get("effective_configuration") != expected.get("effective_configuration"):
        raise ValueError("effective solver configuration differs from frozen expectation")
    if record.get("configuration_id") != expected.get("configuration_id"):
        raise ValueError("configuration identifier differs from frozen effective configuration")
    if receipt.get("argv_sha256") != expected.get("argv_sha256"):
        raise ValueError("execution receipt command differs from scheduled command")
    if receipt.get("argv_redacted") != expected.get("argv_redacted"):
        raise ValueError("execution receipt argument identity differs from schedule")
    if receipt.get("configured_limits") != expected.get("configured_limits"):
        raise ValueError("execution receipt resource settings differ from scheduled reservation")
    if receipt.get("stdout_sha256") != digest(expected["stdout_bytes"]):
        raise ValueError("execution receipt output digest mismatch")
    receipt_copy = dict(receipt)
    claimed_receipt_sha = receipt_copy.pop("receipt_sha256", None)
    if claimed_receipt_sha != canonical_hash(receipt_copy):
        raise ValueError("execution receipt self-binding mismatch")


def invoke(binary: pathlib.Path, solver: str, fixture: str, seed: int = 1729,
           mode: str = "normal", *, rows_override: int | None = None,
           claimed_digest: str | None = None,
           override_payload: bytes | None = None, run_id_override: str | None = None,
           output_mutator=None, cwd_override: pathlib.Path | None = None,
           address_space: int = 512 * 1024 * 1024) -> tuple[dict, float, int]:
    dims, observations = rows(fixture)
    if rows_override is not None:
        observations = observations[:rows_override]
    payload = override_payload if override_payload is not None else encode(dims, observations)
    input_digest = digest(payload)
    claim = claimed_digest if claimed_digest is not None else input_digest
    run_id = run_id_override or f"eng3a-{solver}-{fixture}-{seed}-{mode}-{input_digest[:12]}"
    allowed = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    if not allowed or not shutil.which("taskset"):
        raise RuntimeError("qualification requires taskset and a nonempty inherited CPU affinity set")
    cpu = allowed[0]
    argv = [shutil.which("taskset"), "-c", str(cpu), str(binary), solver, fixture,
            str(seed), claim, mode, run_id]
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C", "LC_ALL": "C"}
    limits = {"max_cpu_seconds": 6.0 if mode == "fit-calibration" else 10.0,
              "max_wall_seconds": 20.0, "max_address_space_bytes": address_space,
              "max_stdin_bytes": 1024 * 1024, "max_output_bytes": 1024 * 1024,
              "max_file_bytes": 1024 * 1024, "supervisor_cpu_seconds": 3}
    started = time.monotonic()
    result = supervised(argv, payload, env, cwd_override or ROOT, limits)
    elapsed = time.monotonic() - started
    out_bytes = result.get("stdout", b"")
    record, output_error = parse_child_output(out_bytes)
    if record is None:
        record = {"schema": 2, "run_id": run_id, "solver": solver, "fixture_id": fixture,
                  "seed": seed, "training_sha256": claim, "eligible": None, "attempted": None,
                  "execution_completed": False, "native_status": "no_valid_adapter_output",
                  "native_admitted": None, "candidate_returned": False,
                  "common_rescore_valid": False, "export_consistent": False,
                  "failure_class": output_error}
    if output_mutator:
        record = output_mutator(dict(record))
    argv_sha = digest(json.dumps(argv, separators=(",", ":")).encode())
    receipt = {"run_id": run_id, "argv_sha256": argv_sha, "stdin_sha256": input_digest,
               "argv_redacted": ["taskset", "-c", str(cpu), "<adapter>", solver, fixture,
                                 str(seed), claim, mode, run_id],
               "stdin_bytes": len(payload), "stdout_sha256": digest(out_bytes),
               "runner_status": result.get("status"), "returncode": result.get("returncode"),
               "process_tree_cpu_seconds": result.get("cpu_seconds"),
               "supervisor_cpu_seconds_lower_bound": result.get("supervisor_cpu_seconds"),
               "elapsed_seconds": result.get("wall_seconds"),
               "peak_sampled_process_group_rss_bytes": result.get("peak_process_group_rss_bytes"),
               "process_group_rss_available": result.get("process_group_rss_available"),
               "memory_limit_reached": result.get("memory_limit_reached"),
               "cpu_limit_reached": result.get("cpu_limit_reached"),
               "timed_out": result.get("timed_out"), "stdin_delivery_complete": result.get("stdin_delivery_complete")}
    receipt["configured_limits"] = limits
    receipt["receipt_sha256"] = canonical_hash(receipt)
    expected = {"run_id": run_id, "training_sha256": input_digest, "solver": solver,
                "fixture_id": fixture, "seed": seed, "dimensions": dims,
                "training_rows": len(observations), "configuration_id": f"phase3a-engineering-v2:{solver}:{mode}",
                "effective_configuration": expected_configuration(solver, mode, dims, len(observations)),
                "argv_sha256": argv_sha,
                "argv_redacted": ["taskset", "-c", str(cpu), "<adapter>", solver, fixture,
                                  str(seed), claim, mode, run_id],
                "configured_limits": limits, "stdout_bytes": out_bytes}
    binding_error = None
    try:
        verify_binding(record, receipt, expected, payload)
    except (ValueError, KeyError) as error:
        binding_error = str(error)
    record["runner_status"] = result.get("status")
    record["runner_returncode"] = result.get("returncode")
    record["execution_receipt"] = receipt
    record["identity_binding_valid"] = binding_error is None
    record["identity_binding_error"] = binding_error
    record["process_tree_cpu_seconds"] = result.get("cpu_seconds")
    record["supervisor_cpu_seconds_lower_bound"] = result.get("supervisor_cpu_seconds")
    record["outer_elapsed_seconds"] = result.get("wall_seconds")
    record["sampled_process_group_rss_bytes"] = result.get("peak_process_group_rss_bytes")
    record["single_core_cpu_affinity"] = cpu
    return record, elapsed, int(result.get("returncode") or 0)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def stable_record(record: dict) -> dict:
    copy = {k: v for k, v in record.items()
            if k not in {"process_cpu_seconds", "elapsed_seconds", "outer_elapsed_seconds",
                          "process_tree_cpu_seconds", "supervisor_cpu_seconds_lower_bound",
                          "sampled_process_group_rss_bytes"}}
    receipt = dict(copy.get("execution_receipt", {}))
    for key in ("process_tree_cpu_seconds", "supervisor_cpu_seconds_lower_bound", "elapsed_seconds",
                "peak_sampled_process_group_rss_bytes", "stdout_sha256", "receipt_sha256"):
        receipt.pop(key, None)
    copy["execution_receipt"] = receipt
    return copy


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: qualify.py ADAPTER OUTPUT_JSONL")
    binary = pathlib.Path(sys.argv[1]).resolve()
    output = pathlib.Path(sys.argv[2])
    output.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    started = time.monotonic()

    positive = [("quadratic", "quadratic3"), ("pair", "pair3"),
                ("composition", "composition3"), ("rational1", "rational1"),
                ("rational2", "rational2"), ("separable", "separable2"),
                ("evolution", "quadratic3")]
    for solver, fixture in positive:
        record, elapsed, _ = invoke(binary, solver, fixture)
        require(record["runner_status"] == "completed" and record["identity_binding_valid"],
                f"{solver}/{fixture}: runner or identity binding failed: {record['identity_binding_error']}")
        require(record["eligible"] and record["attempted"] and record["execution_completed"],
                f"{solver}/{fixture}: invocation disposition incomplete")
        require(record["process_tree_cpu_seconds"] is not None and record["outer_elapsed_seconds"] is not None,
                "process-tree accounting missing")
        require(record["execution_receipt"]["configured_limits"]["max_address_space_bytes"] ==
                512 * 1024 * 1024, "prospective per-process address-space setting missing")
        require(record["single_core_cpu_affinity"] >= 0 and
                record["effective_cpu_affinity"] == [record["single_core_cpu_affinity"]],
                "target did not inherit exactly one CPU from configured affinity")
        if record["candidate_returned"]:
            require(record["common_rescore_valid"], f"{solver}/{fixture}: common rescore invalid")
            require(record["export_consistent"], f"{solver}/{fixture}: serialization round-trip changed representation")
            require(record["nodes"] > 0 and record["depth"] > 0, f"{solver}/{fixture}: complexity missing")
            if record["native_training_mse"] is not None:
                scale = max(1.0, abs(record["common_training_mse"]))
                require(abs(record["native_training_mse"] - record["common_training_mse"]) <= 2e-10 * scale,
                        f"{solver}/{fixture}: native and common MSE differ")
            if solver == "rational2":
                require(record["candidate_grammar_valid"] is False,
                        "2-D rational candidate unexpectedly satisfies the primary grammar without Powi")
            else:
                require(record["candidate_grammar_valid"] is True,
                        f"{solver}/{fixture}: candidate does not satisfy the common grammar")
        if solver in {"quadratic", "pair", "composition", "rational1", "rational2"}:
            require(record["native_admitted"] is True and record["common_rescore_valid"],
                    f"known {solver} fixture was not admitted and independently scorable")
        if solver == "evolution":
            require(record["native_admitted"] is None and record["native_status"] == "generation_limit",
                    "evolution candidate presence was conflated with native admission")
        if solver == "separable":
            require(record["native_admitted"] is None and record["native_detail"] == "detected_additive_separability",
                    "separability detector status was conflated with candidate admission")
        records.append(record)
        print(f"positive {solver}/{fixture}: native={record['native_status']} candidate={record['candidate_returned']} "
              f"mse={record.get('common_training_mse')} tree_cpu={record['process_tree_cpu_seconds']} wall={elapsed:.6f}s")

    cases = [("composition", "rational2", None), ("pair", "pair3", 127),
             ("rational1", "rational2", None), ("rational2", "rational1", None),
             ("separable", "quadratic3", None)]
    for solver, fixture, row_limit in cases:
        record, _, _ = invoke(binary, solver, fixture, rows_override=row_limit)
        require(record["identity_binding_valid"] and record["runner_status"] == "completed",
                f"unsupported case identity failed: {solver}/{fixture}")
        require(record["eligible"] is False and record["attempted"] is False and
                record["native_status"] == "not_invoked" and record["failure_class"] == "ineligibility_refusal",
                f"unsupported {solver}/{fixture} was not distinguished from attempted failure")
        records.append(record)

    # A returned expression can still fail the common domain-safe rescore.
    record, _, _ = invoke(binary, "rescore-probe", "domain1")
    require(record["identity_binding_valid"] and record["candidate_returned"] and
            record["candidate_grammar_valid"] is False and record["common_rescore_valid"] is False and
            record["failure_class"] == "invalid_or_nonfinite_common_rescore",
            "invalid-domain output was conflated with native admission or mathematical success")
    records.append(record)

    checks = [("quadratic", "quadratic3", "no-multiply", "grammar_or_expression_limit"),
              ("quadratic", "quadratic3", "low-work", "resource_limit"),
              ("pair", "pair3", "low-work", "budget"),
              ("composition", "composition3", "low-work", "budget"),
              ("pair", "constant3", "normal", "constant_response"),
              ("pair", "rankdef3", "normal", "deficient_design"),
              ("pair", "pair3", "cancelled", "cancelled"),
              ("composition", "composition3", "cancelled", "cancelled")]
    for solver, fixture, mode, expected_status in checks:
        record, _, _ = invoke(binary, solver, fixture, mode=mode)
        require(record["identity_binding_valid"] and record["runner_status"] == "completed",
                f"{solver}/{fixture}/{mode}: invocation evidence was not bound")
        require(record["eligible"] and record["attempted"] and record["execution_completed"],
                f"{solver}/{fixture}/{mode}: attempted native disposition missing")
        require(record["native_status"] == expected_status,
                f"{solver}/{fixture}/{mode}: expected {expected_status}, got {record['native_status']}")
        expected_failure = ("native_cancelled" if expected_status == "cancelled" else
                            "native_resource_refusal" if expected_status in {"budget", "resource_limit"} else None)
        if expected_failure is not None:
            require(record["failure_class"] == expected_failure,
                    f"{solver}/{fixture}/{mode}: expected failure class {expected_failure}, got {record['failure_class']}")
        if expected_status in {"budget", "resource_limit", "cancelled"}:
            require(record["native_admitted"] is False and not record["candidate_returned"],
                    f"{solver}/{fixture}/{mode}: refusal leaked candidate/admission")
        if expected_status in {"budget", "resource_limit"}:
            require(record["resource_refusal"] is True,
                    f"{solver}/{fixture}/{mode}: resource refusal flag is missing")
        records.append(record)

    # Input bytes, claimed digest, run id, command receipt, output and config all bind independently.
    base, _, _ = invoke(binary, "quadratic", "quadratic3")
    payload = encode(*rows("quadratic3"))
    good_digest = digest(payload)
    for name, bad in [("NOT_THE_SHA256", "NOT_THE_SHA256"),
                      ("well_formed_wrong_digest", "0" * 64)]:
        record, _, _ = invoke(binary, "quadratic", "quadratic3", claimed_digest=bad)
        require(not record["identity_binding_valid"], f"{name} was accepted")
        records.append(record)
    mutated = payload + b"# changed after expected artifact digest\n"
    record, _, _ = invoke(binary, "quadratic", "quadratic3", override_payload=mutated,
                          claimed_digest=good_digest)
    require(not record["identity_binding_valid"], "mutated stdin bytes with stale expected digest were accepted")
    records.append(record)
    record, _, _ = invoke(binary, "quadratic", "quadratic3",
                          output_mutator=lambda value: value.__setitem__("run_id", "stale-run-id") or value)
    require(not record["identity_binding_valid"], "stale run identity was accepted")
    records.append(record)
    for field, wrong in (("seed", 99), ("fixture_id", "other-dataset")):
        record, _, _ = invoke(binary, "quadratic", "quadratic3",
                              output_mutator=lambda value, f=field, v=wrong: value.__setitem__(f, v) or value)
        require(not record["identity_binding_valid"], f"mismatched {field} was accepted")
        records.append(record)
    record, _, _ = invoke(binary, "quadratic", "quadratic3",
                          output_mutator=lambda value: value.__setitem__("effective_configuration", {"mode": "wrong"}) or value)
    require(not record["identity_binding_valid"], "mismatched effective configuration was accepted")
    records.append(record)
    record, _, _ = invoke(binary, "quadratic", "quadratic3",
                          output_mutator=lambda value: value.__setitem__("configuration_id", "stale-config-id") or value)
    require(not record["identity_binding_valid"], "mismatched effective configuration identifier was accepted")
    records.append(record)
    record, _, _ = invoke(binary, "quadratic", "quadratic3",
                          output_mutator=lambda value: value.__setitem__("solver", "pair") or value)
    require(not record["identity_binding_valid"], "mismatched solver identity was accepted")
    records.append(record)
    # Reusing a receipt while changing the bytes/run ID must fail independently of adapter output.
    stale_receipt = dict(base["execution_receipt"])
    stale_payload = payload + b"\n"
    try:
        verify_binding(base, stale_receipt,
                       {"run_id": base["run_id"], "training_sha256": digest(stale_payload)}, stale_payload)
        raise AssertionError("stale receipt bound to altered input was accepted")
    except ValueError:
        pass

    for seed, mode in [("4294967303", "normal"), ("7junk", "normal"), ("-1", "normal"), ("7", "typo")]:
        payload = encode(*rows("quadratic3"))
        run_id = f"negative-seed-{seed}-{mode}"
        argv = [shutil.which("taskset"), "-c", str(min(os.sched_getaffinity(0))), str(binary),
                "evolution", "quadratic3", seed, digest(payload), mode, run_id]
        result = supervised(argv, payload, {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C", "LC_ALL": "C"}, ROOT,
            {"max_cpu_seconds": 3.0, "max_wall_seconds": 10.0, "max_address_space_bytes": 512 * 1024 * 1024,
             "max_stdin_bytes": 1024 * 1024, "max_output_bytes": 1024 * 1024, "max_file_bytes": 1024 * 1024,
             "supervisor_cpu_seconds": 3})
        rec = json.loads(result["stdout"])
        require(result["returncode"] == 2 and rec["failure_class"] == "operational_exception",
                f"invalid seed/mode accepted: {seed}/{mode}")
        records.append({"negative_cli_case": seed + "/" + mode, "runner_status": result["status"],
                        "adapter_output": rec, "process_tree_cpu_seconds": result["cpu_seconds"]})

    # Malformed training bytes produce an accountable child failure rather than a mathematical miss.
    malformed = b"3 128\nnot a training row\n"
    result = supervised([shutil.which("taskset"), "-c", str(min(os.sched_getaffinity(0))),
                                  str(binary), "evolution", "quadratic3", "1729", digest(malformed),
                                  "normal", "malformed-input"], malformed,
        {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C", "LC_ALL": "C"}, ROOT,
        {"max_cpu_seconds": 3.0, "max_wall_seconds": 10.0, "max_address_space_bytes": 512 * 1024 * 1024,
         "max_stdin_bytes": 1024 * 1024, "max_output_bytes": 1024 * 1024, "max_file_bytes": 1024 * 1024,
         "supervisor_cpu_seconds": 3})
    malformed_record = json.loads(result["stdout"])
    require(result["returncode"] == 2 and malformed_record["failure_class"] == "operational_exception" and
            not malformed_record["execution_completed"], "malformed input was not an infrastructure/input failure")
    records.append({"negative_case": "malformed_training_input", "runner_status": result["status"],
                    "adapter_output": malformed_record, "process_tree_cpu_seconds": result["cpu_seconds"]})

    # Invalid assessment values are not in the child's staged input or argv.
    with tempfile.TemporaryDirectory(prefix="phase3a-training-only-") as stage:
        stage_dir = pathlib.Path(stage)
        training_path = stage_dir / "training.txt"
        training_path.write_bytes(payload)
        assessment_path = stage_dir.parent / (stage_dir.name + "-assessment.txt")
        assessment_path.write_text("SYNTHETIC ASSESSMENT SENTINEL\n", encoding="ascii")
        try:
            rec, _, _ = invoke(binary, "quadratic", "quadratic3", cwd_override=stage_dir)
            receipt = rec["execution_receipt"]
            require(digest(training_path.read_bytes()) == receipt["stdin_sha256"] and
                    str(assessment_path) not in json.dumps(receipt) and
                    digest(assessment_path.read_bytes()) not in json.dumps(receipt),
                    "assessment artifact leaked into invocation receipt")
            wrong_association = {
                "run_id": rec["run_id"], "training_sha256": digest(assessment_path.read_bytes()),
                "solver": rec["solver"], "fixture_id": rec["fixture_id"], "seed": rec["seed"],
                "dimensions": rec["dimensions"], "training_rows": rec["training_rows"],
                "configuration_id": rec["configuration_id"],
                "effective_configuration": rec["effective_configuration"],
                "argv_sha256": receipt["argv_sha256"], "argv_redacted": receipt["argv_redacted"],
                "configured_limits": receipt["configured_limits"], "stdout_bytes": b"",
            }
            try:
                verify_binding(rec, receipt, wrong_association, training_path.read_bytes())
                raise AssertionError("assessment digest was accepted as the associated training identity")
            except ValueError:
                pass
            records.append({"negative_case": "training_assessment_separation", "passed": True,
                            "assessment_digest_exposed": False, "wrong_association_rejected": True,
                            "run_id": rec["run_id"]})
        finally:
            assessment_path.unlink(missing_ok=True)

    # External supervisor controls: CPU, wall, address-space and missing output remain distinct.
    python = sys.executable
    controls = []
    cpu_result = supervised([python, "-c", "while True: pass"], b"", {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}, ROOT,
        {"max_cpu_seconds": 1.0, "max_wall_seconds": 5.0, "max_address_space_bytes": 512 * 1024 * 1024,
         "max_stdin_bytes": 1024, "max_output_bytes": 1024, "max_file_bytes": 1024, "supervisor_cpu_seconds": 3})
    require(cpu_result["status"] == "cpu_limit", f"CPU limit classification: {cpu_result['status']}")
    controls.append({"external_control": "cpu_limit", "status": cpu_result["status"], "cpu_seconds": cpu_result["cpu_seconds"]})
    wall_result = supervised([python, "-c", "import time; time.sleep(3)"], b"", {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}, ROOT,
        {"max_cpu_seconds": 5.0, "max_wall_seconds": 0.25, "max_address_space_bytes": 512 * 1024 * 1024,
         "max_stdin_bytes": 1024, "max_output_bytes": 1024, "max_file_bytes": 1024, "supervisor_cpu_seconds": 3})
    require(wall_result["status"] == "timed_out", f"wall limit classification: {wall_result['status']}")
    controls.append({"external_control": "wall_timeout", "status": wall_result["status"], "elapsed_seconds": wall_result["wall_seconds"]})
    memory_result = supervised([python, "-c", "try: bytearray(256*1024*1024); print('unexpected_success')\nexcept MemoryError: print('allocation_refused')"], b"", {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}, ROOT,
        {"max_cpu_seconds": 5.0, "max_wall_seconds": 5.0, "max_address_space_bytes": 64 * 1024 * 1024,
         "max_stdin_bytes": 1024, "max_output_bytes": 1024, "max_file_bytes": 1024, "supervisor_cpu_seconds": 3})
    require(memory_result["status"] == "completed" and b"allocation_refused" in memory_result["stdout"],
            f"per-process address-space allocation refusal not observed: {memory_result['status']}")
    controls.append({"external_control": "per_process_address_space_allocation_refusal", "status": memory_result["status"],
                     "max_address_space_bytes": 64 * 1024 * 1024, "sampled_group_rss_bytes": memory_result.get("peak_process_group_rss_bytes")})
    missing_result = supervised([str(binary.parent / "missing-adapter")], b"", {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}, ROOT,
        {"max_cpu_seconds": 2.0, "max_wall_seconds": 5.0, "max_address_space_bytes": 512 * 1024 * 1024,
         "max_stdin_bytes": 1024, "max_output_bytes": 1024, "max_file_bytes": 1024, "supervisor_cpu_seconds": 3})
    require(missing_result["status"] == "launch_error", f"missing binary classification: {missing_result['status']}")
    missing_value, missing_class = parse_child_output(missing_result["stdout"])
    require(missing_value is None and missing_class == "missing_output", "missing child export was not classified")
    controls.append({"external_control": "missing_executable", "status": missing_result["status"],
                     "disposition": missing_class})
    malformed_output_result = supervised([python, "-c", "print('not-json')"], b"",
        {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}, ROOT,
        {"max_cpu_seconds": 2.0, "max_wall_seconds": 5.0, "max_address_space_bytes": 512 * 1024 * 1024,
         "max_stdin_bytes": 1024, "max_output_bytes": 1024, "max_file_bytes": 1024, "supervisor_cpu_seconds": 3})
    malformed_value, malformed_class = parse_child_output(malformed_output_result["stdout"])
    require(malformed_output_result["status"] == "completed" and malformed_value is None and
            malformed_class == "malformed_output", "malformed adapter export was not separately classified")
    controls.append({"external_control": "malformed_output", "status": malformed_output_result["status"],
                     "disposition": malformed_class})
    records.extend(controls)

    for solver, fixture in positive:
        first, _, _ = invoke(binary, solver, fixture)
        second, _, _ = invoke(binary, solver, fixture)
        require(stable_record(first) == stable_record(second), f"deterministic replay mismatch {solver}/{fixture}")
    print("same-seed deterministic repeatability: seven of seven fixture invocations")

    defaults, _, _ = invoke(binary, "defaults", "quadratic3")
    expected_defaults = {"default_population": 128, "default_generation_attempts": 250,
                         "default_evaluations": 32128, "default_elites": 2,
                         "default_initial_expression_slots": 0, "default_fitting_enabled": 0,
                         "default_final_refinement_enabled": 0}
    require(defaults["native_work"] == expected_defaults, "production defaults changed")
    records.append(defaults)

    # Separate engineering timing calibration, not target-family selection.
    calibrations = []
    for index, fixture in enumerate(("quadratic3", "pair3", "composition3")):
        record, _, _ = invoke(binary, "evolution", fixture, seed=9100 + index, mode="fit-calibration")
        require(record["identity_binding_valid"] and record["runner_status"] == "completed",
                "fitting-enabled calibration did not complete under six-second child CPU limit")
        require(record["execution_completed"] and record["native_status"] != "cancelled",
                "fitting-enabled calibration failed to return search result")
        require(record["native_work"].get("fitting_invocations", 0) > 0 and
                record["native_work"].get("fitting_loss_attempts", 0) > 0,
                "fitting-enabled calibration did not actually execute constant fitting")
        require(record["effective_configuration"]["search"]["constant_fit"]["lower"] == -2 and
                record["effective_configuration"]["search"]["constant_fit"]["upper"] == 2,
                "calibration did not use expression-compatible coefficient bounds")
        calibrations.append({"fixture": fixture, "seed": 9100 + index,
                             "process_tree_cpu_seconds": record["process_tree_cpu_seconds"],
                             "wall_seconds": record["outer_elapsed_seconds"],
                             "native_status": record["native_status"],
                             "candidate_returned": record["candidate_returned"],
                             "native_work": record["native_work"],
                             "effective_configuration": record["effective_configuration"]})
    records.extend({"calibration": item} for item in calibrations)

    total_child_cpu = sum(float(item["target_tree_cpu"]) for item in ACCOUNTING)
    supervisor_cpu_lb = sum(float(item["supervisor_cpu_lower_bound"]) for item in ACCOUNTING)
    elapsed = time.monotonic() - started
    coordinator_cpu = time.process_time()
    require(total_child_cpu + supervisor_cpu_lb + coordinator_cpu <= 600.0 and elapsed <= 1200.0,
            "engineering fixture allowance exceeded (supervisor CPU is separately recorded per call)")
    records.append({"qualification_accounting": {"bounded_invocations": len(ACCOUNTING),
        "target_process_tree_cpu_seconds": total_child_cpu,
        "supervisor_cpu_seconds_lower_bound": supervisor_cpu_lb,
        "qualification_coordinator_process_cpu_seconds": coordinator_cpu,
        "cpu_accounting_sum_lower_bound_seconds": total_child_cpu + supervisor_cpu_lb + coordinator_cpu,
        "qualification_elapsed_seconds": elapsed,
        "maximum_process_address_space_bytes": 512 * 1024 * 1024,
        "peak_sampled_rss_is_hard_limit": False}})
    # Create a new artifact; never replace the retained previous qualification.
    with output.open("x", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    print(f"qualified={len(records)} bounded_invocations={len(ACCOUNTING)} target_tree_cpu={total_child_cpu:.6f}s "
          f"supervisor_cpu_lb={supervisor_cpu_lb:.6f}s coordinator_cpu={coordinator_cpu:.6f}s elapsed={elapsed:.6f}s output={output}")
    for item in calibrations:
        print(f"fit-calibration {item['fixture']}: cpu={item['process_tree_cpu_seconds']:.6f}s "
              f"wall={item['wall_seconds']:.6f}s status={item['native_status']} candidate={item['candidate_returned']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
