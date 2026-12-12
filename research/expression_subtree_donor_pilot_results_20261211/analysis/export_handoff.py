#!/usr/bin/env python3
"""Durable, deadline-aware training-candidate export qualification helpers."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import pathlib
import time


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def monotonic_ns() -> int:
    return time.clock_gettime_ns(time.CLOCK_MONOTONIC)


def clock_binding() -> dict[str, str]:
    boot = pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    return {"clock": "CLOCK_MONOTONIC", "boot_id": boot}


def node_count(text: str) -> int:
    root = ast.parse(text, mode="eval").body

    def count(node):
        if isinstance(node, (ast.Name, ast.Constant)):
            return 1
        if isinstance(node, ast.UnaryOp):
            return count(node.operand)
        if isinstance(node, ast.BinOp):
            return 1 + count(node.left) + count(node.right)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin":
            return 1 + sum(count(arg) for arg in node.args)
        raise ValueError(f"unsupported runner expression AST: {type(node).__name__}")

    return count(root)


def selection_key(candidate: dict) -> tuple[float, int, str]:
    return (float(candidate["training_mse"]), int(candidate["nodes"]), str(candidate["expression"]))


def atomic_write(path: pathlib.Path, payload: bytes, *, before_directory_fsync=None) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{os.getpid()}.{time.monotonic_ns()}.tmp")
    with temp.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    if before_directory_fsync is not None:
        before_directory_fsync()
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return sha(payload)


def atomic_json(path: pathlib.Path, value: dict) -> str:
    payload = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    return atomic_write(path, payload)


class DurableBestExporter:
    """Export immutable candidate records and retain only pre-cutoff acknowledgements."""

    def __init__(self, trace: pathlib.Path, output: pathlib.Path, run_id: str, arm: str,
                 training_sha256: str, started_ns: int, cutoff_ns: int,
                 candidate_write_hook=None):
        self.trace = trace
        self.output = output
        self.run_id = run_id
        self.arm = arm
        self.training_sha256 = training_sha256
        self.started_ns = started_ns
        self.cutoff_ns = cutoff_ns
        self.candidate_write_hook = candidate_write_hook
        self.offset = 0
        self.partial = b""
        self.rows: dict[str, dict] = {}
        self.acknowledgements: list[dict] = []
        self.best: dict | None = None
        self.complete_lines = 0

    def observe(self, *, allow_publish: bool = True) -> None:
        if not self.trace.exists():
            return
        with self.trace.open("rb") as stream:
            stream.seek(self.offset)
            new = stream.read()
            self.offset += len(new)
        lines = (self.partial + new).split(b"\n")
        self.partial = lines.pop()
        for raw in lines:
            if not raw:
                continue
            self.complete_lines += 1
            row = json.loads(raw)
            if row.get("stage") != "committed" or row.get("fitness_state") != "valid":
                continue
            score, expr = row.get("training_mse"), row.get("expression")
            if not isinstance(score, (int, float)) or not isinstance(expr, str):
                continue
            if not __import__("math").isfinite(score):
                continue
            candidate = {"candidate_id": row["candidate_id"], "generation": row.get("generation"),
                         "expression": expr, "nodes": node_count(expr), "training_mse": float(score)}
            self.rows[str(candidate["candidate_id"])] = candidate
            if self.best is None or selection_key(candidate) < selection_key(self.best):
                self.best = candidate
                if allow_publish:
                    self._publish(candidate)

    def _publish(self, candidate: dict) -> None:
        # A candidate file is immutable. A late write can never replace an earlier
        # candidate that was already acknowledged before the cutoff.
        payload = {"schema": "genetik-training-candidate/2", "status": "best_observed_committed_prefix",
                   "run_id": self.run_id, "arm": self.arm, "training_sha256": self.training_sha256,
                   **candidate, "selection_rule": "best committed candidate by training MSE, then node count, then expression text"}
        encoded = (json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        digest = sha(encoded)
        candidate_path = self.output / f"candidate-{digest}.json"
        atomic_write(candidate_path, encoded, before_directory_fsync=self.candidate_write_hook)  # includes rename and parent-directory fsync
        durable_ns = monotonic_ns()  # sampled only after candidate and directory are durable
        ack = {"schema": "genetik-candidate-durable-ack/1", "run_id": self.run_id,
               "candidate_sha256": digest, "candidate_path": candidate_path.name,
               "clock": clock_binding(), "candidate_durable_monotonic_ns": durable_ns,
               "cutoff_monotonic_ns": self.cutoff_ns}
        ack_path = self.output / f"candidate-{digest}.ack.json"
        atomic_json(ack_path, ack)
        ack_complete_ns = monotonic_ns()  # after acknowledgement record and directory fsync
        record = {**ack, "ack_record_sha256": sha(ack_path.read_bytes()),
                  "acknowledgement_complete_monotonic_ns": ack_complete_ns,
                  "eligible_by_cutoff": ack_complete_ns <= self.cutoff_ns,
                  "candidate_file_sha256": sha(candidate_path.read_bytes())}
        self.acknowledgements.append(record)
        if record["eligible_by_cutoff"] and (self.eligible_best is None or selection_key(candidate) < selection_key(self.eligible_best["candidate"])):
            self.eligible_best = {"candidate": candidate, "ack": record, "path": candidate_path}

    @property
    def eligible_best(self):
        return getattr(self, "_eligible_best", None)

    @eligible_best.setter
    def eligible_best(self, value):
        self._eligible_best = value

    def export_runner_return(self, returned: dict) -> dict:
        """Durably export the completed runner's actual selected candidate."""
        candidate = {"candidate_id": returned["candidate_id"], "generation": None,
                     "expression": returned["expression"], "nodes": int(returned["nodes"]),
                     "training_mse": float(returned["training_mse"])}
        payload = {"schema": "genetik-training-candidate/2", "status": "runner_returned",
                   "run_id": self.run_id, "arm": self.arm, "training_sha256": self.training_sha256,
                   **candidate, "selection_rule": "runner's normal training-selected returned candidate"}
        encoded = (json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        digest = sha(encoded)
        candidate_path = self.output / f"runner-return-{digest}.json"
        atomic_write(candidate_path, encoded)
        durable_ns = monotonic_ns()
        ack = {"schema": "genetik-candidate-durable-ack/1", "run_id": self.run_id,
               "candidate_sha256": digest, "candidate_path": candidate_path.name,
               "clock": clock_binding(), "candidate_durable_monotonic_ns": durable_ns,
               "cutoff_monotonic_ns": self.cutoff_ns}
        ack_path = self.output / f"runner-return-{digest}.ack.json"
        atomic_json(ack_path, ack)
        complete_ns = monotonic_ns()
        return {"candidate": payload, "candidate_sha256": digest, "candidate_path": candidate_path.name,
                "ack": {**ack, "acknowledgement_complete_monotonic_ns": complete_ns,
                        "eligible_by_cutoff": complete_ns <= self.cutoff_ns,
                        "ack_record_sha256": sha(ack_path.read_bytes())}}


def compare_runner_return(returned: dict, traced_candidates: dict[str, dict]) -> None:
    observed = {"candidate_id": returned["candidate_id"], "expression": returned["expression"],
                "nodes": int(returned["nodes"]), "training_mse": float(returned["training_mse"])}
    traced = traced_candidates.get(str(returned["candidate_id"]))
    if traced is None:
        raise AssertionError(f"runner-return candidate ID is absent from trace: {observed!r}")
    returned_key = selection_key({"training_mse": observed["training_mse"],
                                  "nodes": observed["nodes"], "expression": observed["expression"]})
    traced_key = selection_key(traced)
    best_key = min(selection_key(row) for row in traced_candidates.values())
    if (observed["expression"] != traced["expression"] or observed["nodes"] != traced["nodes"]
            or observed["training_mse"] != traced["training_mse"] or returned_key != best_key
            or traced_key != best_key):
        raise AssertionError(f"runner-return/trace selection mismatch: returned={observed!r}, trace={traced!r}")


def validate_export_candidate(candidate: dict) -> None:
    """Check export integrity, deliberately without a synthetic loss cutoff."""
    required = ("run_id", "candidate_id", "expression", "nodes", "training_mse", "status")
    if any(key not in candidate for key in required):
        raise ValueError("candidate export is missing a required field")
    import math
    score = float(candidate["training_mse"])
    if not math.isfinite(score) or int(candidate["nodes"]) <= 0:
        raise ValueError("candidate export has invalid score or size")
