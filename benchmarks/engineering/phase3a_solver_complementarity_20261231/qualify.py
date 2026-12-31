#!/usr/bin/env python3
"""Deterministic adapter-contract qualification; never a scientific scorer."""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import subprocess
import sys
import time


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
                if name == "rational2":
                    value = (0.5 + 0.3 * x - 0.2 * y + 0.1 * x * y) / (1.0 + 0.1 * x - 0.05 * y)
                else:
                    value = math.sin(x) + 0.4 * y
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


def invoke(binary: pathlib.Path, solver: str, fixture: str, seed: int = 1729,
           mode: str = "normal", *, rows_override: int | None = None,
           corrupt: bool = False) -> tuple[dict, float, int]:
    dims, observations = rows(fixture)
    if rows_override is not None:
        observations = observations[:rows_override]
    payload = encode(dims, observations)
    digest = hashlib.sha256(payload).hexdigest()
    start = time.monotonic()
    process = subprocess.run([str(binary), solver, fixture, str(seed), digest, mode],
                             input=payload if not corrupt else payload.splitlines()[0] + b"\n",
                             capture_output=True, check=False, timeout=15)
    elapsed = time.monotonic() - start
    if not process.stdout:
        raise AssertionError(f"adapter did not emit a record: {process.stderr.decode(errors='replace')}")
    record = json.loads(process.stdout)
    if record["training_sha256"] != digest:
        raise AssertionError("record is not bound to exact training bytes")
    return record, elapsed, process.returncode


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def stable_record(record: dict) -> dict:
    return {k: v for k, v in record.items() if k not in {"process_cpu_seconds", "elapsed_seconds"}}


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: qualify.py ADAPTER OUTPUT_JSONL")
    binary = pathlib.Path(sys.argv[1]).resolve()
    output = pathlib.Path(sys.argv[2])
    output.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    started = time.monotonic()

    # Positive fixed contract controls. These are engineering fixtures, not a
    # sampled or powered comparison and not candidate-selection experiments.
    positive = [("quadratic", "quadratic3"), ("pair", "pair3"),
                ("composition", "composition3"), ("rational1", "rational1"),
                ("rational2", "rational2"), ("separable", "separable2"),
                ("evolution", "quadratic3")]
    for solver, fixture in positive:
        record, elapsed, status = invoke(binary, solver, fixture)
        require(status == 0, f"{solver}/{fixture}: adapter process failed")
        require(record["eligible"] and record["attempted"], f"{solver}/{fixture}: invocation not recorded")
        require(record["native_status"] != "not_invoked", f"{solver}/{fixture}: native status missing")
        require(record["process_cpu_seconds"] >= 0 and record["elapsed_seconds"] >= 0,
                f"{solver}/{fixture}: invalid timing")
        if record["expression"] is not None:
            require(record["common_rescore_valid"], f"{solver}/{fixture}: common rescore invalid")
            require(record["export_consistent"], f"{solver}/{fixture}: exported representation changed on re-import")
            require(record["nodes"] > 0 and record["depth"] > 0, f"{solver}/{fixture}: complexity missing")
            if record["native_training_mse"] is not None:
                scale = max(1.0, abs(record["common_training_mse"]))
                require(abs(record["native_training_mse"] - record["common_training_mse"]) <= 2e-10 * scale,
                        f"{solver}/{fixture}: native and common MSE differ")
        if solver == "separable":
            require(record["native_detail"] == "detected_additive_separability",
                    "separability adapter lost its detected native hypothesis")
        records.append(record)
        print(f"positive {solver}/{fixture}: {record['native_status']} success={record['native_success']} "
              f"mse={record['common_training_mse']} cpu={record['process_cpu_seconds']:.6f}s wall={elapsed:.6f}s")

    expected_success = {"quadratic", "pair", "composition", "rational1", "rational2"}
    for record in records:
        if record["solver"] in expected_success:
            require(record["native_success"] and record["common_rescore_valid"],
                    f"known {record['solver']} fixture was not admitted and independently scorable")

    # Eligibility refusals must be distinguishable from attempted native refusals.
    cases = [("composition", "rational2", None), ("pair", "pair3", 127),
             ("rational1", "rational2", None), ("rational2", "rational1", None),
             ("separable", "quadratic3", None)]
    for solver, fixture, row_limit in cases:
        record, _, status = invoke(binary, solver, fixture, rows_override=row_limit)
        require(status == 0 and not record["eligible"] and not record["attempted"],
                f"unsupported {solver}/{fixture} was not classified as eligibility refusal")
        require(record["failure_class"] == "ineligibility_refusal" and
                record["native_status"] == "not_invoked",
                f"unsupported {solver}/{fixture} lost its ineligibility distinction")
        require(record["eligibility_reason"], f"unsupported {solver}/{fixture} has no reason")
        records.append(record)
        print(f"unsupported {solver}/{fixture}: {record['eligibility_reason']}")

    # Grammar, constant/rank-degenerate and declared resource refusals.
    checks = [("quadratic", "quadratic3", "no-multiply", "grammar_or_expression_limit"),
              ("quadratic", "quadratic3", "low-work", "resource_limit"),
              ("pair", "pair3", "low-work", "budget"),
              ("composition", "composition3", "low-work", "budget"),
              ("pair", "constant3", "normal", "constant_response"),
              ("pair", "rankdef3", "normal", "deficient_design")]
    for solver, fixture, mode, expected in checks:
        record, _, status = invoke(binary, solver, fixture, mode=mode)
        require(status == 0 and record["eligible"] and record["attempted"],
                f"{solver}/{fixture}/{mode}: expected an attempted solver result")
        require(record["native_status"] == expected,
                f"{solver}/{fixture}/{mode}: expected {expected}, received {record['native_status']}")
        if expected in {"budget", "resource_limit"}:
            require(not record["native_success"] and record["expression"] is None,
                    f"{solver}/{fixture}/{mode}: refusal leaked an expression")
        records.append(record)
        print(f"refusal {solver}/{fixture}/{mode}: {record['native_status']}")

    # Common scoring must report an invalid mathematical domain independently
    # of the solver result; log(x0) is invalid at two supplied negative inputs.
    record, _, status = invoke(binary, "rescore-probe", "domain1")
    require(status == 0 and record["native_success"] and record["expression"] is not None and
            record["export_consistent"] and not record["common_rescore_valid"] and
            record["failure_class"] == "invalid_or_nonfinite_common_rescore",
            "invalid-domain candidate was not distinguished by common rescoring")
    records.append(record)
    print("domain probe: invalid evaluation retained as distinct common-rescore failure")

    # Exact same seed/data/build must reproduce every non-timing public field.
    for solver, fixture in positive:
        first, _, rc1 = invoke(binary, solver, fixture)
        second, _, rc2 = invoke(binary, solver, fixture)
        require(rc1 == rc2 == 0 and stable_record(first) == stable_record(second),
                f"deterministic replay mismatch for {solver}/{fixture}")
    print("deterministic repeated executions: seven of seven byte-bound cases matched")

    defaults, _, status = invoke(binary, "defaults", "quadratic3")
    expected_defaults = {"default_population": 128, "default_generation_attempts": 250,
                         "default_evaluations": 32128, "default_elites": 2,
                         "default_initial_expression_slots": 0, "default_fitting_enabled": 0,
                         "default_final_refinement_enabled": 0}
    require(status == 0 and defaults["native_status"] == "ordinary_symbolic_defaults_inspected" and
            defaults["native_work"] == expected_defaults,
            "ordinary symbolicRegression defaults differ from the documented baseline")
    records.append(defaults)
    print("ordinary search defaults: preserved documented baseline fields")

    # Malformed fixture is an operational failure, not a mathematical miss.
    record, _, status = invoke(binary, "evolution", "quadratic3", corrupt=True)
    require(status == 2 and record["failure_class"] == "operational_exception",
            "malformed input was not reported as an operational failure")
    records.append(record)
    print("malformed input: correctly reported operational_exception")

    with output.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    cpu = sum(float(r.get("process_cpu_seconds", 0.0)) for r in records)
    elapsed = time.monotonic() - started
    require(cpu <= 600.0 and elapsed <= 1200.0, "engineering fixture allowance exceeded")
    print(f"qualified={len(records)} invocation records aggregate_child_cpu={cpu:.6f}s "
          f"qualification_elapsed={elapsed:.6f}s records={output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
