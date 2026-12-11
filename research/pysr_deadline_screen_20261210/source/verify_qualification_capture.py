#!/usr/bin/env python3
"""Read-only validation of the real synthetic PySR HOF capture."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from capture_support import parse_complete_hof


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify(output: Path, expected_run_id: str, expected_training_sha: str) -> dict:
    protocol = json.loads((output / "capture-protocol.json").read_bytes())
    if protocol.get("run_id") != expected_run_id:
        raise ValueError("capture protocol is bound to another run")
    if protocol.get("training_sha256") != expected_training_sha:
        raise ValueError("capture protocol training hash mismatch")
    start = protocol.get("supervisor_started_monotonic_ns")
    deadline = protocol.get("deadline_monotonic_ns")
    if type(start) is not int or type(deadline) is not int or deadline - start != 120_000_000_000:
        raise ValueError("capture protocol lacks a 120-second monotonic deadline")
    index = output / "capture" / "captures.jsonl"
    records = [json.loads(line) for line in index.read_text().splitlines()]
    valid = []
    for record in records:
        if record.get("run_id") != expected_run_id:
            raise ValueError("capture index is bound to another run")
        if record.get("supervisor_started_monotonic_ns") != start:
            raise ValueError("capture and run do not share the frozen monotonic origin")
        if record.get("supervisor_deadline_monotonic_ns") != deadline:
            raise ValueError("capture deadline differs from its protocol")
        artifact = output / "capture" / record["artifact"]
        payload = artifact.read_bytes()
        if sha(payload) != record.get("sha256"):
            raise ValueError("captured Hall-of-Fame content hash mismatch")
        candidates = parse_complete_hof(payload)
        if len(candidates) != record.get("candidate_count"):
            raise ValueError("captured Hall-of-Fame candidate count mismatch")
        if record.get("durable_recorded_monotonic_ns", deadline + 1) <= deadline:
            valid.append({"artifact": record["artifact"], "sha256": record["sha256"],
                          "candidate_count": len(candidates),
                          "durable_recorded_monotonic_ns": record["durable_recorded_monotonic_ns"]})
    if not valid:
        raise ValueError("no complete Hall of Fame was durably captured by the deadline")
    return {"status": "passed", "run_id": expected_run_id,
            "training_sha256": expected_training_sha,
            "monotonic_start_ns": start, "monotonic_deadline_ns": deadline,
            "deadline_qualified_capture_count": len(valid),
            "deadline_qualified_candidate_observations": sum(row["candidate_count"] for row in valid),
            "captures": valid}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--training-sha256", required=True)
    p.add_argument("--write", type=Path)
    a = p.parse_args()
    result = verify(a.output, a.run_id, a.training_sha256)
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
    if a.write:
        a.write.parent.mkdir(parents=True, exist_ok=True)
        a.write.write_text(payload)
    print(payload, end="")


if __name__ == "__main__":
    main()
