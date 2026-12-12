"""One explicit batch of prequalified program slots. No discovery, freeze or retry."""

import hashlib
from pathlib import Path

import research_execution as gate


def status(directory, digest):
    result = gate.verify_program(directory)
    if result["protocol_sha256"] != digest or result["status"] != "valid":
        raise ValueError("protocol changed, unqualified, or pending")
    if any(item["status"] != "completed" for item in result["receipts"]):
        raise ValueError("existing failed slot requires assessment")
    return result


def plan(directory, digest, source, requested):
    protocol, config, actual = gate.read_frozen_program(directory)
    if actual != digest or protocol["source_commit"] != source:
        raise ValueError("source or frozen protocol differs from authorization")
    if config.get("pipeline_descriptor") is None or config.get("continuation_plan") is not None:
        raise ValueError("use the dedicated coordinator for other protocol types")
    result = status(directory, digest)
    complete = [item["run_id"] for item in result["receipts"]]
    runs = config["runs"]
    order = [run["run_id"] for run in runs]
    start = len(complete)
    if (not requested or complete != order[:start] or requested != order[start:start + len(requested)]
            or any(run["phase_id"] not in {"campaign", "verification", "scoring", "aggregation"}
                   for run in runs[start:start + len(requested)])):
        raise ValueError("requested IDs must be the next unexecuted production slots in order")
    return result


def advance(task):
    directory = Path(task["protocol"])
    digest = task["digest"]
    requested = task["remaining"]
    before = plan(directory, digest, task["head"], requested)
    slot = requested[0]
    receipt = gate.run_program(directory, slot)
    after = status(directory, digest)
    if (receipt["run_id"] != slot or receipt["status"] != "completed"
            or receipt["protocol_sha256"] != digest
            or after["receipts"][:-1] != before["receipts"]
            or not after["receipts"] or after["receipts"][-1]["run_id"] != slot
            or after["receipts"][-1]["receipt_sha256"] != hashlib.sha256(gate.canonical_json(receipt)).hexdigest()):
        raise ValueError("inconsistent receipt after dispatch; manual reconciliation required")
    task["remaining"] = requested[1:]
    task["verified"] = after
    return ("program" if task["remaining"] else "assessment_required"), slot
