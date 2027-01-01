#!/usr/bin/env python3
"""Fail-closed, persistent execution gate for external research solvers.

This tool is research-only. A protocol directory is immutable after freeze;
each attempted solver process consumes one atomically reserved query slot.
"""

from __future__ import annotations

import argparse
import copy
from contextlib import ExitStack, contextmanager
import fcntl
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import re
import signal
import shutil
import subprocess
import sys
import selectors
import threading
import tempfile
import time
import uuid

# The admission tool is sibling research tooling, not a library dependency.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scientific_pipeline_preflight import (PreflightError, effective_coordinator_address_space_limit,
                                           validate_runtime_limits, verify_admission)
import missed_law_continuation as missed_law
from bounded_process import run_bounded_process
from research_pipeline import (PipelineDescriptorError, validate_descriptor as validate_pipeline_descriptor,
                               expand_argv as expand_pipeline_argv,
                               descriptor_digest as pipeline_descriptor_digest)


SUCCESSOR_STUDY = Path(__file__).resolve().parents[1] / "research/missed_law_successor_experiment_20261208"
SUCCESSOR_POLICY_PATH = SUCCESSOR_STUDY / "plan/APPEND_ONLY_SUCCESSOR_ADMISSION.json"
SUCCESSOR_POLICY_SHA256 = "054eb1bab709f72a251704bf25c77ec0c7ca85631a47d91778883d355bcc6904"
SUCCESSOR_PROPOSAL_SHA256 = "63b106368a71ee37ec80bca090f8e9f3e621e8d29a69a4b1c5dc6325d38e1653"
SUCCESSOR_PREDECESSOR_EVENT_CHAIN_HEAD = "b48463e4850eae338ab4633ffcf667785a3bdab7c882d51d37529bed520b4fd4"
SUCCESSOR_PREDECESSOR_PROTOCOL_SHA256 = "818773a460b83fce57baea8efd856b517dcd6b474957a3ede5e2dd0dc23d2517"
PREDECESSOR_EXECUTION_GATE_COMMIT = "b3c20edc015905be21db9e406cfca37add57b6e8"
PREDECESSOR_EXECUTION_GATE_GIT_PATH = "scripts/research_execution.py"
PREDECESSOR_EXECUTION_GATE_SHA256 = "368998029516f13939cd92d648699b4465c477ad03b4da2fa8e22c1114592c50"
PREDECESSOR_EXECUTION_GATE_ARCHIVE_PATH = (
    SUCCESSOR_STUDY / "inputs/predecessor-execution-gate.py.gz"
)
PREDECESSOR_EXECUTION_GATE_ARCHIVE_SHA256 = "fbe9c08299250b34d87f7ee7221544670a987700bc5e1ce1e9b714bd6402593e"

# One narrowly scoped append-only recovery for the post-PR #133 synthetic
# benchmark preflight. It replaces only four completed, semantically invalid
# preflight stage IDs; the scientific matrix and time ceilings stay frozen.
SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM = "three-framework-after-pr133-20261219-v1"
SYNTHETIC_PREFLIGHT_RECOVERY_PREDECESSOR = "5b08713c390bd36620258879be4e245fb2ed2a73b9540d3ca1a096201de33c24"
SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD = "d1a44c3bebf783c9527b3f04d4a7b0a9142eee5fef78ff865b028f55ea9a8b4c"
SYNTHETIC_PREFLIGHT_RECOVERY_OLD_INVOCATIONS = 273
SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS = 277
SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING = 18000
SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING = 25200
SYNTHETIC_PREFLIGHT_DURABLE_PREDECESSOR = "85c976c33c7f73da77fcbeb7248ad9cf6f2702187fb8c2458bc39bd9d1db4005"
SYNTHETIC_PREFLIGHT_DURABLE_LEDGER_HEAD = "153cd3ab79f5b120354a7dc883c8294e8c5167f1d57370f8569ad05ba37a62d0"
SYNTHETIC_PREFLIGHT_DURABLE_OLD_INVOCATIONS = 277
SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS = 282
SYNTHETIC_PREFLIGHT_DURABLE_SNAPSHOT_SHA256 = "0108ffe56251fd95eb7f8497e48ab61d1066dbe34cc2f9bd0a5d5413eadf4a36"
PYSR_ADDRESS_SPACE_BYTES = 4 * 1024 * 1024 * 1024
ORDINARY_ADDRESS_SPACE_BYTES = 512 * 1024 * 1024
RESEARCH_DATA_ROOT = Path(os.environ.get(
    "GENETIK_RESEARCH_DATA_ROOT",
    str(Path(__file__).resolve().parents[3].parent / "Genetik-data"),
)).expanduser().resolve()
BENCHMARK_SOURCE_ROOT = Path(os.environ.get(
    "GENETIK_RESEARCH_BENCHMARK_SOURCE_ROOT",
    str(Path(__file__).resolve().parents[3] /
        "research/competitive_benchmark_post_pr133_20261219/source"),
)).expanduser().resolve()
GENETIK_RESEARCH_EXECUTABLE = (
    Path(os.environ["GENETIK_RESEARCH_GENETIK_EXECUTABLE"]).expanduser().resolve()
    if os.environ.get("GENETIK_RESEARCH_GENETIK_EXECUTABLE") else None)
SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS = {
    "runner": "preflight-runner",
    "verifier": "preflight-verifier",
    "scorer": "preflight-scorer",
    "aggregator": "preflight-aggregator",
}
SYNTHETIC_PREFLIGHT_RECOVERY_SOURCE_HASHES = {
    "source-pipeline_stage": "3a7dbeb73d9416ef0b9fffc4c933cf41107fadcb5a0894349ff1f81c33eb70de",
    "source-prepare_program": "9005629861b91701747566457a38405188f4abf577b77989171e445bdbe2b508",
    "source-test_export_contracts": "cd8b7bef348bc9410fff805a021f5b022adf6776406ffd573b3a2e62600c6895",
    "source-admission_pipeline_stage": "4023c6bac6853e27db2ead791519f6cde402eaabfd6390c1fab38357e56db1e5",
}


REQUIRED_LIMITS = {
    "max_solver_invocations",
    "max_query_wall_seconds",
    "max_query_cpu_seconds",
    "max_total_wall_seconds",
    "max_total_cpu_seconds",
    "max_address_space_bytes",
    "max_query_bytes",
    "max_output_bytes",
}
MAX_ATTESTATION_RECEIPT_BYTES = 64 * 1024
MAX_ATTESTATION_RESULT_BYTES = 16 * 1024 * 1024


PROGRAM_LEDGER_ROOT = Path(
    os.environ.get(
        "GENETIK_RESEARCH_LEDGER_ROOT",
        "~/.local/state/genetik/research-program-ledgers",
    )
).expanduser().resolve()

# This ledger is deliberately separate from the historical solver-call ledger.
PROCESS_LEDGER_ROOT = Path(
    os.environ.get(
        "GENETIK_RESEARCH_PROCESS_LEDGER_ROOT",
        "~/.local/state/genetik/research-process-ledgers",
    )
).expanduser().resolve()

# Preserve the historical default supervisor allowance. A run may explicitly
# reserve a larger supervisor CPU allowance when its measured monitoring work
# needs it; the frozen phase plan and ledger charge that amount separately.
BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS = 3.0
# The per-invocation isolated supervisor has a hard wall deadline of target
# allowance plus three seconds; reserve that fixed worst-case wall envelope.
BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS = 3.0

_ACTIVE_COORDINATOR_GUARD: dict | None = None


def _validate_program_budget(value: object) -> dict:
    if not isinstance(value, dict):
        raise GateError("a persistent program-wide solver ledger is required")
    required = {
        "ledger_dir", "program_id", "historical_invocations", "historical_limit", "historical_overrun", "max_lifetime_invocations",
        "max_new_cpu_seconds", "max_new_wall_seconds", "max_query_cpu_seconds",
        "max_query_wall_seconds", "max_address_space_bytes", "max_query_bytes",
        "max_output_bytes", "historical_evidence",
    }
    if not required.issubset(value):
        raise GateError("program_budget is incomplete")
    for field in ("historical_invocations", "max_lifetime_invocations"):
        number = value[field]
        if isinstance(number, bool) or not isinstance(number, int) or number < 0:
            raise GateError(f"program_budget.{field} must be a nonnegative integer")
    if value["max_lifetime_invocations"] < value["historical_invocations"]:
        raise GateError("program-wide lifetime ceiling is below recorded historical use")
    if (
        isinstance(value["historical_limit"], bool)
        or not isinstance(value["historical_limit"], int)
        or isinstance(value["historical_overrun"], bool)
        or not isinstance(value["historical_overrun"], int)
        or value["historical_invocations"] != value["historical_limit"] + value["historical_overrun"]
    ):
        raise GateError("historical invocation ceiling and overrun must be preserved exactly")
    for field in ("max_new_cpu_seconds", "max_new_wall_seconds", "max_query_cpu_seconds", "max_query_wall_seconds"):
        if isinstance(value[field], bool) or not isinstance(value[field], (int, float)) or not math.isfinite(value[field]) or value[field] <= 0:
            raise GateError(f"program_budget.{field} must be finite and positive")
    for field in ("max_address_space_bytes", "max_query_bytes", "max_output_bytes"):
        if isinstance(value[field], bool) or not isinstance(value[field], int) or value[field] < 1:
            raise GateError(f"program_budget.{field} must be a positive integer")
    if not isinstance(value["program_id"], str) or re.fullmatch(r"[A-Za-z0-9_-]+", value["program_id"]) is None:
        raise GateError("program_budget.program_id must be a safe stable identifier")
    if not isinstance(value["ledger_dir"], str) or not Path(value["ledger_dir"]).is_absolute():
        raise GateError("program_budget.ledger_dir must be an absolute path")
    expected_directory = (PROGRAM_LEDGER_ROOT / value["program_id"]).resolve()
    if Path(value["ledger_dir"]).resolve() != expected_directory:
        raise GateError("program ledger path must be the canonical lifetime path for this program_id")
    evidence = value["historical_evidence"]
    if not isinstance(evidence, dict) or not isinstance(evidence.get("path"), str):
        raise GateError("historical query ledger evidence is required")
    path = Path(evidence["path"]).resolve()
    if not path.is_file() or evidence.get("sha256") != sha256_file(path):
        raise GateError("historical query ledger evidence hash mismatch")
    historical = json.loads(path.read_text())
    if historical.get("query_invocations_counted") != value["historical_invocations"]:
        raise GateError("program-wide seed does not match retained historical query count")
    if value["historical_limit"] != historical.get("declared_query_ceiling") or value["historical_overrun"] != historical.get("ceiling_overrun"):
        raise GateError("program-wide seed does not preserve the retained historical ceiling/overrun")
    partial_walls = [
        call.get("wall_seconds")
        for call in historical.get("invocations", [])
        if isinstance(call, dict) and isinstance(call.get("wall_seconds"), (int, float)) and not isinstance(call.get("wall_seconds"), bool)
    ]
    partial_wall = sum(partial_walls) if partial_walls else None
    return {
        **value,
        "ledger_dir": str(Path(value["ledger_dir"]).resolve()),
        "historical_evidence": {**evidence, "path": str(path)},
        "historical_partial_wall_seconds": partial_wall,
    }


def _validate_execution_group(value: object, program_budget: dict) -> dict:
    if not isinstance(value, dict):
        raise GateError("execution_group must be an object")
    required = {"group_id", "ledger_dir", "max_invocations"}
    if not required.issubset(value):
        raise GateError("execution_group is incomplete")
    group_id = value["group_id"]
    if not isinstance(group_id, str) or re.fullmatch(r"[A-Za-z0-9_-]+", group_id) is None:
        raise GateError("execution_group.group_id must be a safe stable identifier")
    maximum = value["max_invocations"]
    if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum < 0:
        raise GateError("execution_group.max_invocations must be a nonnegative integer")
    remaining_program_invocations = (
        program_budget["max_lifetime_invocations"] - program_budget["historical_invocations"]
    )
    if maximum > remaining_program_invocations:
        raise GateError("execution-group ceiling exceeds program lifetime remaining allowance")
    ledger_dir = value["ledger_dir"]
    if not isinstance(ledger_dir, str) or not Path(ledger_dir).is_absolute():
        raise GateError("execution_group.ledger_dir must be an absolute path")
    expected = (
        Path(program_budget["ledger_dir"]) / "execution-groups" / group_id
    ).resolve()
    if Path(ledger_dir).resolve() != expected:
        raise GateError("execution group path must be canonical under its program ledger")
    result = {"group_id": group_id, "ledger_dir": str(expected), "max_invocations": maximum}
    attestation_required = value.get("attestation_required", False)
    if not isinstance(attestation_required, bool):
        raise GateError("execution_group.attestation_required must be Boolean")
    has_stages = "stages" in value or "max_syntax_retries" in value or "attestation_required" in value
    checker_limits = value.get("checker_limits")
    if attestation_required:
        required_checker_limits = {
            "max_attempts", "max_checker_wall_seconds", "max_checker_cpu_seconds",
            "max_total_wall_seconds", "max_total_cpu_seconds",
            "max_address_space_bytes", "max_process_group_rss_bytes", "max_output_bytes",
        }
        if not isinstance(checker_limits, dict) or not required_checker_limits.issubset(checker_limits):
            raise GateError("attested execution groups require complete checker_limits")
        for name in ("max_attempts", "max_address_space_bytes", "max_process_group_rss_bytes", "max_output_bytes"):
            number = checker_limits[name]
            if isinstance(number, bool) or not isinstance(number, int) or number <= 0:
                raise GateError(f"checker limit {name} must be a positive integer")
        for name in ("max_checker_wall_seconds", "max_checker_cpu_seconds", "max_total_wall_seconds", "max_total_cpu_seconds"):
            number = checker_limits[name]
            if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or number <= 0:
                raise GateError(f"checker limit {name} must be positive and finite")
        if checker_limits["max_checker_wall_seconds"] > checker_limits["max_total_wall_seconds"] or checker_limits["max_checker_cpu_seconds"] > checker_limits["max_total_cpu_seconds"]:
            raise GateError("checker aggregate limits must admit one complete checker attempt")
        result["checker_limits"] = {name: checker_limits[name] for name in sorted(required_checker_limits)}
    elif checker_limits is not None:
        raise GateError("checker_limits require attestation_required")
    if has_stages:
        stages = value.get("stages")
        retry_limit = value.get("max_syntax_retries")
        if not isinstance(stages, list) or not stages:
            raise GateError("staged execution_group requires a nonempty ordered stages array")
        if isinstance(retry_limit, bool) or not isinstance(retry_limit, int) or retry_limit != 1:
            raise GateError("staged execution_group requires max_syntax_retries exactly 1")
        valid_statuses = {"successful", "unsatisfiable"}
        stage_ids = set()
        normalized_stages = []
        for stage in stages:
            if not isinstance(stage, dict) or not {"stage_id", "expected_status", "retryable"}.issubset(stage):
                raise GateError("each execution stage requires stage_id, expected_status and retryable")
            stage_id = stage["stage_id"]
            if not isinstance(stage_id, str) or re.fullmatch(r"[A-Za-z0-9_-]+", stage_id) is None or stage_id in stage_ids:
                raise GateError("execution stage IDs must be unique safe identifiers")
            if not isinstance(stage["expected_status"], str) or stage["expected_status"] not in valid_statuses:
                raise GateError("execution stage expected_status must be successful or unsatisfiable")
            if not isinstance(stage["retryable"], bool):
                raise GateError("execution stage retryable must be Boolean")
            if stage_id.startswith("replay-") and stage["retryable"]:
                raise GateError("replay stages cannot be retryable")
            checker_sha256 = stage.get("checker_sha256")
            if checker_sha256 is not None and (
                not isinstance(checker_sha256, str)
                or re.fullmatch(r"[0-9a-f]{64}", checker_sha256) is None
            ):
                raise GateError("stage checker_sha256 must be a lowercase SHA256")
            if attestation_required and stage["expected_status"] == "successful" and checker_sha256 is None:
                raise GateError("attested successful stages require a pinned checker_sha256")
            stage_ids.add(stage_id)
            normalized_stage = {
                "stage_id": stage_id,
                "expected_status": stage["expected_status"],
                "retryable": stage["retryable"],
            }
            if checker_sha256 is not None:
                normalized_stage["checker_sha256"] = checker_sha256
            normalized_stages.append(normalized_stage)
        minimum_calls = len(normalized_stages) + int(any(stage["retryable"] for stage in normalized_stages))
        if maximum < minimum_calls:
            raise GateError("execution-group cap cannot cover every stage and its single syntax retry")
        result["stages"] = normalized_stages
        result["max_syntax_retries"] = retry_limit
        result["attestation_required"] = attestation_required
    elif attestation_required:
        raise GateError("attestation_required needs an ordered staged execution group")
    return result


class GateError(RuntimeError):
    pass


class CoordinatorResourceExceeded(GateError):
    pass


def _require_sha256(value: object, field: str) -> None:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise GateError(f"{field} must be a lowercase SHA256")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_exclusive(path: Path, data: bytes, mode: int = 0o444) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    _fsync_directory(path.parent)


def _fsync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def canonical_json(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def compact_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


PROGRAM_SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}\Z")
CONTINUATION_SLOT_COUNTS = {
    "primary_preflight": 4,
    "recovery_preflight": 4,
    "campaign": 38,
    "final_scoring": 3,
}
CONTINUATION_ALLOWANCE = {"invocations": 49, "cpu_seconds": 333.0, "wall_seconds": 426.0}
CONTINUATION_COORDINATOR_ALLOWANCE = {"cpu_seconds": 11.0, "exclusive_wall_seconds": 11.0}
CONTINUATION_PHASE_IDS = ("primary_preflight", "recovery_preflight", "campaign_orchestration", "final_scoring_orchestration")
CONTINUATION_MEMORY_BYTES = 512 * 1024 * 1024
MAX_BOUNDED_RUN_ADDRESS_SPACE_BYTES = 4 * 1024 * 1024 * 1024
CONTINUATION_OUTPUT_BYTES = 1024 * 1024
HISTORICAL_STAGE_WALL_SECONDS = {
    "v2": 1.075066692661494,
    "v3": 1.0878780307248235,
    "v4": 1.1183677860535681,
    "v5": 1.0839218073524535,
}
HISTORICAL_STAGE_RECEIPT_SHA256 = {
    "v2": "8d0f868433735f8188135b7bc7f493332622e66caa8d3ca1612921a2f0049263",
    "v3": "6c2bb1b4106b2baa674c925f034a20f7740d44512ea07d1051bfbc258a2db581",
    "v4": "ac8e835f2b9fdc1dcbf565737c8b1df83c4be3a8e9c9c70a73b9b5727f776074",
    "v5": "6d85cee6426bde045ffcd3dd88addb6493cbb6eac74fd77ea66d21f3f26fb540",
}
PROGRAM_LIMIT_FIELDS = {
    "max_invocations", "max_total_cpu_seconds", "max_total_wall_seconds",
    "max_cpu_seconds", "max_wall_seconds", "max_address_space_bytes",
    "max_stdin_bytes", "max_output_bytes", "max_file_bytes",
}


def _safe_program_id(value: object, field: str) -> str:
    if not isinstance(value, str) or PROGRAM_SAFE_ID.fullmatch(value) is None:
        raise GateError(f"{field} must be a safe identifier")
    return value


def _effective_run_address_space_limit(run: dict, limits: dict) -> int:
    """Return the explicit per-invocation address-space cap, defaulting to policy."""
    cap = limits.get("max_run_address_space_bytes", limits["max_address_space_bytes"])
    requested = run.get("max_address_space_bytes", limits["max_address_space_bytes"])
    if (isinstance(cap, bool) or not isinstance(cap, int)
            or cap < limits["max_address_space_bytes"]
            or cap > MAX_BOUNDED_RUN_ADDRESS_SPACE_BYTES
            or isinstance(requested, bool) or not isinstance(requested, int)
            or requested < 1024 * 1024 or requested > cap):
        raise GateError("per-run address-space request is outside the frozen program cap")
    return requested


def _validate_controller_file_phase(phase_id: object, slot: str) -> None:
    if phase_id not in {"preflight", "recovery"}:
        raise GateError("controller files are limited to primary/recovery preflight inputs")
    if slot == "assessment_bundle" and phase_id not in {"preflight", "recovery"}:
        raise GateError("synthetic assessment input is limited to preflight qualification")


def validate_run_output_list_binding(binding: object, slot: str, target_run_id: str,
                                     prior_runs: dict[str, dict]) -> list[dict]:
    """Validate an ordered list fan-in of previously admitted output slots."""
    if slot != "candidate_outputs" or not isinstance(binding, list) or not binding:
        raise GateError("list-valued run_output binding is supported only for nonempty candidate_outputs")
    result = []
    seen = set()
    for reference in binding:
        if (not isinstance(reference, dict) or set(reference) != {"kind", "run_id", "slot"}
                or reference.get("kind") != "run_output"):
            raise GateError("candidate_outputs list entries must be exact run_output references")
        source_id, source_slot = reference["run_id"], reference["slot"]
        if (not isinstance(source_id, str) or PROGRAM_SAFE_ID.fullmatch(source_id) is None
                or not isinstance(source_slot, str) or not source_slot):
            raise GateError("candidate_outputs list source identity or slot is malformed")
        key = (source_id, source_slot)
        if key in seen:
            raise GateError("candidate_outputs list repeats a source run/slot")
        seen.add(key)
        source = prior_runs.get(source_id)
        if source is None or source_id == target_run_id:
            raise GateError("candidate_outputs list source must be an earlier admitted run")
        source_stage = source.get("stage_id")
        # The producer stage is checked against the frozen descriptor by the caller.
        if not isinstance(source_stage, str) or not isinstance(source_slot, str):
            raise GateError("candidate_outputs list source has an invalid stage/slot")
        result.append(reference)
    return result


def validate_run_receipt_list_binding(binding: object, target_run_id: str,
                                      target_phase: str, prior_runs: dict[str, dict]) -> list[dict]:
    """Validate an ordered fan-in of completed campaign runner receipts."""
    if not isinstance(binding, list):
        raise GateError("execution_receipts must be a typed ordered list")
    if not binding and target_phase != "preflight":
        raise GateError("campaign scoring requires every runner execution receipt")
    run_order = list(prior_runs)
    target_index = run_order.index(target_run_id)
    result, seen = [], set()
    for reference in binding:
        if (not isinstance(reference, dict) or set(reference) != {"kind", "run_id"}
                or reference.get("kind") != "run_receipt"):
            raise GateError("execution receipt entries must be exact run_receipt references")
        source_id = reference["run_id"]
        source = prior_runs.get(source_id)
        if (not isinstance(source_id, str) or source is None or source_id == target_run_id
                or run_order.index(source_id) >= target_index or source.get("stage_id") != "runner"
                or source.get("phase_id") != "campaign" or source_id in seen):
            raise GateError("execution receipt must uniquely reference an earlier campaign runner")
        seen.add(source_id)
        result.append({"kind": "run_receipt", "run_id": source_id})
    if target_phase == "scoring":
        expected = [run_id for run_id, run in prior_runs.items()
                    if run.get("stage_id") == "runner" and run.get("phase_id") == "campaign"]
        if [item["run_id"] for item in result] != expected:
            raise GateError("campaign scoring receipts must cover every campaign runner in frozen order")
    return result


def validate_continuation_phase_plan(phase_plan: object, runs: list[dict], slots: dict) -> list[str]:
    """Validate the amended allowlist order without imposing the legacy cursor."""
    group_bindings = (("primary_preflight", "primary_preflight", "preflight"),
                      ("recovery_preflight", "recovery_preflight", "recovery"),
                      ("campaign", "campaign", "campaign"),
                      ("final_scoring", "final_scoring", "scoring"))
    if (not isinstance(phase_plan, list)
            or [phase.get("phase_id") for phase in phase_plan if isinstance(phase, dict)]
            != [phase_id for phase_id, _, _ in group_bindings]
            or len(phase_plan) != len(group_bindings)):
        raise GateError("amended phase_plan must declare the four continuation slot groups")
    run_by_id = {run.get("run_id"): run for run in runs}
    flattened = []
    for phase, (phase_id, slot_name, run_phase_id) in zip(phase_plan, group_bindings):
        ids = phase.get("run_ids")
        if (not isinstance(ids, list) or not all(isinstance(value, str) for value in ids)
                or len(ids) != len(set(ids)) or ids != slots.get(slot_name)):
            raise GateError(f"amended phase {phase_id} must match its exact ordered authorization slots")
        if any(run_id not in run_by_id or run_by_id[run_id].get("phase_id") != run_phase_id for run_id in ids):
            raise GateError(f"amended phase {phase_id} contains a run with the wrong legacy phase label")
        flattened.extend(ids)
    if flattened != [run.get("run_id") for run in runs]:
        raise GateError("amended phase_plan must cover the exact allowlist once in frozen slot order")
    return flattened


def validate_continuation_history(history: object) -> dict:
    """Validate exact known/unknown imported history without opening its files."""
    history_keys = {"source_protocol_artifact_id", "evidence_manifest_artifact_id", "prior_declared_invocation_cap",
                    "known_governed_preflight", "unmeasured_pre_freeze_executions", "prior_v1_activity"}
    if not isinstance(history, dict) or set(history) != history_keys:
        raise GateError("continuation historical_import fields are incomplete or unexpected")
    if history["prior_declared_invocation_cap"] != 45 or isinstance(history["prior_declared_invocation_cap"], bool):
        raise GateError("historical 45-invocation authorization must be preserved exactly")
    known = history["known_governed_preflight"]
    known_keys = {"count", "status", "cpu_seconds", "stage_wall_seconds", "stage_wall_scope", "receipt_sha256_by_version"}
    if not isinstance(known, dict) or set(known) != known_keys:
        raise GateError("known governed history must distinguish measured stage wall from unknown CPU/coordinator work")
    stage_wall = known["stage_wall_seconds"]
    if (known["count"] != 16 or isinstance(known["count"], bool) or known["status"] != "successful"
            or known["cpu_seconds"] is not None
            or isinstance(stage_wall, bool) or not isinstance(stage_wall, (int, float))
            or not math.isfinite(stage_wall) or stage_wall != sum(HISTORICAL_STAGE_WALL_SECONDS.values())
            or known["stage_wall_scope"] != "sum_of_16_bounded_stage_wall_records_only; coordinator_total_unknown"
            or known["receipt_sha256_by_version"] != HISTORICAL_STAGE_RECEIPT_SHA256):
        raise GateError("historical preflight evidence must preserve exact stage receipts and explicitly unknown CPU/coordinator totals")
    unknown = history["unmeasured_pre_freeze_executions"]
    if (not isinstance(unknown, dict) or set(unknown) != {"count", "cpu_seconds", "wall_seconds"}
            or unknown["count"] != 2 or isinstance(unknown["count"], bool)
            or unknown["cpu_seconds"] is not None or unknown["wall_seconds"] is not None):
        raise GateError("two unmeasured pre-freeze executions must retain unknown resource values")
    v1 = history["prior_v1_activity"]
    if (not isinstance(v1, dict) or set(v1) != {"invocations", "cpu_seconds", "wall_seconds"}
            or any(v1[field] is not None for field in v1)):
        raise GateError("prior v1 count and resource totals must remain explicitly unknown")
    return history


def validate_bounded_program_continuation(
    amendment: object,
    runs: list[dict],
    artifacts_by_id: dict[str, dict],
    limits: dict,
    program_budget: dict,
    pipeline_descriptor: dict | None,
    *,
    allow_legacy_predecessor: bool = False,
) -> dict:
    """Validate the narrowly scoped, additive finite-identifiability authorization.

    This is an offline contract check: it reads no scientific rows and launches
    no process. Historical unknowns remain null and are not folded into the
    prospective counters.
    """
    required_v2 = {"schema", "amendment_id", "authorization_artifact_id", "coordinator_entrypoint_artifact_id",
                "preflight_coordinator_artifact_id", "coordinator_supervisor_artifact_id", "historical_import",
                "prospective_allowance", "coordinator_allowance", "overall_deadline_seconds",
                "coordinator_phase_ids", "slots", "interactive_session"}
    required_v1 = required_v2 - {"coordinator_supervisor_artifact_id"}
    legacy = (isinstance(amendment, dict) and allow_legacy_predecessor
              and amendment.get("schema") == 1 and set(amendment) == required_v1)
    if not isinstance(amendment, dict) or (not legacy and
            (set(amendment) != required_v2 or amendment.get("schema") != 2)):
        raise GateError("bounded-program continuation amendment schema is incomplete")
    _safe_program_id(amendment["amendment_id"], "continuation amendment_id")

    def require_artifact(artifact_id: object, role: str, field: str) -> dict:
        artifact_id = _safe_program_id(artifact_id, field)
        artifact = artifacts_by_id.get(artifact_id)
        if artifact is None or artifact.get("role") != role:
            raise GateError(f"continuation {field} must reference a pinned {role} artifact")
        return artifact

    authorization_artifact = require_artifact(amendment["authorization_artifact_id"], "authorization-amendment", "authorization_artifact_id")
    coordinator_entrypoint_artifact = require_artifact(amendment["coordinator_entrypoint_artifact_id"],
                                                       "coordinator-entrypoint", "coordinator_entrypoint_artifact_id")
    preflight_coordinator_artifact = require_artifact(amendment["preflight_coordinator_artifact_id"],
                                                      "coordinator-entrypoint", "preflight_coordinator_artifact_id")
    if (not allow_legacy_predecessor and
            Path(coordinator_entrypoint_artifact["path"]).resolve() != Path(__file__).resolve().with_name("execute_continuation_phase.py")):
        raise GateError("continuation coordinator entrypoint must pin execute_continuation_phase.py")
    if (not allow_legacy_predecessor and
            Path(preflight_coordinator_artifact["path"]).resolve() != Path(__file__).resolve().with_name("scientific_pipeline_preflight.py")):
        raise GateError("preflight coordinator entrypoint must pin scientific_pipeline_preflight.py")
    coordinator_supervisor_artifact = None
    if not legacy:
        coordinator_supervisor_artifact = require_artifact(amendment["coordinator_supervisor_artifact_id"],
                                                          "coordinator-entrypoint", "coordinator_supervisor_artifact_id")
    if (coordinator_supervisor_artifact is not None and not allow_legacy_predecessor and
            Path(coordinator_supervisor_artifact["path"]).resolve() != Path(__file__).resolve().with_name("coordinator_supervisor.py")):
        raise GateError("coordinator supervisor artifact must pin coordinator_supervisor.py")
    history = validate_continuation_history(amendment["historical_import"])
    source_protocol_artifact = require_artifact(history["source_protocol_artifact_id"], "historical-protocol", "source_protocol_artifact_id")
    history_manifest_artifact = require_artifact(history["evidence_manifest_artifact_id"], "historical-evidence-manifest", "evidence_manifest_artifact_id")

    allowance = amendment["prospective_allowance"]
    if not isinstance(allowance, dict) or set(allowance) != set(CONTINUATION_ALLOWANCE):
        raise GateError("prospective continuation allowance is incomplete")
    if allowance != CONTINUATION_ALLOWANCE:
        raise GateError("prospective continuation allowance exceeds or differs from authorization")
    if amendment["coordinator_allowance"] != CONTINUATION_COORDINATOR_ALLOWANCE:
        raise GateError("coordinator CPU/exclusive-wall allowance differs from the frozen authorization")
    if amendment["overall_deadline_seconds"] != CONTINUATION_ALLOWANCE["wall_seconds"]:
        raise GateError("overall continuation deadline differs from the frozen wall-time authorization")
    if amendment["coordinator_phase_ids"] != list(CONTINUATION_PHASE_IDS):
        raise GateError("coordinator phase receipt plan differs from the frozen continuation plan")
    if (program_budget.get("max_new_invocations") != allowance["invocations"]
            or program_budget.get("max_new_cpu_seconds") != allowance["cpu_seconds"]
            or program_budget.get("max_new_wall_seconds") != allowance["wall_seconds"]):
        raise GateError("program budget does not match additive prospective authorization")
    if (limits.get("max_invocations") != allowance["invocations"]
            or limits.get("max_total_cpu_seconds") != allowance["cpu_seconds"]
            or limits.get("max_total_wall_seconds") != allowance["wall_seconds"]
            or limits.get("max_address_space_bytes") != CONTINUATION_MEMORY_BYTES
            or limits.get("max_output_bytes") != CONTINUATION_OUTPUT_BYTES
            or limits.get("max_file_bytes") != CONTINUATION_OUTPUT_BYTES):
        raise GateError("continuation limits differ from the authorized invocation/resource caps")

    slots = amendment["slots"]
    if not isinstance(slots, dict) or set(slots) != set(CONTINUATION_SLOT_COUNTS):
        raise GateError("continuation slots must define primary, recovery, campaign and final-scoring arrays")
    flattened: list[str] = []
    expected_phase = {"primary_preflight": "preflight", "recovery_preflight": "recovery",
                      "campaign": "campaign", "final_scoring": "scoring"}
    run_by_id = {run["run_id"]: run for run in runs}
    if len(run_by_id) != len(runs):
        raise GateError("continuation run allowlist contains duplicate run IDs")
    for name, count in CONTINUATION_SLOT_COUNTS.items():
        values = slots[name]
        if not isinstance(values, list) or len(values) != count or not all(isinstance(item, str) for item in values):
            raise GateError(f"continuation {name} must contain exactly {count} ordered run IDs")
        if len(set(values)) != count:
            raise GateError(f"continuation {name} repeats a run ID")
        for run_id in values:
            run = run_by_id.get(run_id)
            if run is None or run.get("phase_id") != expected_phase[name]:
                raise GateError(f"continuation slot {run_id} is missing or has the wrong phase")
            expected_cpu, expected_wall = ((2, 3) if name == "campaign" else (9, 14))
            if run.get("max_cpu_seconds") != expected_cpu or run.get("max_wall_seconds") != expected_wall:
                raise GateError(f"continuation slot {run_id} per-run budget differs from its frozen phase allocation")
        flattened.extend(values)
    if len(set(flattened)) != len(flattened) or set(flattened) != set(run_by_id) or len(flattened) != 49:
        raise GateError("continuation slots must partition the complete 49-run allowlist exactly once")

    session = amendment["interactive_session"]
    session_keys = {"python_executable", "python_sha256", "helper_path", "helper_sha256", "peer_path", "peer_sha256",
                    "runner_runtime_files", "peer_runtime_files", "max_frame_bytes", "max_terminal_frame_bytes", "max_protocol_bytes",
                    "max_requests", "max_cpu_seconds", "max_memory_bytes", "terminal_type"}
    if not isinstance(session, dict) or set(session) != session_keys:
        raise GateError("interactive-session manifest is incomplete or contains unsupported fields")
    for path_field, hash_field in (("python_executable", "python_sha256"), ("helper_path", "helper_sha256"),
                                   ("peer_path", "peer_sha256")):
        path = session[path_field]
        _require_sha256(session[hash_field], f"interactive_session.{hash_field}")
        if not isinstance(path, str) or not Path(path).is_absolute():
            raise GateError(f"interactive_session.{path_field} must be an absolute pinned path")
        if not Path(path).is_file() or sha256_file(Path(path)) != session[hash_field]:
            raise GateError(f"interactive_session.{path_field} is missing or hash-mismatched")
    for file_list_name in ("runner_runtime_files", "peer_runtime_files"):
        files = session[file_list_name]
        if not isinstance(files, list):
            raise GateError(f"interactive_session.{file_list_name} must be an array")
        paths = set()
        for entry in files:
            if not isinstance(entry, dict) or set(entry) != {"path", "sha256"} or not isinstance(entry["path"], str):
                raise GateError(f"interactive_session.{file_list_name} entries require path and SHA256")
            _require_sha256(entry["sha256"], f"interactive_session.{file_list_name}.sha256")
            path = Path(entry["path"]).resolve()
            if path in paths:
                raise GateError(f"interactive_session.{file_list_name} contains duplicate paths")
            paths.add(path)
            if not path.is_file() or sha256_file(path) != entry["sha256"]:
                raise GateError(f"interactive_session.{file_list_name} contains a missing or hash-mismatched file")
    exact_session_limits = {"max_frame_bytes": 4096, "max_terminal_frame_bytes": CONTINUATION_OUTPUT_BYTES,
                            "max_protocol_bytes": CONTINUATION_OUTPUT_BYTES,
                            "max_requests": 8, "max_cpu_seconds": 2,
                            "max_memory_bytes": CONTINUATION_MEMORY_BYTES, "terminal_type": "final"}
    if any(session.get(key) != value for key, value in exact_session_limits.items()):
        raise GateError("interactive-session limits differ from the frozen continuation contract")
    if session["max_terminal_frame_bytes"] < session["max_frame_bytes"]:
        raise GateError("terminal frame limit cannot be below the ordinary frame limit")
    if pipeline_descriptor is None:
        raise GateError("continuation interactive session requires a pinned pipeline descriptor")
    artifacts_by_path = {str(Path(artifact["path"]).resolve()): artifact for artifact in artifacts_by_id.values()}
    pinned_paths = {str(Path(path).resolve()) for path in (
        session["python_executable"], session["helper_path"], session["peer_path"])}
    pinned_paths.update(str(Path(item["path"]).resolve()) for name in ("runner_runtime_files", "peer_runtime_files")
                        for item in session[name])
    for raw_path in pinned_paths:
        artifact = artifacts_by_path.get(raw_path)
        if artifact is None or artifact.get("role") not in {"pipeline-executable", "pipeline-dependency"}:
            raise GateError("interactive session files must all be bound as pipeline code/dependency artifacts")
    runner_dependencies = pipeline_descriptor["stages"]["runner"]["dependencies"]
    runner_dependency_paths = {str(Path(artifacts_by_id[artifact_id]["path"]).resolve())
                               for artifact_id in runner_dependencies}
    if not pinned_paths.issubset(runner_dependency_paths | {
            str(Path(artifacts_by_id[stage_artifact]["path"]).resolve())
            for stage_artifact in (pipeline_descriptor["stages"]["runner"]["entrypoint_artifact"],
                                   pipeline_descriptor["stages"]["runner"]["executable_artifact"])}):
        raise GateError("runner pipeline identity does not pin every interactive executable and runtime")
    return {"amendment_id": amendment["amendment_id"], "authorization_sha256": authorization_artifact["sha256"],
            "slots": slots, "run_by_id": run_by_id,
            "history": history, "allowance": allowance,
            "coordinator_allowance": amendment["coordinator_allowance"],
            "overall_deadline_seconds": amendment["overall_deadline_seconds"],
            "coordinator_phase_ids": amendment["coordinator_phase_ids"],
            "coordinator_entrypoint": {"path": coordinator_entrypoint_artifact["path"],
                                        "sha256": coordinator_entrypoint_artifact["sha256"]},
            "preflight_coordinator_entrypoint": {"path": preflight_coordinator_artifact["path"],
                                                   "sha256": preflight_coordinator_artifact["sha256"]},
            "coordinator_supervisor_entrypoint": (
                {"path": coordinator_supervisor_artifact["path"],
                 "sha256": coordinator_supervisor_artifact["sha256"]}
                if coordinator_supervisor_artifact is not None else None),
            "history_artifact_sha256": {
                "source_protocol": source_protocol_artifact["sha256"],
                "evidence_manifest": history_manifest_artifact["sha256"],
            },
            "interactive_session": session}


def continuation_next_action(plan: dict, events: list[dict]) -> dict:
    """Pure state transition used by run admission; no files or processes touched."""
    if any(event.get("event") in {"admission_refused", "program_terminal",
                                   "coordinator_phase_failure_requested"}
           or (event.get("event") == "coordinator_phase"
               and (event.get("terminal_status") is not None
                    or (event.get("status") == "failed"
                        and event.get("failure_category") == "coordinator_phase_failure")))
           for event in events):
        return {"state": "terminal_failure", "next_run_id": None, "retire_run_ids": []}
    slots = plan["slots"]
    reserved = {event.get("run_id") for event in events if event.get("event") == "reserved"}
    completed = {event.get("run_id"): event for event in events if event.get("event") == "completed"}
    qualification_events = [event for event in events if event.get("event") == "qualified"]
    if len(qualification_events) > 1:
        raise GateError("continuation qualification is one-shot")
    qualified_path = qualification_events[-1].get("qualification_path", "primary") if qualification_events else None
    failed = any(event.get("event") == "preflight_rejected" for event in events)
    recovery_rejected = any(event.get("event") == "recovery_rejected" for event in events)
    retired = {event.get("run_id") for event in events if event.get("event") == "recovery_retired"}
    recovery_started = any(run_id in reserved for run_id in slots["recovery_preflight"])

    def next_in_order(ids: list[str]) -> str | None:
        for run_id in ids:
            if run_id not in reserved:
                return run_id
            result = completed.get(run_id)
            if result is None:
                raise GateError("continuation has an unresolved invocation")
            if result.get("status") != "completed":
                return None
        return None

    primary_process_failed = any(
        run_id in completed and completed[run_id].get("status") != "completed"
        for run_id in slots["primary_preflight"]
    )
    primary_failed = failed
    if primary_process_failed and not primary_failed:
        return {"state": "primary_rejection_required", "next_run_id": None, "retire_run_ids": []}
    if recovery_started or primary_failed:
        if qualified_path == "primary":
            raise GateError("qualified continuation cannot also enter recovery")
        if recovery_rejected:
            return {"state": "terminal_failure", "next_run_id": None, "retire_run_ids": []}
        recovery_process_failed = any(run_id in completed and completed[run_id].get("status") != "completed"
                                      for run_id in slots["recovery_preflight"])
        if recovery_process_failed and not recovery_rejected:
            return {"state": "recovery_rejection_required", "next_run_id": None, "retire_run_ids": []}
        if recovery_process_failed:
            return {"state": "terminal_failure", "next_run_id": None, "retire_run_ids": []}
        next_recovery = next_in_order(slots["recovery_preflight"])
        if next_recovery is not None:
            return {"state": "recovery", "next_run_id": next_recovery, "retire_run_ids": []}
        if all(run_id in completed and completed[run_id].get("status") == "completed"
               for run_id in slots["recovery_preflight"]):
            if qualified_path != "recovery":
                return {"state": "recovery_qualification_required", "next_run_id": None, "retire_run_ids": []}
        else:
            return {"state": "terminal_failure", "next_run_id": None, "retire_run_ids": []}
    else:
        next_primary = next_in_order(slots["primary_preflight"])
        if next_primary is not None:
            return {"state": "primary_preflight", "next_run_id": next_primary, "retire_run_ids": []}
        if qualified_path != "primary":
            return {"state": "primary_qualification_required", "next_run_id": None, "retire_run_ids": []}
        missing_retirements = [run_id for run_id in slots["recovery_preflight"] if run_id not in retired]
        if missing_retirements:
            return {"state": "retire_recovery", "next_run_id": None, "retire_run_ids": missing_retirements}

    for phase_name in ("campaign", "final_scoring"):
        next_run = next_in_order(slots[phase_name])
        if next_run is not None:
            return {"state": phase_name, "next_run_id": next_run, "retire_run_ids": []}
        if any(run_id not in completed or completed[run_id].get("status") != "completed"
               for run_id in slots[phase_name]):
            return {"state": "terminal_failure", "next_run_id": None, "retire_run_ids": []}
    return {"state": "complete", "next_run_id": None, "retire_run_ids": []}


def validate_continuation_events(plan: dict, events: list[dict]) -> dict:
    """Check ordered reservations, qualification and no-charge retirements."""
    prefix: list[dict] = []
    pending: str | None = None
    amendment_id = plan.get("amendment_id")
    program_starts = [event for event in events if event.get("event") == "program_started"]
    if len(program_starts) > 1:
        raise GateError("continuation overall deadline may be started only once")
    program_protocol_sha = program_starts[0].get("protocol_sha256") if program_starts else None
    program_starts = [event for event in events if event.get("event") == "program_started"]
    if len(program_starts) > 1:
        raise GateError("continuation overall deadline may be started only once")
    program_protocol_sha = program_starts[0].get("protocol_sha256") if program_starts else None
    active_phase: dict | None = None
    seen_phases: set[str] = set()
    closed_phase_status: dict[str, str] = {}
    closed_phase_category: dict[str, str | None] = {}
    phase_failure_requests: dict[str, dict] = {}
    terminal_seen = False
    for event in events:
        kind = event.get("event")
        if terminal_seen and kind != "program_terminal":
            raise GateError("continuation ledger contains events after terminal refusal/failure")
        if kind == "coordinator_phase_started":
            if active_phase is not None:
                raise GateError("coordinator phases may not overlap")
            phase_id = event.get("phase_id")
            action = continuation_next_action(plan, prefix)
            expected_phase = _phase_id_for_state(plan, action["state"])
            if (phase_id != expected_phase or phase_id in seen_phases
                    or event.get("amendment_id") != amendment_id
                    or event.get("protocol_sha256") is None
                    or program_protocol_sha is None
                    or event.get("protocol_sha256") != program_protocol_sha
                    or program_protocol_sha is None
                    or event.get("protocol_sha256") != program_protocol_sha
                    or not isinstance(event.get("token"), str)
                    or type(event.get("pid")) is not int
                    or type(event.get("pid_starttime_ticks")) is not int
                    or event.get("pid_starttime_ticks") <= 0
                    or type(event.get("start_monotonic_ns")) is not int
                    or not isinstance(event.get("start_cpu_seconds"), (int, float))
                    or not math.isfinite(float(event["start_cpu_seconds"]))):
                raise GateError("coordinator phase start is unauthorized, repeated, or malformed")
            active_phase = event
            seen_phases.add(phase_id)
        elif kind == "reserved":
            action = continuation_next_action(plan, prefix)
            if action["state"] not in {"primary_preflight", "recovery", "campaign", "final_scoring"}:
                raise GateError("continuation reservation occurred before required qualification/retirement")
            if event.get("run_id") != action["next_run_id"]:
                raise GateError("continuation run reservation is out of immutable slot order")
            if pending is not None:
                raise GateError("continuation reserved another process while a prior process was unresolved")
            expected_phase = _phase_id_for_state(plan, action["state"])
            if active_phase is None or active_phase.get("phase_id") != expected_phase:
                raise GateError("continuation process invocation is outside its measured coordinator phase")
            pending = event["run_id"]
        elif kind == "completed":
            if pending is None or event.get("run_id") != pending:
                raise GateError("continuation completion does not resolve its reservation")
            pending = None
        elif kind == "qualification_prepared":
            action = continuation_next_action(plan, prefix)
            path = event.get("qualification_path")
            expected = "primary_qualification_required" if path == "primary" else "recovery_qualification_required"
            phase_id = "primary_preflight" if path == "primary" else "recovery_preflight"
            if (active_phase is None or active_phase.get("phase_id") != phase_id
                    or action["state"] != expected or event.get("amendment_id") != amendment_id
                    or not isinstance(event.get("evidence_sha256"), str)):
                raise GateError("prepared qualification is not bound to the active preflight phase")
            _require_sha256(event["evidence_sha256"], "qualification_prepared.evidence_sha256")
        elif kind == "coordinator_phase":
            if (active_phase is None or event.get("token") != active_phase.get("token")
                    or event.get("phase_id") != active_phase.get("phase_id")
                    or event.get("amendment_id") != amendment_id
                    or event.get("status") not in {"completed", "failed"}):
                raise GateError("coordinator phase receipt does not close its active phase")
            cpu, wall = event.get("coordinator_cpu_seconds"), event.get("coordinator_exclusive_wall_seconds")
            measurements_available = (
                isinstance(cpu, (int, float)) and not isinstance(cpu, bool) and math.isfinite(cpu) and cpu >= 0
                and isinstance(wall, (int, float)) and not isinstance(wall, bool) and math.isfinite(wall) and wall >= 0
            )
            if not measurements_available and not (event.get("status") == "failed" and cpu is None and wall is None):
                raise GateError("coordinator phase receipt has invalid resource measurements")
            if not isinstance(event.get("receipt_sha256"), str):
                raise GateError("coordinator phase receipt lacks immutable evidence identity")
            _require_sha256(event["receipt_sha256"], "coordinator_phase.receipt_sha256")
            closed_phase_status[event["phase_id"]] = event["status"]
            category = event.get("failure_category")
            if (event.get("terminal_status") is not None
                    and (not isinstance(event["terminal_status"], str)
                         or not event["terminal_status"])):
                raise GateError("coordinator phase terminal status is malformed")
            requested = phase_failure_requests.get(event.get("token"))
            if requested is not None:
                if (event.get("status") != "failed"
                        or category != "coordinator_phase_failure"
                        or event.get("terminal_status") != requested.get("terminal_status")):
                    raise GateError("coordinator phase did not close its terminal request consistently")
            if event["status"] == "completed" and category is not None:
                raise GateError("successful coordinator phase has a failure category")
            if event["status"] == "failed" and category not in {
                    "stage_failure", "qualification_failure", "coordinator_phase_failure"}:
                raise GateError("failed coordinator phase lacks a valid failure category")
            closed_phase_category[event["phase_id"]] = category
            active_phase = None
        elif kind == "coordinator_phase_failure_requested":
            if (active_phase is None
                    or event.get("token") != active_phase.get("token")
                    or event.get("phase_id") != active_phase.get("phase_id")
                    or event.get("protocol_sha256") != active_phase.get("protocol_sha256")
                    or event.get("amendment_id") != amendment_id
                    or not isinstance(event.get("terminal_status"), str)
                    or not event["terminal_status"]
                    or not isinstance(event.get("reason"), str) or not event["reason"]
                    or event.get("token") in phase_failure_requests):
                raise GateError("coordinator terminal request is malformed or out of phase")
            phase_failure_requests[event["token"]] = event
        elif kind == "coordinator_worker_supervised":
            matching = [prior for prior in prefix if prior.get("event") == "coordinator_phase"
                        and prior.get("token") == event.get("token")]
            if len(matching) != 1:
                raise GateError("supervisor measurement does not bind exactly one closed phase receipt")
            phase_event = matching[0]
            if (event.get("phase_id") != phase_event.get("phase_id")
                    or event.get("amendment_id") != amendment_id
                    or event.get("status") not in {"verified", "failed"}
                    or not isinstance(event.get("script_path"), str)
                    or not isinstance(event.get("script_sha256"), str)):
                raise GateError("coordinator supervisor measurement identity is malformed")
            _require_sha256(event["script_sha256"], "coordinator_worker_supervised.script_sha256")
            if event.get("status") == "verified":
                for key in ("pid", "pid_starttime_ticks", "worker_self_peak_rss_bytes",
                            "worker_self_vm_hwm_bytes", "wait4_ru_maxrss_including_waited_children_bytes"):
                    if type(event.get(key)) is not int or event[key] <= 0:
                        raise GateError(f"coordinator supervisor measurement lacks {key}")
                if (event["pid"] != phase_event.get("pid")
                        or event["worker_self_peak_rss_bytes"] != phase_event.get("coordinator_peak_rss_bytes")
                        or event["worker_self_vm_hwm_bytes"] != phase_event.get("coordinator_proc_vm_hwm_bytes")
                        or event.get("worker_self_ru_maxrss_diagnostic_bytes") != phase_event.get("coordinator_rusage_self_ru_maxrss_diagnostic_bytes")
                        or event.get("worker_self_vm_rss_bytes") != phase_event.get("coordinator_proc_vm_rss_bytes")):
                    raise GateError("supervisor and coordinator worker self-memory measurements disagree")
                for key in ("supervisor_vm_hwm_bytes", "supervisor_vm_rss_bytes",
                            "supervisor_memory_limit_bytes"):
                    if type(event.get(key)) is not int or event[key] <= 0:
                        raise GateError(f"coordinator supervisor measurement lacks {key}")
                diagnostic = event.get("supervisor_ru_maxrss_diagnostic_bytes")
                if diagnostic is not None and (type(diagnostic) is not int or diagnostic <= 0):
                    raise GateError("coordinator supervisor ru_maxrss diagnostic is malformed")
                if (event["supervisor_memory_limit_bytes"] != CONTINUATION_MEMORY_BYTES
                        or event["supervisor_vm_hwm_bytes"] > CONTINUATION_MEMORY_BYTES
                        or event["supervisor_vm_rss_bytes"] > CONTINUATION_MEMORY_BYTES):
                    raise GateError("coordinator supervisor process memory cap/measurements are invalid")
                for key in ("supervisor_cpu_seconds", "supervisor_exclusive_wall_seconds"):
                    value = event.get(key)
                    if (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not math.isfinite(value) or value < 0):
                        raise GateError(f"coordinator supervisor lacks valid {key}")
            else:
                if event.get("failure_category") != "coordinator_phase_failure" or not event.get("reason"):
                    raise GateError("failed supervisor measurement lacks terminal failure detail")
        elif kind == "admission_refused":
            if active_phase is not None or pending is not None:
                raise GateError("admission refusal cannot be recorded inside an open coordinator phase")
            action = continuation_next_action(plan, prefix)
            if (event.get("phase_id") != _phase_id_for_state(plan, action["state"])
                    or event.get("amendment_id") != amendment_id
                    or event.get("failure_category") != "admission_refused"
                    or not isinstance(event.get("reason"), str) or not event["reason"]):
                raise GateError("coordinator admission refusal is malformed or out of phase")
            terminal_seen = True
        elif kind == "coordinator_admission_attempt_refused":
            requester_pid = event.get("requester_pid")
            requester_start = event.get("requester_pid_starttime_ticks")
            if (active_phase is None
                    or event.get("active_phase_token") != active_phase.get("token")
                    or event.get("amendment_id") != amendment_id
                    or event.get("protocol_sha256") != active_phase.get("protocol_sha256")
                    or event.get("requested_phase_id") not in plan.get("coordinator_phase_ids", [])
                    or type(requester_pid) is not int or requester_pid <= 0
                    or type(requester_start) is not int or requester_start <= 0
                    or not isinstance(event.get("reason"), str) or not event["reason"]):
                raise GateError("concurrent coordinator admission refusal is malformed or owns the active phase")
        elif kind == "preflight_rejected":
            action = continuation_next_action(plan, prefix)
            if (action["state"] not in {"primary_qualification_required", "primary_rejection_required"}
                    or closed_phase_status.get("primary_preflight") != "failed"
                    or closed_phase_category.get("primary_preflight") not in {"stage_failure", "qualification_failure"}
                    or not any(event.get("event") == "coordinator_worker_supervised"
                               and event.get("phase_id") == "primary_preflight"
                               and event.get("status") == "verified" for event in prefix)):
                raise GateError("primary preflight rejection was recorded outside its qualification boundary")
            if event.get("amendment_id") != amendment_id or not event.get("reason"):
                raise GateError("primary rejection lacks amendment identity or reason")
            if event.get("failure_category") != closed_phase_category.get("primary_preflight"):
                raise GateError("primary rejection category differs from immutable failed phase receipt")
        elif kind == "recovery_rejected":
            action = continuation_next_action(plan, prefix)
            if (action["state"] not in {"recovery_qualification_required", "recovery_rejection_required"}
                    or closed_phase_status.get("recovery_preflight") != "failed"
                    or not any(event.get("event") == "coordinator_worker_supervised"
                               and event.get("phase_id") == "recovery_preflight"
                               and event.get("status") == "verified" for event in prefix)):
                raise GateError("recovery rejection was recorded outside its qualification boundary")
            if (event.get("amendment_id") != amendment_id or not event.get("reason")
                    or event.get("failure_category") not in {
                        "stage_failure", "qualification_failure", "coordinator_phase_failure"}):
                raise GateError("recovery rejection lacks amendment identity or reason")
            if event.get("failure_category") != closed_phase_category.get("recovery_preflight"):
                raise GateError("recovery rejection category differs from immutable failed phase receipt")
        elif kind == "qualified":
            action = continuation_next_action(plan, prefix)
            path = event.get("qualification_path")
            expected = "primary_qualification_required" if path == "primary" else "recovery_qualification_required"
            phase_id = "primary_preflight" if path == "primary" else "recovery_preflight"
            phase_event = next((row for row in reversed(prefix)
                                if row.get("event") == "coordinator_phase" and row.get("phase_id") == phase_id), None)
            prepared = [row for row in prefix if row.get("event") == "qualification_prepared"
                        and row.get("qualification_path") == path]
            if (action["state"] != expected or event.get("amendment_id") != amendment_id
                    or closed_phase_status.get(phase_id) != "completed"
                    or phase_event is None
                    or not any(row.get("event") == "coordinator_worker_supervised"
                               and row.get("token") == phase_event.get("token")
                               and row.get("status") == "verified" for row in prefix)
                    or len(prepared) != 1
                    or event.get("preflight_evidence_sha256") != prepared[0].get("evidence_sha256")
                    or event.get("coordinator_phase_receipt_sha256") != phase_event.get("receipt_sha256")):
                raise GateError("continuation qualification is inconsistent with its selected branch")
        elif kind == "recovery_retired":
            action = continuation_next_action(plan, prefix)
            if action["state"] != "retire_recovery" or event.get("run_id") not in action["retire_run_ids"]:
                raise GateError("recovery slot retirement is out of order or unauthorized")
            if (event.get("amendment_id") != amendment_id or event.get("charged_cpu_seconds") != 0
                    or event.get("charged_wall_seconds") != 0 or "invocation_id" in event):
                raise GateError("recovery retirement must be an immutable zero-charge non-invocation event")
        elif kind == "program_terminal":
            if any(previous.get("event") == "program_terminal" for previous in prefix):
                raise GateError("continuation program has more than one terminal event")
            if not isinstance(event.get("status"), str) or not event["status"]:
                raise GateError("program terminal event lacks a status")
            if active_phase is not None or pending is not None:
                raise GateError("program cannot terminalize before its coordinator phase/invocation closes")
            closed_phases = [row for row in prefix if row.get("event") == "coordinator_phase"]
            for closed in closed_phases:
                if not any(row.get("event") == "coordinator_worker_supervised"
                           and row.get("token") == closed.get("token") for row in prefix):
                    raise GateError("program terminal event precedes coordinator parent supervision")
            terminal_request = next((request for request in phase_failure_requests.values()
                                     if request.get("terminal_status") == event.get("status")), None)
            if phase_failure_requests and terminal_request is None:
                raise GateError("program terminal status differs from its active-phase request")
            if terminal_request is not None and not any(
                    row.get("event") == "coordinator_worker_supervised"
                    and row.get("token") == terminal_request.get("token")
                    for row in prefix):
                raise GateError("requested terminal event precedes coordinator parent supervision")
            requested_phase_terminal = next((row for row in reversed(closed_phases)
                                             if row.get("terminal_status") is not None), None)
            if (requested_phase_terminal is not None
                    and (requested_phase_terminal.get("terminal_status") != event.get("status")
                         or not any(row.get("event") == "coordinator_worker_supervised"
                                    and row.get("token") == requested_phase_terminal.get("token")
                                    for row in prefix))):
                raise GateError("program terminal event differs from its supervised phase closure")
            terminal_seen = True
        prefix.append(event)
    if pending is not None:
        raise GateError("continuation has an unresolved invocation")
    return continuation_next_action(plan, prefix)


def continuation_remaining_run_ids(plan: dict, events: list[dict]) -> list[str]:
    """Worst-case remaining calls along the currently eligible branch."""
    slots = plan["slots"]
    reserved = {event.get("run_id") for event in events if event.get("event") == "reserved"}
    retired = {event.get("run_id") for event in events if event.get("event") == "recovery_retired"}
    action = continuation_next_action(plan, events)
    if action["state"] in {"primary_preflight", "primary_qualification_required"}:
        phase_names = ("primary_preflight", "recovery_preflight", "campaign", "final_scoring")
    elif action["state"] == "primary_rejection_required":
        phase_names = ("recovery_preflight", "campaign", "final_scoring")
    elif action["state"] in {"recovery", "recovery_qualification_required"}:
        phase_names = ("recovery_preflight", "campaign", "final_scoring")
    elif action["state"] == "recovery_rejection_required":
        return []
    elif action["state"] == "retire_recovery":
        phase_names = ("campaign", "final_scoring")
    elif action["state"] in {"campaign", "final_scoring"}:
        phase_names = ("campaign", "final_scoring")
    else:
        return []
    return [run_id for phase in phase_names for run_id in slots[phase]
            if run_id not in reserved and run_id not in retired]


def _reviewed_predecessor_execution_gate_bytes() -> bytes:
    """Load archived source bytes from the pinned commit/path provenance record."""
    try:
        archive = PREDECESSOR_EXECUTION_GATE_ARCHIVE_PATH.read_bytes()
    except OSError as error:
        raise GateError("reviewed historical predecessor execution-gate bytes are unavailable") from error
    archive_sha256 = sha256_bytes(archive)
    if archive_sha256 != PREDECESSOR_EXECUTION_GATE_ARCHIVE_SHA256:
        raise GateError(
            "historical predecessor execution-gate archive checksum mismatch: "
            f"expected {PREDECESSOR_EXECUTION_GATE_ARCHIVE_SHA256}, observed {archive_sha256}"
        )
    try:
        historical_bytes = gzip.decompress(archive)
    except (OSError, EOFError) as error:
        raise GateError("historical predecessor execution-gate archive is corrupt") from error
    observed_sha256 = sha256_bytes(historical_bytes)
    if observed_sha256 != PREDECESSOR_EXECUTION_GATE_SHA256:
        raise GateError(
            "reviewed historical predecessor execution-gate provenance mismatch "
            f"for {PREDECESSOR_EXECUTION_GATE_COMMIT}:{PREDECESSOR_EXECUTION_GATE_GIT_PATH}: "
            f"expected {PREDECESSOR_EXECUTION_GATE_SHA256}, observed {observed_sha256}"
        )
    return historical_bytes


def _validate_bounded_program(
    protocol: object,
    *,
    allow_legacy_predecessor: bool = False,
    authenticated_predecessor_protocol_sha256: str | None = None,
) -> dict:
    """Validate the separate pinned-process protocol (not the solver schema)."""
    if not isinstance(protocol, dict) or protocol.get("schema") != 1 or protocol.get("kind") != "bounded_program":
        raise GateError("unsupported bounded-program protocol")
    historical_execution_gate = None
    if authenticated_predecessor_protocol_sha256 is not None:
        observed_protocol_sha256 = sha256_bytes(canonical_json(protocol))
        if (authenticated_predecessor_protocol_sha256 != SUCCESSOR_PREDECESSOR_PROTOCOL_SHA256
                or observed_protocol_sha256 != SUCCESSOR_PREDECESSOR_PROTOCOL_SHA256):
            raise GateError("historical execution-gate exception requires the authenticated predecessor package")
        historical_execution_gate = _reviewed_predecessor_execution_gate_bytes()
    source_commit = protocol.get("source_commit")
    if not isinstance(source_commit, str) or re.fullmatch(r"[0-9a-f]{40}", source_commit) is None:
        raise GateError("source_commit must be a full lowercase Git SHA1")
    _safe_program_id(protocol.get("protocol_id"), "protocol_id")
    budget = protocol.get("program_budget")
    if not isinstance(budget, dict):
        raise GateError("bounded program requires a persistent program_budget")
    program_id = _safe_program_id(budget.get("program_id"), "program_budget.program_id")
    expected_ledger = (PROCESS_LEDGER_ROOT / program_id).resolve()
    if not isinstance(budget.get("ledger_dir"), str) or Path(budget["ledger_dir"]).resolve() != expected_ledger:
        raise GateError("bounded-program ledger must use its canonical process-ledger path")
    amended = protocol.get("continuation_authorization") is not None
    invocation_cap_key = "max_new_invocations" if amended else "max_lifetime_invocations"
    cpu_cap_key = "max_new_cpu_seconds" if amended else "max_lifetime_cpu_seconds"
    wall_cap_key = "max_new_wall_seconds" if amended else "max_lifetime_wall_seconds"
    if amended:
        if program_id != "finite-domain-identifiability-v1":
            raise GateError("prospective continuation must retain the stable finite-identifiability program_id")
        if any(key in budget for key in ("max_lifetime_invocations", "max_lifetime_cpu_seconds", "max_lifetime_wall_seconds")):
            raise GateError("continuation budget must separate prospective caps from unknown historical totals")
        if not isinstance(budget.get(invocation_cap_key), int) or isinstance(budget.get(invocation_cap_key), bool) or budget[invocation_cap_key] < 0:
            raise GateError(f"program_budget.{invocation_cap_key} must be a nonnegative integer")
    else:
        if isinstance(budget.get(invocation_cap_key), bool) or not isinstance(budget.get(invocation_cap_key), int) or budget[invocation_cap_key] < 0:
            raise GateError(f"program_budget.{invocation_cap_key} must be a nonnegative integer")
    for key in (cpu_cap_key, wall_cap_key):
        value = budget.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise GateError(f"program_budget.{key} must be finite and positive")

    limits = protocol.get("limits")
    if not isinstance(limits, dict) or not PROGRAM_LIMIT_FIELDS.issubset(limits):
        raise GateError("bounded-program limits are incomplete")
    for key in ("max_invocations", "max_address_space_bytes", "max_stdin_bytes", "max_output_bytes", "max_file_bytes"):
        if isinstance(limits.get(key), bool) or not isinstance(limits.get(key), int) or limits[key] < 0:
            raise GateError(f"limits.{key} must be a nonnegative integer")
    if limits["max_address_space_bytes"] < 1024 * 1024 or limits["max_output_bytes"] < 1 or limits["max_file_bytes"] < 1:
        raise GateError("address-space, output and file limits must be positive and practical")
    for key in ("max_total_cpu_seconds", "max_total_wall_seconds", "max_cpu_seconds", "max_wall_seconds"):
        value = limits.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise GateError(f"limits.{key} must be finite and positive")
    max_run_memory = limits.get("max_run_address_space_bytes", limits["max_address_space_bytes"])
    if (isinstance(max_run_memory, bool) or not isinstance(max_run_memory, int)
            or max_run_memory < limits["max_address_space_bytes"]
            or max_run_memory > MAX_BOUNDED_RUN_ADDRESS_SPACE_BYTES):
        raise GateError("limits.max_run_address_space_bytes exceeds the bounded per-run policy ceiling")
    if limits["max_invocations"] > budget[invocation_cap_key]:
        raise GateError("protocol invocation cap exceeds authorized program cap")
    if limits["max_total_cpu_seconds"] > budget[cpu_cap_key] or limits["max_total_wall_seconds"] > budget[wall_cap_key]:
        raise GateError("protocol time cap exceeds authorized program cap")
    if limits["max_cpu_seconds"] > limits["max_total_cpu_seconds"] or limits["max_wall_seconds"] > limits["max_total_wall_seconds"]:
        raise GateError("aggregate budget must admit one complete invocation")

    descriptor_raw = protocol.get("pipeline_descriptor")
    command = protocol.get("command")
    command_by_stage = {}
    if descriptor_raw is not None:
        if command is not None:
            raise GateError("descriptor-mode protocol must not also define a global command")
        try:
            pipeline_descriptor = validate_pipeline_descriptor(descriptor_raw, protocol.get("artifacts", []))
        except PipelineDescriptorError as error:
            raise GateError(str(error)) from error
        artifact_map = {a["id"]: a for a in protocol.get("artifacts", [])}
        for stage_name, stage in pipeline_descriptor["stages"].items():
            executable_record = artifact_map[stage["executable_artifact"]]
            command_by_stage[stage_name] = {
                "executable": str(Path(executable_record["path"]).resolve()),
                "sha256": executable_record["sha256"], "version": stage["version"],
                "args": [], "environment": stage["environment"],
                "runtime_files": [{"path": str(Path(artifact_map[dep]["path"]).resolve()),
                                   "sha256": artifact_map[dep]["sha256"]}
                                  for dep in stage["dependencies"]],
            }
    else:
        required_command = {"executable", "sha256", "version", "args", "environment", "runtime_files"}
        if not isinstance(command, dict) or not required_command.issubset(command):
            raise GateError("bounded-program command identity is incomplete")
        executable = Path(command["executable"]).resolve()
        _require_sha256(command["sha256"], "command.sha256")
        if not executable.is_file() or not os.access(executable, os.X_OK) or sha256_file(executable) != command["sha256"]:
            raise GateError("bounded-program executable is missing or hash-mismatched")
        if not isinstance(command["version"], str) or not command["version"].strip():
            raise GateError("command.version must be recorded")
        if not isinstance(command["args"], list) or not all(isinstance(arg, str) for arg in command["args"]):
            raise GateError("command.args must be a string array")
        env = command["environment"]
        if not isinstance(env, dict) or not env or not all(isinstance(k, str) and isinstance(v, str) for k, v in env.items()):
            raise GateError("command.environment must be an explicit string mapping")
        if not {"PATH", "LANG", "LC_ALL"}.issubset(env):
            raise GateError("command.environment must pin PATH, LANG and LC_ALL")
        runtime_files = command["runtime_files"]
        if not isinstance(runtime_files, list):
            raise GateError("command.runtime_files must be an array")
        seen_runtime = set()
        for item in runtime_files:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                raise GateError("runtime file identity requires path and SHA256")
            path = Path(item["path"]).resolve()
            _require_sha256(item.get("sha256"), "runtime_file.sha256")
            if path in seen_runtime or not path.is_file() or sha256_file(path) != item["sha256"]:
                raise GateError("runtime file is duplicate, missing or hash-mismatched")
            seen_runtime.add(path)

    artifacts = protocol.get("artifacts")
    if not isinstance(artifacts, list):
        raise GateError("bounded-program artifacts must be an array")
    artifacts_by_id = {}
    artifact_paths = set()
    for item in artifacts:
        if not isinstance(item, dict) or not {"id", "path", "sha256", "role"}.issubset(item):
            raise GateError("artifact requires id, path, SHA256 and role")
        artifact_id = _safe_program_id(item["id"], "artifact id")
        path = Path(item["path"]).resolve()
        _require_sha256(item["sha256"], f"artifact {artifact_id} SHA256")
        must_read = item.get("role") not in {"assessment", "preflight-input"}
        if artifact_id in artifacts_by_id or path in artifact_paths:
            raise GateError(f"artifact identity is duplicate: {artifact_id}")
        if must_read and (not path.is_file() or sha256_file(path) != item["sha256"]):
            historical_gate_matches = (
                historical_execution_gate is not None
                and artifact_id == "execution-gate"
                and item.get("role") == "execution-gate"
                and item.get("sha256") == PREDECESSOR_EXECUTION_GATE_SHA256
                and sha256_bytes(historical_execution_gate) == item["sha256"]
            )
            if not historical_gate_matches:
                raise GateError(f"artifact identity is missing or hash-mismatched: {artifact_id}")
        artifacts_by_id[artifact_id] = {**item, "path": str(path)}
        artifact_paths.add(path)
    runs = protocol.get("runs")
    if not isinstance(runs, list) or len(runs) != limits["max_invocations"]:
        raise GateError("bounded-program run allowlist must exactly match max_invocations")
    run_ids = set()
    run_by_id = {}
    planned_cpu = 0.0
    planned_wall = 0.0
    for item in runs:
        common_keys = {"run_id", "stdin_artifact", "phase_id"}
        if descriptor_raw is not None:
            common_keys |= {"stage_id", "slot_bindings"}
        if not isinstance(item, dict) or not common_keys.issubset(item):
            raise GateError("each bounded-program run is missing its required stage/input bindings")
        run_id = _safe_program_id(item["run_id"], "run_id")
        if run_id in run_ids:
            raise GateError("bounded-program run IDs must be unique")
        run_ids.add(run_id)
        run_by_id[run_id] = item
        if item["stdin_artifact"] is not None and item["stdin_artifact"] not in artifacts_by_id:
            raise GateError(f"run {run_id} refers to an unknown stdin artifact")
        if descriptor_raw is not None:
            stage_id = item["stage_id"]
            if stage_id not in pipeline_descriptor["stages"] or item["stdin_artifact"] is not None or item.get("args"):
                raise GateError(f"descriptor run {run_id} must select a pinned stage and cannot override argv/stdin")
            stage = pipeline_descriptor["stages"][stage_id]
            templates = {m.group(1) for arg in stage["argv"] if (m := re.fullmatch(r"\{([a-z][a-z0-9_]*)\}", arg))}
            outputs = set(stage["output_roles"])
            bindings = item["slot_bindings"]
            if not isinstance(bindings, dict) or set(bindings) != templates - outputs:
                raise GateError(f"descriptor run {run_id} slot bindings must exactly match stage inputs")
            for slot, binding in bindings.items():
                if isinstance(binding, list):
                    if slot == "execution_receipts":
                        validate_run_receipt_list_binding(binding, run_id, item["phase_id"], run_by_id)
                        continue
                    references = validate_run_output_list_binding(binding, slot, run_id, run_by_id)
                    for reference in references:
                        source = run_by_id[reference["run_id"]]
                        source_stage = pipeline_descriptor["stages"][source["stage_id"]]
                        if reference["slot"] not in source_stage["output_roles"]:
                            raise GateError("candidate_outputs list references an undeclared producer output slot")
                    continue
                if not isinstance(binding, dict) or binding.get("kind") not in {"artifact", "controller_file", "run_output"}:
                    raise GateError(f"descriptor run {run_id} has an invalid typed binding for {slot}")
                if binding["kind"] == "artifact":
                    artifact = artifacts_by_id.get(binding.get("artifact_id"))
                    if artifact is None or artifact.get("role") in {"pipeline-executable", "pipeline-dependency"}:
                        raise GateError(f"descriptor run {run_id} binds an unknown/data-ineligible artifact")
                    if artifact.get("role") == "assessment" and (item["phase_id"] != "scoring" or slot != "assessment_bundle"):
                        raise GateError("assessment artifacts are admitted only to assessment_bundle in scoring")
                elif binding["kind"] == "controller_file":
                    rel = Path(binding.get("path", ""))
                    _validate_controller_file_phase(item["phase_id"], slot)
                    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
                        raise GateError("controller files must use safe relative typed input paths")
                else:
                    source_id, source_slot = binding.get("run_id"), binding.get("slot")
                    source = run_by_id.get(source_id)
                    if source is None or source_id == run_id:
                        raise GateError("run_output binding must refer to an earlier admitted run")
                    source_stage = pipeline_descriptor["stages"][source["stage_id"]]
                    if source_slot not in source_stage["output_roles"]:
                        raise GateError("run_output binding references an undeclared output slot")
            if set(stage["input_roles"]) != set(bindings):
                raise GateError(f"descriptor run {run_id} must bind every declared stage input exactly once")
        elif item.get("stage_id") is not None or item.get("slot_bindings") is not None:
            raise GateError("stage bindings require a pipeline_descriptor")
        extra_args = item.get("args", [])
        if not isinstance(extra_args, list) or not all(isinstance(arg, str) for arg in extra_args):
            raise GateError(f"run {run_id} args must be a string array")
        run_cpu = item.get("max_cpu_seconds", limits["max_cpu_seconds"])
        run_wall = item.get("max_wall_seconds", limits["max_wall_seconds"])
        _effective_run_address_space_limit(item, limits)
        supervisor_cpu = item.get("max_supervisor_cpu_seconds", BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS)
        for name, number, cap in (("max_cpu_seconds", run_cpu, limits["max_cpu_seconds"]),
                                  ("max_wall_seconds", run_wall, limits["max_wall_seconds"])):
            if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or number <= 0 or number > cap:
                raise GateError(f"run {run_id} {name} must be positive and no greater than the protocol per-run cap")
        if (isinstance(supervisor_cpu, bool) or not isinstance(supervisor_cpu, (int, float))
                or not math.isfinite(supervisor_cpu)
                or not float(supervisor_cpu).is_integer()
                or supervisor_cpu < BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS
                or supervisor_cpu > 8.0):
            raise GateError(f"run {run_id} max_supervisor_cpu_seconds must be an integer between the default 3 and the 8 second policy ceiling")
        planned_cpu += float(run_cpu) + float(supervisor_cpu)
        planned_wall += float(run_wall) + BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS
    phase_plan = protocol.get("phase_plan")
    flattened = []
    if amended:
        flattened = validate_continuation_phase_plan(
            phase_plan, runs, protocol["continuation_authorization"]["slots"])
    else:
        required_phases = ["preflight", "campaign", "verification", "scoring", "aggregation", "recovery"]
        if not isinstance(phase_plan, list) or [phase.get("phase_id") for phase in phase_plan if isinstance(phase, dict)] != required_phases:
            raise GateError("phase_plan must name preflight, campaign, verification, scoring, aggregation and recovery in order")
        for phase in phase_plan:
            ids = phase.get("run_ids")
            if not isinstance(ids, list) or not all(isinstance(value, str) for value in ids):
                raise GateError(f"phase {phase['phase_id']} run_ids must be an ordered string array")
            if len(ids) != len(set(ids)):
                raise GateError(f"phase {phase['phase_id']} repeats a run ID")
            for run_id in ids:
                if run_id not in run_by_id or run_by_id[run_id]["phase_id"] != phase["phase_id"]:
                    raise GateError(f"phase plan/run phase mismatch for {run_id}")
                flattened.append(run_id)
    if not amended and flattened != [run["run_id"] for run in runs]:
        raise GateError("phase plan must cover the exact allowlist once in frozen slot order")
    continuation_plan = None
    if amended:
        if descriptor_raw is None:
            raise GateError("continuation authorization requires descriptor-mode pipeline stages")
        continuation_plan = validate_bounded_program_continuation(
            protocol["continuation_authorization"], runs, artifacts_by_id, limits, budget,
            pipeline_descriptor, allow_legacy_predecessor=allow_legacy_predecessor)
        if limits["max_invocations"] != len(runs):
            raise GateError("continuation invocation ceiling must cover the complete immutable run allowlist")
        campaign_outputs = continuation_plan["slots"]["campaign"]
        for run in runs:
            if run.get("stage_id") != "verifier" or run.get("phase_id") != "scoring":
                continue
            binding = run.get("slot_bindings", {}).get("candidate_outputs")
            if not isinstance(binding, list) or [row.get("run_id") for row in binding if isinstance(row, dict)] != campaign_outputs:
                raise GateError("final verifier candidate_outputs must bind every campaign output in frozen order")
    qualification = protocol.get("preflight_qualification") if descriptor_raw is not None else None
    recovery_qualification = protocol.get("recovery_qualification") if amended and descriptor_raw is not None else None
    charged = protocol.get("charged_preflight_continuation")
    if charged is not None:
        if (amended or descriptor_raw is None or qualification is not None
                or program_id != missed_law.PROGRAM or not isinstance(charged, dict)
                or charged.get("ledger_head") != missed_law.HEAD
                or charged.get("predecessor_sha256") != missed_law.PREDECESSOR
                or flattened != missed_law.SLOTS or phase_plan[0]["run_ids"]):
            raise GateError("invalid charged-preflight continuation contract")
    elif descriptor_raw is not None:
        if not isinstance(qualification, dict) or set(qualification) != {"stage_run_ids", "expected_score_run_ids", "expected_control_count", "expected_score_bindings", "spec_artifact_id"}:
            raise GateError("descriptor protocol requires a frozen preflight_qualification contract")
        stage_ids = qualification["stage_run_ids"]
        if not isinstance(stage_ids, dict) or set(stage_ids) != {"runner", "verifier", "scorer", "aggregator"}:
            raise GateError("preflight qualification must bind all four stage run IDs")
        for stage_name, run_id in stage_ids.items():
            stage_run = run_by_id.get(run_id)
            if stage_run is None or stage_run.get("phase_id") != "preflight" or stage_run.get("stage_id") != stage_name:
                raise GateError(f"preflight qualification run mismatch for {stage_name}")
        if amended:
            primary_slots = protocol["continuation_authorization"].get("slots", {}).get("primary_preflight")
            if primary_slots != [stage_ids[name] for name in ("runner", "verifier", "scorer", "aggregator")]:
                raise GateError("primary preflight qualification must bind the exact ordered primary slot quartet")
            if not isinstance(recovery_qualification, dict) or set(recovery_qualification) != set(qualification):
                raise GateError("continuation recovery qualification contract is incomplete")
            recovery_stage_ids = recovery_qualification.get("stage_run_ids")
            if not isinstance(recovery_stage_ids, dict) or set(recovery_stage_ids) != {"runner", "verifier", "scorer", "aggregator"}:
                raise GateError("recovery qualification must bind all four stage run IDs")
            for stage_name, run_id in recovery_stage_ids.items():
                stage_run = run_by_id.get(run_id)
                if stage_run is None or stage_run.get("phase_id") != "recovery" or stage_run.get("stage_id") != stage_name:
                    raise GateError(f"recovery qualification run mismatch for {stage_name}")
            recovery_slots = protocol["continuation_authorization"].get("slots", {}).get("recovery_preflight")
            if recovery_slots != [recovery_stage_ids[name] for name in ("runner", "verifier", "scorer", "aggregator")]:
                raise GateError("recovery qualification must bind the exact ordered recovery slot quartet")
        score_ids = qualification["expected_score_run_ids"]
        if not isinstance(score_ids, list) or not score_ids or len(score_ids) != len(set(score_ids)) or not all(isinstance(v, str) for v in score_ids):
            raise GateError("preflight qualification needs unique expected scorer run IDs")
        if type(qualification["expected_control_count"]) is not int or qualification["expected_control_count"] < 2:
            raise GateError("preflight qualification requires at least two controls")
        bindings = qualification["expected_score_bindings"]
        required_binding_keys = {"run_id", "control_id", "method", "seed"}
        if (not isinstance(bindings, list) or len(bindings) != len(score_ids)
                or any(not isinstance(binding, dict) or set(binding) != required_binding_keys for binding in bindings)
                or [binding["run_id"] for binding in bindings] != score_ids
                or len({binding["control_id"] for binding in bindings}) != qualification["expected_control_count"]):
            raise GateError("preflight qualification must freeze ordered run/control/method/seed mappings")
        spec_artifact = artifacts_by_id.get(qualification["spec_artifact_id"])
        if spec_artifact is None or spec_artifact.get("role") != "preflight-spec":
            raise GateError("preflight qualification must pin its synthetic specification artifact")
    if planned_cpu > limits["max_total_cpu_seconds"] or planned_wall > limits["max_total_wall_seconds"]:
        raise GateError("complete phase plan per-run CPU/wall ceilings exceed protocol aggregate limits")
    if planned_cpu > budget[cpu_cap_key] or planned_wall > budget[wall_cap_key]:
        raise GateError("complete phase plan exceeds persistent program-wide CPU/wall ceilings")
    if len(runs) > budget[invocation_cap_key]:
        raise GateError("complete phase plan exceeds persistent program-wide invocation ceiling")
    if amended and (
        not math.isclose(planned_cpu + CONTINUATION_COORDINATOR_ALLOWANCE["cpu_seconds"],
                         CONTINUATION_ALLOWANCE["cpu_seconds"], rel_tol=0, abs_tol=1e-9)
        or not math.isclose(planned_wall + CONTINUATION_COORDINATOR_ALLOWANCE["exclusive_wall_seconds"],
                            CONTINUATION_ALLOWANCE["wall_seconds"], rel_tol=0, abs_tol=1e-9)
    ):
        raise GateError("declared per-stage envelopes plus coordinator overhead do not reconcile with authorization")
    normalized_command = ({**command, "executable": str(executable)} if command is not None else None)
    return {"protocol": protocol, "program_id": program_id, "ledger_dir": expected_ledger,
            "command": normalized_command, "artifacts": artifacts_by_id,
            "commands_by_stage": command_by_stage, "pipeline_descriptor": pipeline_descriptor if descriptor_raw is not None else None,
            "preflight_qualification": qualification,
            "recovery_qualification": recovery_qualification,
            "runs": runs, "run_by_id": run_by_id, "phase_plan": phase_plan,
            "continuation_plan": continuation_plan,
            "planned_cpu_seconds": planned_cpu, "planned_wall_seconds": planned_wall,
            "limits": limits, "budget": budget}


def _process_ledger_identity(config: dict) -> dict:
    budget = config["budget"]
    protocol_sha256 = config.get("frozen_protocol_sha256")
    if protocol_sha256 is None:
        protocol_sha256 = sha256_bytes(canonical_json(config["protocol"]))
    identity = {"schema": 1, "kind": "bounded_program_ledger", "program_id": config["program_id"],
                "frozen_protocol_sha256": protocol_sha256}
    if config.get("continuation_plan") is not None:
        identity.update({
            "accounting_scope": "prospective_continuation_only",
            "max_new_invocations": budget["max_new_invocations"],
            "max_new_cpu_seconds": budget["max_new_cpu_seconds"],
            "max_new_wall_seconds": budget["max_new_wall_seconds"],
            "amendment_id": config["continuation_plan"]["amendment_id"],
            "max_coordinator_cpu_seconds": config["continuation_plan"]["coordinator_allowance"]["cpu_seconds"],
            "max_coordinator_exclusive_wall_seconds": config["continuation_plan"]["coordinator_allowance"]["exclusive_wall_seconds"],
            "overall_deadline_seconds": config["continuation_plan"]["overall_deadline_seconds"],
        })
    else:
        identity.update({
            "accounting_scope": "program_lifetime",
            "max_lifetime_invocations": budget["max_lifetime_invocations"],
            "max_lifetime_cpu_seconds": budget["max_lifetime_cpu_seconds"],
            "max_lifetime_wall_seconds": budget["max_lifetime_wall_seconds"],
        })
    return identity


def _process_budget_caps(state: dict) -> tuple[int, float, float]:
    if state.get("accounting_scope") == "prospective_continuation_only":
        return (int(state["max_new_invocations"]), float(state["max_new_cpu_seconds"]),
                float(state["max_new_wall_seconds"]))
    return (int(state["max_lifetime_invocations"]), float(state["max_lifetime_cpu_seconds"]),
            float(state["max_lifetime_wall_seconds"]))


def _self_cpu_seconds() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return float(usage.ru_utime + usage.ru_stime)


def _self_peak_rss_bytes() -> int:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    # Linux reports ru_maxrss in KiB. Continuation is Linux-only because its
    # process-ledger deadline is bound to /proc boot identity.
    return int(usage.ru_maxrss * 1024)


def _proc_self_vm_hwm_bytes() -> int:
    """Read this live process's Linux VmHWM in bytes, independently of wait4."""
    try:
        for line in Path("/proc/self/status").read_text(encoding="ascii").splitlines():
            if line.startswith("VmHWM:"):
                fields = line.split()
                if len(fields) != 3 or fields[2] != "kB":
                    break
                value = int(fields[1]) * 1024
                if value > 0:
                    return value
                break
    except (OSError, ValueError):
        pass
    raise GateError("coordinator /proc VmHWM measurement unavailable")


def _proc_self_vm_rss_bytes() -> int:
    """Read this live process's current Linux VmRSS in bytes."""
    try:
        for line in Path("/proc/self/status").read_text(encoding="ascii").splitlines():
            if line.startswith("VmRSS:"):
                fields = line.split()
                if len(fields) != 3 or fields[2] != "kB":
                    break
                value = int(fields[1]) * 1024
                if value > 0:
                    return value
                break
    except (OSError, ValueError):
        pass
    raise GateError("coordinator /proc VmRSS measurement unavailable")


def _coordinator_memory_measurements() -> tuple[int | None, int, int]:
    """Return inherited-prone RUSAGE diagnostic, authoritative VmHWM, and current VmRSS."""
    try:
        usage_peak = _self_peak_rss_bytes()
    except GateError:
        usage_peak = None
    proc_peak = _proc_self_vm_hwm_bytes()
    proc_current = _proc_self_vm_rss_bytes()
    return usage_peak, proc_peak, proc_current


def _require_coordinator_vm_hwm_within_limit(vm_hwm_bytes: int) -> None:
    """Apply the resident-peak policy to post-exec VmHWM, never inherited ru_maxrss."""
    if type(vm_hwm_bytes) is not int or vm_hwm_bytes <= 0:
        raise GateError("coordinator /proc VmHWM measurement unavailable")
    if vm_hwm_bytes > CONTINUATION_MEMORY_BYTES:
        raise GateError("coordinator has exceeded its 512 MiB observed VmHWM cap")


def _process_starttime_ticks(pid: int) -> int:
    try:
        text = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
        fields_after_comm = text[text.rfind(")") + 2:].split()
        return int(fields_after_comm[19])
    except (OSError, ValueError, IndexError) as error:
        raise GateError("coordinator PID starttime measurement unavailable") from error


def _enforce_coordinator_address_space(limit_bytes: int) -> None:
    if not hasattr(resource, "RLIMIT_AS"):
        raise GateError("coordinator address-space enforcement is unavailable")
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    if hard != resource.RLIM_INFINITY and hard < limit_bytes:
        limit_bytes = int(hard)
    if limit_bytes <= 0:
        raise GateError("coordinator address-space limit is invalid")
    try:
        resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))
    except (OSError, ValueError) as error:
        raise GateError("could not enforce coordinator address-space limit") from error
    applied_soft, applied_hard = resource.getrlimit(resource.RLIMIT_AS)
    if applied_soft != limit_bytes or applied_hard != limit_bytes:
        raise GateError("coordinator address-space limit could not be verified")


def _kernel_boot_id() -> str:
    try:
        value = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    except OSError as error:
        raise GateError("cannot establish Linux boot identity for the continuation deadline") from error
    if not value:
        raise GateError("Linux boot identity is empty")
    return value


def _process_ledger_event(path: Path, payload: dict, previous_hash: str) -> str:
    event = {**payload, "previous_hash": previous_hash}
    event_hash = sha256_bytes(compact_json(event))
    event["event_sha256"] = event_hash
    fd = os.open(path, os.O_WRONLY | os.O_APPEND)
    with os.fdopen(fd, "ab") as stream:
        stream.write(compact_json(event) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    return event_hash


def _replace_process_budget(directory: Path, state: dict) -> None:
    temporary = directory / f"process-budget.{uuid.uuid4().hex}.tmp"
    write_exclusive(temporary, canonical_json(state), 0o600)
    os.replace(temporary, directory / "process-budget.json")
    _fsync_directory(directory)


def _append_program_terminal(directory: Path, state: dict, status: str) -> None:
    if state.get("terminal_status") is not None:
        return
    if state.get("active_coordinator_phase") is not None:
        raise GateError("program terminalization requires coordinator phase closure")
    events = _read_process_ledger_events(directory)
    if _pending_coordinator_supervision(events):
        raise GateError("program terminalization requires parent supervision of every closed phase")
    state["ledger_head"] = _process_ledger_event(
        directory / "process-events.jsonl",
        {"event": "program_terminal", "status": status, "at_unix_ns": time.time_ns()},
        state["ledger_head"])
    state["event_count"] += 1
    state["terminal_status"] = status
    _replace_process_budget(directory, state)


def _request_program_terminal(directory: Path, state: dict, protocol_sha: str,
                              status: str, reason: str) -> None:
    """Defer terminalization until an active phase is closed and parent-supervised."""
    if state.get("terminal_status") is not None:
        return
    active = state.get("active_coordinator_phase")
    if not isinstance(active, dict):
        _append_program_terminal(directory, state, status)
        return
    plan = read_frozen_program(directory)[1].get("continuation_plan")
    if not isinstance(plan, dict):
        raise GateError("active coordinator phase lacks a continuation plan")
    if any(event.get("event") == "coordinator_phase_failure_requested"
           and event.get("token") == active.get("token")
           for event in _read_process_ledger_events(directory)):
        raise GateError("active coordinator phase already has a terminal request")
    _append_continuation_event(directory, state, {
        "event": "coordinator_phase_failure_requested",
        "protocol_sha256": protocol_sha,
        "amendment_id": plan["amendment_id"],
        "phase_id": active["phase_id"],
        "token": active["token"],
        "terminal_status": status,
        "reason": reason,
    })
    _replace_process_budget(directory, state)


def _append_continuation_event(directory: Path, state: dict, payload: dict) -> dict:
    event_hash = _process_ledger_event(directory / "process-events.jsonl", payload, state["ledger_head"])
    state["ledger_head"] = event_hash
    state["event_count"] += 1
    return {**payload, "previous_hash": "", "event_sha256": event_hash}


def _pending_coordinator_supervision(events: list[dict]) -> list[str]:
    closed = {event.get("token") for event in events if event.get("event") == "coordinator_phase"}
    supervised = {event.get("token") for event in events if event.get("event") == "coordinator_worker_supervised"}
    return sorted(token for token in closed - supervised if isinstance(token, str))


def record_supervised_coordinator_worker(directory: Path, phase_id: str,
                                        measurement: dict | None,
                                        script_path: Path) -> dict:
    """Bind parent wait4/proc measurements to the worker's immutable phase receipt."""
    _, config, protocol_sha = read_frozen_program(directory)
    plan = config.get("continuation_plan")
    if not isinstance(plan, dict):
        raise GateError("coordinator worker measurement requires an amended protocol")
    ledger = config["ledger_dir"]
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads((ledger / "process-budget.json").read_text())
        events = _verify_process_ledger(ledger, state, protocol_sha, plan)
        scoped = [event for event in events if event.get("protocol_sha256") == protocol_sha]
        phase_events = [event for event in scoped if event.get("event") == "coordinator_phase"
                        and event.get("phase_id") == phase_id]
        if not phase_events:
            if state.get("terminal_status") is not None:
                return {"status": "terminal_failure", "terminal_status": state["terminal_status"]}
            active = state.get("active_coordinator_phase")
            if isinstance(active, dict):
                requester_pid = (measurement.get("pid") if isinstance(measurement, dict)
                                 else os.getpid())
                requester_start = (measurement.get("starttime_ticks") if isinstance(measurement, dict)
                                   else _process_starttime_ticks(os.getpid()))
                owns_process = (isinstance(measurement, dict)
                                and requester_pid == active.get("pid")
                                and requester_start == active.get("pid_starttime_ticks")
                                and phase_id == active.get("phase_id"))
                if owns_process:
                    entrypoint = (plan.get("preflight_coordinator_entrypoint")
                                  if phase_id.endswith("preflight") else plan.get("coordinator_entrypoint"))
                    actual_path = script_path.resolve()
                    actual_sha = sha256_file(actual_path)
                    if (not isinstance(entrypoint, dict)
                            or Path(entrypoint.get("path", "")).resolve() != actual_path
                            or entrypoint.get("sha256") != actual_sha):
                        _append_program_terminal(ledger, state, "coordinator_worker_identity_mismatch")
                        _replace_process_budget(ledger, state)
                        raise GateError("failed coordinator worker does not match the frozen entrypoint")
                    failure = "coordinator worker exited without an immutable phase receipt"
                    receipt = {
                        "schema": 1, "protocol_sha256": protocol_sha,
                        "amendment_id": plan["amendment_id"], "phase_id": active["phase_id"],
                        "token": active["token"], "pid": active["pid"],
                        "pid_starttime_ticks": active.get("pid_starttime_ticks"), "status": "failed",
                        "measurement_method": "FRESH_WORKER_RUSAGE_SELF_AND_PROC_VM_HWM_RESIDUAL_WALL",
                        "coordinator_cpu_seconds": None, "coordinator_exclusive_wall_seconds": None,
                        "coordinator_peak_rss_bytes": None, "coordinator_proc_vm_hwm_bytes": None,
                        "coordinator_rusage_self_ru_maxrss_diagnostic_bytes": None,
                        "coordinator_proc_vm_rss_bytes": None,
                        "coordinator_memory_scope": "single_fresh_worker_process",
                        "memory_measurement_status": "unavailable",
                        "failure_category": "coordinator_phase_failure", "reason": failure,
                    }
                    receipt_dir = ledger / "coordinator-phases"
                    receipt_dir.mkdir(exist_ok=True)
                    receipt_path = receipt_dir / f"{active['phase_id']}-{active['token']}.json"
                    write_exclusive(receipt_path, canonical_json(receipt))
                    _append_continuation_event(ledger, state, {
                        "event": "coordinator_phase", "protocol_sha256": protocol_sha,
                        "amendment_id": plan["amendment_id"], "phase_id": active["phase_id"],
                        "token": active["token"], "status": "failed", "pid": active["pid"],
                        "pid_starttime_ticks": active.get("pid_starttime_ticks"),
                        "receipt_path": str(receipt_path.resolve()),
                        "receipt_sha256": sha256_file(receipt_path),
                        "coordinator_cpu_seconds": None, "coordinator_exclusive_wall_seconds": None,
                        "coordinator_peak_rss_bytes": None, "coordinator_proc_vm_hwm_bytes": None,
                        "coordinator_rusage_self_ru_maxrss_diagnostic_bytes": None,
                        "coordinator_proc_vm_rss_bytes": None,
                        "coordinator_memory_scope": "single_fresh_worker_process",
                        "failure_category": "coordinator_phase_failure", "reason": failure,
                    })
                    entry_event = {
                        "event": "coordinator_worker_supervised", "protocol_sha256": protocol_sha,
                        "amendment_id": plan["amendment_id"], "phase_id": active["phase_id"],
                        "token": active["token"], "script_path": str(actual_path),
                        "script_sha256": actual_sha, "pid": requester_pid,
                        "pid_starttime_ticks": requester_start, "status": "failed",
                        "failure_category": "coordinator_phase_failure", "reason": failure,
                    }
                    _append_continuation_event(ledger, state, entry_event)
                    state["active_coordinator_phase"] = None
                    _append_program_terminal(ledger, state, "coordinator_worker_failed_without_phase_receipt")
                    _replace_process_budget(ledger, state)
                    return {"status": "terminal_failure", "failure_category": "coordinator_phase_failure"}
                else:
                    _append_continuation_event(ledger, state, {
                        "event": "coordinator_admission_attempt_refused",
                        "protocol_sha256": protocol_sha,
                        "amendment_id": plan["amendment_id"],
                        "active_phase_token": active["token"],
                        "requested_phase_id": phase_id,
                        "requester_pid": requester_pid,
                        "requester_pid_starttime_ticks": requester_start,
                        "reason": "supervised request has no exact ownership of the active coordinator phase",
                    })
                    _replace_process_budget(ledger, state)
                    return {"status": "admission_attempt_refused", "active_phase_token": active["token"]}
            try:
                action = continuation_next_action(plan, scoped)
                expected_phase = _phase_id_for_state(plan, action["state"])
            except GateError:
                expected_phase = phase_id
            _append_continuation_event(ledger, state, {
                "event": "admission_refused", "protocol_sha256": protocol_sha,
                "amendment_id": plan["amendment_id"], "phase_id": expected_phase,
                "requested_phase_id": phase_id, "failure_category": "admission_refused",
                "reason": "coordinator worker exited without an immutable phase receipt",
            })
            _append_program_terminal(ledger, state, "coordinator_admission_refused")
            state["active_coordinator_phase"] = None
            _replace_process_budget(ledger, state)
            return {"status": "terminal_failure", "failure_category": "coordinator_phase_failure"}
        phase_event = phase_events[-1]
        if any(event.get("event") == "coordinator_worker_supervised"
               and event.get("token") == phase_event.get("token") for event in scoped):
            raise GateError("coordinator worker measurement is already recorded")
        receipt_path = Path(phase_event["receipt_path"])
        receipt = json.loads(receipt_path.read_text())
        entrypoint = (plan.get("preflight_coordinator_entrypoint") if phase_id.endswith("preflight")
                      else plan.get("coordinator_entrypoint"))
        actual_path = script_path.resolve()
        actual_sha = sha256_file(actual_path)
        if (not isinstance(entrypoint, dict) or Path(entrypoint.get("path", "")).resolve() != actual_path
                or entrypoint.get("sha256") != actual_sha):
            _append_program_terminal(ledger, state, "coordinator_worker_identity_mismatch")
            _replace_process_budget(ledger, state)
            raise GateError("supervised coordinator source path/hash differs from frozen entrypoint")
        reason = None
        if not isinstance(measurement, dict):
            reason = "supervisor measurement unavailable"
        else:
            pid = measurement.get("pid")
            start_ticks = measurement.get("starttime_ticks")
            worker_rss = receipt.get("coordinator_peak_rss_bytes")
            worker_hwm = receipt.get("coordinator_proc_vm_hwm_bytes")
            sampled_hwm = measurement.get("worker_proc_vm_hwm_sampled_bytes")
            waited_rss = measurement.get("wait4_ru_maxrss_including_waited_children_bytes")
            if (pid != receipt.get("pid") or pid != measurement.get("pid")
                    or start_ticks != receipt.get("coordinator_pid_starttime_ticks")
                    or start_ticks != measurement.get("starttime_ticks")):
                reason = "coordinator worker PID/starttime identity mismatch"
            elif (type(worker_rss) is not int or type(worker_hwm) is not int
                  or worker_rss <= 0 or worker_hwm <= 0 or worker_rss != worker_hwm):
                reason = "worker self RSS/VmHWM receipt is unavailable or inconsistent"
            elif sampled_hwm is not None and sampled_hwm > worker_hwm + max(1024 * 1024, int(os.sysconf("SC_PAGE_SIZE"))):
                reason = "supervisor observed worker VmHWM above worker receipt"
            elif type(waited_rss) is not int or waited_rss <= 0:
                reason = "wait4 waited-process RSS observation is unavailable"
            elif worker_rss > CONTINUATION_MEMORY_BYTES:
                reason = "coordinator worker RSS cap exceeded"
            elif (measurement.get("address_space_limit_bytes") != CONTINUATION_MEMORY_BYTES
                  or type(measurement.get("supervisor_ru_maxrss_diagnostic_bytes")) is not int
                  or type(measurement.get("supervisor_vm_hwm_bytes")) is not int
                  or type(measurement.get("supervisor_vm_rss_bytes")) is not int
                  or measurement["supervisor_ru_maxrss_diagnostic_bytes"] <= 0
                  or measurement["supervisor_vm_hwm_bytes"] <= 0
                  or measurement["supervisor_vm_rss_bytes"] <= 0
                  or measurement["supervisor_vm_hwm_bytes"] > CONTINUATION_MEMORY_BYTES
                  or measurement["supervisor_vm_rss_bytes"] > CONTINUATION_MEMORY_BYTES):
                reason = "coordinator supervisor memory limit/measurement unavailable or exceeded"
            elif (isinstance(measurement.get("supervisor_cpu_seconds"), bool)
                  or not isinstance(measurement.get("supervisor_cpu_seconds"), (int, float))
                  or not math.isfinite(measurement["supervisor_cpu_seconds"])
                  or measurement["supervisor_cpu_seconds"] < 0
                  or isinstance(measurement.get("supervisor_exclusive_wall_seconds"), bool)
                  or not isinstance(measurement.get("supervisor_exclusive_wall_seconds"), (int, float))
                  or not math.isfinite(measurement["supervisor_exclusive_wall_seconds"])
                  or measurement["supervisor_exclusive_wall_seconds"] < 0):
                reason = "coordinator supervisor CPU/wall measurement unavailable"
            elif measurement.get("timed_out") or measurement.get("output_limit_exceeded"):
                reason = "coordinator supervisor wall/output limit reached"
            elif measurement.get("returncode") != 0 and phase_event.get("status") == "completed":
                reason = "worker reported successful phase but process returned failure"
        payload = {
            "event": "coordinator_worker_supervised", "protocol_sha256": protocol_sha,
            "amendment_id": plan["amendment_id"], "phase_id": phase_id,
            "token": phase_event["token"], "script_path": str(actual_path),
            "script_sha256": actual_sha,
            "pid": measurement.get("pid") if isinstance(measurement, dict) else None,
            "pid_starttime_ticks": measurement.get("starttime_ticks") if isinstance(measurement, dict) else None,
            "worker_self_peak_rss_bytes": receipt.get("coordinator_peak_rss_bytes"),
            "worker_self_vm_hwm_bytes": receipt.get("coordinator_proc_vm_hwm_bytes"),
            "worker_self_ru_maxrss_diagnostic_bytes": receipt.get("coordinator_rusage_self_ru_maxrss_diagnostic_bytes"),
            "worker_self_vm_rss_bytes": receipt.get("coordinator_proc_vm_rss_bytes"),
            "supervisor_sampled_vm_hwm_bytes": measurement.get("worker_proc_vm_hwm_sampled_bytes") if isinstance(measurement, dict) else None,
            "wait4_ru_maxrss_including_waited_children_bytes": measurement.get("wait4_ru_maxrss_including_waited_children_bytes") if isinstance(measurement, dict) else None,
            "wait4_cpu_seconds_including_waited_children": measurement.get("cpu_seconds") if isinstance(measurement, dict) else None,
            "supervisor_cpu_seconds": measurement.get("supervisor_cpu_seconds") if isinstance(measurement, dict) else None,
            "supervisor_exclusive_wall_seconds": measurement.get("supervisor_exclusive_wall_seconds") if isinstance(measurement, dict) else None,
            "supervisor_ru_maxrss_diagnostic_bytes": measurement.get("supervisor_ru_maxrss_diagnostic_bytes") if isinstance(measurement, dict) else None,
            "supervisor_vm_hwm_bytes": measurement.get("supervisor_vm_hwm_bytes") if isinstance(measurement, dict) else None,
            "supervisor_vm_rss_bytes": measurement.get("supervisor_vm_rss_bytes") if isinstance(measurement, dict) else None,
            "supervisor_memory_limit_bytes": measurement.get("address_space_limit_bytes") if isinstance(measurement, dict) else None,
            "status": "failed" if reason else "verified",
            "failure_category": "coordinator_phase_failure" if reason else None,
            "reason": reason,
        }
        if not reason and isinstance(measurement, dict):
            projected_cpu = state["coordinator_cpu_seconds_charged"] + float(measurement["supervisor_cpu_seconds"])
            projected_wall = state["coordinator_exclusive_wall_seconds_charged"] + float(measurement["supervisor_exclusive_wall_seconds"])
            state["coordinator_cpu_seconds_charged"] = projected_cpu
            state["coordinator_exclusive_wall_seconds_charged"] = projected_wall
            if (projected_cpu > state["max_coordinator_cpu_seconds"]
                    or projected_wall > state["max_coordinator_exclusive_wall_seconds"]):
                reason = "coordinator supervisor overhead allowance exceeded"
                payload["status"] = "failed"
                payload["failure_category"] = "coordinator_phase_failure"
                payload["reason"] = reason
        _append_continuation_event(ledger, state, payload)
        if reason:
            _append_program_terminal(ledger, state, "coordinator_worker_measurement_failed")
        elif phase_event.get("terminal_status") is not None:
            _append_program_terminal(ledger, state, phase_event["terminal_status"])
        elif phase_event.get("status") == "failed" and state.get("terminal_status") is None:
            failure_category = phase_event.get("failure_category")
            if phase_id == "primary_preflight" and failure_category in {"stage_failure", "qualification_failure"}:
                _append_continuation_event(ledger, state, {
                    "event": "preflight_rejected", "protocol_sha256": protocol_sha,
                    "amendment_id": plan["amendment_id"], "failure_category": failure_category,
                    "reason": phase_event.get("reason") or "primary preflight failed",
                })
            elif phase_id == "recovery_preflight":
                _append_continuation_event(ledger, state, {
                    "event": "recovery_rejected", "protocol_sha256": protocol_sha,
                    "amendment_id": plan["amendment_id"],
                    "failure_category": failure_category or "coordinator_phase_failure",
                    "reason": phase_event.get("reason") or "recovery preflight failed",
                })
                _append_program_terminal(ledger, state, "recovery_preflight_failed")
            else:
                _append_program_terminal(ledger, state, f"{phase_id}_failed")
        elif phase_event.get("status") == "completed" and phase_id in {"primary_preflight", "recovery_preflight"}:
            path = "primary" if phase_id == "primary_preflight" else "recovery"
            prepared = [event for event in scoped if event.get("event") == "qualification_prepared"
                        and event.get("qualification_path") == path
                        and event.get("amendment_id") == plan["amendment_id"]]
            phase_evidence_sha = receipt.get("evidence_sha256")
            prepared_evidence_sha = prepared[0].get("evidence_sha256") if len(prepared) == 1 else None
            if (len(prepared) != 1 or not isinstance(phase_evidence_sha, str)
                    or not isinstance(prepared_evidence_sha, str)):
                _append_program_terminal(ledger, state, "qualification_evidence_invalid_after_supervision")
                _replace_process_budget(ledger, state)
                raise GateError("worker qualification evidence was not bound to its supervised phase receipt")
            _append_continuation_event(ledger, state, {
                "event": "qualified", "protocol_sha256": protocol_sha,
                "amendment_id": plan["amendment_id"], "qualification_path": path,
                "preflight_evidence_sha256": prepared_evidence_sha,
                "coordinator_phase_receipt_sha256": phase_event["receipt_sha256"],
                "coordinator_phase_input_evidence_sha256": phase_evidence_sha,
            })
            state["qualification_status"] = "qualified"
            if path == "primary":
                for run_id in plan["slots"]["recovery_preflight"]:
                    _append_continuation_event(ledger, state, {
                        "event": "recovery_retired", "protocol_sha256": protocol_sha,
                        "amendment_id": plan["amendment_id"], "run_id": run_id,
                        "charged_cpu_seconds": 0, "charged_wall_seconds": 0,
                        "reason": "primary_preflight_qualified_after_supervision",
                    })
        _replace_process_budget(ledger, state)
        if reason:
            raise GateError(reason)
        return payload


def _ensure_continuation_started(directory: Path, state: dict, plan: dict, protocol_sha: str,
                                *, start_monotonic_ns: int | None = None) -> None:
    if state.get("overall_start_monotonic_ns") is not None:
        return
    started = time.monotonic_ns() if start_monotonic_ns is None else start_monotonic_ns
    boot_id = _kernel_boot_id()
    deadline = started + int(plan["overall_deadline_seconds"] * 1_000_000_000)
    payload = {"event": "program_started", "protocol_sha256": protocol_sha,
               "amendment_id": plan["amendment_id"], "start_monotonic_ns": started,
               "deadline_monotonic_ns": deadline, "boot_id": boot_id,
               "deadline_seconds": plan["overall_deadline_seconds"]}
    _append_continuation_event(directory, state, payload)
    state.update({"overall_start_monotonic_ns": started,
                  "overall_deadline_monotonic_ns": deadline, "kernel_boot_id": boot_id})


def _phase_id_for_state(plan: dict, state_name: str) -> str:
    mapping = {"primary_preflight": "primary_preflight", "recovery": "recovery_preflight",
               "campaign": "campaign_orchestration", "final_scoring": "final_scoring_orchestration"}
    try:
        return mapping[state_name]
    except KeyError as error:
        raise GateError(f"no coordinator phase may begin while continuation is {state_name}") from error


def _record_coordinator_admission_failure(directory: Path, requested_phase: str,
                                         reason: str,
                                         worker_identity: dict | None = None) -> None:
    """Persist any failed phase admission/worker start as terminal, never recovery."""
    _, config, protocol_sha = read_frozen_program(directory)
    plan = config.get("continuation_plan")
    if not isinstance(plan, dict):
        return
    ledger = config["ledger_dir"]
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads((ledger / "process-budget.json").read_text())
        events = _verify_process_ledger(ledger, state, protocol_sha, plan)
        if state.get("terminal_status") is not None:
            return
        scoped = [event for event in events if event.get("protocol_sha256") == protocol_sha]
        # A phase receipt without its parent-side supervision event is an
        # interrupted, incomplete transition. Do not append an admission
        # refusal or fabricate terminal accounting while that receipt awaits
        # reconciliation by its original supervisor.
        if _pending_coordinator_supervision(scoped):
            return
        starts = [event for event in scoped if event.get("event") == "coordinator_phase_started"]
        closes = {event.get("token") for event in scoped if event.get("event") == "coordinator_phase"}
        active = next((event for event in reversed(starts) if event.get("token") not in closes), None)
        if active is None:
            try:
                if continuation_next_action(plan, scoped)["state"] == "terminal_failure":
                    return
            except GateError:
                # A malformed chain remains unchanged and fail-closed.
                return
        if active is not None:
            owns_active = (isinstance(worker_identity, dict)
                           and worker_identity.get("pid") == active.get("pid")
                           and worker_identity.get("pid_starttime_ticks") == active.get("pid_starttime_ticks")
                           and worker_identity.get("token") == active.get("token"))
            if owns_active:
                # The phase owner cannot create its own parent-side supervision
                # receipt. Leave reconciliation to record_supervised... in the
                # launching process; an interrupted worker stays fail-closed.
                return
            _append_continuation_event(ledger, state, {
                "event": "coordinator_admission_attempt_refused",
                "protocol_sha256": protocol_sha,
                "amendment_id": plan["amendment_id"],
                "active_phase_token": active["token"],
                "requested_phase_id": requested_phase,
                "requester_pid": os.getpid(),
                "requester_pid_starttime_ticks": _process_starttime_ticks(os.getpid()),
                "reason": reason,
            })
            _replace_process_budget(ledger, state)
            return
        try:
            action = continuation_next_action(plan, scoped)
            expected_phase = _phase_id_for_state(plan, action["state"])
        except GateError:
            expected_phase = requested_phase
        _append_continuation_event(ledger, state, {
            "event": "admission_refused", "protocol_sha256": protocol_sha,
            "amendment_id": plan["amendment_id"], "phase_id": expected_phase,
            "requested_phase_id": requested_phase,
            "failure_category": "admission_refused", "reason": reason,
        })
        _append_program_terminal(ledger, state, "coordinator_admission_refused")
        _replace_process_budget(ledger, state)


def begin_coordinator_phase(directory: Path, phase_id: str) -> dict:
    """Admit a phase or immutably terminalize an admission refusal."""
    try:
        return _begin_coordinator_phase(directory, phase_id)
    except BaseException as error:
        try:
            _record_coordinator_admission_failure(
                directory, phase_id, f"{type(error).__name__}: {error}")
        except BaseException as record_error:
            raise GateError(f"coordinator admission failed ({error}); refusal accounting failed ({record_error})") from error
        raise


def _begin_coordinator_phase(directory: Path, phase_id: str) -> dict:
    """Open a measured coordinator phase; callers must finish it exactly once."""
    phase_cpu_start = _self_cpu_seconds()
    phase_mono_start = time.monotonic_ns()
    if (_COORDINATOR_ENTRY_BASELINE is not None
            and _COORDINATOR_ENTRY_BASELINE[0] == os.getpid()):
        _, phase_cpu_start, phase_mono_start = _COORDINATOR_ENTRY_BASELINE
    _, config, protocol_sha = read_frozen_program(directory)
    plan = config.get("continuation_plan")
    if plan is None or phase_id not in plan["coordinator_phase_ids"]:
        raise GateError("coordinator phase is not declared by this continuation")
    _enforce_coordinator_address_space(CONTINUATION_MEMORY_BYTES)
    start_ru_maxrss, start_vm_hwm, start_vm_rss = _coordinator_memory_measurements()
    _require_coordinator_vm_hwm_within_limit(start_vm_hwm)
    ledger = config["ledger_dir"]
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = ledger / "process-budget.json"
        state = json.loads(state_path.read_text())
        events = _verify_process_ledger(ledger, state, protocol_sha, plan)
        pevents = [event for event in events if event.get("protocol_sha256") == protocol_sha]
        if _pending_coordinator_supervision(pevents):
            raise GateError("prior coordinator worker is awaiting parent resource measurement")
        if state.get("terminal_status") is not None or state.get("active_coordinator_phase") is not None:
            raise GateError("continuation is terminal or already has an open coordinator phase")
        action = validate_continuation_events(plan, pevents)
        expected = _phase_id_for_state(plan, action["state"])
        if phase_id != expected:
            raise GateError(f"coordinator phase {phase_id} cannot start while continuation requires {expected}")
        _ensure_continuation_started(ledger, state, plan, protocol_sha,
                                     start_monotonic_ns=phase_mono_start)
        now_ns = phase_mono_start
        if now_ns >= state["overall_deadline_monotonic_ns"]:
            _append_program_terminal(ledger, state, "overall_wall_deadline")
            raise GateError("continuation overall hard wall deadline expired")
        token = uuid.uuid4().hex
        start_ru_maxrss, start_vm_hwm, start_vm_rss = _coordinator_memory_measurements()
        _require_coordinator_vm_hwm_within_limit(start_vm_hwm)
        start = {"event": "coordinator_phase_started", "protocol_sha256": protocol_sha,
                 "amendment_id": plan["amendment_id"], "phase_id": phase_id,
                 "token": token, "pid": os.getpid(), "boot_id": _kernel_boot_id(),
                 "start_monotonic_ns": now_ns, "start_cpu_seconds": phase_cpu_start,
                 "pid_starttime_ticks": _process_starttime_ticks(os.getpid()),
                 "start_rusage_self_ru_maxrss_diagnostic_bytes": start_ru_maxrss,
                 "start_vm_hwm_bytes": start_vm_hwm, "start_vm_rss_bytes": start_vm_rss,
                 "memory_measurement_scope": "fresh_coordinator_worker_process"}
        _append_continuation_event(ledger, state, start)
        state["active_coordinator_phase"] = {
            "token": token, "phase_id": phase_id, "pid": os.getpid(),
            "pid_starttime_ticks": start["pid_starttime_ticks"],
            "start_monotonic_ns": now_ns, "start_cpu_seconds": start["start_cpu_seconds"],
            "boot_id": start["boot_id"],
        }
        _replace_process_budget(ledger, state)
        return {key: start[key] for key in ("token", "phase_id", "pid", "boot_id", "start_monotonic_ns", "start_cpu_seconds")}


@contextmanager
def coordinator_phase_guard(directory: Path, token: str):
    """Enforce the remaining coordinator CPU and exclusive-wall allowance.

    The real-time timer is paused only while a separately bounded worker is
    running. Its wall span remains charged to the overall deadline and the
    worker's own frozen wall budget.
    """
    global _ACTIVE_COORDINATOR_GUARD
    if threading.current_thread() is not threading.main_thread():
        raise GateError("coordinator resource timers require the main thread")
    if _ACTIVE_COORDINATOR_GUARD is not None:
        raise GateError("nested coordinator phase guards are forbidden")
    _, config, protocol_sha = read_frozen_program(directory)
    plan = config.get("continuation_plan")
    if plan is None:
        raise GateError("coordinator phase guard requires an amended continuation")
    ledger = config["ledger_dir"]
    state = json.loads((ledger / "process-budget.json").read_text())
    active = state.get("active_coordinator_phase")
    if not isinstance(active, dict) or active.get("token") != token or active.get("pid") != os.getpid():
        raise GateError("coordinator guard token does not match the active phase")
    events = [json.loads(line) for line in (ledger / "process-events.jsonl").read_text().splitlines()]
    phase = active["phase_id"]
    phase_runs = {"primary_preflight": set(plan["slots"]["primary_preflight"]),
                  "recovery_preflight": set(plan["slots"]["recovery_preflight"]),
                  "campaign_orchestration": set(plan["slots"]["campaign"]),
                  "final_scoring_orchestration": set(plan["slots"]["final_scoring"])}[phase]
    run_cpu = sum(float(event["coordinator_cpu_seconds"]) for event in events
                  if event.get("event") == "coordinator_accounted" and event.get("run_id") in phase_runs)
    run_wall = sum(float(event["coordinator_exclusive_wall_seconds"]) for event in events
                   if event.get("event") == "coordinator_accounted" and event.get("run_id") in phase_runs)
    worker_wall = sum(float(event["worker_span_seconds"]) for event in events
                      if event.get("event") == "completed" and event.get("run_id") in phase_runs
                      and isinstance(event.get("worker_span_seconds"), (int, float)))
    elapsed = (time.monotonic_ns() - int(active["start_monotonic_ns"])) / 1e9
    phase_cpu_so_far = _self_cpu_seconds() - float(active["start_cpu_seconds"]) - run_cpu
    phase_wall_so_far = elapsed - run_wall - worker_wall
    cpu_remaining = float(state["max_coordinator_cpu_seconds"]) - float(state["coordinator_cpu_seconds_charged"]) - max(0.0, phase_cpu_so_far)
    wall_remaining = float(state["max_coordinator_exclusive_wall_seconds"]) - float(state["coordinator_exclusive_wall_seconds_charged"]) - max(0.0, phase_wall_so_far)
    overall_remaining = ((int(state["overall_deadline_monotonic_ns"]) - time.monotonic_ns()) / 1e9
                         if state.get("overall_deadline_monotonic_ns") is not None else 0.0)
    if cpu_remaining <= 0 or wall_remaining <= 0 or overall_remaining <= 0:
        raise GateError("coordinator resource or overall deadline allowance is exhausted")
    prior_real_timer = signal.getitimer(signal.ITIMER_REAL)
    prior_profile_timer = signal.getitimer(signal.ITIMER_PROF)
    if prior_real_timer != (0.0, 0.0) or prior_profile_timer != (0.0, 0.0):
        raise GateError("cannot safely install coordinator timers over an existing process timer")
    old_real_handler = signal.getsignal(signal.SIGALRM)
    old_profile_handler = signal.getsignal(signal.SIGPROF)

    def exceeded(signum, _frame):
        label = "exclusive wall" if signum == signal.SIGALRM else "CPU"
        raise CoordinatorResourceExceeded(f"coordinator {label} allowance exhausted")

    signal.signal(signal.SIGALRM, exceeded)
    signal.signal(signal.SIGPROF, exceeded)
    wall_timer = min(wall_remaining, overall_remaining)
    signal.setitimer(signal.ITIMER_REAL, wall_timer)
    signal.setitimer(signal.ITIMER_PROF, cpu_remaining)
    guard = {"token": token, "wall_remaining": wall_timer, "wall_timer_active": True,
             "overall_deadline_monotonic_ns": state["overall_deadline_monotonic_ns"]}
    _ACTIVE_COORDINATOR_GUARD = guard
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        signal.setitimer(signal.ITIMER_PROF, 0.0)
        signal.signal(signal.SIGALRM, old_real_handler)
        signal.signal(signal.SIGPROF, old_profile_handler)
        _ACTIVE_COORDINATOR_GUARD = None
_COORDINATOR_ENTRY_BASELINE: tuple[int, float, int] | None = None


def register_coordinator_entry_baseline(cpu_seconds: float, monotonic_ns: int) -> None:
    """Include fresh-worker script startup/import work in its phase accounting."""
    global _COORDINATOR_ENTRY_BASELINE
    if (isinstance(cpu_seconds, bool) or not isinstance(cpu_seconds, (int, float))
            or not math.isfinite(cpu_seconds) or cpu_seconds < 0
            or type(monotonic_ns) is not int or monotonic_ns <= 0):
        raise GateError("coordinator entry baseline is invalid")
    _COORDINATOR_ENTRY_BASELINE = (os.getpid(), float(cpu_seconds), monotonic_ns)


@contextmanager
def _pause_coordinator_exclusive_wall_timer():
    guard = _ACTIVE_COORDINATOR_GUARD
    if guard is None:
        yield
        return
    if not guard["wall_timer_active"]:
        raise GateError("coordinator exclusive-wall timer is already paused")
    remaining, interval = signal.getitimer(signal.ITIMER_REAL)
    signal.setitimer(signal.ITIMER_REAL, 0.0)
    guard["wall_remaining"] = remaining
    guard["wall_timer_active"] = False
    try:
        yield
    finally:
        overall = (int(guard["overall_deadline_monotonic_ns"]) - time.monotonic_ns()) / 1e9
        if overall <= 0:
            raise CoordinatorResourceExceeded("continuation overall wall deadline expired during worker execution")
        resume = min(float(guard["wall_remaining"]), overall)
        if resume <= 0:
            raise CoordinatorResourceExceeded("coordinator exclusive-wall allowance exhausted")
        signal.setitimer(signal.ITIMER_REAL, resume)
        guard["wall_timer_active"] = True


def finish_coordinator_phase(directory: Path, token: str, *, status: str,
                            evidence_sha256: str | None = None, reason: str | None = None,
                            failure_category: str | None = None) -> dict:
    """Close a phase and charge only residual coordinator CPU/wall, once."""
    if status not in {"completed", "failed"}:
        raise GateError("coordinator phase status must be completed or failed")
    if evidence_sha256 is not None:
        _require_sha256(evidence_sha256, "coordinator phase evidence_sha256")
    _, config, protocol_sha = read_frozen_program(directory)
    plan = config.get("continuation_plan")
    if plan is None:
        raise GateError("coordinator phases require an amended continuation")
    ledger = config["ledger_dir"]
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = ledger / "process-budget.json"
        state = json.loads(state_path.read_text())
        events = _verify_process_ledger(ledger, state, protocol_sha, plan)
        active = state.get("active_coordinator_phase")
        if not isinstance(active, dict) or active.get("token") != token:
            raise GateError("coordinator phase token is missing, stale, or mismatched")
        if (active.get("pid") != os.getpid() or active.get("boot_id") != _kernel_boot_id()
                or active.get("pid_starttime_ticks") != _process_starttime_ticks(os.getpid())):
            raise GateError("coordinator phase must finish in its originating process and kernel boot")
        now_ns = time.monotonic_ns()
        terminal_requests = [event for event in events
                             if event.get("event") == "coordinator_phase_failure_requested"
                             and event.get("token") == token]
        if len(terminal_requests) > 1:
            raise GateError("coordinator phase has multiple terminal requests")
        terminal_status = None
        if terminal_requests:
            request = terminal_requests[0]
            status = "failed"
            failure_category = "coordinator_phase_failure"
            reason = request["reason"]
            terminal_status = request["terminal_status"]
        raw_cpu = _self_cpu_seconds() - float(active["start_cpu_seconds"])
        raw_wall = (now_ns - int(active["start_monotonic_ns"])) / 1_000_000_000.0
        failure_category = None if status == "completed" else (failure_category or "stage_failure")
        phase = active["phase_id"]
        phase_runs = {"primary_preflight": set(plan["slots"]["primary_preflight"]),
                      "recovery_preflight": set(plan["slots"]["recovery_preflight"]),
                      "campaign_orchestration": set(plan["slots"]["campaign"]),
                      "final_scoring_orchestration": set(plan["slots"]["final_scoring"])}[phase]
        completed = [event for event in events if event.get("event") == "completed"
                     and event.get("protocol_sha256") == protocol_sha and event.get("run_id") in phase_runs]
        run_ids = {event.get("run_id") for event in completed}
        worker_wall = sum(float(event["worker_span_seconds"]) for event in completed
                          if isinstance(event.get("worker_span_seconds"), (int, float))
                          and math.isfinite(float(event["worker_span_seconds"])))
        coordinator_runs = [event for event in events if event.get("event") == "coordinator_accounted"
                            and event.get("protocol_sha256") == protocol_sha
                            and event.get("run_id") in phase_runs]
        prior_run_cpu = sum(float(event["coordinator_cpu_seconds"]) for event in coordinator_runs)
        prior_run_wall = sum(float(event["coordinator_exclusive_wall_seconds"]) for event in coordinator_runs)
        phase_cpu = raw_cpu - prior_run_cpu
        phase_wall = raw_wall - worker_wall - prior_run_wall
        measurement_ok = all(math.isfinite(value) and value >= -1e-6
                             for value in (raw_cpu, raw_wall, phase_cpu, phase_wall))
        phase_cpu = max(0.0, phase_cpu) if measurement_ok else None
        phase_wall = max(0.0, phase_wall) if measurement_ok else None
        try:
            ru_maxrss_diagnostic, peak_vm_hwm, current_vm_rss = _coordinator_memory_measurements()
            peak_rss = peak_vm_hwm
            memory_measurement_ok = True
        except GateError as error:
            ru_maxrss_diagnostic = peak_rss = peak_vm_hwm = current_vm_rss = None
            memory_measurement_ok = False
            status, reason = "failed", str(error)
        if memory_measurement_ok and peak_vm_hwm > CONTINUATION_MEMORY_BYTES:
            status, reason = "failed", "coordinator worker observed VmHWM exceeded 512 MiB"
            failure_category = "coordinator_phase_failure"
        if phase in {"primary_preflight", "recovery_preflight"}:
            expected_runs = (plan["slots"]["primary_preflight"] if phase == "primary_preflight"
                             else plan["slots"]["recovery_preflight"])
            prepared = any(event.get("event") == "qualification_prepared"
                           and event.get("protocol_sha256") == protocol_sha
                           and event.get("qualification_path") == ("primary" if phase == "primary_preflight" else "recovery")
                           for event in events)
            if status == "completed" and run_ids != set(expected_runs):
                status, reason = "failed", "preflight stage set was incomplete"
                failure_category = "stage_failure"
            elif status == "completed" and any(event.get("status") != "completed" for event in completed):
                status, reason = "failed", "preflight stage failed"
                failure_category = "stage_failure"
            elif status == "completed" and not prepared:
                status, reason = "failed", "preflight outputs did not satisfy the frozen qualification contract"
                failure_category = "qualification_failure"
        if phase == "campaign_orchestration" and status == "completed" and run_ids != phase_runs:
            status, reason = "failed", "campaign stage outputs are incomplete"
            failure_category = "stage_failure"
        if phase == "final_scoring_orchestration" and status == "completed" and run_ids != phase_runs:
            status, reason = "failed", "final scoring stage outputs are incomplete"
            failure_category = "stage_failure"
        if not measurement_ok or phase_cpu is None or phase_wall is None or not memory_measurement_ok:
            status, reason = "failed", "coordinator phase resource measurement unavailable"
            failure_category = "coordinator_phase_failure"
        coordinator_cpu_total = float(state["coordinator_cpu_seconds_charged"]) + (phase_cpu or 0.0)
        coordinator_wall_total = float(state["coordinator_exclusive_wall_seconds_charged"]) + (phase_wall or 0.0)
        if (coordinator_cpu_total > state["max_coordinator_cpu_seconds"]
                or coordinator_wall_total > state["max_coordinator_exclusive_wall_seconds"]):
            status, reason = "failed", "coordinator phase allowance exceeded"
            failure_category = "coordinator_phase_failure"
        if status == "failed" and failure_category not in {
                "stage_failure", "qualification_failure", "coordinator_phase_failure"}:
            failure_category = "coordinator_phase_failure"
        if now_ns >= state["overall_deadline_monotonic_ns"]:
            terminal_status = terminal_status or "overall_wall_deadline"
        receipt = {"schema": 1, "protocol_sha256": protocol_sha, "amendment_id": plan["amendment_id"],
                   "phase_id": phase, "token": token, "pid": os.getpid(), "status": status,
                   "measurement_method": "FRESH_WORKER_RUSAGE_SELF_AND_PROC_VM_HWM_RESIDUAL_WALL",
                   "raw_cpu_seconds": raw_cpu if measurement_ok else None,
                   "worker_cpu_already_charged": prior_run_cpu,
                   "coordinator_cpu_seconds": phase_cpu, "raw_wall_seconds": raw_wall if measurement_ok else None,
                   "worker_span_seconds_already_charged": worker_wall,
                   "per_run_coordinator_wall_already_charged": prior_run_wall,
                   "coordinator_exclusive_wall_seconds": phase_wall,
                   "coordinator_peak_rss_bytes": peak_rss,
                   "coordinator_proc_vm_hwm_bytes": peak_vm_hwm,
                   "coordinator_rusage_self_ru_maxrss_diagnostic_bytes": ru_maxrss_diagnostic,
                   "coordinator_proc_vm_rss_bytes": current_vm_rss,
                   "coordinator_memory_scope": "single_fresh_worker_process",
                   "coordinator_pid_starttime_ticks": active.get("pid_starttime_ticks"),
                   "memory_measurement_status": "measured" if memory_measurement_ok else "unavailable",
                   "failure_category": failure_category,
                   "completed_run_ids": sorted(run_ids), "evidence_sha256": evidence_sha256,
                   "reason": reason, "measured_at_monotonic_ns": now_ns}
        receipt_dir = ledger / "coordinator-phases"
        receipt_dir.mkdir(exist_ok=True)
        receipt_path = receipt_dir / f"{phase}-{token}.json"
        write_exclusive(receipt_path, canonical_json(receipt))
        phase_event = {"event": "coordinator_phase", "protocol_sha256": protocol_sha,
                       "amendment_id": plan["amendment_id"], "phase_id": phase, "token": token,
                       "pid": os.getpid(), "pid_starttime_ticks": active.get("pid_starttime_ticks"),
                       "status": status, "receipt_path": str(receipt_path.resolve()),
                       "receipt_sha256": sha256_file(receipt_path),
                       "coordinator_cpu_seconds": phase_cpu,
                       "coordinator_exclusive_wall_seconds": phase_wall,
                       "coordinator_peak_rss_bytes": peak_rss,
                       "coordinator_proc_vm_hwm_bytes": peak_vm_hwm,
                       "coordinator_rusage_self_ru_maxrss_diagnostic_bytes": ru_maxrss_diagnostic,
                       "coordinator_proc_vm_rss_bytes": current_vm_rss,
                       "coordinator_memory_scope": "single_fresh_worker_process",
                       "failure_category": failure_category,
                       **({"terminal_status": terminal_status} if terminal_status else {}),
                       "evidence_sha256": evidence_sha256, "reason": reason}
        _append_continuation_event(ledger, state, phase_event)
        state["active_coordinator_phase"] = None
        if phase_cpu is not None and phase_wall is not None:
            state["coordinator_cpu_seconds_charged"] = coordinator_cpu_total
            state["coordinator_exclusive_wall_seconds_charged"] = coordinator_wall_total
        _replace_process_budget(ledger, state)
        if status != "completed":
            raise GateError(reason or f"coordinator phase {phase} failed")
        return receipt


@contextmanager
def measured_coordinator_phase(directory: Path, phase_id: str):
    """Convenience wrapper for pinned coordinators around campaign/final work."""
    token = begin_coordinator_phase(directory, phase_id)
    try:
        with coordinator_phase_guard(directory, token["token"]):
            yield token
        finish_coordinator_phase(directory, token["token"], status="completed")
    except BaseException as error:
        try:
            finish_coordinator_phase(directory, token["token"], status="failed",
                                     reason=f"{type(error).__name__}: {error}")
        except BaseException as accounting_error:
            raise GateError(f"phase failure and accounting failure: {error}; {accounting_error}") from error
        raise


def _require_receipt_measurements(receipt: dict, event: dict,
                                 fields: tuple[str | tuple[str, str], ...]) -> None:
    """Bind ledgered resource values to their immutable receipt payload."""
    for mapping in fields:
        receipt_field, event_field = mapping if isinstance(mapping, tuple) else (mapping, mapping)
        receipt_value, event_value = receipt.get(receipt_field), event.get(event_field)
        if receipt_field.endswith("_bytes") or event_field.endswith("_bytes"):
            valid = (type(receipt_value) is int and receipt_value >= 0
                     and type(event_value) is int and event_value >= 0)
        else:
            valid = (not isinstance(receipt_value, bool) and isinstance(receipt_value, (int, float))
                     and math.isfinite(float(receipt_value)) and float(receipt_value) >= 0
                     and not isinstance(event_value, bool) and isinstance(event_value, (int, float))
                     and math.isfinite(float(event_value)) and float(event_value) >= 0)
        if not valid or receipt_value != event_value:
            raise GateError(f"immutable coordinator receipt disagrees with ledger measurement {event_field}")


def execute_continuation_phase(directory: Path, phase_id: str) -> dict:
    """Execute only the frozen campaign or final-stage slots under one guard."""
    _, config, protocol_sha = read_frozen_program(directory)
    plan = config.get("continuation_plan")
    if plan is None:
        raise GateError("continuation phase execution requires an amended protocol")
    slots_by_phase = {"campaign_orchestration": "campaign",
                      "final_scoring_orchestration": "final_scoring"}
    if phase_id not in slots_by_phase:
        raise GateError("execute_continuation_phase handles campaign/final phases only")
    run_ids = plan["slots"][slots_by_phase[phase_id]]
    token = begin_coordinator_phase(directory, phase_id)
    receipts = []
    try:
        with coordinator_phase_guard(directory, token["token"]):
            for run_id in run_ids:
                result = run_program(directory, run_id)
                if result.get("status") != "completed":
                    raise GateError(f"continuation stage {run_id} ended with {result.get('status')}")
                receipt_path = directory / "runs" / run_id / "receipt.json"
                receipts.append({"run_id": run_id, "receipt_sha256": sha256_file(receipt_path),
                                 "output_slots": result.get("output_slots", {})})
        evidence = sha256_bytes(canonical_json({"protocol_sha256": protocol_sha,
                                                "phase_id": phase_id, "receipts": receipts}))
        phase_receipt = finish_coordinator_phase(directory, token["token"], status="completed",
                                                 evidence_sha256=evidence)
        return {"status": "completed", "phase_id": phase_id,
                "completed_stage_count": len(receipts), "evidence_sha256": evidence,
                "coordinator_receipt_sha256": sha256_bytes(canonical_json(phase_receipt)),
                "coordinator_phase": {
                    "token": phase_receipt["token"], "phase_id": phase_receipt["phase_id"],
                    "pid": phase_receipt["pid"],
                    "pid_starttime_ticks": phase_receipt["coordinator_pid_starttime_ticks"],
                    "worker_self_peak_rss_bytes": phase_receipt["coordinator_peak_rss_bytes"],
                    "worker_self_vm_hwm_bytes": phase_receipt["coordinator_proc_vm_hwm_bytes"],
                    "status": phase_receipt["status"],
                }}
    except BaseException as error:
        try:
            finish_coordinator_phase(directory, token["token"], status="failed",
                                     reason=f"{type(error).__name__}: {error}")
        except BaseException as accounting_error:
            raise GateError(f"phase failure and accounting failure: {error}; {accounting_error}") from error
        raise


def _read_process_ledger_events(directory: Path) -> list[dict]:
    """Read the append-only event chain, inserting its atomic successor record."""
    raw_events = [json.loads(line) for line in (directory / "process-events.jsonl").read_bytes().splitlines()]
    successor_path = directory / "protocol-successor.json"
    successor = json.loads(successor_path.read_text()) if successor_path.exists() else None
    if successor is not None:
        claimed = successor.pop("event_sha256", None)
        if (successor.get("event") not in {"protocol_successor_authorized", "charged_preflight_admitted",
                                             "post_smoke_correction_authorized",
                                             "completed_synthetic_preflight_recovery_authorized"}
                or claimed != sha256_bytes(compact_json(successor))):
            raise GateError("protocol-successor record checksum/type is invalid")
        successor["event_sha256"] = claimed
        event_index = successor.get("event_index")
        if type(event_index) is not int or event_index < 1 or event_index > len(raw_events):
            raise GateError("protocol-successor record has an invalid event position")

    events: list[dict] = []
    previous = "0" * 64
    inserted = False
    for index, raw in enumerate(raw_events):
        if successor is not None and not inserted and index == successor["event_index"]:
            if successor.get("previous_hash") != previous:
                raise GateError("protocol-successor record does not extend the ledger head")
            events.append(successor)
            previous = successor["event_sha256"]
            inserted = True
        event = dict(raw)
        claimed = event.pop("event_sha256", None)
        if event.get("previous_hash") != previous or claimed != sha256_bytes(compact_json(event)):
            raise GateError("bounded-process ledger hash-chain mismatch")
        event["event_sha256"] = claimed
        previous = claimed
        events.append(event)
    if successor is not None and not inserted:
        if successor["event_index"] != len(raw_events) or successor.get("previous_hash") != previous:
            raise GateError("protocol-successor record cannot be placed in the ledger chain")
        events.append(successor)
    return events


def _active_protocol_sha256(events: list[dict]) -> str:
    if not events or events[0].get("event") != "created":
        raise GateError("bounded-process ledger has no creation event")
    genesis = events[0].get("frozen_protocol_sha256")
    _require_sha256(genesis, "ledger creation protocol SHA256")
    synthetic_recoveries = [event for event in events
                            if event.get("event") == "completed_synthetic_preflight_recovery_authorized"]
    if synthetic_recoveries:
        event = synthetic_recoveries[0]
        position = events.index(event)
        durable = [row for row in events if row.get("event") == "durable_synthetic_successor_authorized"]
        forbidden = {"protocol_successor_authorized", "charged_preflight_admitted",
                     "post_smoke_correction_authorized", "successor_campaign_admitted"}
        if (len(synthetic_recoveries) != 1 or any(row.get("event") in forbidden for row in events)
                or position != 9 or event.get("event_index") != position
                or event.get("previous_hash") != events[position - 1].get("event_sha256")
                or genesis != SYNTHETIC_PREFLIGHT_RECOVERY_PREDECESSOR
                or event.get("predecessor_protocol_sha256") != genesis
                or event.get("predecessor_ledger_head") != SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD
                or event.get("program_id") != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM
                or event.get("recovery_attempt") != 1):
            raise GateError("completed synthetic preflight recovery is not the unique exact append")
        _require_sha256(event.get("successor_protocol_sha256"), "recovered synthetic protocol SHA256")
        active = event["successor_protocol_sha256"]
        for later in events[position + 1:]:
            if later.get("event") == "durable_synthetic_successor_authorized":
                if (durable != [later] or later.get("event_index") != events.index(later)
                        or later.get("previous_hash") != events[events.index(later) - 1].get("event_sha256")
                        or later.get("protocol_sha256") != active
                        or later.get("predecessor_protocol_sha256") != active
                        or later.get("predecessor_ledger_head") != later.get("previous_hash")
                        or later.get("predecessor_protocol_sha256") != SYNTHETIC_PREFLIGHT_DURABLE_PREDECESSOR
                        or later.get("predecessor_ledger_head") != SYNTHETIC_PREFLIGHT_DURABLE_LEDGER_HEAD
                        or later.get("event_index") != 20
                        or later.get("program_id") != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM
                        or later.get("prior_invocation_ceiling") != SYNTHETIC_PREFLIGHT_DURABLE_OLD_INVOCATIONS
                        or later.get("new_invocation_ceiling") != SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS
                        or later.get("cpu_ceiling_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING
                        or later.get("wall_ceiling_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING
                        or Path(later.get("successor_program_dir", "/tmp")).resolve().is_relative_to(Path("/tmp"))):
                    raise GateError("durable synthetic successor is not the unique terminal continuation")
                _require_sha256(later.get("source_package_sha256"), "durable predecessor package SHA256")
                _require_sha256(later.get("successor_protocol_sha256"), "durable protocol SHA256")
                active = later["successor_protocol_sha256"]
                continue
            if later.get("protocol_sha256") != active:
                raise GateError("post-recovery ledger events are not exclusive to the active successor")
        return active
    recoveries = [event for event in events if event.get("event") == "post_smoke_correction_authorized"]
    if recoveries:
        if len(recoveries) != 1 or any(event.get("event") in {
                "protocol_successor_authorized", "charged_preflight_admitted",
                "successor_campaign_admitted"} for event in events):
            raise GateError("bounded-process ledger permits only one smoke-correction successor")
        recovery = recoveries[0]
        position = events.index(recovery)
        if (recovery.get("event_index") != position
                or recovery.get("previous_hash") != events[position - 1].get("event_sha256")
                or recovery.get("predecessor_protocol_sha256") != genesis
                or recovery.get("program_id") != events[0].get("program_id")
                or recovery.get("correction_attempt") != 1):
            raise GateError("smoke-correction successor is not the unique terminal append")
        _require_sha256(recovery.get("successor_protocol_sha256"), "corrected protocol SHA256")
        for later in events[position + 1:]:
            if later.get("protocol_sha256") != recovery["successor_protocol_sha256"]:
                raise GateError("post-correction ledger events are not exclusive to the active successor")
        return recovery["successor_protocol_sha256"]
    successors = [event for event in events if event.get("event") == "protocol_successor_authorized"]
    charged = [event for event in events if event.get("event") == "charged_preflight_admitted"]
    if charged:
        event = charged[0]
        if (len(charged) != 1 or successors or len(events) < 4 or events[3] != event
                or event.get("event_index") != 3 or genesis != missed_law.PREDECESSOR
                or events[0].get("program_id") != missed_law.PROGRAM
                or event.get("previous_hash") != missed_law.HEAD
                or events[2].get("event_sha256") != missed_law.HEAD
                or events[2].get("receipt_sha256") != missed_law.RECEIPT
                or event.get("protocol_sha256") != event.get("successor_protocol_sha256")):
            raise GateError("charged continuation does not extend the reviewed failed invocation")
        _require_sha256(event["protocol_sha256"], "charged continuation protocol SHA256")
        campaign_successors = [item for item in events if item.get("event") == "successor_campaign_admitted"]
        if campaign_successors:
            campaign = campaign_successors[0]
            position = events.index(campaign)
            if (len(campaign_successors) != 1
                    or campaign.get("event_index") != position
                    or campaign.get("previous_hash") != events[position - 1].get("event_sha256")
                    or campaign.get("predecessor_protocol_sha256") != event.get("protocol_sha256")
                    or campaign.get("predecessor_event_chain_head") != campaign.get("previous_hash")
                    or campaign.get("prior_invocation_cap") != 13
                    or campaign.get("successor_invocation_cap") != 16
                    or campaign.get("proposal_sha256") != SUCCESSOR_PROPOSAL_SHA256
                    or campaign.get("predecessor_event_chain_head")
                    != SUCCESSOR_PREDECESSOR_EVENT_CHAIN_HEAD):
                raise GateError("successor campaign admission does not append to its exact reviewed predecessor")
            _require_sha256(campaign.get("successor_protocol_sha256"), "campaign successor protocol SHA256")
            for later in events[position + 1:]:
                if (later.get("event") == "successor_campaign_admitted"
                        or later.get("protocol_sha256") != campaign["successor_protocol_sha256"]):
                    raise GateError("post-admission ledger events are not exclusive to the frozen successor")
            return campaign["successor_protocol_sha256"]
        return event["protocol_sha256"]
    if len(successors) > 1:
        raise GateError("bounded-process ledger permits only one pre-execution protocol successor")
    if not successors:
        return genesis
    successor = successors[0]
    successor_index = events.index(successor)
    prefix_names = [event.get("event") for event in events[:successor_index]]
    allowed_prefixes = (["created"], ["created", "historical_import", "amendment_authorized"])
    if (successor.get("event_index") != successor_index or prefix_names not in allowed_prefixes
            or successor.get("predecessor_protocol_sha256") != genesis
            or successor.get("previous_hash") != events[successor_index - 1].get("event_sha256")
            or successor.get("program_id") != events[0].get("program_id")):
        raise GateError("protocol successor is not the authorized pre-execution extension")
    if any(event.get("event") in {"reserved", "completed", "qualified", "program_started",
                                  "coordinator_phase_started", "coordinator_phase"}
           for event in events[:successor_index]):
        raise GateError("protocol successor cannot follow execution or phase admission")
    _require_sha256(successor.get("successor_protocol_sha256"), "successor protocol SHA256")
    return successor["successor_protocol_sha256"]


def _verify_process_ledger(directory: Path, state: dict, expected_protocol_sha256: str,
                           continuation_plan: dict | None = None,
                           events_override: list[dict] | None = None) -> list[dict]:
    events = _read_process_ledger_events(directory) if events_override is None else events_override
    if (not events or len(events) != state.get("event_count")
            or events[-1].get("event_sha256") != state.get("ledger_head")):
        raise GateError("bounded-process ledger state/head mismatch")
    genesis_sha = events[0].get("frozen_protocol_sha256") if events else None
    active_sha = _active_protocol_sha256(events)
    if (active_sha != expected_protocol_sha256
            or state.get("frozen_protocol_sha256") != active_sha):
        raise GateError("bounded-process ledger is bound to a different frozen protocol or inactive successor")
    cap_keys = (("max_new_invocations", "max_new_cpu_seconds", "max_new_wall_seconds")
                if state.get("accounting_scope") == "prospective_continuation_only"
                else ("max_lifetime_invocations", "max_lifetime_cpu_seconds", "max_lifetime_wall_seconds"))
    identity_args = {"budget": {key: state.get(key) for key in cap_keys},
        "program_id": state.get("program_id"),
        **({"continuation_plan": {
                "amendment_id": state.get("amendment_id"),
                "coordinator_allowance": {
                    "cpu_seconds": state.get("max_coordinator_cpu_seconds"),
                    "exclusive_wall_seconds": state.get("max_coordinator_exclusive_wall_seconds"),
                },
                "overall_deadline_seconds": state.get("overall_deadline_seconds"),
            }}
           if state.get("accounting_scope") == "prospective_continuation_only" else {})}
    identity = _process_ledger_identity({**identity_args, "frozen_protocol_sha256": active_sha})
    creation_args = copy.deepcopy(identity_args)
    campaign_amendments = [event for event in events if event.get("event") == "successor_campaign_admitted"]
    if campaign_amendments:
        if len(campaign_amendments) != 1 or campaign_amendments[0].get("prior_invocation_cap") != 13:
            raise GateError("successor invocation-cap amendment is not one-time")
        creation_args["budget"]["max_lifetime_invocations"] = campaign_amendments[0]["prior_invocation_cap"]
    smoke_amendments = [event for event in events if event.get("event") == "post_smoke_correction_authorized"]
    if smoke_amendments and smoke_amendments[0].get("allocation_amendment") is not None:
        prior = smoke_amendments[0]["allocation_amendment"]
        for field, event_field in (("max_lifetime_invocations", "prior_invocation_ceiling"),
                                   ("max_lifetime_cpu_seconds", "prior_cpu_ceiling_seconds"),
                                   ("max_lifetime_wall_seconds", "prior_wall_ceiling_seconds")):
            creation_args["budget"][field] = prior[event_field]
    synthetic_recoveries = [event for event in events
                            if event.get("event") == "completed_synthetic_preflight_recovery_authorized"]
    if synthetic_recoveries:
        if len(synthetic_recoveries) != 1:
            raise GateError("completed synthetic preflight recovery is not one-shot")
        recovery = synthetic_recoveries[0]
        durable = [event for event in events if event.get("event") == "durable_synthetic_successor_authorized"]
        expected_invocations = (SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS if durable
                                else SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS)
        if (recovery.get("prior_invocation_ceiling") != SYNTHETIC_PREFLIGHT_RECOVERY_OLD_INVOCATIONS
                or recovery.get("new_invocation_ceiling") != SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS
                or recovery.get("cpu_ceiling_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING
                or recovery.get("wall_ceiling_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING
                or recovery.get("allocation_sha256") != sha256_bytes(canonical_json({
                    "prior_invocation_ceiling": SYNTHETIC_PREFLIGHT_RECOVERY_OLD_INVOCATIONS,
                    "new_invocation_ceiling": SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS,
                    "cpu_ceiling_seconds": SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING,
                    "wall_ceiling_seconds": SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING}))
                or expected_invocations != state.get("max_lifetime_invocations")
                or recovery.get("cpu_ceiling_seconds") != state.get("max_lifetime_cpu_seconds")
                or recovery.get("wall_ceiling_seconds") != state.get("max_lifetime_wall_seconds")):
            raise GateError("completed synthetic preflight recovery changed an unauthorized resource ceiling")
        creation_args["budget"]["max_lifetime_invocations"] = recovery["prior_invocation_ceiling"]
    creation_identity = _process_ledger_identity({**creation_args, "frozen_protocol_sha256": genesis_sha})
    if not events or any(state.get(key) != value for key, value in identity.items()):
        raise GateError("bounded-process ledger identity mismatch")
    if events[0].get("event") != "created" or any(events[0].get(k) != v for k, v in creation_identity.items()):
        raise GateError("bounded-process ledger creation event mismatch")
    successor_events = [event for event in events if event.get("event") == "protocol_successor_authorized"]
    smoke_corrections = [event for event in events
                         if event.get("event") == "post_smoke_correction_authorized"]
    if smoke_corrections:
        if len(smoke_corrections) != 1:
            raise GateError("smoke-correction activation is not one-shot")
        correction = smoke_corrections[0]
        for field in ("correction_spec_sha256", "authorization_sha256",
                      "review_decision_sha256", "compatibility_sha256",
                      "predecessor_ledger_head"):
            _require_sha256(correction.get(field), f"smoke-correction {field}")
        if (correction.get("correction_attempt") != 1
                or correction.get("predecessor_protocol_sha256") != genesis_sha
                or correction.get("program_id") != state.get("program_id")
                or type(correction.get("deadline_monotonic_ns")) is not int
                or correction["deadline_monotonic_ns"] <= 0
                or not isinstance(correction.get("deadline_boot_id"), str)
                or not correction["deadline_boot_id"]):
            raise GateError("smoke-correction activation identity is invalid")
        amendment = correction.get("allocation_amendment")
        if amendment is not None:
            if (amendment.get("new_invocation_ceiling") != state.get("max_lifetime_invocations")
                    or amendment.get("new_cpu_ceiling_seconds") != state.get("max_lifetime_cpu_seconds")
                    or amendment.get("new_wall_ceiling_seconds") != state.get("max_lifetime_wall_seconds")
                    or correction.get("allocation_amendment_sha256") != sha256_bytes(canonical_json(amendment))):
                raise GateError("smoke-correction allocation amendment differs from active canonical caps")
    if successor_events:
        successor = successor_events[0]
        auth = next((event for event in events[:3] if event.get("event") == "amendment_authorized"), None)
        authorization_matches = (
            successor.get("authorization_sha256") is None and successor.get("allowance") is None
            if auth is None else
            successor.get("authorization_sha256") == auth.get("authorization_sha256")
            and successor.get("allowance") == auth.get("allowance")
        )
        if not authorization_matches:
            raise GateError("protocol successor does not preserve the recorded authorization/contract")
        _require_sha256(successor.get("compatibility_sha256"), "successor compatibility projection SHA256")
    reserved = [e for e in events if e.get("event") == "reserved"]
    completed = [e for e in events if e.get("event") == "completed"]
    reserved_ids = [e.get("invocation_id") for e in reserved]
    completed_ids = [e.get("invocation_id") for e in completed]
    if len(set(reserved_ids)) != len(reserved_ids) or len(set(completed_ids)) != len(completed_ids):
        raise GateError("duplicate invocation identity in bounded-process ledger")
    if not set(completed_ids).issubset(reserved_ids):
        raise GateError("completion event lacks a bounded-process reservation")
    unresolved = set(reserved_ids) - set(completed_ids)
    pending = next(iter(unresolved)) if len(unresolved) == 1 else None
    if len(unresolved) > 1 or state.get("pending") != pending:
        raise GateError("unresolved bounded-process reservation; fail closed")
    cpu = sum(float(e["charged_cpu_seconds"]) for e in completed)
    wall = sum(float(e["charged_wall_seconds"]) for e in completed)
    if len(reserved) != state.get("invocations_reserved") or not math.isclose(cpu, state.get("cpu_seconds_charged", -1), rel_tol=1e-12, abs_tol=1e-9) or not math.isclose(wall, state.get("wall_seconds_charged", -1), rel_tol=1e-12, abs_tol=1e-9):
        raise GateError("bounded-process counters disagree with completion ledger")
    qualification_events = [e for e in events if e.get("event") == "qualified"]
    if len(qualification_events) > 1:
        raise GateError("bounded-process preflight qualification is not one-shot")
    qualification_status = "qualified" if qualification_events else "preflight_pending"
    if any(e.get("event") == "charged_preflight_admitted" for e in events):
        if qualification_events:
            raise GateError("charged continuation cannot replay qualification")
        qualification_status = "saved_evidence_accepted"
    if state.get("qualification_status", "preflight_pending") != qualification_status:
        raise GateError("bounded-process qualification state disagrees with event ledger")
    invocation_cap, cpu_cap, wall_cap = _process_budget_caps(state)
    if state["invocations_reserved"] > invocation_cap or cpu > cpu_cap or wall > wall_cap:
        raise GateError("bounded-process authorized execution ceiling exceeded")
    if state.get("accounting_scope") == "prospective_continuation_only" and continuation_plan is None:
        raise GateError("continuation ledger verification requires the frozen continuation contract")
    if continuation_plan is not None:
        if state.get("accounting_scope") != "prospective_continuation_only" or state.get("amendment_id") != continuation_plan["amendment_id"]:
            raise GateError("continuation ledger is not bound to the authorized amendment")
        validate_continuation_events(continuation_plan, events)
        imports = [event for event in events if event.get("event") == "historical_import"]
        authorizations = [event for event in events if event.get("event") == "amendment_authorized"]
        if len(imports) != 1 or len(authorizations) != 1 or events.index(imports[0]) >= events.index(authorizations[0]):
            raise GateError("continuation ledger must contain one ordered history import and authorization")
        if imports[0].get("history") != continuation_plan["history"]:
            raise GateError("continuation historical import differs from its frozen protocol")
        if imports[0].get("source_artifact_sha256") != continuation_plan["history_artifact_sha256"]:
            raise GateError("continuation historical source artifact identity mismatch")
        if imports[0].get("history_sha256") != sha256_bytes(canonical_json(continuation_plan["history"])):
            raise GateError("continuation historical import checksum mismatch")
        if authorizations[0].get("allowance") != continuation_plan["allowance"]:
            raise GateError("continuation authorization differs from its frozen prospective allowance")
        if authorizations[0].get("authorization_sha256") != continuation_plan["authorization_sha256"]:
            raise GateError("continuation authorization evidence checksum mismatch")
        process_receipts = [event for event in events if event.get("event") == "coordinator_accounted"]
        receipt_invocations = [event.get("invocation_id") for event in process_receipts]
        unavailable_events = [event for event in events if event.get("event") == "coordinator_accounting_unavailable"]
        unavailable_ids = {event.get("invocation_id") for event in unavailable_events}
        missing_receipts = set(completed_ids) - set(receipt_invocations)
        if (len(set(receipt_invocations)) != len(receipt_invocations)
                or set(receipt_invocations) | unavailable_ids != set(completed_ids)
                or set(receipt_invocations) & unavailable_ids
                or missing_receipts != unavailable_ids
                or (unavailable_ids and state.get("terminal_status") is None)):
            raise GateError("every amended bounded process must have exactly one resource receipt or explicit terminal accounting failure")
        for receipt_event in process_receipts:
            receipt_path = Path(receipt_event.get("receipt_path", ""))
            if not receipt_path.is_file() or sha256_file(receipt_path) != receipt_event.get("receipt_sha256"):
                raise GateError("coordinator resource receipt is missing or hash-mismatched")
            receipt = json.loads(receipt_path.read_text())
            if (receipt.get("invocation_id") != receipt_event.get("invocation_id")
                    or receipt.get("run_id") != receipt_event.get("run_id")
                    or receipt.get("measurement_method") != "RUSAGE_SELF_AND_EXCLUSIVE_WALL"):
                raise GateError("coordinator resource receipt identity/method mismatch")
            _require_receipt_measurements(receipt, receipt_event,
                (("cpu_seconds", "coordinator_cpu_seconds"),
                 ("exclusive_wall_seconds", "coordinator_exclusive_wall_seconds")))
        coord_cpu = sum(float(event["coordinator_cpu_seconds"]) for event in process_receipts)
        coord_wall = sum(float(event["coordinator_exclusive_wall_seconds"]) for event in process_receipts)
        phase_receipts = [event for event in events if event.get("event") == "coordinator_phase"]
        phase_tokens = [event.get("token") for event in phase_receipts]
        if len(set(phase_tokens)) != len(phase_tokens):
            raise GateError("duplicate coordinator phase receipt token")
        for receipt_event in phase_receipts:
            cpu_value, wall_value = receipt_event.get("coordinator_cpu_seconds"), receipt_event.get("coordinator_exclusive_wall_seconds")
            if cpu_value is None or wall_value is None:
                if receipt_event.get("status") != "failed" or state.get("terminal_status") is None:
                    raise GateError("coordinator phase receipt has unavailable resource measurements")
            elif (not math.isfinite(float(cpu_value)) or not math.isfinite(float(wall_value))
                  or float(cpu_value) < 0 or float(wall_value) < 0):
                raise GateError("coordinator phase receipt has invalid resource measurements")
            receipt_path = Path(receipt_event.get("receipt_path", ""))
            if not receipt_path.is_file() or sha256_file(receipt_path) != receipt_event.get("receipt_sha256"):
                raise GateError("coordinator phase receipt is missing or hash-mismatched")
            receipt = json.loads(receipt_path.read_text())
            if (receipt.get("token") != receipt_event.get("token")
                    or receipt.get("phase_id") != receipt_event.get("phase_id")
                    or receipt.get("status") != receipt_event.get("status")):
                raise GateError("coordinator phase receipt identity/method mismatch")
            method = receipt.get("measurement_method")
            if method == "RUSAGE_SELF_RESIDUAL_AND_EXCLUSIVE_WALL_RESIDUAL":
                _require_receipt_measurements(receipt, receipt_event,
                    ("coordinator_peak_rss_bytes",) if cpu_value is None else
                    ("coordinator_cpu_seconds", "coordinator_exclusive_wall_seconds", "coordinator_peak_rss_bytes"))
            elif method == "FRESH_WORKER_RUSAGE_SELF_AND_PROC_VM_HWM_RESIDUAL_WALL":
                if receipt.get("coordinator_memory_scope") != "single_fresh_worker_process":
                    raise GateError("coordinator worker memory scope is not explicit")
                if cpu_value is None:
                    if (receipt_event.get("status") != "failed" or state.get("terminal_status") is None
                            or receipt.get("memory_measurement_status") != "unavailable"
                            or receipt.get("coordinator_peak_rss_bytes") is not None
                            or receipt_event.get("coordinator_peak_rss_bytes") is not None):
                        raise GateError("coordinator worker memory failure is not explicitly terminal")
                else:
                    _require_receipt_measurements(receipt, receipt_event,
                        ("coordinator_cpu_seconds", "coordinator_exclusive_wall_seconds",
                         "coordinator_peak_rss_bytes", "coordinator_proc_vm_hwm_bytes"))
                    vm_hwm = receipt.get("coordinator_proc_vm_hwm_bytes")
                    vm_rss = receipt.get("coordinator_proc_vm_rss_bytes")
                    ru_diagnostic = receipt.get("coordinator_rusage_self_ru_maxrss_diagnostic_bytes")
                    if (type(vm_hwm) is not int or vm_hwm <= 0
                            or vm_hwm > CONTINUATION_MEMORY_BYTES
                            or receipt.get("coordinator_peak_rss_bytes") != vm_hwm
                            or type(vm_rss) is not int or vm_rss <= 0
                            or vm_rss > CONTINUATION_MEMORY_BYTES
                            or (ru_diagnostic is not None
                                and (type(ru_diagnostic) is not int or ru_diagnostic <= 0))
                            or receipt_event.get("coordinator_proc_vm_hwm_bytes") != vm_hwm
                            or receipt_event.get("coordinator_proc_vm_rss_bytes") != vm_rss):
                        raise GateError("fresh-worker VmHWM/VmRSS cap data is invalid")
                    if (receipt.get("memory_measurement_status") != "measured"
                            or type(receipt.get("coordinator_pid_starttime_ticks")) is not int
                            or receipt.get("coordinator_pid_starttime_ticks") <= 0):
                        raise GateError("coordinator worker memory identity/measurement is incomplete")
            else:
                raise GateError("coordinator phase receipt has an unknown measurement method")
            if cpu_value is not None and wall_value is not None:
                coord_cpu += float(cpu_value)
                coord_wall += float(wall_value)
        supervised_events = [event for event in events
                             if event.get("event") == "coordinator_worker_supervised"
                             and event.get("protocol_sha256") == expected_protocol_sha256]
        supervised_tokens = [event.get("token") for event in supervised_events]
        if len(set(supervised_tokens)) != len(supervised_tokens):
            raise GateError("duplicate coordinator supervisor measurement token")
        for event in supervised_events:
            if event.get("status") != "verified":
                if state.get("terminal_status") is None:
                    raise GateError("failed coordinator supervisor measurement is not terminal")
                continue
            coord_cpu += float(event["supervisor_cpu_seconds"])
            coord_wall += float(event["supervisor_exclusive_wall_seconds"])
        if (not math.isclose(coord_cpu, state.get("coordinator_cpu_seconds_charged", -1), rel_tol=1e-12, abs_tol=1e-9)
                or not math.isclose(coord_wall, state.get("coordinator_exclusive_wall_seconds_charged", -1), rel_tol=1e-12, abs_tol=1e-9)):
            raise GateError("coordinator resource counters disagree with immutable receipt events")
        if (coord_cpu > state["max_coordinator_cpu_seconds"]
                or coord_wall > state["max_coordinator_exclusive_wall_seconds"]):
            raise GateError("coordinator overhead allowance exceeded")
        started = state.get("overall_start_monotonic_ns")
        deadline = state.get("overall_deadline_monotonic_ns")
        if (started is None) != (deadline is None) or (started is not None
                and deadline != started + int(state["overall_deadline_seconds"] * 1_000_000_000)):
            raise GateError("overall monotonic deadline state is incomplete or inconsistent")
        start_events = [event for event in events if event.get("event") == "program_started"]
        if started is None:
            if start_events:
                raise GateError("program start event exists without a deadline state")
        elif (len(start_events) != 1 or start_events[0].get("start_monotonic_ns") != started
              or start_events[0].get("deadline_monotonic_ns") != deadline
              or start_events[0].get("boot_id") != state.get("kernel_boot_id")
              or start_events[0].get("deadline_seconds") != state["overall_deadline_seconds"]):
            raise GateError("overall deadline is not bound to its immutable program-start event")
        if started is not None and state.get("kernel_boot_id") != _kernel_boot_id():
            raise GateError("continuation monotonic deadline cannot be verified after a kernel boot change")
        phase_starts = [event for event in events if event.get("event") == "coordinator_phase_started"]
        phase_closes = {event.get("token") for event in phase_receipts}
        active_starts = [event for event in phase_starts if event.get("token") not in phase_closes]
        if len(active_starts) > 1:
            raise GateError("continuation ledger contains overlapping unclosed coordinator phases")
        expected_active = None
        if active_starts:
            start_event = active_starts[0]
            expected_active = {key: start_event.get(key) for key in
                               ("token", "phase_id", "pid", "pid_starttime_ticks",
                                "start_monotonic_ns", "start_cpu_seconds", "boot_id")}
        if state.get("active_coordinator_phase") != expected_active:
            raise GateError("active coordinator phase state disagrees with immutable ledger")
        terminal_events = [event for event in events if event.get("event") == "program_terminal"]
        if len(terminal_events) > 1 or (terminal_events and state.get("terminal_status") != terminal_events[0].get("status")):
            raise GateError("continuation terminal state differs from immutable ledger")
    return events


def _initialize_process_ledger(config: dict) -> None:
    directory = config["ledger_dir"]
    directory.mkdir(parents=True, exist_ok=True)
    lock_fd = os.open(directory / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = directory / "process-budget.json"
        events_path = directory / "process-events.jsonl"
        identity = _process_ledger_identity(config)
        if state_path.exists() or events_path.exists():
            if not state_path.is_file() or not events_path.is_file():
                raise GateError("bounded-process ledger is incomplete; fail closed")
            state = json.loads(state_path.read_text())
            if any(state.get(k) != v for k, v in identity.items()):
                raise GateError("bounded-process lifetime identity/limits changed")
            _verify_process_ledger(directory, state, identity["frozen_protocol_sha256"], config.get("continuation_plan"))
            return
        event = {"event": "created", **identity, "previous_hash": "0" * 64}
        event_hash = sha256_bytes(compact_json(event))
        event["event_sha256"] = event_hash
        write_exclusive(events_path, compact_json(event) + b"\n", 0o600)
        event_count = 1
        if config.get("continuation_plan") is not None:
            continuation = config["continuation_plan"]
            amendment = config["protocol"]["continuation_authorization"]
            event_hash = _process_ledger_event(events_path, {
                "event": "historical_import", "amendment_id": continuation["amendment_id"],
                "history": continuation["history"],
                "history_sha256": sha256_bytes(canonical_json(continuation["history"])),
                "source_artifact_sha256": continuation["history_artifact_sha256"],
                "imported_at_freeze": True,
            }, event_hash)
            event_count += 1
            event_hash = _process_ledger_event(events_path, {
                "event": "amendment_authorized", "amendment_id": continuation["amendment_id"],
                "authorization_artifact_id": amendment["authorization_artifact_id"],
                "authorization_sha256": config["artifacts"][amendment["authorization_artifact_id"]]["sha256"],
                "allowance": continuation["allowance"],
                "prior_declared_cap": continuation["history"]["prior_declared_invocation_cap"],
                "authorized_prospectively": True,
            }, event_hash)
            event_count += 1
            state_caps = {"accounting_scope": "prospective_continuation_only"}
        else:
            state_caps = {}
        state = {**identity, **state_caps, "invocations_reserved": 0, "cpu_seconds_charged": 0.0,
                 "wall_seconds_charged": 0.0, "pending": None, "qualification_status": "preflight_pending",
                 "event_count": event_count, "ledger_head": event_hash}
        if config.get("continuation_plan") is not None:
            state.update({"coordinator_cpu_seconds_charged": 0.0,
                          "coordinator_exclusive_wall_seconds_charged": 0.0,
                          "overall_start_monotonic_ns": None, "overall_deadline_monotonic_ns": None,
                          "kernel_boot_id": None, "terminal_status": None})
        write_exclusive(state_path, canonical_json(state), 0o600)


def freeze_program_protocol(source: Path, destination: Path) -> str:
    raw = source.read_bytes()
    protocol = json.loads(raw)
    config = _validate_bounded_program(protocol)
    if "charged_preflight_continuation" in protocol:
        raise GateError("use admit-charged-program on the existing charged ledger")
    if config["pipeline_descriptor"] is not None:
        requested = config["limits"]["max_address_space_bytes"]
        effective = effective_coordinator_address_space_limit()
        if requested > effective:
            raise GateError(
                f"bounded program requests {requested} bytes of address space, "
                f"above the effective {effective}-byte scientific preflight coordinator ceiling")
        qualification = config["preflight_qualification"]
        spec_artifact = config["artifacts"][qualification["spec_artifact_id"]]
        try:
            spec_bytes = Path(spec_artifact["path"]).read_bytes()
        except OSError as error:
            raise GateError(f"pinned synthetic preflight specification cannot be read: {error}") from error
        if sha256_bytes(spec_bytes) != spec_artifact["sha256"]:
            raise GateError("pinned synthetic preflight specification changed during freeze validation")
        try:
            spec = json.loads(spec_bytes)
            validate_runtime_limits(spec)
        except (ValueError, PreflightError) as error:
            raise GateError(f"pinned synthetic preflight specification has invalid runtime limits: {error}") from error
        expected_bindings = config["preflight_qualification"].get("expected_score_bindings")
        if "runs" in spec:
            declared_runs = spec["runs"]
            if (not isinstance(declared_runs, list)
                    or not isinstance(expected_bindings, list)):
                raise GateError("pinned preflight run matrix must be an ordered array")
            binding_keys = ("run_id", "control_id", "method", "seed")
            if any(not isinstance(row, dict) or any(key not in row for key in binding_keys)
                   for row in declared_runs):
                raise GateError("pinned preflight run matrix has incomplete run/control/method/seed bindings")
            declared_bindings = [{key: row[key] for key in binding_keys} for row in declared_runs]
            if declared_bindings != expected_bindings:
                raise GateError("pinned preflight run matrix differs from the frozen ordered qualification bindings")

        _validate_supplied_preflight_receipt(protocol, config, spec_artifact, spec_bytes, spec)
    if (config["ledger_dir"] / "protocol-successor.json").exists():
        raise GateError("program ledger already has an active successor; use its registered frozen package")
    _initialize_process_ledger(config)
    destination.mkdir(parents=True, exist_ok=False)
    _fsync_directory(destination.parent)
    encoded = canonical_json(protocol)
    digest = sha256_bytes(encoded)
    write_exclusive(destination / "program.json", encoded)
    write_exclusive(destination / "PROGRAM.sha256", f"{digest}  program.json\n".encode())
    _fsync_directory(destination)
    return digest


def _validate_supplied_preflight_receipt(protocol: dict, config: dict,
                                         spec_artifact: dict, spec_bytes: bytes,
                                         spec: dict) -> None:
    """Validate either supported pinned-receipt declaration before freeze writes."""
    admission = protocol.get("admission_preflight")
    explicit = admission is not None
    required = {"preflight_id", "spec_path", "spec_sha256", "receipt_path", "receipt_sha256"}
    if explicit and (not isinstance(admission, dict) or not required.issubset(admission)):
        raise GateError("pinned preflight receipt declaration is incomplete")

    artifacts = list(config["artifacts"].values())
    historical = [item for item in artifacts if item.get("role") == "preflight-receipt"]
    if len(historical) > 1:
        raise GateError("multiple historical preflight-receipt artifacts are ambiguous")
    role_record = historical[0] if historical else None
    if not explicit and role_record is None:
        # Receipt-free protocols are valid: qualification may run after freeze.
        return

    spec_sha = sha256_bytes(spec_bytes)
    spec_path = Path(spec_artifact["path"]).resolve()
    role_path = Path(role_record["path"]).resolve() if role_record is not None else None
    if explicit:
        declared_spec_path = Path(admission["spec_path"]).resolve()
        if declared_spec_path != spec_path or admission["spec_sha256"] != spec_sha:
            raise GateError("pinned preflight receipt spec identity differs from exact frozen spec bytes")
        receipt_path = Path(admission["receipt_path"]).resolve()
        receipt_record = next((item for item in artifacts
                               if item.get("role") in {"admission_preflight_receipt", "preflight-receipt"}
                               and Path(item["path"]).resolve() == receipt_path), None)
        if receipt_record is None or receipt_record["sha256"] != admission["receipt_sha256"]:
            raise GateError("pinned preflight receipt is not a hash-pinned protocol artifact")
        if role_record is not None and (
                receipt_path != role_path or receipt_record["sha256"] != role_record["sha256"]):
            raise GateError("preflight receipt declarations identify different pinned artifacts")
        expected_receipt_sha = admission["receipt_sha256"]
        expected_preflight_id = admission["preflight_id"]
    else:
        receipt_record = role_record
        receipt_path = role_path
        expected_receipt_sha = receipt_record["sha256"]
        expected_preflight_id = spec.get("preflight_id")

    try:
        receipt_bytes = receipt_path.read_bytes()
        receipt = json.loads(receipt_bytes)
    except (OSError, ValueError) as error:
        raise GateError(f"pinned preflight receipt cannot be read: {error}") from error
    if sha256_bytes(receipt_bytes) != expected_receipt_sha:
        raise GateError("pinned preflight receipt hash mismatch")
    if (receipt.get("status") != "passed"
            or receipt.get("preflight_id") != expected_preflight_id
            or receipt.get("spec_sha256") != spec_sha):
        raise GateError("pinned preflight receipt does not attest to the exact pinned spec hash")


_SUCCESSOR_CODE_ROLES = {"pipeline-executable", "pipeline-dependency", "coordinator-entrypoint"}

# Independently recorded identities for the one refused PR #56 package and its
# pre-target refusal. Resource-only succession is intentionally study-specific.
PR56_PREDECESSOR_PROTOCOL_SHA256 = "f8fe5c0e221ca922e96920cc7b1afe75eb600b1cbf239e308082e23a9defbc28"
PR56_RETAINED_REFUSAL_SHA256 = "b64038b2977e5960b692559d18c94b45e6b37717d2fd9a70b017fc88820b7d7a"
PR56_PREVIOUS_ADDRESS_SPACE_BYTES = 3 * 1024 * 1024 * 1024
PR56_SUCCESSOR_ADDRESS_SPACE_BYTES = 512 * 1024 * 1024

# One append-only recovery for the rational-seeded study's pre-target refusal.
# It adds only the resource limits object from the already-passing rehearsal.
RATIONAL_SEEDED_PREDECESSOR_PROTOCOL_SHA256 = "c76ea83695b9bf8a00a36ab72ba1147bfc2982065a4c13b8bbda4a38a4423d25"
RATIONAL_SEEDED_REFUSAL_SHA256 = "22dce9ba4e3dbe0970cafe1696e6ff8d812de76e837621be56805c80f7e17850"
RATIONAL_SEEDED_PREDECESSOR_SPEC_SHA256 = "fa871794acbbf892cb029e88bab617e798a1564a235c15f33294a39264a5620b"
RATIONAL_SEEDED_LIMITS_SOURCE_SHA256 = "f8076b6c5568fada8d4998010890725c042fc81ffac2d7197f10851c015ae1fd"
RATIONAL_SEEDED_PROGRAM_ID = "rational-seeded-fixed-budget-202611"
RATIONAL_SEEDED_LIMITS = {
    "address_space_bytes": 536870912,
    "cpu_seconds": 8,
    "output_bytes": 8388608,
    "wall_seconds": 20,
}


def _successor_projection(protocol: dict) -> dict:
    """Remove only source-version and pinned software identity fields."""
    projection = copy.deepcopy(protocol)
    projection["source_commit"] = "<source-commit>"
    projection["protocol_id"] = "<protocol-version>"
    for artifact in projection.get("artifacts", []):
        if artifact.get("role") in _SUCCESSOR_CODE_ROLES:
            artifact["path"] = "<pinned-software-path>"
            artifact["sha256"] = "<pinned-software-sha256>"
    continuation = projection.get("continuation_authorization")
    if isinstance(continuation, dict) and continuation.get("schema") == 2:
        if continuation.get("coordinator_supervisor_artifact_id") == "source-supervisor":
            projection["artifacts"] = [item for item in projection.get("artifacts", [])
                                        if item.get("id") != "source-supervisor"]
        continuation["schema"] = 1
        continuation.pop("coordinator_supervisor_artifact_id", None)
    projection["artifacts"] = sorted(projection.get("artifacts", []), key=lambda item: item.get("id", ""))
    return projection


def _validate_protocol_successor(predecessor: dict, successor: dict,
                                 predecessor_config: dict, successor_config: dict,
                                 resource_reduction: dict | None = None,
                                 preflight_limits_recovery: dict | None = None) -> str:
    """Require a pre-execution, software-identity-only protocol successor."""
    if predecessor_config["program_id"] != successor_config["program_id"]:
        raise GateError("protocol successor must retain the same persistent program identity")
    if predecessor_config["ledger_dir"] != successor_config["ledger_dir"]:
        raise GateError("protocol successor must retain the canonical lifetime ledger")
    if not isinstance(predecessor.get("source_commit"), str) or not isinstance(successor.get("source_commit"), str):
        raise GateError("protocol successor source commit identity is missing")
    if predecessor["source_commit"] == successor["source_commit"]:
        raise GateError("protocol successor must pin the repaired source commit")
    if predecessor.get("protocol_id") == successor.get("protocol_id"):
        raise GateError("protocol successor must use a new protocol version identity")

    previous_amendment = predecessor.get("continuation_authorization")
    next_amendment = successor.get("continuation_authorization")
    if isinstance(previous_amendment, dict):
        if (previous_amendment.get("schema") != 1 or not isinstance(next_amendment, dict)
                or next_amendment.get("schema") != 2
                or next_amendment.get("coordinator_supervisor_artifact_id") != "source-supervisor"):
            raise GateError("continuation protocol successor must add the qualified supervisor binding")

    old_artifacts = {item["id"]: item for item in predecessor.get("artifacts", [])}
    new_artifacts = {item["id"]: item for item in successor.get("artifacts", [])}
    added = set(new_artifacts) - set(old_artifacts)
    removed = set(old_artifacts) - set(new_artifacts)
    if removed or (added and added != {"source-supervisor"}):
        raise GateError("protocol successor may add only the qualified coordinator supervisor identity")
    if added:
        extra = new_artifacts["source-supervisor"]
        if extra.get("role") != "coordinator-entrypoint":
            raise GateError("the new supervisor binding must be a coordinator entrypoint")

    if resource_reduction is not None and preflight_limits_recovery is not None:
        raise GateError("a protocol successor cannot combine independent amendments")
    if resource_reduction is None and preflight_limits_recovery is None:
        if _successor_projection(predecessor) != _successor_projection(successor):
            raise GateError("protocol successor changes frozen science, data, phase plan, criteria, or resource limits")
    elif resource_reduction is not None:
        _validate_resource_reduction(predecessor, successor, resource_reduction,
                                     predecessor_config["program_id"],
                                     sha256_bytes(canonical_json(predecessor)))
    else:
        _validate_preflight_limits_recovery(
            predecessor, successor, preflight_limits_recovery,
            predecessor_config["program_id"],
            sha256_bytes(canonical_json(predecessor)))
    compatibility = sha256_bytes(canonical_json(_successor_projection(predecessor)))
    return compatibility


def _validate_resource_reduction(predecessor: dict, successor: dict, amendment: dict,
                                 program_id: str, predecessor_sha256: str) -> None:
    """Allow a single address-space reduction backed by the preserved refusal."""
    required = {"kind", "refusal_path", "refusal_sha256", "previous_bytes", "requested_bytes",
                "predecessor_sha256"}
    if not isinstance(amendment, dict) or set(amendment) != required or amendment.get("kind") != "address_space_reduction":
        raise GateError("resource-only successor amendment is incomplete")
    if program_id != "constant-folding-screen-pr56":
        raise GateError("resource-only successor is authorized only for the refused PR #56 study")
    if (predecessor_sha256 != PR56_PREDECESSOR_PROTOCOL_SHA256
            or amendment.get("predecessor_sha256") != PR56_PREDECESSOR_PROTOCOL_SHA256):
        raise GateError("resource-only successor predecessor is not the independently recorded PR #56 package")
    refusal_path = Path(amendment["refusal_path"]).resolve()
    try:
        refusal = refusal_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise GateError("resource-only successor refusal record is unavailable") from error
    if (sha256_file(refusal_path) != amendment["refusal_sha256"]
            or amendment["refusal_sha256"] != PR56_RETAINED_REFUSAL_SHA256):
        raise GateError("resource-only successor refusal record hash changed")
    old_limit = predecessor.get("limits", {}).get("max_address_space_bytes")
    new_limit = successor.get("limits", {}).get("max_address_space_bytes")
    if (old_limit != amendment["previous_bytes"] or new_limit != amendment["requested_bytes"]
            or not isinstance(old_limit, int) or isinstance(old_limit, bool)
            or not isinstance(new_limit, int) or isinstance(new_limit, bool)
            or old_limit != PR56_PREVIOUS_ADDRESS_SPACE_BYTES
            or new_limit != PR56_SUCCESSOR_ADDRESS_SPACE_BYTES):
        raise GateError("resource-only successor must reduce the approved 3 GiB limit exactly to 512 MiB")
    required_evidence = (
        "No D7 target run started",
        amendment["predecessor_sha256"],
        f"max_address_space_bytes={old_limit}",
        "effective inherited address-space ceiling is 536870912 bytes",
        "launched no worker",
        "no pending reservation",
    )
    if any(marker not in refusal for marker in required_evidence):
        raise GateError("resource-only successor is not backed by the recorded pre-target refusal")
    adjusted = copy.deepcopy(successor)
    adjusted["protocol_id"] = predecessor["protocol_id"]
    adjusted["source_commit"] = predecessor["source_commit"]
    adjusted["limits"]["max_address_space_bytes"] = old_limit
    if predecessor != adjusted:
        raise GateError("resource-only successor changes frozen settings or pinned benchmark artifacts")


def _resource_reduction_from_event(event: dict | None) -> dict | None:
    if event is None or event.get("amendment_kind") is None:
        return None
    if event.get("amendment_kind") != "address_space_reduction":
        raise GateError("unknown bounded-program successor amendment kind")
    return {
        "kind": event["amendment_kind"],
        "refusal_path": event.get("refusal_path"),
        "refusal_sha256": event.get("refusal_sha256"),
        "previous_bytes": event.get("previous_address_space_bytes"),
        "requested_bytes": event.get("requested_address_space_bytes"),
        "predecessor_sha256": event.get("predecessor_protocol_sha256"),
    }


def _preflight_limits_recovery_from_event(event: dict | None) -> dict | None:
    if event is None or event.get("amendment_kind") is None:
        return None
    if event.get("amendment_kind") != "rational_seeded_preflight_limits":
        raise GateError("unknown bounded-program successor amendment kind")
    return {
        "kind": "rational_seeded_preflight_limits",
        "refusal_path": event.get("refusal_path"),
        "refusal_sha256": event.get("refusal_sha256"),
        "limits_source_path": event.get("limits_source_path"),
        "limits_source_sha256": event.get("limits_source_sha256"),
        "predecessor_sha256": event.get("predecessor_protocol_sha256"),
        "predecessor_spec_sha256": event.get("predecessor_spec_sha256"),
        "successor_spec_sha256": event.get("successor_spec_sha256"),
    }


def _same_json_value_with_types(left: object, right: object) -> bool:
    """Compare decoded JSON values without treating bool/int/float as aliases."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return (left.keys() == right.keys()
                and all(_same_json_value_with_types(left[key], right[key]) for key in left))
    if isinstance(left, list):
        return (len(left) == len(right)
                and all(_same_json_value_with_types(a, b) for a, b in zip(left, right)))
    return left == right


def _successor_amendments_from_event(event: dict) -> tuple[dict | None, dict | None]:
    kind = event.get("amendment_kind")
    if kind is None:
        return None, None
    if kind == "address_space_reduction":
        return _resource_reduction_from_event(event), None
    if kind == "rational_seeded_preflight_limits":
        return None, _preflight_limits_recovery_from_event(event)
    raise GateError("unknown bounded-program successor amendment kind")


def _validate_preflight_limits_recovery(predecessor: dict, successor: dict, amendment: dict,
                                        program_id: str, predecessor_sha256: str) -> None:
    required = {"kind", "refusal_path", "refusal_sha256", "limits_source_path",
                "limits_source_sha256", "predecessor_sha256", "predecessor_spec_sha256",
                "successor_spec_sha256"}
    if (not isinstance(amendment, dict) or set(amendment) != required
            or amendment.get("kind") != "rational_seeded_preflight_limits"):
        raise GateError("rational-seeded preflight-limits successor evidence is incomplete")
    if (program_id != RATIONAL_SEEDED_PROGRAM_ID
            or predecessor_sha256 != RATIONAL_SEEDED_PREDECESSOR_PROTOCOL_SHA256
            or amendment.get("predecessor_sha256") != RATIONAL_SEEDED_PREDECESSOR_PROTOCOL_SHA256):
        raise GateError("preflight-limits recovery is restricted to the retained rational-seeded predecessor")

    def read_pinned(path_value: object, expected_sha: str, label: str) -> tuple[Path, bytes]:
        if not isinstance(path_value, str):
            raise GateError(f"rational-seeded {label} path is missing")
        path = Path(path_value).resolve()
        try:
            raw = path.read_bytes()
        except OSError as error:
            raise GateError(f"rational-seeded {label} is unavailable") from error
        if sha256_bytes(raw) != expected_sha:
            raise GateError(f"rational-seeded {label} hash changed")
        return path, raw

    _, refusal_bytes = read_pinned(
        amendment["refusal_path"], RATIONAL_SEEDED_REFUSAL_SHA256, "retained refusal")
    if amendment.get("refusal_sha256") != RATIONAL_SEEDED_REFUSAL_SHA256:
        raise GateError("rational-seeded refusal identity is not the retained pre-target refusal")
    refusal = refusal_bytes.decode("utf-8", errors="strict")
    required_refusal_markers = (
        "No bounded stage was launched and no target run started.",
        RATIONAL_SEEDED_PREDECESSOR_PROTOCOL_SHA256,
        "0 invocations reserved, 0 CPU seconds charged, 0 wall seconds charged",
        "no pending reservation",
        "only ledger event is creation",
    )
    if any(marker not in refusal for marker in required_refusal_markers):
        raise GateError("retained rational-seeded refusal does not establish an unused pre-target ledger")

    _, limits_bytes = read_pinned(
        amendment["limits_source_path"], RATIONAL_SEEDED_LIMITS_SOURCE_SHA256,
        "passing rehearsal limits source")
    if amendment.get("limits_source_sha256") != RATIONAL_SEEDED_LIMITS_SOURCE_SHA256:
        raise GateError("rational-seeded limits source identity is not the passing rehearsal")
    try:
        limits_source = json.loads(limits_bytes)
    except (ValueError, UnicodeDecodeError) as error:
        raise GateError("passing rehearsal limits source is malformed") from error
    limits = limits_source.get("limits") if isinstance(limits_source, dict) else None
    if not _same_json_value_with_types(limits, RATIONAL_SEEDED_LIMITS):
        raise GateError("passing rehearsal limits differ from the recorded four-value authorization")
    authorized_limits = predecessor.get("limits", {})
    authorized_pairs = (
        ("address_space_bytes", "max_address_space_bytes"),
        ("cpu_seconds", "max_cpu_seconds"),
        ("wall_seconds", "max_wall_seconds"),
        ("output_bytes", "max_output_bytes"),
    )
    if any(limits[source] > authorized_limits.get(target, -1)
           for source, target in authorized_pairs):
        raise GateError("passing rehearsal limits exceed the original bounded-program authorization")

    qualification = predecessor.get("preflight_qualification")
    if not isinstance(qualification, dict):
        raise GateError("rational-seeded predecessor lacks a pinned preflight specification")
    spec_id = qualification.get("spec_artifact_id")
    predecessor_artifacts = {item.get("id"): item for item in predecessor.get("artifacts", [])}
    successor_artifacts = {item.get("id"): item for item in successor.get("artifacts", [])}
    old_artifact, new_artifact = predecessor_artifacts.get(spec_id), successor_artifacts.get(spec_id)
    if (spec_id != "preflight-spec" or not isinstance(old_artifact, dict)
            or not isinstance(new_artifact, dict) or old_artifact.get("role") != "preflight-spec"
            or new_artifact.get("role") != "preflight-spec"):
        raise GateError("rational-seeded successor must retain its pinned preflight-spec artifact")
    if old_artifact.get("sha256") != RATIONAL_SEEDED_PREDECESSOR_SPEC_SHA256:
        raise GateError("rational-seeded predecessor specification identity is not the refused package")
    _, old_spec_bytes = read_pinned(old_artifact.get("path"), RATIONAL_SEEDED_PREDECESSOR_SPEC_SHA256,
                                   "refused preflight specification")
    _, candidate_bytes = read_pinned(
        new_artifact.get("path"), amendment["successor_spec_sha256"], "successor preflight specification")
    if amendment.get("predecessor_spec_sha256") != RATIONAL_SEEDED_PREDECESSOR_SPEC_SHA256:
        raise GateError("rational-seeded refused specification hash is not the retained package identity")
    try:
        old_spec, candidate_spec = json.loads(old_spec_bytes), json.loads(candidate_bytes)
    except (ValueError, UnicodeDecodeError) as error:
        raise GateError("rational-seeded preflight specification is malformed") from error
    if "limits" in old_spec:
        raise GateError("rational-seeded predecessor already contains preflight limits")
    expected_spec = dict(old_spec)
    expected_spec["limits"] = RATIONAL_SEEDED_LIMITS
    try:
        validate_runtime_limits(candidate_spec)
    except (PreflightError, TypeError, ValueError) as error:
        raise GateError(f"successor preflight specification has invalid runtime limits: {error}") from error
    if not _same_json_value_with_types(candidate_spec, expected_spec):
        raise GateError("rational-seeded recovery may add only the four limits from the passing rehearsal")
    if (new_artifact.get("id") != old_artifact.get("id")
            or new_artifact.get("role") != old_artifact.get("role")):
        raise GateError("rational-seeded recovery must preserve the preflight-spec artifact identity")

    # After restoring only the corrected preflight artifact and version metadata,
    # every protocol field, including each executable and software pin, must match.
    adjusted = copy.deepcopy(successor)
    adjusted["protocol_id"] = predecessor["protocol_id"]
    adjusted["source_commit"] = predecessor["source_commit"]
    for artifact in adjusted.get("artifacts", []):
        if artifact.get("id") == spec_id:
            artifact["path"] = old_artifact["path"]
            artifact["sha256"] = old_artifact["sha256"]
            break
    if not _same_json_value_with_types(predecessor, adjusted):
        raise GateError("rational-seeded preflight recovery changes fields beyond the limits-only specification correction")


def _ensure_unstarted_ledger(state: dict, events: list[dict]) -> None:
    allowed_events = ["created"]
    if state.get("accounting_scope") == "prospective_continuation_only":
        allowed_events.extend(["historical_import", "amendment_authorized"])
    if [event.get("event") for event in events] != allowed_events:
        raise GateError("protocol succession is allowed only before any admission or execution event")
    if (state.get("invocations_reserved") != 0 or state.get("pending") is not None
            or state.get("qualification_status") != "preflight_pending"
            or state.get("active_coordinator_phase") is not None
            or state.get("terminal_status") is not None
            or state.get("overall_start_monotonic_ns") is not None
            or state.get("overall_deadline_monotonic_ns") is not None
            or state.get("cpu_seconds_charged") != 0
            or state.get("wall_seconds_charged") != 0
            or state.get("coordinator_cpu_seconds_charged", 0) != 0
            or state.get("coordinator_exclusive_wall_seconds_charged", 0) != 0):
        raise GateError("protocol succession requires an unused ledger with no active or reserved phase")


def _verify_unstarted_predecessor(state: dict, events: list[dict], config: dict,
                                  protocol_sha256: str) -> None:
    """Verify the complete pre-execution ledger prefix before successor recovery."""
    _ensure_unstarted_ledger(state, events)
    if (not events or state.get("event_count") != len(events)
            or state.get("ledger_head") != events[-1].get("event_sha256")):
        raise GateError("predecessor ledger prefix does not match its state cache")
    plan = config.get("continuation_plan")
    identity = _process_ledger_identity({
        "budget": config["budget"], "program_id": config["program_id"],
        "frozen_protocol_sha256": protocol_sha256, "continuation_plan": plan,
    })
    if any(state.get(key) != value for key, value in identity.items()):
        raise GateError("predecessor ledger identity differs from its frozen protocol")
    if events[0].get("event") != "created" or any(events[0].get(key) != value for key, value in identity.items()):
        raise GateError("predecessor ledger creation identity is invalid")
    if plan is not None:
        imports = [event for event in events if event.get("event") == "historical_import"]
        authorizations = [event for event in events if event.get("event") == "amendment_authorized"]
        if (len(imports) != 1 or len(authorizations) != 1
                or imports[0].get("history") != plan["history"]
                or imports[0].get("history_sha256") != sha256_bytes(canonical_json(plan["history"]))
                or imports[0].get("source_artifact_sha256") != plan["history_artifact_sha256"]
                or authorizations[0].get("allowance") != plan["allowance"]
                or authorizations[0].get("authorization_sha256") != plan["authorization_sha256"]):
            raise GateError("predecessor authorization/history events do not match the frozen amendment")


def _atomic_write_successor_record(path: Path, event: dict) -> None:
    encoded = canonical_json(event)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    write_exclusive(temporary, encoded, 0o600)
    try:
        os.link(temporary, path)
        _fsync_directory(path.parent)
    except FileExistsError:
        if path.read_bytes() != encoded:
            raise GateError("an incompatible protocol successor record already exists")
    finally:
        temporary.unlink(missing_ok=True)
        _fsync_directory(path.parent)


def _write_successor_package(destination: Path, protocol: dict, digest: str, event: dict,
                             generated_artifacts: dict[str, bytes] | None = None) -> None:
    generated_artifacts = generated_artifacts or {}
    if destination.exists():
        try:
            current, current_sha = _read_frozen_program_unchecked(destination)
            current_record = json.loads((destination / "SUCCESSOR.json").read_text())
        except (OSError, json.JSONDecodeError, GateError) as error:
            raise GateError("existing successor package is incomplete; preserve it and choose a new evidence path") from error
        if current_sha != digest or current_record != event:
            raise GateError("successor evidence path already contains a different immutable package")
        artifacts = {item["id"]: item for item in protocol.get("artifacts", [])}
        for artifact_id, content in generated_artifacts.items():
            artifact = artifacts.get(artifact_id)
            path = Path(artifact["path"]) if artifact else Path()
            if (artifact is None or not path.is_file() or path.read_bytes() != content
                    or sha256_file(path) != artifact.get("sha256")):
                raise GateError("successor package-owned run manifest is missing or changed")
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{destination.name}.staging-", dir=destination.parent))
    try:
        write_exclusive(staging / "program.json", canonical_json(protocol))
        write_exclusive(staging / "PROGRAM.sha256", f"{digest}  program.json\n".encode("ascii"))
        write_exclusive(staging / "SUCCESSOR.json", canonical_json(event))
        if generated_artifacts:
            inputs = staging / "inputs"
            inputs.mkdir()
            for artifact_id, content in generated_artifacts.items():
                write_exclusive(inputs / f"{artifact_id}.json", content)
        _fsync_directory(staging)
        os.rename(staging, destination)
        _fsync_directory(destination.parent)
    except BaseException:
        if staging.exists():
            for item in staging.iterdir():
                item.unlink()
            staging.rmdir()
        raise


def _read_frozen_program_unchecked(directory: Path) -> tuple[dict, str]:
    raw = (directory / "program.json").read_bytes()
    digest = sha256_bytes(raw)
    marker = (directory / "PROGRAM.sha256").read_text(encoding="ascii").split()
    if marker != [digest, "program.json"]:
        raise GateError("bounded-program protocol checksum mismatch")
    protocol = json.loads(raw)
    return protocol, digest


def _check_charged_prefix(state: dict, events: list[dict]) -> None:
    if ([e.get("event") for e in events] != ["created", "reserved", "completed"]
            or events[-1]["event_sha256"] != missed_law.HEAD
            or state.get("ledger_head") != missed_law.HEAD or state.get("event_count") != 3
            or state.get("frozen_protocol_sha256") != missed_law.PREDECESSOR
            or state.get("qualification_status") != "preflight_pending"
            or state.get("invocations_reserved") != 1 or state.get("pending") is not None
            or state.get("cpu_seconds_charged") != events[-1]["charged_cpu_seconds"]
            or state.get("wall_seconds_charged") != events[-1]["charged_wall_seconds"]
            or any(state.get(k) != v for k, v in events[0].items()
                   if k not in {"event", "previous_hash", "event_sha256"})):
        raise GateError("charged predecessor state differs from the reviewed ledger head or charge")


def _charged_event(directory: Path, protocol: dict, digest: str) -> dict:
    event = {"event": "charged_preflight_admitted", "event_index": 3,
             "previous_hash": missed_law.HEAD, "protocol_sha256": digest,
             "successor_protocol_sha256": digest, "successor_program_dir": str(directory.resolve()),
             "evidence": protocol["charged_preflight_continuation"]}
    event["event_sha256"] = sha256_bytes(compact_json(event))
    return event


def _check_charged_package(directory: Path, config: dict, digest: str,
                           *, activate: bool = False) -> None:
    def validate_destination() -> None:
        # A committed admission event does not make a damaged local package
        # safe to treat as a successful retry or use for cache recovery.
        try:
            admitted_protocol, admitted_digest = _read_frozen_program_unchecked(directory)
        except (OSError, UnicodeError, json.JSONDecodeError, GateError) as error:
            raise GateError("charged continuation destination package is missing or invalid") from error
        if admitted_digest != digest or admitted_protocol != config["protocol"]:
            raise GateError("charged continuation destination package differs from the admitted protocol")

    # Initial admission creates the destination below. Existing destinations
    # are checked before any ledger interaction; newly created ones are checked
    # immediately after the atomic package write.
    if directory.exists():
        validate_destination()
    ledger = config["ledger_dir"]
    event = _charged_event(directory, config["protocol"], digest)
    with (ledger / "process-budget.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads((ledger / "process-budget.json").read_bytes())
        events = _read_process_ledger_events(ledger)
        record = ledger / "protocol-successor.json"
        if not record.exists():
            if not activate:
                raise GateError("charged continuation has not been admitted")
            _verify_process_ledger(ledger, state, missed_law.PREDECESSOR)
            _check_charged_prefix(state, events)
            _write_successor_package(directory, config["protocol"], digest, event)
            validate_destination()
            _atomic_write_successor_record(record, event)
            events = _read_process_ledger_events(ledger)
        if (len(events) < 4 or events[3] != event
                or json.loads((directory / "SUCCESSOR.json").read_bytes()) != event):
            raise GateError("charged admission conflicts with the registered successor or package")
        # Recheck under the ledger lock immediately before cache repair/return.
        validate_destination()
        # A committed event is authoritative after interruption before the cache rename.
        if state.get("frozen_protocol_sha256") == missed_law.PREDECESSOR:
            if len(events) != 4:
                raise GateError("cannot recover a stale charged predecessor cache after execution")
            _check_charged_prefix(state, events[:3])
            state.update(frozen_protocol_sha256=digest, qualification_status="saved_evidence_accepted",
                         ledger_head=event["event_sha256"], event_count=4)
            _replace_process_budget(ledger, state)
        _verify_process_ledger(ledger, state, digest)


def charged_program_protocol(predecessor_dir: Path, adapter: Path, destination: Path | None,
                             reviewed_sha256: str | None = None, proposal: Path | None = None) -> str:
    protocol = missed_law.make_protocol(predecessor_dir, adapter)
    config = _validate_bounded_program(protocol)
    if config["limits"]["max_address_space_bytes"] > effective_coordinator_address_space_limit():
        raise GateError("charged continuation exceeds the effective coordinator memory ceiling")
    digest = sha256_bytes(canonical_json(protocol))
    if proposal is not None:
        write_exclusive(proposal, canonical_json(protocol))
    if destination is not None:
        if reviewed_sha256 != digest:
            raise GateError("charged successor differs from the reviewed protocol SHA256")
        _check_charged_package(destination, config, digest, activate=True)
    return digest


def _successor_policy() -> dict:
    raw = SUCCESSOR_POLICY_PATH.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SUCCESSOR_POLICY_SHA256:
        raise GateError("successor-admission policy checksum mismatch")
    policy = json.loads(raw)
    if policy.get("predecessor_event_chain_head") != SUCCESSOR_PREDECESSOR_EVENT_CHAIN_HEAD:
        raise GateError("successor policy predecessor ledger-head pin changed")
    proposal = SUCCESSOR_STUDY / "plan/SUCCESSOR_PROPOSAL.json"
    if (sha256_file(proposal) != policy.get("proposal_sha256")
            or policy.get("proposal_sha256") != SUCCESSOR_PROPOSAL_SHA256):
        raise GateError("reviewed successor proposal bytes changed")
    predecessor_protocol = SUCCESSOR_STUDY / "inputs/predecessor-continuation-program.json"
    predecessor_record = SUCCESSOR_STUDY / "inputs/predecessor-admission-record.json"
    if (sha256_file(predecessor_protocol) != policy.get("predecessor_protocol_artifact_sha256")
            or policy.get("predecessor_protocol_artifact_sha256") != policy.get("predecessor_protocol_sha256")
            or sha256_file(predecessor_record) != policy.get("predecessor_admission_record_sha256")):
        raise GateError("archived predecessor protocol or admission record changed")
    return policy


def _verify_successor_predecessor_receipts(ledger: Path, state: dict, events: list[dict],
                                           policy: dict) -> list[dict]:
    """Reconcile every one of the seven completed calls with pinned receipt bytes."""
    expected = {item["run_id"]: item for item in policy["expected_completed_receipts"]}
    completions = [event for event in events if event.get("event") == "completed"]
    if len(completions) != len(expected) or {event.get("run_id") for event in completions} != set(expected):
        raise GateError("predecessor ledger must contain exactly the seven reviewed completed receipts")
    reservation_events = [event for event in events if event.get("event") == "reserved"]
    reservations = {event.get("invocation_id"): event for event in reservation_events}
    if (len(reservation_events) != 7 or len(reservations) != 7
            or any(event.get("invocation_id") not in reservations for event in completions)):
        raise GateError("predecessor reservations do not pair one-to-one with the seven receipts")
    archive = SUCCESSOR_STUDY.parent / "missed_law_search_diagnosis_20261206/revision_03/outputs/receipts"
    bindings = []
    for event in completions:
        run_id = event["run_id"]
        item = expected[run_id]
        archive_name = "preflight-runner-receipt.json" if run_id == "preflight-runner" else f"{run_id}.json"
        archive_path = archive / archive_name
        if sha256_file(archive_path) != item["receipt_sha256"]:
            raise GateError(f"pinned predecessor receipt bytes changed: {archive_name}")
        if (event.get("stage_id", item["stage_id"]) != item["stage_id"] or event.get("status") != item["status"]
                or event.get("receipt_sha256") != item["receipt_sha256"]
                or event.get("charged_cpu_seconds") != item["charged_cpu_seconds"]
                or event.get("charged_wall_seconds") != item["charged_wall_seconds"]):
            raise GateError(f"predecessor ledger receipt/stage/charge mismatch for {run_id}")
        receipt_path = Path(event.get("receipt_path", ""))
        if not receipt_path.is_file() or sha256_file(receipt_path) != item["receipt_sha256"]:
            raise GateError(f"live predecessor receipt bytes missing or changed for {run_id}")
        receipt = json.loads(receipt_path.read_bytes())
        if (receipt.get("run_id") != run_id or receipt.get("stage_id") != item["stage_id"]
                or receipt.get("status") != item["status"]
                or receipt.get("charged_cpu_seconds") != item["charged_cpu_seconds"]
                or receipt.get("charged_wall_seconds") != item["charged_wall_seconds"]
                or receipt.get("invocation_id") != event.get("invocation_id")):
            raise GateError(f"receipt payload does not match its ledger event for {run_id}")
        expected_protocol = (policy["predecessor_base_protocol_sha256"] if run_id == "preflight-runner"
                             else policy["predecessor_protocol_sha256"])
        if event.get("protocol_sha256") != expected_protocol:
            raise GateError(f"predecessor receipt protocol mismatch for {run_id}")
        reservation = reservations[event["invocation_id"]]
        if (reservation.get("run_id") != run_id
                or reservation.get("stage_id", item["stage_id"]) != item["stage_id"]
                or reservation.get("protocol_sha256") != expected_protocol):
            raise GateError(f"predecessor reservation identity mismatch for {run_id}")
        bindings.append({"run_id": run_id, "stage_id": item["stage_id"], "status": item["status"],
                         "receipt_sha256": item["receipt_sha256"],
                         "charged_cpu_seconds": item["charged_cpu_seconds"],
                         "charged_wall_seconds": item["charged_wall_seconds"],
                         "invocation_id": event["invocation_id"]})
    bindings.sort(key=lambda binding: binding["run_id"])
    cpu = sum(item["charged_cpu_seconds"] for item in bindings)
    wall = sum(item["charged_wall_seconds"] for item in bindings)
    if (state.get("max_lifetime_invocations") != policy["expected_predecessor_lifetime_invocation_cap"]
            or state.get("invocations_reserved") != 7 or state.get("pending") is not None
            or not math.isclose(cpu, 723.270748, rel_tol=0, abs_tol=1e-12)
            or not math.isclose(wall, 723.4578214000212, rel_tol=0, abs_tol=1e-12)
            or not math.isclose(state.get("cpu_seconds_charged", -1), cpu, rel_tol=0, abs_tol=1e-9)
            or not math.isclose(state.get("wall_seconds_charged", -1), wall, rel_tol=0, abs_tol=1e-9)):
        raise GateError("predecessor lifetime count, unresolved reservation, or aggregate charges differ")
    if (cpu + policy["successor_cpu_reservation_seconds"] > policy["lifetime_cpu_cap_seconds"]
            or wall + policy["successor_wall_reservation_seconds"] > policy["lifetime_wall_cap_seconds"]
            or state["invocations_reserved"] + 9 > policy["successor_lifetime_invocation_cap"]):
        raise GateError("successor reservation would exhaust a lifetime resource cap")
    return bindings


def _make_successor_campaign_protocol(predecessor: dict, policy: dict, ledger_head: str,
                                      receipt_bindings: list[dict], destination: Path
                                      ) -> tuple[dict, dict[str, bytes]]:
    protocol = copy.deepcopy(predecessor)
    if (protocol.get("protocol_id") != "missed-law-search-diagnosis-20261206-v1-qualified-r02"
            or protocol.get("limits", {}).get("max_invocations") != 9
            or [run.get("run_id") for run in protocol.get("runs", [])] != policy["successor_run_order"]
            or [run_id for phase in protocol.get("phase_plan", []) for run_id in phase["run_ids"]]
            != policy["successor_run_order"]):
        raise GateError("predecessor protocol does not contain the exact frozen nine-slot campaign")
    protocol["protocol_id"] = "missed-law-search-diagnosis-20261206-v1-successor-r01"
    # Keep the saved qualification binding for protocol validation. The
    # successor marker below makes repeated task/seed IDs new executions.
    gate_artifact = next((artifact for artifact in protocol["artifacts"]
                          if artifact.get("id") == "execution-gate"), None)
    if gate_artifact is None:
        raise GateError("predecessor protocol lacks its pinned execution gate")
    gate_artifact.update(path=str(Path(__file__).resolve()), sha256=sha256_file(Path(__file__).resolve()))
    protocol["program_budget"]["max_lifetime_invocations"] = policy["successor_lifetime_invocation_cap"]
    if (protocol["program_budget"].get("max_lifetime_cpu_seconds") != policy["lifetime_cpu_cap_seconds"]
            or protocol["program_budget"].get("max_lifetime_wall_seconds") != policy["lifetime_wall_cap_seconds"]):
        raise GateError("successor must preserve the existing 1,800-second lifetime CPU/wall caps")
    protocol["limits"].update(max_invocations=9,
                              max_total_cpu_seconds=policy["successor_cpu_reservation_seconds"],
                              max_total_wall_seconds=policy["successor_wall_reservation_seconds"])
    for run in protocol["runs"]:
        run["max_supervisor_cpu_seconds"] = 8
    generated_artifacts: dict[str, bytes] = {}
    capture_paths = {}
    artifact_by_id = {artifact["id"]: artifact for artifact in protocol["artifacts"]}
    for run_id in policy["successor_run_order"][:6]:
        run = next(item for item in protocol["runs"] if item["run_id"] == run_id)
        manifest_binding = run["slot_bindings"].get("run_manifest")
        if not isinstance(manifest_binding, dict) or manifest_binding.get("kind") != "artifact":
            raise GateError(f"successor search {run_id} has no pinned run manifest")
        artifact = artifact_by_id.get(manifest_binding.get("artifact_id"))
        if artifact is None or artifact.get("role") != "run-config":
            raise GateError(f"successor search {run_id} does not bind its frozen run configuration")
        source_path = Path(artifact["path"])
        if not source_path.is_file():
            source_path = (SUCCESSOR_STUDY.parent
                           / "missed_law_search_diagnosis_20261206/plan/run-configs"
                           / f"{run_id}.json")
        if not source_path.is_file() or sha256_file(source_path) != artifact["sha256"]:
            raise GateError(f"frozen run manifest bytes are unavailable or changed for {run_id}")
        source_manifest = json.loads(source_path.read_bytes())
        if len(source_manifest.get("runs", [])) != 1 or source_manifest["runs"][0].get("run_id") != run_id:
            raise GateError(f"frozen run manifest does not identify {run_id}")
        capture_dir = destination / "runs" / run_id / "capture"
        trace_path = capture_dir / "trace.jsonl"
        snapshots_path = capture_dir / "snapshots.jsonl"
        run_record = source_manifest["runs"][0]
        run_record["capture"] = {"trace_path": str(trace_path.resolve()),
                                  "snapshot_path": str(snapshots_path.resolve())}
        config_rel = Path("inputs") / f"{artifact['id']}.json"
        config_path = (destination / config_rel).resolve()
        artifact["path"] = str(config_path)
        artifact["sha256"] = sha256_bytes(canonical_json(source_manifest))
        generated_artifacts[artifact["id"]] = canonical_json(source_manifest)
        capture_paths[run_id] = {
            "trace": str(trace_path.resolve()),
            "snapshots": str(snapshots_path.resolve()),
            "snapshot_commits": str((capture_dir / "snapshot-commits.jsonl").resolve()),
            "latest": str((capture_dir / "latest.json").resolve()),
            "candidate_export": str((destination / "runs" / run_id / "outputs" / "candidate_outputs.json").resolve()),
        }
    protocol["successor_campaign_admission"] = {
        "proposal_sha256": policy["proposal_sha256"],
        "admission_policy_sha256": SUCCESSOR_POLICY_SHA256,
        "predecessor_protocol_sha256": policy["predecessor_protocol_sha256"],
        "predecessor_event_chain_head": ledger_head,
        "predecessor_receipts": receipt_bindings,
        "invocation_cap_amendment": {"from": 13, "to": 16},
        "run_order": policy["successor_run_order"],
        "reservation": {"cpu_seconds": 971, "wall_seconds": 1029},
        "capture_paths": capture_paths,
        "output_isolation": "new-successor-package-runs-directory",
    }
    return protocol, generated_artifacts


def _campaign_admission_event(destination: Path, policy: dict, predecessor_sha: str,
                              successor_sha: str, previous_hash: str, event_index: int,
                              receipt_bindings: list[dict]) -> dict:
    event = {"event": "successor_campaign_admitted", "event_index": event_index,
             "previous_hash": previous_hash, "predecessor_event_chain_head": previous_hash,
             "predecessor_protocol_sha256": predecessor_sha,
             "successor_protocol_sha256": successor_sha,
             "successor_program_dir": str(destination.resolve()),
             "proposal_sha256": policy["proposal_sha256"],
             "admission_policy_sha256": SUCCESSOR_POLICY_SHA256,
             "prior_invocation_cap": 13, "successor_invocation_cap": 16,
             "receipt_bindings": receipt_bindings}
    event["event_sha256"] = sha256_bytes(compact_json(event))
    return event


def successor_campaign_protocol(predecessor_dir: Path, destination: Path,
                                reviewed_proposal_sha256: str) -> str:
    """Append a reviewed nine-slot successor to the exact seven-receipt live ledger."""
    policy = _successor_policy()
    if reviewed_proposal_sha256 != policy["proposal_sha256"]:
        raise GateError("successor proposal does not match the reviewed SHA256")
    predecessor_protocol, predecessor_sha = _read_frozen_program_unchecked(predecessor_dir)
    if predecessor_sha != policy["predecessor_protocol_sha256"]:
        raise GateError("successor predecessor protocol digest differs from the reviewed package")
    predecessor_config = _validate_bounded_program(
        predecessor_protocol,
        authenticated_predecessor_protocol_sha256=predecessor_sha,
    )
    ledger = predecessor_config["ledger_dir"]
    if destination.resolve() == predecessor_dir.resolve() or destination.resolve().is_relative_to(predecessor_dir.resolve()):
        raise GateError("successor output package must have an isolated directory outside the predecessor")
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads((ledger / "process-budget.json").read_bytes())
        events = _read_process_ledger_events(ledger)
        already_admitted = [item for item in events if item.get("event") == "successor_campaign_admitted"]
        if already_admitted:
            if len(already_admitted) != 1:
                raise GateError("successor admission ledger contains duplicate campaign events")
            saved = already_admitted[0]
            if (saved.get("proposal_sha256") != policy["proposal_sha256"]
                    or saved.get("admission_policy_sha256") != SUCCESSOR_POLICY_SHA256
                    or saved.get("predecessor_protocol_sha256") != predecessor_sha
                    or saved.get("successor_program_dir") != str(destination.resolve())
                    or saved.get("prior_invocation_cap") != 13
                    or saved.get("successor_invocation_cap") != 16
                    or saved.get("predecessor_event_chain_head")
                    != policy["predecessor_event_chain_head"]):
                raise GateError("existing successor admission is bound to different reviewed inputs")
            if _active_protocol_sha256(events) != saved.get("successor_protocol_sha256"):
                raise GateError("existing successor admission is not the active ledger protocol")
            protocol, digest = _read_frozen_program_unchecked(destination)
            config = _validate_bounded_program(protocol)
            _check_successor_campaign_package(destination, config, digest, saved, events)
            if state.get("frozen_protocol_sha256") == predecessor_sha:
                if len(events) != events.index(saved) + 1:
                    raise GateError("cannot recover a stale successor cache after successor execution began")
                reconstructed = dict(state, frozen_protocol_sha256=digest,
                                     max_lifetime_invocations=16,
                                     ledger_head=events[-1]["event_sha256"], event_count=len(events))
                _verify_process_ledger(ledger, reconstructed, digest, events_override=events)
                _replace_process_budget(ledger, reconstructed)
                state = reconstructed
            _verify_process_ledger(ledger, state, digest, events_override=events)
            return digest
        if _active_protocol_sha256(events) != predecessor_sha:
            raise GateError("live ledger no longer has the reviewed predecessor protocol active")
        if (not events or events[-1]["event_sha256"] != state.get("ledger_head")
                or len(events) != state.get("event_count") or state.get("pending") is not None):
            raise GateError("successor admission requires a consistent ledger head and no pending invocation")
        if (state.get("ledger_head") != policy["predecessor_event_chain_head"]
                or events[-1].get("event_sha256") != policy["predecessor_event_chain_head"]):
            raise GateError("live predecessor event-chain head differs from the reviewed admission pin")
        _verify_process_ledger(ledger, state, predecessor_sha)
        bindings = _verify_successor_predecessor_receipts(ledger, state, events, policy)
        protocol, generated_artifacts = _make_successor_campaign_protocol(
            predecessor_protocol, policy, state["ledger_head"], bindings, destination)
        digest = sha256_bytes(canonical_json(protocol))
        event = _campaign_admission_event(destination, policy, predecessor_sha, digest,
                                         state["ledger_head"], len(events), bindings)
        # A package created before an interrupted append is retryable only if
        # it is byte-identical to this exact current-head proposal.
        _write_successor_package(destination, protocol, digest, event, generated_artifacts)
        config = _validate_bounded_program(protocol)
        if (config["program_id"] != predecessor_config["program_id"]
                or config["ledger_dir"] != ledger):
            raise GateError("successor changed its persistent program or ledger identity")
        _check_successor_campaign_package(destination, config, digest, event, events)
        new_head_preview = sha256_bytes(compact_json({
            **{key: value for key, value in event.items()
               if key not in {"event_sha256"}},
            "previous_hash": state["ledger_head"],
        }))
        preview_event = {**event, "event_sha256": new_head_preview}
        reconstructed = dict(state, frozen_protocol_sha256=digest, max_lifetime_invocations=16,
                             ledger_head=new_head_preview, event_count=len(events) + 1)
        _verify_process_ledger(ledger, reconstructed, digest,
                               events_override=[*events, preview_event])
        new_head = _append_event(ledger / "process-events.jsonl",
                                 {key: value for key, value in event.items()
                                  if key not in {"event_sha256", "previous_hash"}},
                                 state["ledger_head"])
        committed_events = _read_process_ledger_events(ledger)
        if (committed_events[-1]["event_sha256"] != new_head
                or committed_events[-1].get("event") != "successor_campaign_admitted"):
            raise GateError("successor admission event was not durably appended")
        # The event, not the replaceable budget cache, is authoritative on retry.
        if new_head != new_head_preview:
            raise GateError("successor admission preview did not match the durable event")
        reconstructed.update(ledger_head=new_head, event_count=len(committed_events))
        _verify_process_ledger(ledger, reconstructed, digest, events_override=committed_events)
        _replace_process_budget(ledger, reconstructed)
        _verify_process_ledger(ledger, reconstructed, digest)
        return digest


def _check_successor_campaign_package(directory: Path, config: dict, digest: str,
                                      event: dict, events: list[dict]) -> None:
    try:
        protocol, package_digest = _read_frozen_program_unchecked(directory)
        saved = json.loads((directory / "SUCCESSOR.json").read_bytes())
    except (OSError, UnicodeError, json.JSONDecodeError, GateError) as error:
        raise GateError("successor campaign package is missing or invalid") from error
    if package_digest != digest or protocol != config["protocol"] or saved != event:
        raise GateError("successor campaign package differs from the reviewed admission")
    registered = [item for item in events if item.get("event") == "successor_campaign_admitted"]
    if registered and (len(registered) != 1 or registered[0] != event):
        raise GateError("successor campaign package conflicts with the append-only ledger event")


def _reconcile_active_protocol(directory: Path, config: dict, digest: str) -> None:
    ledger = config["ledger_dir"]
    state_path = ledger / "process-budget.json"
    successor_path = ledger / "protocol-successor.json"
    events = _read_process_ledger_events(ledger)
    durable = [event for event in events if event.get("event") == "durable_synthetic_successor_authorized"]
    if durable:
        _reconcile_durable_synthetic_successor(directory, config, digest, durable[0])
        return
    if successor_path.exists():
        saved = json.loads(successor_path.read_bytes())
        if saved.get("event") == "completed_synthetic_preflight_recovery_authorized":
            if (saved.get("successor_protocol_sha256") != digest
                    or Path(saved.get("successor_program_dir", "")).resolve() != directory.resolve()):
                raise GateError("predecessor protocol is inactive after synthetic preflight recovery")
            _reconcile_completed_synthetic_recovery(directory, config, digest, saved)
            return
        if saved.get("event") == "post_smoke_correction_authorized":
            _reconcile_smoke_correction_active(directory, config, digest, saved)
            return
    if "successor_campaign_admission" in config["protocol"]:
        policy = _successor_policy()
        if config["protocol"]["successor_campaign_admission"].get("proposal_sha256") != policy["proposal_sha256"]:
            raise GateError("successor campaign proposal binding changed")
        state = json.loads(state_path.read_bytes())
        events = _read_process_ledger_events(ledger)
        event = next((item for item in events if item.get("event") == "successor_campaign_admitted"), None)
        if (event is None or event.get("successor_protocol_sha256") != digest
                or event.get("successor_program_dir") != str(directory.resolve())
                or state.get("frozen_protocol_sha256") != digest
                or state.get("max_lifetime_invocations") != 16):
            raise GateError("successor campaign is not the active append-only ledger admission")
        _check_successor_campaign_package(directory, config, digest, event, events)
        _verify_process_ledger(ledger, state, digest)
        if not _protocol_has_authenticated_qualification(events, config["protocol"], digest):
            raise GateError("successor admission does not authenticate the reviewed qualification")
        return
    if "charged_preflight_continuation" in config["protocol"]:
        if config["protocol"]["charged_preflight_continuation"] != missed_law.qualification(missed_law.STUDY):
            raise GateError("charged continuation qualification evidence changed")
        _check_charged_package(directory, config, digest)
        return
    if successor_path.exists() and json.loads(successor_path.read_bytes()).get("event") == "charged_preflight_admitted":
        raise GateError("predecessor is inactive after charged continuation admission")
    initial_state = json.loads(state_path.read_text())
    if not successor_path.exists() and initial_state.get("frozen_protocol_sha256") == digest:
        initial_events = _read_process_ledger_events(ledger)
        if (_active_protocol_sha256(initial_events) == digest
                and initial_state.get("event_count") == len(initial_events)
                and initial_state.get("ledger_head") == initial_events[-1].get("event_sha256")):
            return
    if successor_path.exists() and initial_state.get("frozen_protocol_sha256") == digest:
        initial_events = _read_process_ledger_events(ledger)
        active_sha = _active_protocol_sha256(initial_events)
        if (active_sha == digest and initial_state.get("event_count") == len(initial_events)
                and initial_state.get("ledger_head") == initial_events[-1].get("event_sha256")):
            successor = next(event for event in initial_events
                             if event.get("event") == "protocol_successor_authorized")
            if Path(successor.get("successor_program_dir", "")).resolve() != directory.resolve():
                raise GateError("frozen protocol is not the active successor registered in the lifetime ledger")
            if json.loads((directory / "SUCCESSOR.json").read_text()) != successor:
                raise GateError("successor package record differs from the canonical ledger activation")
            predecessor_dir = Path(successor.get("predecessor_program_dir", "")).resolve()
            predecessor_protocol, predecessor_sha = _read_frozen_program_unchecked(predecessor_dir)
            predecessor_config = _validate_bounded_program(predecessor_protocol, allow_legacy_predecessor=True)
            resource_reduction, limits_recovery = _successor_amendments_from_event(successor)
            if (predecessor_sha != successor.get("predecessor_protocol_sha256")
                    or sha256_file(directory / "program.json") != digest
                    or _validate_protocol_successor(predecessor_protocol, config["protocol"],
                                                    predecessor_config, config, resource_reduction,
                                                    limits_recovery)
                    != successor.get("compatibility_sha256")):
                raise GateError("protocol successor predecessor/compatibility binding is invalid")
            return
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = ledger / "process-budget.json"
        if not state_path.is_file():
            raise GateError("bounded-program lifetime ledger is missing")
        state = json.loads(state_path.read_text())
        events = _read_process_ledger_events(ledger)
        active_sha = _active_protocol_sha256(events)
        successor = next((event for event in events if event.get("event") == "protocol_successor_authorized"), None)
        if successor is not None:
            successor_dir = Path(successor.get("successor_program_dir", "")).resolve()
            if successor_dir != directory.resolve():
                raise GateError("frozen protocol is not the active successor registered in the lifetime ledger")
            package_event = json.loads((directory / "SUCCESSOR.json").read_text())
            if package_event != successor:
                raise GateError("successor package record differs from the canonical ledger activation")
            if sha256_file(directory / "program.json") != successor.get("successor_protocol_sha256"):
                raise GateError("registered successor protocol file hash changed")
            predecessor_dir = Path(successor.get("predecessor_program_dir", "")).resolve()
            predecessor_protocol, predecessor_sha = _read_frozen_program_unchecked(predecessor_dir)
            if predecessor_sha != successor.get("predecessor_protocol_sha256"):
                raise GateError("protocol successor predecessor package hash changed")
            predecessor_config = _validate_bounded_program(
                predecessor_protocol, allow_legacy_predecessor=True)
            resource_reduction, limits_recovery = _successor_amendments_from_event(successor)
            if _validate_protocol_successor(predecessor_protocol, config["protocol"],
                                            predecessor_config, config, resource_reduction,
                                            limits_recovery) != successor.get("compatibility_sha256"):
                raise GateError("protocol successor compatibility proof does not match its frozen packages")
            state_is_predecessor = (
                state.get("frozen_protocol_sha256") == successor.get("predecessor_protocol_sha256")
                and state.get("event_count") == successor.get("event_index")
                and state.get("ledger_head") == successor.get("previous_hash")
            )
            if state_is_predecessor:
                _verify_unstarted_predecessor(
                    state, events[:successor["event_index"]], predecessor_config, predecessor_sha)
                state["frozen_protocol_sha256"] = active_sha
                state["event_count"] = len(events)
                state["ledger_head"] = events[-1]["event_sha256"]
                _replace_process_budget(ledger, state)
            elif not (state.get("frozen_protocol_sha256") == active_sha
                      and state.get("event_count") == len(events)
                      and state.get("ledger_head") == events[-1]["event_sha256"]):
                raise GateError("successor ledger cache is inconsistent; fail closed")
        elif state.get("frozen_protocol_sha256") != active_sha:
            raise GateError("bounded-program lifetime ledger is bound to a different frozen protocol")
        if active_sha != digest:
            raise GateError("bounded-process ledger is bound to a different frozen protocol; predecessor is inactive")


def successor_program_protocol(predecessor_directory: Path, source: Path,
                               destination: Path,
                               refusal_record: Path | None = None,
                               preflight_limits_refusal: Path | None = None,
                               preflight_limits_source: Path | None = None) -> str:
    """Freeze an unused software successor or a narrowly evidenced amendment."""
    predecessor_protocol, predecessor_sha = _read_frozen_program_unchecked(predecessor_directory)
    predecessor_config = _validate_bounded_program(predecessor_protocol, allow_legacy_predecessor=True)
    successor_protocol = json.loads(source.read_bytes())
    successor_config = _validate_bounded_program(successor_protocol)
    resource_reduction = None
    preflight_limits_recovery = None
    if (preflight_limits_refusal is None) != (preflight_limits_source is None):
        raise GateError("preflight-limits recovery requires both its retained refusal and limits source")
    if refusal_record is not None and preflight_limits_refusal is not None:
        raise GateError("a successor cannot combine resource and preflight-spec amendments")
    if refusal_record is not None:
        refusal_record = refusal_record.resolve()
        old_limit = predecessor_protocol.get("limits", {}).get("max_address_space_bytes")
        new_limit = successor_protocol.get("limits", {}).get("max_address_space_bytes")
        resource_reduction = {
            "kind": "address_space_reduction", "refusal_path": str(refusal_record),
            "refusal_sha256": sha256_file(refusal_record), "previous_bytes": old_limit,
            "requested_bytes": new_limit, "predecessor_sha256": predecessor_sha,
        }
    elif preflight_limits_refusal is not None:
        refusal_path = preflight_limits_refusal.resolve()
        source_path = preflight_limits_source.resolve()
        spec_id = predecessor_config["preflight_qualification"]["spec_artifact_id"]
        old_artifact = next(item for item in predecessor_protocol["artifacts"] if item["id"] == spec_id)
        new_artifact = next((item for item in successor_protocol["artifacts"] if item["id"] == spec_id), None)
        if new_artifact is None:
            raise GateError("successor preflight-spec artifact is missing")
        preflight_limits_recovery = {
            "kind": "rational_seeded_preflight_limits",
            "refusal_path": str(refusal_path), "refusal_sha256": sha256_file(refusal_path),
            "limits_source_path": str(source_path), "limits_source_sha256": sha256_file(source_path),
            "predecessor_sha256": predecessor_sha,
            "predecessor_spec_sha256": old_artifact["sha256"],
            "successor_spec_sha256": new_artifact["sha256"],
        }
    compatibility_sha = _validate_protocol_successor(
        predecessor_protocol, successor_protocol, predecessor_config, successor_config,
        resource_reduction, preflight_limits_recovery)
    if resource_reduction is not None:
        requested = successor_config["limits"]["max_address_space_bytes"]
        effective = effective_coordinator_address_space_limit()
        if requested > effective:
            raise GateError(
                f"bounded successor requests {requested} bytes of address space, "
                f"above the effective {effective}-byte scientific preflight coordinator ceiling")
    if predecessor_config["ledger_dir"] != successor_config["ledger_dir"]:
        raise GateError("protocol successor may not create or select another ledger")
    ledger = predecessor_config["ledger_dir"]
    encoded = canonical_json(successor_protocol)
    successor_sha = sha256_bytes(encoded)
    destination = destination.resolve()
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = ledger / "process-budget.json"
        state = json.loads(state_path.read_text())
        events = _read_process_ledger_events(ledger)
        successor_path = ledger / "protocol-successor.json"
        if successor_path.exists():
            existing = json.loads(successor_path.read_text())
            if (existing.get("successor_protocol_sha256") != successor_sha
                    or Path(existing.get("successor_program_dir", "")).resolve() != destination
                    or existing.get("compatibility_sha256") != compatibility_sha
                    or _successor_amendments_from_event(existing) != (resource_reduction, preflight_limits_recovery)):
                raise GateError("a different protocol successor is already recorded")
            package_protocol, package_sha = _read_frozen_program_unchecked(destination)
            package_record = json.loads((destination / "SUCCESSOR.json").read_text())
            if package_sha != successor_sha or package_protocol != successor_protocol or package_record != existing:
                raise GateError("registered successor package is missing or inconsistent")
            active_sha = _active_protocol_sha256(events)
            if active_sha != successor_sha:
                raise GateError("recorded protocol successor does not match the requested protocol")
            if (state.get("frozen_protocol_sha256") == existing.get("predecessor_protocol_sha256")
                    and state.get("event_count") == existing.get("event_index")
                    and state.get("ledger_head") == existing.get("previous_hash")):
                _verify_unstarted_predecessor(
                    state, events[:existing["event_index"]], predecessor_config, predecessor_sha)
                state["frozen_protocol_sha256"] = active_sha
                state["event_count"] = len(events)
                state["ledger_head"] = events[-1]["event_sha256"]
                _replace_process_budget(ledger, state)
            elif not (state.get("frozen_protocol_sha256") == active_sha
                      and state.get("event_count") == len(events)
                      and state.get("ledger_head") == events[-1]["event_sha256"]):
                raise GateError("successor ledger state is inconsistent; fail closed")
            _verify_process_ledger(ledger, state, successor_sha, successor_config.get("continuation_plan"))
            return successor_sha

        if _active_protocol_sha256(events) != predecessor_sha:
            raise GateError("protocol successor predecessor is not the active ledger identity")
        _verify_process_ledger(ledger, state, predecessor_sha, predecessor_config.get("continuation_plan"))
        _ensure_unstarted_ledger(state, events)
        if state.get("frozen_protocol_sha256") != predecessor_sha:
            raise GateError("protocol successor predecessor does not match the canonical ledger")

        authorizations = [event for event in events if event.get("event") == "amendment_authorized"]
        continuation = successor_config.get("continuation_plan")
        if continuation is not None and len(authorizations) != 1:
            raise GateError("protocol successor requires the original single authorization event")
        event_body = {
            "schema": 1,
            "event": "protocol_successor_authorized",
            "program_id": successor_config["program_id"],
            "predecessor_protocol_sha256": predecessor_sha,
            "successor_protocol_sha256": successor_sha,
            "predecessor_program_dir": str(predecessor_directory.resolve()),
            "successor_program_dir": str(destination),
            "event_index": len(events),
            "compatibility_sha256": compatibility_sha,
            "authorization_sha256": authorizations[0].get("authorization_sha256") if authorizations else None,
            "allowance": authorizations[0].get("allowance") if authorizations else None,
        }
        if resource_reduction is not None:
            event_body.update({
                "amendment_kind": resource_reduction["kind"],
                "refusal_path": resource_reduction["refusal_path"],
                "refusal_sha256": resource_reduction["refusal_sha256"],
                "previous_address_space_bytes": resource_reduction["previous_bytes"],
                "requested_address_space_bytes": resource_reduction["requested_bytes"],
            })
        if preflight_limits_recovery is not None:
            event_body.update({
                "amendment_kind": preflight_limits_recovery["kind"],
                "refusal_path": preflight_limits_recovery["refusal_path"],
                "refusal_sha256": preflight_limits_recovery["refusal_sha256"],
                "limits_source_path": preflight_limits_recovery["limits_source_path"],
                "limits_source_sha256": preflight_limits_recovery["limits_source_sha256"],
                "predecessor_spec_sha256": preflight_limits_recovery["predecessor_spec_sha256"],
                "successor_spec_sha256": preflight_limits_recovery["successor_spec_sha256"],
            })
        event = {**event_body, "previous_hash": state["ledger_head"]}
        event["event_sha256"] = sha256_bytes(compact_json(event))
        _write_successor_package(destination, successor_protocol, successor_sha, event)
        _atomic_write_successor_record(successor_path, event)
        state["frozen_protocol_sha256"] = successor_sha
        state["event_count"] += 1
        state["ledger_head"] = event["event_sha256"]
        _replace_process_budget(ledger, state)
        verified = _verify_process_ledger(ledger, state, successor_sha, successor_config.get("continuation_plan"))
        if verified[-1]["event_sha256"] != event["event_sha256"]:
            raise GateError("successor event was not retained at the active ledger head")
    return successor_sha


_SMOKE_SOFTWARE_ARTIFACT_ROLES = {
    "admission-tool", "execution-gate", "pipeline-dependency", "source",
    "executable", "profile-source", "build-manifest", "preflight-code",
}
_SMOKE_QUALIFICATION_ROLES = {
    "admission_preflight_spec", "admission_preflight_receipt",
    "preflight-spec", "preflight-receipt",
}


def _smoke_recovery_projection(protocol: dict, replacements: dict[str, str]) -> dict:
    """Return the immutable scientific/resource portion of a corrected protocol."""
    value = copy.deepcopy(protocol)
    budget = value.get("program_budget")
    if isinstance(budget, dict):
        for field in ("max_lifetime_invocations", "max_lifetime_cpu_seconds", "max_lifetime_wall_seconds"):
            budget.pop(field, None)
    limits = value.get("limits")
    if isinstance(limits, dict):
        limits.pop("max_invocations", None)
    value.pop("source_commit", None)
    # A corrected executable requires a fresh admission preflight; its receipt
    # and binding are qualification evidence, not a change to the scientific plan.
    value.pop("admission_preflight", None)
    for collection in ("artifacts", "frozen_artifacts"):
        rows = value.get(collection)
        if isinstance(rows, list):
            projected = []
            for row in rows:
                role = row.get("role")
                if role in _SMOKE_SOFTWARE_ARTIFACT_ROLES | _SMOKE_QUALIFICATION_ROLES:
                    continue
                else:
                    projected.append(row)
            value[collection] = projected
    command = value.get("command")
    if isinstance(command, dict):
        runner_artifact = next((row for row in protocol.get("artifacts", [])
                                if row.get("id") == "bounded-driver"), None)
        argv = command.get("args")
        if (isinstance(runner_artifact, dict) and isinstance(argv, list) and len(argv) == 1
                and argv[0] == runner_artifact.get("path")):
            command["args"] = ["declared-corrected-bounded-driver"]
        for field in ("executable", "sha256", "version", "runtime_files"):
            command.pop(field, None)
    for key in ("pipeline_identity",):
        if key in value:
            value[key] = {name: "declared-correction" for name in value[key]}
    study = value.get("study")
    if isinstance(study, dict):
        for field in ("source_commit", "profile_source_sha256", "translation_unit",
                      "translation_dependencies_by_arm", "expected_binaries"):
            study.pop(field, None)
        flags = study.get("common_flags")
        if isinstance(flags, list):
            for index, flag in enumerate(flags[:-1]):
                if flag == "-I":
                    flags[index + 1] = "declared-corrected-source-root"

    def normalize_run(run: dict) -> dict:
        run = copy.deepcopy(run)
        run_id = run.get("run_id")
        reverse = {new: old for old, new in replacements.items()}
        run["run_id"] = reverse.get(run_id, run_id)
        args = run.get("args")
        if isinstance(args, list) and len(args) > 1 and args[0] in {"build", "run"}:
            args[1] = "declared-source-revision"
            if args[0] == "build":
                args = list(args)
                for index in range(2, len(args)):
                    args[index] = "declared-executable-identity"
                run["args"] = args
        return run

    for field in ("runs", "run_matrix"):
        if isinstance(value.get(field), list):
            value[field] = [normalize_run(run) for run in value[field]]
    if isinstance(value.get("phase_plan"), list):
        reverse = {new: old for old, new in replacements.items()}
        for phase in value["phase_plan"]:
            phase["run_ids"] = [reverse.get(run_id, run_id) for run_id in phase.get("run_ids", [])]
    descriptor = value.get("pipeline_descriptor")
    if isinstance(descriptor, dict):
        for stage in descriptor.get("stages", {}).values():
            stage.pop("executable_artifact", None)
            stage.pop("runtime_artifacts", None)
            stage["software_identity"] = "declared-correction"
    return value


def _json_leaf_hashes(value: object, prefix: str = "") -> dict[str, str]:
    if isinstance(value, dict):
        result = {}
        for key in sorted(value):
            escaped = str(key).replace("~", "~0").replace("/", "~1")
            result.update(_json_leaf_hashes(value[key], f"{prefix}/{escaped}"))
        return result
    if isinstance(value, list):
        result = {}
        for index, item in enumerate(value):
            result.update(_json_leaf_hashes(item, f"{prefix}/{index}"))
        return result
    return {prefix or "/": sha256_bytes(canonical_json(value))}


def _smoke_protocol_changes(predecessor: dict, successor: dict) -> list[dict]:
    before, after = _json_leaf_hashes(predecessor), _json_leaf_hashes(successor)
    return [{"path": path, "before_sha256": before.get(path), "after_sha256": after.get(path)}
            for path in sorted(set(before) | set(after)) if before.get(path) != after.get(path)]


def _load_reviewed_smoke_correction(predecessor_dir: Path, predecessor: dict,
                                    predecessor_sha: str, successor: dict,
                                    successor_sha: str, correction_spec_path: Path,
                                    authorization_path: Path,
                                    review_path: Path) -> tuple[dict, dict, dict, str]:
    spec = json.loads(correction_spec_path.read_bytes())
    authorization = json.loads(authorization_path.read_bytes())
    review = json.loads(review_path.read_bytes())
    spec_sha, authorization_sha, review_sha = (
        sha256_file(correction_spec_path), sha256_file(authorization_path), sha256_file(review_path))
    required_spec = {"schema", "correction_id", "program_id", "predecessor_protocol_sha256",
                     "successor_protocol_sha256", "predecessor_ledger_head",
                     "premeasurement_phase_ids", "measurement_phase_ids",
                     "replacement_run_ids", "failed_smoke_run_ids", "declared_changes",
                     "preserved_science_sha256"}
    valid_spec_shapes = (required_spec | {"deadline_monotonic_ns", "deadline_boot_id"},
                         required_spec | {"allocation_amendment", "deadline_seconds"})
    if (not isinstance(spec, dict) or set(spec) not in valid_spec_shapes
            or spec.get("schema") != 1):
        raise GateError("smoke-correction specification has missing or unexpected fields")
    if (spec.get("program_id") != predecessor["program_budget"]["program_id"]
            or spec.get("predecessor_protocol_sha256") != predecessor_sha
            or spec.get("successor_protocol_sha256") != successor_sha):
        raise GateError("smoke-correction specification is not bound to these frozen protocols")
    if spec.get("premeasurement_phase_ids") != ["preflight"] or spec.get("measurement_phase_ids") != ["campaign"]:
        raise GateError("smoke-correction is limited to the declared preflight-before-campaign phase boundary")
    replacements = spec.get("replacement_run_ids")
    if (not isinstance(replacements, dict) or not replacements
            or len(set(replacements.values())) != len(replacements)
            or any(not isinstance(old, str) or not isinstance(new, str) or old == new
                   for old, new in replacements.items())):
        raise GateError("smoke-correction run-ID replacement map is invalid")
    predecessor_config = _validate_bounded_program(predecessor, allow_legacy_predecessor=True)
    successor_config = _validate_bounded_program(successor)
    amendment = spec.get("allocation_amendment")
    if amendment is None and (spec.get("deadline_monotonic_ns", 0) <= 0
                              or not isinstance(spec.get("deadline_boot_id"), str)):
        raise GateError("smoke-correction requires its original prospective monotonic deadline")
    if amendment is not None and (not isinstance(amendment, dict) or set(amendment) != {
            "schema", "kind", "prior_invocation_ceiling", "prior_invocations_reserved",
            "prior_cpu_ceiling_seconds", "prior_cpu_charged_seconds",
            "prior_wall_ceiling_seconds", "prior_wall_charged_seconds",
            "additional_invocations", "additional_cpu_seconds",
            "additional_wall_seconds", "new_invocation_ceiling", "new_cpu_ceiling_seconds",
            "new_wall_ceiling_seconds"}):
        raise GateError("smoke-correction allocation amendment is incomplete")
    if amendment is not None and (amendment.get("schema") != 1 or amendment.get("kind") != "one_shot_failed_smoke_allocation"
            or amendment.get("additional_invocations") != len(successor.get("runs", []))
            or amendment.get("new_invocation_ceiling") != (
                amendment.get("prior_invocations_reserved", -2) + amendment.get("additional_invocations", -1))
            or amendment.get("new_cpu_ceiling_seconds") != (
                amendment.get("prior_cpu_charged_seconds", -2) + amendment.get("additional_cpu_seconds", -1))
            or amendment.get("new_wall_ceiling_seconds") != (
                amendment.get("prior_wall_charged_seconds", -2) + amendment.get("additional_wall_seconds", -1))
            or amendment.get("additional_cpu_seconds") != 1800.0
            or amendment.get("additional_wall_seconds") != 2400.0
            or spec.get("deadline_seconds") != 2400
            or amendment.get("additional_invocations") != 20
            or amendment.get("prior_invocation_ceiling") != 20
            or amendment.get("prior_invocations_reserved") != 2):
        raise GateError("smoke-correction allocation amendment exceeds the one reviewed Stage B allowance")
    if amendment is not None:
        envelope = successor.get("study", {}).get("resource_envelope", {})
        phase_cpu = envelope.get("phase_reserved_cpu_seconds", [])
        phase_wall = envelope.get("phase_reserved_wall_seconds", [])
        if (envelope.get("total_reserved_cpu_seconds") != amendment["additional_cpu_seconds"]
                or envelope.get("total_reserved_wall_seconds") != amendment["additional_wall_seconds"]
                or len(phase_cpu) != 4 or len(phase_wall) != 4
                or sum(phase_cpu) + envelope.get("pipeline_preflight_cpu_seconds", 0)
                    > amendment["additional_cpu_seconds"]
                or sum(phase_wall) + envelope.get("pipeline_preflight_wall_seconds", 0)
                    > amendment["additional_wall_seconds"]
                or envelope.get("analysis_and_reporting_cpu_seconds", 0) > phase_cpu[-1]
                or envelope.get("analysis_and_reporting_wall_seconds", 0) > phase_wall[-1]):
            raise GateError("Stage B phase, pipeline, analysis, or reporting reservations exceed the fresh allocation")
    if (predecessor_config["ledger_dir"] != successor_config["ledger_dir"]
            or predecessor_config["program_id"] != successor_config["program_id"]
            or predecessor.get("protocol_id") != successor.get("protocol_id")):
        raise GateError("smoke-correction may not alter identity or canonical ledger")
    if amendment is not None and (successor["program_budget"].get("max_lifetime_invocations") != amendment["new_invocation_ceiling"]
            or successor["program_budget"].get("max_lifetime_cpu_seconds") != amendment["new_cpu_ceiling_seconds"]
            or successor["program_budget"].get("max_lifetime_wall_seconds") != amendment["new_wall_ceiling_seconds"]
            or successor["limits"].get("max_invocations") != len(successor.get("runs", []))
            or successor["program_budget"].get("max_new_cpu_seconds") != amendment["additional_cpu_seconds"]
            or successor["program_budget"].get("max_new_wall_seconds") != amendment["additional_wall_seconds"]
            or any(predecessor["limits"].get(k) != successor["limits"].get(k)
                   for k in set(predecessor["limits"]) - {"max_invocations"})):
        raise GateError("smoke-correction protocol ceilings differ from the explicit allocation amendment")
    if amendment is not None and (predecessor["program_budget"].get("max_lifetime_invocations") != amendment["prior_invocation_ceiling"]
            or predecessor["program_budget"].get("max_lifetime_cpu_seconds") != amendment["prior_cpu_ceiling_seconds"]
            or predecessor["program_budget"].get("max_lifetime_wall_seconds") != amendment["prior_wall_ceiling_seconds"]):
        raise GateError("allocation amendment does not start from the exact predecessor ceilings")
    if amendment is None and (predecessor["program_budget"] != successor["program_budget"]
                              or predecessor["limits"] != successor["limits"]):
        raise GateError("smoke-correction may not alter resource ceilings without explicit allocation authorization")
    if _smoke_recovery_projection(predecessor, replacements) != _smoke_recovery_projection(successor, replacements):
        raise GateError("smoke-correction changes a protected scientific objective, input, seed, criterion, or resource")
    changes = _smoke_protocol_changes(predecessor, successor)
    if spec.get("declared_changes") != changes:
        raise GateError("smoke-correction does not enumerate every exact protocol change")
    compatibility = sha256_bytes(canonical_json({
        "preserved_science": _smoke_recovery_projection(predecessor, replacements),
        "declared_changes": changes,
    }))
    if spec.get("preserved_science_sha256") != sha256_bytes(
            canonical_json(_smoke_recovery_projection(predecessor, replacements))):
        raise GateError("smoke-correction preserved-science digest mismatch")

    required_auth = {"schema", "authorization_id", "authorized", "program_id",
                     "predecessor_protocol_sha256", "successor_protocol_sha256",
                     "predecessor_ledger_head", "correction_spec_sha256",
                     "max_correction_attempts"}
    if amendment is None:
        auth_fields = required_auth | {"deadline_monotonic_ns", "deadline_boot_id"}
    else:
        auth_fields = required_auth | {"allocation_amendment_sha256", "deadline_seconds"}
    if (not isinstance(authorization, dict) or set(authorization) != auth_fields
            or authorization.get("schema") != 1 or authorization.get("authorized") is not True
            or authorization.get("max_correction_attempts") != 1
            or authorization.get("program_id") != spec["program_id"]
            or authorization.get("predecessor_protocol_sha256") != predecessor_sha
            or authorization.get("successor_protocol_sha256") != successor_sha
            or authorization.get("predecessor_ledger_head") != spec["predecessor_ledger_head"]
            or authorization.get("correction_spec_sha256") != spec_sha):
        raise GateError("explicit one-attempt operator authorization is missing or mismatched")
    if amendment is not None and authorization.get("allocation_amendment_sha256") != sha256_bytes(
            canonical_json(amendment)):
        raise GateError("explicit authorization does not bind the exact allocation amendment")
    if amendment is None and (authorization.get("deadline_monotonic_ns") != spec["deadline_monotonic_ns"]
                              or authorization.get("deadline_boot_id") != spec["deadline_boot_id"]):
        raise GateError("smoke-correction authorization deadline differs from its reviewed specification")
    if amendment is not None and authorization.get("deadline_seconds") != spec["deadline_seconds"]:
        raise GateError("smoke-correction authorization does not bind the prospective deadline duration")
    if (not isinstance(review, dict) or review.get("decision") != "ready"
            or review.get("inspected") is not True
            or review.get("candidate_protocol_sha256") != successor_sha
            or review.get("correction_spec_sha256") != spec_sha
            or not isinstance(review.get("commands"), list) or not review["commands"]
            or not isinstance(review.get("review_log_path"), str)
            or not isinstance(review.get("review_log_sha256"), str)):
        raise GateError("independent review does not qualify the exact successor and correction specification")
    _require_sha256(review["review_log_sha256"], "smoke-correction independent review log SHA256")
    review_log = Path(review["review_log_path"])
    if not review_log.is_file() or sha256_file(review_log) != review["review_log_sha256"]:
        raise GateError("independent review event log is missing or hash-mismatched")
    return spec, authorization, review, compatibility


def _validate_smoke_correction_prefix(predecessor_directory: Path, predecessor: dict,
                                      predecessor_sha: str, successor: dict, spec: dict,
                                      state: dict, events: list[dict], *, enforce_deadline: bool = False,
                                      deadline_override: int | None = None) -> None:
    if state.get("pending") is not None or state.get("active_coordinator_phase") is not None:
        raise GateError("smoke-correction refuses pending invocations or active coordinator phases")
    if state.get("terminal_status") is not None:
        raise GateError("smoke-correction refuses a terminal resource/deadline state")
    if state.get("overall_start_monotonic_ns") is not None:
        raise GateError("smoke-correction refuses a started coordinator deadline")
    deadline = deadline_override if deadline_override is not None else spec.get("deadline_monotonic_ns")
    boot_id = _kernel_boot_id() if deadline_override is not None else spec.get("deadline_boot_id")
    if (type(deadline) is not int or deadline <= 0 or not isinstance(boot_id, str) or not boot_id):
        raise GateError("smoke-correction requires a prospective monotonic deadline")
    if enforce_deadline and (boot_id != _kernel_boot_id() or time.monotonic_ns() >= deadline):
        raise GateError("smoke-correction original deadline expired or cannot be verified")
    run_by_id = {run["run_id"]: run for run in predecessor["runs"]}
    reserved = [event for event in events if event.get("event") == "reserved"
                and event.get("protocol_sha256") == predecessor_sha]
    completed = [event for event in events if event.get("event") == "completed"
                 and event.get("protocol_sha256") == predecessor_sha]
    reserved_by_id = {event.get("run_id"): event for event in reserved}
    completed_by_id = {event.get("run_id"): event for event in completed}
    if len(reserved_by_id) != len(reserved) or set(reserved_by_id) != set(completed_by_id):
        raise GateError("smoke-correction predecessor has duplicate, interrupted, or ambiguous reservations")
    if not reserved:
        raise GateError("smoke-correction requires an actually admitted failed premeasurement smoke")
    failed_smokes = []
    for run_id in reserved_by_id:
        run = run_by_id.get(run_id)
        if run is None or run.get("phase_id") != "preflight":
            raise GateError("smoke-correction refuses any started measurement or out-of-phase invocation")
        event = completed_by_id[run_id]
        receipt_path = Path(event.get("receipt_path", ""))
        if not receipt_path.is_file() or sha256_file(receipt_path) != event.get("receipt_sha256"):
            raise GateError("smoke-correction predecessor receipt is missing or tampered")
        receipt = json.loads(receipt_path.read_bytes())
        if (receipt.get("run_id") != run_id or receipt.get("status") != event.get("status")
                or receipt.get("protocol_sha256") != predecessor_sha):
            raise GateError("smoke-correction predecessor receipt identity mismatch")
        if event.get("status") != "completed":
            if run.get("method") != "smoke":
                raise GateError("smoke-correction cannot recover a failed build or non-smoke preflight")
            failed_smokes.append(run_id)
    if not failed_smokes or set(failed_smokes) != set(spec.get("failed_smoke_run_ids", failed_smokes)):
        raise GateError("smoke-correction requires exact failed premeasurement smoke identities")
    if set(spec["replacement_run_ids"]) != set(reserved_by_id):
        raise GateError("every consumed premeasurement invocation needs a fresh successor run ID")
    successor_runs = successor.get("runs", [])
    successor_ids = {run.get("run_id") for run in successor_runs}
    if any(run_id not in successor_ids for run_id in spec["replacement_run_ids"].values()):
        raise GateError("replacement run IDs are absent from the corrected protocol")
    successor_methods = {run.get("method") for run in successor_runs
                         if run.get("phase_id") == "preflight"}
    if not {"build", "smoke"}.issubset(successor_methods):
        raise GateError("corrected software requires fresh bounded build and feasibility-smoke runs")
    if (state.get("qualification_status") != "preflight_pending"
            or any(event.get("event") in {"qualified", "program_started", "coordinator_phase_started"}
                   for event in events)):
        raise GateError("smoke-correction refuses previously qualified or deadline-started programs")
    # Existing immutable result files without corresponding events are ambiguous evidence.
    for run in predecessor["runs"]:
        if run.get("phase_id") == "campaign":
            result = predecessor_directory / "runs" / run["run_id"] / "receipt.json"
            if result.exists():
                raise GateError("smoke-correction found an unledgered measurement receipt")


def _smoke_correction_remaining_fits(successor: dict, config: dict, state: dict,
                                     deadline_monotonic_ns: int | None = None,
                                     allocation_amendment: dict | None = None) -> None:
    invocation_cap, cpu_cap, wall_cap = _process_budget_caps(state)
    if allocation_amendment is not None:
        amendment = allocation_amendment
        if (state.get("max_lifetime_invocations") != amendment["prior_invocation_ceiling"]
                or state.get("max_lifetime_cpu_seconds") != amendment["prior_cpu_ceiling_seconds"]
                or state.get("max_lifetime_wall_seconds") != amendment["prior_wall_ceiling_seconds"]
                or state.get("invocations_reserved") != amendment["prior_invocations_reserved"]
                or state.get("cpu_seconds_charged") != amendment["prior_cpu_charged_seconds"]
                or state.get("wall_seconds_charged") != amendment["prior_wall_charged_seconds"]
                or amendment["new_cpu_ceiling_seconds"] !=
                    state["cpu_seconds_charged"] + amendment["additional_cpu_seconds"]
                or amendment["new_wall_ceiling_seconds"] !=
                    state["wall_seconds_charged"] + amendment["additional_wall_seconds"]):
            raise GateError("allocation amendment predecessor ceilings differ from the live ledger")
        invocation_cap = amendment["new_invocation_ceiling"]
        cpu_cap = amendment["new_cpu_ceiling_seconds"]
        wall_cap = amendment["new_wall_ceiling_seconds"]
    runs = config["runs"]
    remaining_invocations = len(runs)
    limits = config["limits"]
    cpu_reservation = sum(float(run.get("max_cpu_seconds", limits["max_cpu_seconds"]))
                          + float(run.get("max_supervisor_cpu_seconds", BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS))
                          for run in runs)
    wall_reservation = sum(float(run.get("max_wall_seconds", limits["max_wall_seconds"]))
                           + BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS for run in runs)
    if state["invocations_reserved"] + remaining_invocations > invocation_cap:
        raise GateError("corrected full execution plan does not fit the remaining cumulative invocation ceiling")
    if state["cpu_seconds_charged"] + cpu_reservation > cpu_cap:
        raise GateError("corrected full execution plan does not fit remaining cumulative CPU allowance")
    if state["wall_seconds_charged"] + wall_reservation > wall_cap:
        raise GateError("corrected full execution plan does not fit remaining cumulative elapsed allowance")
    if (cpu_reservation > limits["max_total_cpu_seconds"]
            or wall_reservation > limits["max_total_wall_seconds"]):
        raise GateError("corrected remaining run reservations exceed the frozen protocol totals")
    if allocation_amendment is not None:
        _verify_stage_b_phase_run_reservations(successor, limits)
    if deadline_monotonic_ns is not None:
        remaining_wall = (deadline_monotonic_ns - time.monotonic_ns()) / 1_000_000_000.0
        if remaining_wall <= 0 or wall_reservation > remaining_wall:
            raise GateError("corrected run reservations cannot fit before the original monotonic deadline")


def _verify_stage_b_phase_run_reservations(successor: dict, limits: dict) -> None:
    """Reconcile the reviewed Stage B four-stage reservations to every gated run."""
    envelope = successor.get("study", {}).get("resource_envelope", {})
    phase_cpu = envelope.get("phase_reserved_cpu_seconds", [])
    phase_wall = envelope.get("phase_reserved_wall_seconds", [])
    if len(phase_cpu) != 4 or len(phase_wall) != 4:
        raise GateError("Stage B phase reservation vectors must contain exactly four phases")
    phase_methods = (
        {"build", "smoke"},
        {"neutral-full", "neutral-count", "neutral-off"},
        {"throughput-o0", "throughput-o2", "profile-o2"},
    )
    phase_cpu_runs = [0.0, 0.0, 0.0, 0.0]
    phase_wall_runs = [0.0, 0.0, 0.0, 0.0]
    for run in successor.get("runs", []):
        method = run.get("method")
        phase_index = next((index for index, methods in enumerate(phase_methods)
                            if method in methods), None)
        if phase_index is None:
            raise GateError(f"Stage B run method has no reserved phase: {method!r}")
        phase_cpu_runs[phase_index] += (
            float(run.get("max_cpu_seconds", limits["max_cpu_seconds"]))
            + float(run.get("max_supervisor_cpu_seconds", BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS)))
        phase_wall_runs[phase_index] += (
            float(run.get("max_wall_seconds", limits["max_wall_seconds"]))
            + BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS)
    phase_cpu_runs[0] += float(envelope.get("pipeline_preflight_cpu_seconds", 0))
    phase_wall_runs[0] += float(envelope.get("pipeline_preflight_wall_seconds", 0))
    phase_cpu_runs[3] += float(envelope.get("analysis_and_reporting_cpu_seconds", 0))
    phase_wall_runs[3] += float(envelope.get("analysis_and_reporting_wall_seconds", 0))
    if (any(actual > float(reserved) for actual, reserved in zip(phase_cpu_runs, phase_cpu))
            or any(actual > float(reserved) for actual, reserved in zip(phase_wall_runs, phase_wall))):
        raise GateError("Stage B run, supervisor, preflight, or reporting reservations exceed a phase reservation")


def recover_smoke_correction(predecessor_directory: Path, source: Path,
                              destination: Path, correction_spec_path: Path,
                              authorization_path: Path, review_path: Path,
                              dry_run: bool = False,
                              ledger_snapshot: Path | None = None) -> str:
    """Append one reviewed software/configuration correction after a failed preflight smoke."""
    predecessor, predecessor_sha = _read_frozen_program_unchecked(predecessor_directory)
    predecessor_config = _validate_bounded_program(predecessor, allow_legacy_predecessor=True)
    successor = json.loads(source.read_bytes())
    successor_config = _validate_bounded_program(successor)
    successor_sha = sha256_bytes(canonical_json(successor))
    spec, authorization, review, compatibility = _load_reviewed_smoke_correction(
        predecessor_directory, predecessor, predecessor_sha, successor, successor_sha,
        correction_spec_path, authorization_path, review_path)
    ledger = predecessor_config["ledger_dir"]
    if successor_config["ledger_dir"] != ledger:
        raise GateError("corrected protocol must retain the canonical predecessor ledger")
    canonical_read_lock = None
    if dry_run:
        if ledger_snapshot is None:
            raise GateError("isolated dry run requires an exact disposable ledger snapshot")
        snapshot = ledger_snapshot.resolve()
        if snapshot == ledger.resolve() or not snapshot.is_dir():
            raise GateError("dry-run ledger snapshot must be a separate existing directory")
        canonical_read_lock = (ledger / "process-budget.lock").open("rb")
        fcntl.flock(canonical_read_lock, fcntl.LOCK_SH)
        names = ["process-events.jsonl", "process-budget.json", "process-budget.lock"]
        source_successor = ledger / "protocol-successor.json"
        snapshot_successor = snapshot / "protocol-successor.json"
        for name in names:
            source_file, snapshot_file = ledger / name, snapshot / name
            if (not source_file.is_file() or not snapshot_file.is_file()
                    or sha256_file(source_file) != sha256_file(snapshot_file)):
                raise GateError("dry-run ledger snapshot is missing, stale, or differs from canonical history")
        if source_successor.exists() != snapshot_successor.exists() or (
                source_successor.exists() and sha256_file(source_successor) != sha256_file(snapshot_successor)):
            raise GateError("dry-run successor cache differs from canonical ledger state")
        predecessor_config["ledger_dir"] = snapshot
        successor_config["ledger_dir"] = snapshot
        ledger = snapshot
    destination = destination.resolve()
    with (ledger / "process-budget.lock").open("rb" if dry_run else "a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH if dry_run else fcntl.LOCK_EX)
        state = json.loads((ledger / "process-budget.json").read_bytes())
        raw_events = [json.loads(line) for line in (ledger / "process-events.jsonl").read_bytes().splitlines()]
        events = _read_process_ledger_events(ledger)
        record_path = ledger / "protocol-successor.json"
        if record_path.exists():
            existing = json.loads(record_path.read_bytes())
            if (existing.get("event") != "post_smoke_correction_authorized"
                    or existing.get("successor_protocol_sha256") != successor_sha
                    or Path(existing.get("successor_program_dir", "")).resolve() != destination
                    or existing.get("correction_spec_sha256") != sha256_file(correction_spec_path)
                    or existing.get("authorization_sha256") != sha256_file(authorization_path)
                    or existing.get("review_decision_sha256") != sha256_file(review_path)):
                raise GateError("the canonical ledger already has a different one-shot correction")
            _check_smoke_correction_package(destination, successor_config, successor_sha,
                                            existing, events)
            active_events = _read_process_ledger_events(ledger)
            if (state.get("frozen_protocol_sha256") == predecessor_sha
                    and state.get("event_count") == existing.get("event_index")
                    and state.get("ledger_head") == existing.get("previous_hash")):
                allocation = existing.get("allocation_amendment")
                if allocation is not None:
                    state.update(max_lifetime_invocations=allocation["new_invocation_ceiling"],
                                 max_lifetime_cpu_seconds=allocation["new_cpu_ceiling_seconds"],
                                 max_lifetime_wall_seconds=allocation["new_wall_ceiling_seconds"])
                state.update(frozen_protocol_sha256=successor_sha,
                             event_count=len(active_events),
                             ledger_head=active_events[-1]["event_sha256"])
                _replace_process_budget(ledger, state)
            elif not (state.get("frozen_protocol_sha256") == successor_sha
                      and state.get("event_count") == len(active_events)
                      and state.get("ledger_head") == active_events[-1]["event_sha256"]):
                raise GateError("one-shot correction activation cache is inconsistent")
            _verify_process_ledger(ledger, state, successor_sha,
                                   successor_config.get("continuation_plan"))
            return successor_sha
        if _active_protocol_sha256(events) != predecessor_sha:
            raise GateError("smoke-correction predecessor is not the active canonical protocol")
        _verify_process_ledger(ledger, state, predecessor_sha,
                               predecessor_config.get("continuation_plan"), events_override=events)
        requested_deadline = spec.get("deadline_monotonic_ns")
        if spec.get("allocation_amendment") is not None:
            requested_deadline = time.monotonic_ns() + int(spec["deadline_seconds"] * 1_000_000_000)
        _validate_smoke_correction_prefix(predecessor_directory, predecessor, predecessor_sha,
                                          successor, spec, state, events, enforce_deadline=True,
                                          deadline_override=requested_deadline)
        if (spec.get("predecessor_ledger_head") != state.get("ledger_head")
                or spec.get("predecessor_ledger_head") != raw_events[-1].get("event_sha256")):
            raise GateError("smoke-correction is stale: predecessor ledger head changed")
        allocation = spec.get("allocation_amendment")
        _smoke_correction_remaining_fits(successor, successor_config, state,
                                         requested_deadline, allocation)
        if dry_run:
            if destination.exists():
                raise GateError("read-only smoke-correction dry run requires an unused destination")
            return successor_sha
        event_body = {
            "schema": 1, "event": "post_smoke_correction_authorized",
            "program_id": predecessor_config["program_id"],
            "predecessor_protocol_sha256": predecessor_sha,
            "successor_protocol_sha256": successor_sha,
            "predecessor_program_dir": str(predecessor_directory.resolve()),
            "successor_program_dir": str(destination),
            "event_index": len(raw_events), "correction_attempt": 1,
            "predecessor_ledger_head": state["ledger_head"],
            "correction_spec_path": str(correction_spec_path.resolve()),
            "correction_spec_sha256": sha256_file(correction_spec_path),
            "authorization_path": str(authorization_path.resolve()),
            "authorization_sha256": sha256_file(authorization_path),
            "review_decision_path": str(review_path.resolve()),
            "review_decision_sha256": sha256_file(review_path),
            "compatibility_sha256": compatibility,
            "deadline_monotonic_ns": requested_deadline,
            "deadline_boot_id": (_kernel_boot_id() if allocation is not None else spec["deadline_boot_id"]),
        }
        if allocation is not None:
            event_body["allocation_amendment"] = allocation
            event_body["allocation_amendment_sha256"] = sha256_bytes(canonical_json(allocation))
        event = {**event_body, "previous_hash": state["ledger_head"]}
        event["event_sha256"] = sha256_bytes(compact_json(event))
        _write_successor_package(destination, successor, successor_sha, event)
        _atomic_write_successor_record(record_path, event)
        state["frozen_protocol_sha256"] = successor_sha
        if allocation is not None:
            state["max_lifetime_invocations"] = allocation["new_invocation_ceiling"]
            state["max_lifetime_cpu_seconds"] = allocation["new_cpu_ceiling_seconds"]
            state["max_lifetime_wall_seconds"] = allocation["new_wall_ceiling_seconds"]
        state["event_count"] += 1
        state["ledger_head"] = event["event_sha256"]
        _replace_process_budget(ledger, state)
        _verify_process_ledger(ledger, state, successor_sha,
                               successor_config.get("continuation_plan"))
    return successor_sha


def _replace_exact_strings(value: object, replacements: dict[str, str]) -> object:
    if isinstance(value, dict):
        return {key: _replace_exact_strings(item, replacements) for key, item in value.items()}
    if isinstance(value, list):
        return [_replace_exact_strings(item, replacements) for item in value]
    if isinstance(value, str):
        return replacements.get(value, value)
    return value


def _completed_synthetic_recovery_successor(predecessor: dict,
                                             replacements: dict[str, str]) -> dict:
    """Construct the only permitted successor for this completed preflight defect."""
    old_ids = set(SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS.values())
    if set(replacements) != old_ids or len(set(replacements.values())) != 4:
        raise GateError("synthetic recovery must replace exactly the four original preflight stage IDs")
    for stage, old_id in SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS.items():
        new_id = replacements[old_id]
        if (not isinstance(new_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,95}", new_id)
                or not new_id.startswith(f"{old_id}-recovery-") or new_id == old_id):
            raise GateError(f"synthetic recovery requires a fresh {stage} run identity")
    successor = _replace_exact_strings(copy.deepcopy(predecessor), replacements)
    successor["program_budget"]["max_lifetime_invocations"] = SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS

    # Pin the corrected production-stage package from the reviewed local f07faa71
    # benchmark commit. These are the only allowed software artifact changes.
    artifacts = {row["id"]: row for row in successor["artifacts"]}
    original_artifacts = {row["id"]: row for row in predecessor["artifacts"]}
    for artifact_id, expected_old in (
            ("source-pipeline_stage", "b335b79b119d40b708b500120ae8d9f3e9494b1ed739155849358182d61f2d4e"),
            ("source-prepare_program", "ae8c0b075fcff4ebf5579829b68ca65acc5594f1f9042189711e6ee14ec39d25"),
            ("source-test_export_contracts", "b0ba9224e2239ca2438fa5cff1664d30dd6c2a7ee055760eded5d01f84651b62"),
            ("source-admission_pipeline_stage", SYNTHETIC_PREFLIGHT_RECOVERY_SOURCE_HASHES[
                "source-admission_pipeline_stage"])):
        if artifact_id not in original_artifacts or original_artifacts[artifact_id].get("sha256") != expected_old:
            raise GateError(f"retained predecessor does not contain the reviewed {artifact_id} identity")
    for artifact_id in ("source-pipeline_stage", "source-prepare_program", "source-test_export_contracts"):
        row = artifacts.get(artifact_id)
        if row is None:
            raise GateError(f"corrected protocol lacks {artifact_id}")
        path = Path(row["path"])
        if not path.is_file():
            raise GateError(f"corrected production stage source is unavailable: {artifact_id}")
        observed = sha256_file(path)
        if observed != SYNTHETIC_PREFLIGHT_RECOVERY_SOURCE_HASHES[artifact_id]:
            raise GateError(f"corrected production stage source is not the reviewed f07faa71 content: {artifact_id}")
        row["sha256"] = observed
    successor["artifacts"] = [row for row in successor["artifacts"]
                               if row["id"] != "source-admission_pipeline_stage"]
    for stage in successor["pipeline_descriptor"]["stages"].values():
        stage["dependencies"] = [item for item in stage["dependencies"]
                                 if item != "source-admission_pipeline_stage"]
    from research_pipeline import descriptor_digest
    successor["pipeline_descriptor"]["sha256"] = descriptor_digest(successor["pipeline_descriptor"])
    successor["pipeline_identity"]["descriptor_sha256"] = successor["pipeline_descriptor"]["sha256"]
    return successor


def _verify_preflight_receipt_binding(directory: Path, run: dict, reserved: dict,
                                      completed: dict, protocol_sha: str) -> dict:
    run_id = run["run_id"]
    expected_receipt = (directory / "runs" / run_id / "receipt.json").resolve()
    receipt_path = Path(completed.get("receipt_path", "")).resolve()
    if (reserved.get("run_id") != run_id or completed.get("run_id") != run_id
            or reserved.get("protocol_sha256") != protocol_sha
            or completed.get("protocol_sha256") != protocol_sha
            or reserved.get("phase_id") != "preflight"
            or reserved.get("stage_id") != run.get("stage_id")
            or completed.get("status") != "completed" or receipt_path != expected_receipt
            or not receipt_path.is_file()
            or sha256_file(receipt_path) != completed.get("receipt_sha256")):
        raise GateError("completed synthetic preflight receipt is missing, unbound, or changed")
    receipt = json.loads(receipt_path.read_bytes())
    if (receipt.get("run_id") != run_id or receipt.get("status") != "completed"
            or receipt.get("protocol_sha256") != protocol_sha
            or receipt.get("phase_id") != "preflight"
            or receipt.get("stage_id") != run.get("stage_id")
            or receipt.get("invocation_id") != completed.get("invocation_id")
            or receipt.get("command") != reserved.get("command")
            or receipt.get("executable_sha256") != reserved.get("executable_sha256")
            or receipt.get("limits") != reserved.get("limits")
            or receipt.get("runtime_files") != reserved.get("runtime_files")
            or receipt.get("input_slot_hashes") != reserved.get("input_slot_hashes")
            or receipt.get("input_slot_paths") != reserved.get("input_slot_paths")):
        raise GateError("synthetic preflight receipt content differs from its authenticated reservation")
    for stream in ("stdout", "stderr"):
        path = expected_receipt.parent / f"{stream}.bin"
        if not path.is_file() or sha256_file(path) != receipt.get(f"{stream}_sha256"):
            raise GateError(f"retained preflight {stream} evidence is missing or changed")
    for slot, path_value in receipt.get("input_slot_paths", {}).items():
        paths = path_value if isinstance(path_value, list) else [path_value]
        hashes = receipt.get("input_slot_hashes", {}).get(slot)
        hashes = hashes if isinstance(hashes, list) else [hashes]
        if not paths or len(paths) != len(hashes):
            raise GateError("retained preflight input evidence has ambiguous slot bindings")
        for path, digest in zip(paths, hashes):
            if not Path(path).is_file() or sha256_file(Path(path)) != digest:
                raise GateError("retained preflight input fixture is missing or hash-mismatched")
    for slot, output in receipt.get("output_slots", {}).items():
        path = Path(output.get("path", ""))
        reserved_path = reserved.get("output_slot_paths", {}).get(slot)
        if (not path.is_file() or sha256_file(path) != output.get("sha256")
                or reserved_path is None or path.resolve() != Path(reserved_path).resolve()
                or str(path.resolve()).startswith(str(directory.resolve()) + "/runs/") is False):
            raise GateError(f"retained preflight output slot {slot} is missing, unbound, or changed")
    return receipt


def _verify_completed_synthetic_preflight_failure(directory: Path, protocol: dict,
                                                   state: dict, events: list[dict],
                                                   protocol_sha: str) -> str:
    """Recompute the one known failure from immutable four-stage evidence."""
    if (protocol.get("program_budget", {}).get("program_id") != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM
            or protocol_sha != SYNTHETIC_PREFLIGHT_RECOVERY_PREDECESSOR
            or state.get("ledger_head") != SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD
            or len(events) != 9 or state.get("event_count") != 9
            or state.get("invocations_reserved") != 4 or state.get("pending") is not None
            or state.get("qualification_status") != "preflight_pending"
            or state.get("terminal_status") is not None
            or state.get("max_lifetime_invocations") != SYNTHETIC_PREFLIGHT_RECOVERY_OLD_INVOCATIONS
            or state.get("max_lifetime_cpu_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING
            or state.get("max_lifetime_wall_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING):
        raise GateError("predecessor is not the exact unqualified completed synthetic preflight")
    if _active_protocol_sha256(events) != protocol_sha:
        raise GateError("synthetic recovery refuses an inactive or superseded predecessor")
    if any(item.get("event") in {"qualified", "program_started", "coordinator_phase_started"}
           for item in events):
        raise GateError("synthetic recovery refuses qualification, started deadline, or target execution")
    if any(item.get("event") == "reserved" and item.get("phase_id") != "preflight"
           for item in events):
        raise GateError("synthetic recovery refuses a ledger with a scientific or non-preflight run")
    runs_by_id = {row.get("run_id"): row for row in protocol.get("runs", [])}
    reserved_by_id = {row.get("run_id"): row for row in events if row.get("event") == "reserved"}
    completed_by_id = {row.get("run_id"): row for row in events if row.get("event") == "completed"}
    expected_ids = set(SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS.values())
    if (set(reserved_by_id) != expected_ids or set(completed_by_id) != expected_ids
            or not expected_ids.issubset(runs_by_id)):
        raise GateError("synthetic recovery requires exactly four completed original stage invocations")
    receipt_hashes = {}
    for run_id in sorted(expected_ids):
        receipt = _verify_preflight_receipt_binding(
            directory, runs_by_id[run_id], reserved_by_id[run_id], completed_by_id[run_id], protocol_sha)
        receipt_hashes[run_id] = completed_by_id[run_id]["receipt_sha256"]

    qualification = protocol.get("preflight_qualification", {})
    bindings = qualification.get("expected_score_bindings")
    if not isinstance(bindings, list) or len(bindings) != 255 or len({row.get("run_id") for row in bindings}) != 255:
        raise GateError("retained synthetic qualification matrix is incomplete or ambiguous")
    manifests = {}
    for stage, filename in (("runner", "preflight-runner.json"),
                            ("scorer", "preflight-scorer.json"),
                            ("aggregator", "preflight-aggregator.json")):
        path = directory / "inputs" / filename
        receipt = json.loads((directory / "runs" / SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS[stage]
                              / "receipt.json").read_bytes())
        expected = receipt.get("input_slot_hashes", {}).get("run_manifest")
        if (not path.is_file() or sha256_file(path) != expected):
            raise GateError("retained synthetic stage manifest is missing or differs from its receipt")
        manifests[stage] = json.loads(path.read_bytes())
    runner, scorer, aggregate = manifests["runner"], manifests["scorer"], manifests["aggregator"]
    if (runner.get("expected_run_count") != 255 or scorer.get("expected_run_count") != 255
            or aggregate.get("expected_run_count") != 255
            or runner.get("runs") != [{key: row[key] for key in ("run_id", "control_id", "method", "seed")}
                                     | {"training_artifact": next(c["training"]["id"] for c in runner["controls"]
                                                                     if c["id"] == row["control_id"])}
                                     for row in bindings]):
        raise GateError("retained preflight runner does not use the exact training-only 255-run matrix")
    binding_keys = ("run_id", "control_id", "method", "seed")
    if any([{key: row.get(key) for key in binding_keys} for row in manifest.get("runs", [])] != bindings
           for manifest in (scorer, aggregate)):
        raise GateError("retained synthetic stages disagree about a run identity or dataset association")
    if any("assessment" in str(key).lower() for key in runner):
        raise GateError("retained runner manifest exposed synthetic assessment data")

    controls = {row["id"]: row for row in runner["controls"]}
    score_controls = {row["id"]: row for row in scorer["controls"]}
    for control_id, control in controls.items():
        training = control["training"]
        training_path = Path(training["path"])
        if not training_path.is_file() or sha256_file(training_path) != training["sha256"]:
            raise GateError("retained synthetic training fixture is missing or changed")
        rows = json.loads(training_path.read_bytes()).get("rows")
        if (not isinstance(rows, list) or len(rows) != 4
                or [row.get("expected") for row in rows] != [0, 0, 0, 0]):
            raise GateError("retained synthetic training fixture does not match the recorded defect case")
        assessment = score_controls.get(control_id, {}).get("assessment", {})
        assessment_path = Path(assessment.get("path", ""))
        if not assessment_path.is_file() or sha256_file(assessment_path) != assessment.get("sha256"):
            raise GateError("retained synthetic assessment fixture is missing or changed")
        assessment_rows = json.loads(assessment_path.read_bytes()).get("rows")
        if (not isinstance(assessment_rows, list) or len(assessment_rows) != 3
                or [row.get("expected") for row in assessment_rows] != [0, 0, 0]):
            raise GateError("retained assessment fixture does not match the recorded four/three split")

    runner_output = json.loads((directory / "runs" / SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS["runner"]
                                / "outputs" / "candidate_outputs.json").read_bytes())
    verifier_output = json.loads((directory / "runs" / SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS["verifier"]
                                  / "outputs" / "verified_receipts.json").read_bytes())
    score_output = json.loads((directory / "runs" / SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS["scorer"]
                               / "outputs" / "scores_output.json").read_bytes())
    report = json.loads((directory / "runs" / SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS["aggregator"]
                         / "outputs" / "report_output.json").read_bytes())
    maps = []
    for rows in (runner_output, verifier_output, score_output):
        if (not isinstance(rows, list) or len(rows) != 255
                or len({row.get("run_id") for row in rows if isinstance(row, dict)}) != 255):
            raise GateError("retained stage output has missing or duplicate synthetic run identities")
        maps.append({row["run_id"]: row for row in rows})
    candidate_by_id, verifier_by_id, score_by_id = maps
    if set(candidate_by_id) != {row["run_id"] for row in bindings}:
        raise GateError("retained candidate output identities differ from the frozen synthetic matrix")
    for binding in bindings:
        candidate, verification, score = (mapping[binding["run_id"]] for mapping in maps)
        if any(row.get(key) != binding.get(key) for row in (candidate, verification, score)
               for key in ("run_id", "control_id", "method", "seed")):
            raise GateError("retained synthetic stage output binding is incorrect")
        if (candidate.get("predictions") != [0]
                or candidate.get("training_artifact") != controls[binding["control_id"]]["training"]["id"]
                or candidate.get("training_sha256") != controls[binding["control_id"]]["training"]["sha256"]
                or verification.get("status") != "verified"
                or verification.get("candidate_sha256") != sha256_bytes(compact_json(candidate))
                or score.get("assessment_artifact") != score_controls[binding["control_id"]]["assessment"]["id"]
                or score.get("assessment_sha256") != score_controls[binding["control_id"]]["assessment"]["sha256"]
                or score.get("exact") is not False or score.get("checked_observations") != 3):
            raise GateError("retained synthetic evidence does not reproduce the exact known length/score failure")
    if (not isinstance(report, dict) or report.get("status") != "passed"
            or report.get("assessment_source") != "synthetic"
            or report.get("run_count") != 255 or report.get("scored_run_count") != 255
            or report.get("exact_run_count") != 0
            or report.get("run_ids") != [row["run_id"] for row in bindings]
            or report.get("run_bindings") != bindings
            or sum(row.get("exact") is True for row in score_output) != 0):
        raise GateError("retained aggregator no longer reproduces the false-positive zero-exact report")
    return sha256_bytes(canonical_json({
        "protocol_sha256": protocol_sha, "ledger_head": state["ledger_head"],
        "stage_receipt_sha256": receipt_hashes,
        "candidate_output_sha256": sha256_file(directory / "runs" / SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS["runner"]
                                                / "outputs" / "candidate_outputs.json"),
        "score_output_sha256": sha256_file(directory / "runs" / SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS["scorer"]
                                            / "outputs" / "scores_output.json"),
        "aggregate_output_sha256": sha256_file(directory / "runs" / SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS["aggregator"]
                                                / "outputs" / "report_output.json"),
        "reason": "training-vector-length-1-vs-4;assessment-length-3;zero-exact-aggregate-reported-passed",
    }))


def _recovery_resource_fit(successor_config: dict, state: dict) -> None:
    if (state.get("max_lifetime_cpu_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING
            or state.get("max_lifetime_wall_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING
            or successor_config["budget"].get("max_lifetime_cpu_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING
            or successor_config["budget"].get("max_lifetime_wall_seconds") != SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING
            or successor_config["budget"].get("max_lifetime_invocations") != SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS):
        raise GateError("synthetic recovery may raise only the invocation ceiling from 273 to 277")
    cpu_reservation = successor_config["planned_cpu_seconds"]
    wall_reservation = successor_config["planned_wall_seconds"]
    if (state["invocations_reserved"] + len(successor_config["runs"]) > SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS
            or state["cpu_seconds_charged"] + cpu_reservation > SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING
            or state["wall_seconds_charged"] + wall_reservation > SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING
            or cpu_reservation > successor_config["limits"]["max_total_cpu_seconds"]
            or wall_reservation > successor_config["limits"]["max_total_wall_seconds"]):
        raise GateError("complete remaining benchmark reservations exceed the unchanged cumulative resource ceilings")


def _load_completed_synthetic_recovery(predecessor_directory: Path, predecessor: dict,
                                       predecessor_sha: str, successor: dict, successor_sha: str,
                                       spec_path: Path, authorization_path: Path,
                                       review_path: Path, failure_sha: str) -> tuple[dict, dict, dict]:
    spec, authorization, review = (json.loads(path.read_bytes())
                                   for path in (spec_path, authorization_path, review_path))
    spec_sha = sha256_file(spec_path)
    if (set(spec) != {"schema", "program_id", "correction_id", "predecessor_protocol_sha256",
                      "predecessor_ledger_head", "successor_protocol_sha256", "replacement_run_ids",
                      "failure_evidence_sha256", "preserved_science_sha256"}
            or spec.get("schema") != 1 or spec.get("program_id") != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM
            or spec.get("predecessor_protocol_sha256") != predecessor_sha
            or spec.get("predecessor_ledger_head") != SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD
            or spec.get("successor_protocol_sha256") != successor_sha
            or spec.get("failure_evidence_sha256") != failure_sha):
        raise GateError("completed synthetic recovery specification is not bound to retained failure evidence")
    correction_id = spec.get("correction_id")
    if not isinstance(correction_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,64}", correction_id):
        raise GateError("synthetic recovery correction ID is invalid")
    replacements = spec.get("replacement_run_ids")
    if not isinstance(replacements, dict):
        raise GateError("synthetic recovery replacement map is missing")
    for old in SYNTHETIC_PREFLIGHT_RECOVERY_STAGE_IDS.values():
        if replacements.get(old) != f"{old}-recovery-{correction_id}":
            raise GateError("replacement preflight stage IDs are not fresh and deterministically bound")
    expected = _completed_synthetic_recovery_successor(predecessor, replacements)
    if successor != expected:
        raise GateError("corrected protocol changes protected benchmark science or exceeds the minimal recovery")
    preserved = copy.deepcopy(predecessor)
    preserved["program_budget"]["max_lifetime_invocations"] = SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS
    if spec.get("preserved_science_sha256") != sha256_bytes(canonical_json(preserved)):
        raise GateError("synthetic recovery scientific-plan digest does not match the exact successor projection")
    if (not isinstance(authorization, dict)
            or authorization != {
                "schema": 1, "authorization_id": "completed-synthetic-preflight-recovery-r1",
                "authorized": True, "program_id": spec["program_id"],
                "predecessor_protocol_sha256": predecessor_sha,
                "predecessor_ledger_head": spec["predecessor_ledger_head"],
                "successor_protocol_sha256": successor_sha,
                "correction_spec_sha256": spec_sha,
                "prior_invocation_ceiling": 273, "new_invocation_ceiling": 277,
                "cpu_ceiling_seconds": 18000, "wall_ceiling_seconds": 25200,
                "max_recoveries": 1,
            }):
        raise GateError("explicit one-shot authorization does not match the user-approved invocation amendment")
    review_log = Path(review.get("review_log_path", "")) if isinstance(review, dict) else Path()
    if (not isinstance(review, dict) or review.get("decision") != "ready"
            or review.get("inspected") is not True
            or review.get("candidate_protocol_sha256") != successor_sha
            or review.get("correction_spec_sha256") != spec_sha
            or not isinstance(review.get("review_log_sha256"), str)
            or not review_log.is_file() or sha256_file(review_log) != review.get("review_log_sha256")
            or not isinstance(review.get("commands"), list) or not review["commands"]
            or any(item.get("exit_code") != 0 for item in review["commands"])):
        raise GateError("independent review does not qualify the exact recovery protocol and test evidence")
    _require_sha256(review["review_log_sha256"], "synthetic recovery review log SHA256")
    return spec, authorization, review


def _write_completed_synthetic_recovery_package(destination: Path, predecessor_directory: Path,
                                                successor: dict, digest: str, event: dict) -> None:
    if destination.exists():
        try:
            current, current_sha = _read_frozen_program_unchecked(destination)
            saved = json.loads((destination / "SUCCESSOR.json").read_bytes())
        except (OSError, json.JSONDecodeError, GateError) as error:
            raise GateError("recovery destination contains incomplete immutable evidence") from error
        if current_sha != digest or current != successor or saved != event:
            raise GateError("recovery destination already contains a different immutable package")
        return
    inputs = predecessor_directory / "inputs"
    if not inputs.is_dir() or any(path.is_symlink() or not path.is_file() for path in inputs.rglob("*")):
        raise GateError("predecessor controller inputs are missing or ambiguous")
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{destination.name}.staging-", dir=destination.parent))
    try:
        write_exclusive(staging / "program.json", canonical_json(successor))
        write_exclusive(staging / "PROGRAM.sha256", f"{digest}  program.json\n".encode("ascii"))
        write_exclusive(staging / "SUCCESSOR.json", canonical_json(event))
        copied_inputs = staging / "inputs"
        copied_inputs.mkdir()
        for source in sorted(inputs.rglob("*")):
            if source.is_file():
                relative = source.relative_to(inputs)
                target = copied_inputs / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                write_exclusive(target, source.read_bytes())
        _fsync_directory(copied_inputs)
        _fsync_directory(staging)
        os.rename(staging, destination)
        _fsync_directory(destination.parent)
    except BaseException:
        if staging.exists():
            for path in sorted(staging.rglob("*"), reverse=True):
                if path.is_file():
                    path.unlink()
                elif path.is_dir():
                    path.rmdir()
            staging.rmdir()
        raise


def recover_completed_synthetic_preflight(predecessor_directory: Path, source: Path,
                                          destination: Path, recovery_spec_path: Path,
                                          authorization_path: Path, review_path: Path,
                                          ledger_snapshot: Path | None = None) -> str:
    """Append one reviewed successor after this exact completed-but-invalid preflight."""
    predecessor, predecessor_sha = _read_frozen_program_unchecked(predecessor_directory)
    if (predecessor_sha != SYNTHETIC_PREFLIGHT_RECOVERY_PREDECESSOR
            or predecessor.get("program_budget", {}).get("program_id") != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM):
        raise GateError("synthetic preflight recovery is restricted to the exact retained benchmark predecessor")
    successor = json.loads(source.read_bytes())
    successor_sha = sha256_bytes(canonical_json(successor))
    ledger = Path(predecessor["program_budget"]["ledger_dir"]).resolve()
    read_lock = None
    if ledger_snapshot is not None:
        snapshot = ledger_snapshot.resolve()
        if snapshot == ledger or not snapshot.is_dir():
            raise GateError("disposable ledger snapshot must be separate from the canonical ledger")
        with (ledger / "process-budget.lock").open("rb") as read_lock:
            fcntl.flock(read_lock, fcntl.LOCK_SH)
            canonical_events = ledger / "process-events.jsonl"
            snapshot_events = snapshot / "process-events.jsonl"
            if not canonical_events.is_file() or not snapshot_events.is_file():
                raise GateError("disposable ledger snapshot is missing its predecessor event chain")
            canonical_record, snapshot_record = ledger / "protocol-successor.json", snapshot / "protocol-successor.json"
            if not snapshot_record.exists():
                for name in ("process-events.jsonl", "process-budget.json", "process-budget.lock"):
                    left, right = ledger / name, snapshot / name
                    if not left.is_file() or not right.is_file() or sha256_file(left) != sha256_file(right):
                        raise GateError("disposable ledger snapshot differs from the canonical predecessor")
                if canonical_record.exists():
                    raise GateError("canonical ledger already has a successor; disposable replay is stale")
            else:
                base_lines = canonical_events.read_bytes().splitlines()
                snapshot_lines = snapshot_events.read_bytes().splitlines()
                if (canonical_record.exists() or len(snapshot_lines) < len(base_lines)
                        or snapshot_lines[:len(base_lines)] != base_lines):
                    raise GateError("disposable recovery ledger does not preserve the exact canonical predecessor prefix")
        ledger = snapshot
    destination = destination.resolve()
    with (ledger / "process-budget.lock").open("rb" if ledger_snapshot else "a+b") as lock:
        # Disposable qualification is still mutable: serialize concurrent
        # recovery attempts against the snapshot just as against the live log.
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads((ledger / "process-budget.json").read_bytes())
        raw_events = [json.loads(line) for line in (ledger / "process-events.jsonl").read_bytes().splitlines()]
        events = _read_process_ledger_events(ledger)
        record_path = ledger / "protocol-successor.json"
        if record_path.exists():
            existing = json.loads(record_path.read_bytes())
            if (existing.get("event") != "completed_synthetic_preflight_recovery_authorized"
                    or existing.get("successor_protocol_sha256") != successor_sha
                    or Path(existing.get("successor_program_dir", "")).resolve() != destination
                    or existing.get("recovery_spec_sha256") != sha256_file(recovery_spec_path)
                    or existing.get("authorization_sha256") != sha256_file(authorization_path)
                    or existing.get("review_decision_sha256") != sha256_file(review_path)):
                raise GateError("the ledger already contains a different one-shot synthetic recovery")
            prefix_events = events[:9]
            prefix_state = dict(state)
            prefix_state.update(frozen_protocol_sha256=predecessor_sha,
                                max_lifetime_invocations=SYNTHETIC_PREFLIGHT_RECOVERY_OLD_INVOCATIONS,
                                event_count=9, ledger_head=SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD,
                                invocations_reserved=4, pending=None,
                                qualification_status="preflight_pending",
                                cpu_seconds_charged=sum(float(row["charged_cpu_seconds"]) for row in prefix_events
                                                        if row.get("event") == "completed"),
                                wall_seconds_charged=sum(float(row["charged_wall_seconds"]) for row in prefix_events
                                                         if row.get("event") == "completed"))
            _verify_process_ledger(ledger, prefix_state, predecessor_sha, events_override=prefix_events)
            failure_sha = _verify_completed_synthetic_preflight_failure(
                predecessor_directory, predecessor, prefix_state, prefix_events, predecessor_sha)
            successor_config = _validate_bounded_program(successor)
            successor_config["ledger_dir"] = ledger
            _recovery_resource_fit(successor_config, prefix_state)
            spec, _, _ = _load_completed_synthetic_recovery(
                predecessor_directory, predecessor, predecessor_sha, successor, successor_sha,
                recovery_spec_path, authorization_path, review_path, failure_sha)
            _check_completed_synthetic_recovery_package(destination, successor, successor_sha, existing,
                                                       predecessor_directory, recovery_spec_path,
                                                       authorization_path, review_path, events)
            if (state.get("frozen_protocol_sha256") == predecessor_sha
                    and state.get("event_count") == existing.get("event_index")
                    and state.get("ledger_head") == existing.get("previous_hash")):
                state.update(frozen_protocol_sha256=successor_sha,
                             max_lifetime_invocations=SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS,
                             event_count=len(events), ledger_head=events[-1]["event_sha256"])
                _replace_process_budget(ledger, state)
            elif not (state.get("frozen_protocol_sha256") == successor_sha
                      and state.get("max_lifetime_invocations") == SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS
                      and state.get("event_count") == len(events)
                      and state.get("ledger_head") == events[-1]["event_sha256"]):
                raise GateError("synthetic recovery restart found an inconsistent ledger cache")
            _verify_process_ledger(ledger, state, successor_sha)
            return successor_sha
        if state.get("frozen_protocol_sha256") != predecessor_sha:
            raise GateError("synthetic recovery predecessor is inactive or its ledger cache is stale")
        _verify_process_ledger(ledger, state, predecessor_sha, events_override=events)
        if (state.get("ledger_head") != SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD
                or events[-1].get("event_sha256") != SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD):
            raise GateError("synthetic recovery predecessor ledger head changed")
        failure_sha = _verify_completed_synthetic_preflight_failure(
            predecessor_directory, predecessor, state, events, predecessor_sha)
        successor_config = _validate_bounded_program(successor)
        if successor_config["ledger_dir"] != Path(predecessor["program_budget"]["ledger_dir"]).resolve():
            raise GateError("corrected synthetic protocol must preserve the canonical benchmark ledger")
        successor_config["ledger_dir"] = ledger
        _recovery_resource_fit(successor_config, state)
        spec, authorization, review = _load_completed_synthetic_recovery(
            predecessor_directory, predecessor, predecessor_sha, successor, successor_sha,
            recovery_spec_path, authorization_path, review_path, failure_sha)
        if record_path.exists() or _active_protocol_sha256(events) != predecessor_sha:
            raise GateError("synthetic recovery was already used or predecessor is not active")
        spec_sha, auth_sha, review_sha = map(sha256_file,
                                             (recovery_spec_path, authorization_path, review_path))
        event = {
            "schema": 1, "event": "completed_synthetic_preflight_recovery_authorized",
            "program_id": SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM,
            "predecessor_protocol_sha256": predecessor_sha,
            "successor_protocol_sha256": successor_sha,
            "predecessor_program_dir": str(predecessor_directory.resolve()),
            "successor_program_dir": str(destination),
            "predecessor_ledger_head": state["ledger_head"],
            "event_index": len(raw_events), "recovery_attempt": 1,
            "recovery_id": spec["correction_id"], "failure_evidence_sha256": failure_sha,
            "recovery_spec_path": str(recovery_spec_path.resolve()), "recovery_spec_sha256": spec_sha,
            "authorization_path": str(authorization_path.resolve()), "authorization_sha256": auth_sha,
            "review_decision_path": str(review_path.resolve()), "review_decision_sha256": review_sha,
            "prior_invocation_ceiling": SYNTHETIC_PREFLIGHT_RECOVERY_OLD_INVOCATIONS,
            "new_invocation_ceiling": SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS,
            "cpu_ceiling_seconds": SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING,
            "wall_ceiling_seconds": SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING,
            "allocation_sha256": sha256_bytes(canonical_json({
                "prior_invocation_ceiling": SYNTHETIC_PREFLIGHT_RECOVERY_OLD_INVOCATIONS,
                "new_invocation_ceiling": SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS,
                "cpu_ceiling_seconds": SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING,
                "wall_ceiling_seconds": SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING})),
            "previous_hash": state["ledger_head"],
        }
        event["event_sha256"] = sha256_bytes(compact_json(event))
        _write_completed_synthetic_recovery_package(destination, predecessor_directory, successor,
                                                    successor_sha, event)
        _atomic_write_successor_record(record_path, event)
        state.update(frozen_protocol_sha256=successor_sha,
                     max_lifetime_invocations=SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS,
                     event_count=state["event_count"] + 1, ledger_head=event["event_sha256"])
        _replace_process_budget(ledger, state)
        _verify_process_ledger(ledger, state, successor_sha)
        return successor_sha


def _check_completed_synthetic_recovery_package(directory: Path, protocol: dict, digest: str,
                                                event: dict, predecessor_directory: Path,
                                                spec_path: Path, authorization_path: Path,
                                                review_path: Path, events: list[dict]) -> None:
    saved, saved_digest = _read_frozen_program_unchecked(directory)
    saved_event = json.loads((directory / "SUCCESSOR.json").read_bytes())
    if saved != protocol or saved_digest != digest or saved_event != event:
        raise GateError("completed synthetic recovery package differs from the immutable ledger event")
    for path, expected, field in ((spec_path, event.get("recovery_spec_sha256"), "recovery spec"),
                                  (authorization_path, event.get("authorization_sha256"), "authorization"),
                                  (review_path, event.get("review_decision_sha256"), "review")):
        if not path.is_file() or sha256_file(path) != expected:
            raise GateError(f"completed synthetic recovery {field} evidence is missing or changed")
    if (event.get("predecessor_program_dir") != str(predecessor_directory.resolve())
            or event.get("predecessor_protocol_sha256") != SYNTHETIC_PREFLIGHT_RECOVERY_PREDECESSOR
            or event.get("predecessor_ledger_head") != SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD
            or event.get("program_id") != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM
            or event.get("recovery_attempt") != 1
            or event.get("new_invocation_ceiling") != SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS):
        raise GateError("completed synthetic recovery event identity is invalid")
    _require_sha256(event.get("failure_evidence_sha256"), "synthetic recovery failure-evidence SHA256")


def _reconcile_completed_synthetic_recovery(directory: Path, config: dict, digest: str,
                                            event: dict) -> None:
    ledger = config["ledger_dir"]
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = ledger / "process-budget.json"
        state = json.loads(state_path.read_bytes())
        events = _read_process_ledger_events(ledger)
        if (not events or events[9] != event
                or event.get("successor_protocol_sha256") != digest
                or Path(event.get("successor_program_dir", "")).resolve() != directory.resolve()):
            raise GateError("synthetic recovery successor is not the unique active ledger package")
        predecessor_dir = Path(event.get("predecessor_program_dir", "")).resolve()
        predecessor, predecessor_sha = _read_frozen_program_unchecked(predecessor_dir)
        if predecessor_sha != SYNTHETIC_PREFLIGHT_RECOVERY_PREDECESSOR:
            raise GateError("synthetic recovery predecessor protocol evidence changed")
        predecessor_state = dict(state)
        predecessor_state.update(
            frozen_protocol_sha256=predecessor_sha,
            max_lifetime_invocations=SYNTHETIC_PREFLIGHT_RECOVERY_OLD_INVOCATIONS,
            event_count=9, ledger_head=SYNTHETIC_PREFLIGHT_RECOVERY_LEDGER_HEAD,
            invocations_reserved=4, pending=None, qualification_status="preflight_pending")
        predecessor_events = events[:9]
        predecessor_state["cpu_seconds_charged"] = sum(
            float(row["charged_cpu_seconds"]) for row in predecessor_events if row.get("event") == "completed")
        predecessor_state["wall_seconds_charged"] = sum(
            float(row["charged_wall_seconds"]) for row in predecessor_events if row.get("event") == "completed")
        _verify_process_ledger(ledger, predecessor_state, predecessor_sha,
                               events_override=predecessor_events)
        failure_sha = _verify_completed_synthetic_preflight_failure(
            predecessor_dir, predecessor, predecessor_state, predecessor_events, predecessor_sha)
        if failure_sha != event.get("failure_evidence_sha256"):
            raise GateError("synthetic recovery failure evidence no longer reproduces")
        spec_path = Path(event.get("recovery_spec_path", ""))
        authorization_path = Path(event.get("authorization_path", ""))
        review_path = Path(event.get("review_decision_path", ""))
        spec, _, _ = _load_completed_synthetic_recovery(
            predecessor_dir, predecessor, predecessor_sha, config["protocol"], digest,
            spec_path, authorization_path, review_path, failure_sha)
        if (spec.get("correction_id") != event.get("recovery_id")
                or event.get("recovery_spec_sha256") != sha256_file(spec_path)
                or event.get("authorization_sha256") != sha256_file(authorization_path)
                or event.get("review_decision_sha256") != sha256_file(review_path)):
            raise GateError("synthetic recovery review and authorization do not bind the active package")
        _check_completed_synthetic_recovery_package(
            directory, config["protocol"], digest, event, predecessor_dir,
            spec_path, authorization_path, review_path, events)
        if (state.get("frozen_protocol_sha256") != digest
                or state.get("max_lifetime_invocations") != SYNTHETIC_PREFLIGHT_RECOVERY_NEW_INVOCATIONS
                or state.get("event_count") != len(events)
                or state.get("ledger_head") != events[-1]["event_sha256"]):
            raise GateError("synthetic recovery successor state cache is inconsistent")
        _verify_process_ledger(ledger, state, digest)
        fcntl.flock(lock, fcntl.LOCK_UN)


def _durable_package_sha256(directory: Path) -> str:
    """Hash every regular file in an immutable package, with path binding."""
    if not directory.is_dir() or directory.is_symlink():
        raise GateError("durable package root is missing or is a symlink")
    records = []
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise GateError("durable package contains a symlink")
        if path.is_file():
            records.append({"path": path.relative_to(directory).as_posix(),
                            "sha256": sha256_file(path), "size": path.stat().st_size})
        elif not path.is_dir():
            raise GateError("durable package contains an unsupported filesystem object")
    return sha256_bytes(canonical_json(records))


def _durable_payload_sha256(directory: Path, excluded: set[str] | None = None) -> str:
    payload = directory / "inputs"
    if not payload.is_dir() or payload.is_symlink():
        raise GateError("durable successor inputs are missing")
    excluded = excluded or set()
    records = []
    for path in sorted(payload.rglob("*")):
        if path.is_symlink():
            raise GateError("durable successor inputs contain a symlink")
        if path.is_file():
            relative = path.relative_to(payload).as_posix()
            if relative in excluded:
                continue
            records.append({"path": relative,
                            "sha256": sha256_file(path), "size": path.stat().st_size})
        elif not path.is_dir():
            raise GateError("durable successor inputs contain an unsupported filesystem object")
    return sha256_bytes(canonical_json(records))


def _validate_durable_successor_resource_fit(config: dict, state: dict) -> None:
    """Require the entire unstarted matrix to fit after historical charges."""
    cpu_cap = SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING
    wall_cap = SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING
    invocation_cap = SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS
    budget = config.get("budget", {})
    cpu = config.get("planned_cpu_seconds")
    wall = config.get("planned_wall_seconds")
    runs = config.get("runs", [])
    if (state.get("max_lifetime_cpu_seconds") != cpu_cap
            or state.get("max_lifetime_wall_seconds") != wall_cap
            or budget.get("max_lifetime_cpu_seconds") != cpu_cap
            or budget.get("max_lifetime_wall_seconds") != wall_cap
            or budget.get("max_lifetime_invocations") != invocation_cap
            or type(cpu) not in (int, float) or not math.isfinite(cpu)
            or type(wall) not in (int, float) or not math.isfinite(wall)
            or type(runs) is not list
            or state.get("invocations_reserved", 0) + len(runs) > invocation_cap
            or state.get("cpu_seconds_charged", 0) + cpu > cpu_cap
            or state.get("wall_seconds_charged", 0) + wall > wall_cap
            or cpu > config.get("limits", {}).get("max_total_cpu_seconds", -1)
            or wall > config.get("limits", {}).get("max_total_wall_seconds", -1)):
        raise GateError("complete durable successor reservations exceed cumulative campaign ceilings")


def _durable_runtime_claims(predecessor: dict, successor: dict | None = None) -> dict[str, str]:
    """Rebuild the already-qualified runtime mapping from pinned artifacts.

    The pre-PR136 run manifests omitted these claims even though the frozen
    pipeline descriptor and runtime artifacts identify the same installations.
    Derive the missing interpreter/project paths from those pinned runtime
    locations; do not copy a temporary adapter output or trust caller input.
    """
    source_program = successor if successor is not None else predecessor
    artifacts = {item.get("id"): item for item in source_program.get("artifacts", [])}

    def artifact_path(ident: str) -> Path:
        item = artifacts.get(ident)
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise GateError(f"durable successor is missing pinned runtime artifact {ident}")
        path = Path(item["path"]).absolute()
        if not path.exists() or path.is_symlink() or sha256_file(path) != item.get("sha256"):
            raise GateError(f"pinned runtime artifact changed: {ident}")
        return path

    genetik = artifact_path("runtime-07")
    if successor is not None and any(item.get("id") == "source-run-genetik"
                                     for item in successor.get("artifacts", [])):
        artifact_path("source-run-genetik")
    julia = artifact_path("runtime-04")
    julia_project_toml = artifact_path("runtime-05")
    artifact_path("runtime-06")
    artifact_path("runtime-08")
    try:
        environment = json.loads(artifact_path("environment-lock").read_bytes())
    except (OSError, json.JSONDecodeError) as error:
        raise GateError("pinned runtime environment lock is unavailable or malformed") from error
    claims = {
        "genetik_executable": str(genetik),
        "pysr_python": environment.get("pysr_python"),
        "operon_python": environment.get("pyoperon_python"),
        "julia_executable": environment.get("julia"),
        "julia_project": environment.get("julia_project"),
        "julia_depot": environment.get("julia_depot", str(julia.parents[3] / "julia-depot")),
    }
    for name, raw in claims.items():
        if not isinstance(raw, str) or not raw:
            raise GateError(f"pinned runtime environment is missing {name}")
        path = Path(raw)
        if not path.exists() or ((name.endswith("python") or name.endswith("executable"))
                                 and not path.is_file()):
            raise GateError(f"qualified runtime path is unavailable for {name}: {path}")
    if claims["julia_executable"] != str(julia) or claims["julia_project"] != str(julia_project_toml.parent):
        raise GateError("runtime environment paths disagree with pinned Julia artifacts")
    return claims


def _durable_successor_protocol(predecessor: dict, destination: Path) -> dict:
    protocol = copy.deepcopy(predecessor)
    destination = destination.resolve()
    protocol["program_budget"]["max_lifetime_invocations"] = SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS
    protocol["limits"]["max_run_address_space_bytes"] = PYSR_ADDRESS_SPACE_BYTES
    artifact_by_id = {item["id"]: item for item in protocol["artifacts"]}
    for artifact_id, filename in (("source-pipeline_stage", "pipeline_stage.py"),
                                  ("source-assess", "assess.py")):
        path = BENCHMARK_SOURCE_ROOT / filename
        if not path.is_file():
            raise GateError(f"merged benchmark source dependency is missing: {filename}")
        artifact = artifact_by_id.get(artifact_id)
        if not isinstance(artifact, dict):
            raise GateError(f"frozen benchmark source identity is missing: {artifact_id}")
        artifact["path"] = str(path.resolve())
        artifact["sha256"] = sha256_file(path)
    pipeline_entrypoint = artifact_by_id["source-pipeline_stage"]["path"]
    descriptor = protocol["pipeline_descriptor"]
    for stage in descriptor["stages"].values():
        stage["argv"] = [pipeline_entrypoint if token.endswith("/pipeline_stage.py") else token
                         for token in stage["argv"]]
    descriptor["sha256"] = pipeline_descriptor_digest(descriptor)
    protocol["pipeline_identity"]["descriptor_sha256"] = descriptor["sha256"]
    protocol["pipeline_identity"]["stage_argv_sha256"] = {
        name: sha256_bytes(json.dumps(stage["argv"], sort_keys=True,
                                      separators=(",", ":")).encode())
        for name, stage in descriptor["stages"].items()
    }
    manifests = {item["id"]: item for item in protocol["artifacts"] if item.get("role") == "run-manifest"}
    if GENETIK_RESEARCH_EXECUTABLE is None:
        raise GateError("corrected qualified Genetik executable must be explicitly pinned")
    source_path = BENCHMARK_SOURCE_ROOT / "run_genetik.cpp"
    if (not GENETIK_RESEARCH_EXECUTABLE.is_file() or GENETIK_RESEARCH_EXECUTABLE.is_symlink()
            or not os.access(GENETIK_RESEARCH_EXECUTABLE, os.X_OK) or not source_path.is_file()):
        raise GateError("corrected qualified Genetik adapter source or executable is unavailable")
    runtime_directory = destination.parent / f"{destination.name}.runtime"
    runtime_directory.mkdir(parents=True, exist_ok=True)
    for source, target, mode in ((GENETIK_RESEARCH_EXECUTABLE,
                                  runtime_directory / "run_genetik", 0o500),
                                 (source_path, runtime_directory / "run_genetik.cpp", 0o400)):
        source_bytes = source.read_bytes()
        if target.exists():
            if target.is_symlink() or sha256_file(target) != sha256_bytes(source_bytes):
                raise GateError("durable Genetik runtime asset already differs from its reviewed source")
        else:
            write_exclusive(target, source_bytes, mode)
        if sha256_file(target) != sha256_bytes(source_bytes):
            raise GateError("durable Genetik runtime asset failed digest verification")
    runtime_artifact = artifact_by_id.get("runtime-07")
    if not isinstance(runtime_artifact, dict):
        raise GateError("pinned Genetik runtime artifact identity is missing")
    runtime_artifact["path"] = str((runtime_directory / "run_genetik").resolve())
    runtime_artifact["sha256"] = sha256_file(runtime_directory / "run_genetik")
    protocol["artifacts"].append({"id": "source-run-genetik", "role": "source",
        "path": str((runtime_directory / "run_genetik.cpp").resolve()),
        "sha256": sha256_file(runtime_directory / "run_genetik.cpp")})
    runtime = _durable_runtime_claims(predecessor, protocol)
    renamed_run_ids = {}
    qualification_run_bindings = {}
    for run in protocol["runs"]:
        if run.get("run_id") in {
                "preflight-runner-recovery-preflight-r1",
                "preflight-verifier-recovery-preflight-r1",
                "preflight-scorer-recovery-preflight-r1",
                "preflight-aggregator-recovery-preflight-r1"}:
            old_id = run["run_id"]
            run["run_id"] = old_id.removesuffix("-recovery-preflight-r1") + "-durable-preflight-r2"
            renamed_run_ids[old_id] = run["run_id"]
        elif run.get("run_id") == "qual-historical-a":
            old_id = run["run_id"]
            run["run_id"] = "qual-historical-a-durable-r2"
            renamed_run_ids[old_id] = run["run_id"]
    for run in protocol["runs"]:
        def rebind_run_outputs(value: object) -> None:
            if isinstance(value, dict):
                if value.get("kind") == "run_output":
                    value["run_id"] = renamed_run_ids.get(value.get("run_id"), value.get("run_id"))
                else:
                    for child in value.values():
                        rebind_run_outputs(child)
            elif isinstance(value, list):
                for child in value:
                    rebind_run_outputs(child)
        rebind_run_outputs(run.get("slot_bindings", {}))
    for phase in protocol.get("phase_plan", []):
        phase["run_ids"] = [renamed_run_ids.get(run_id, run_id) for run_id in phase.get("run_ids", [])]
    qualification = protocol.get("preflight_qualification", {})
    if isinstance(qualification.get("stage_run_ids"), dict):
        qualification["stage_run_ids"] = {
            stage: renamed_run_ids.get(run_id, run_id)
            for stage, run_id in qualification["stage_run_ids"].items()
        }
    for run in protocol["runs"]:
        if run.get("stage_id") != "runner":
            continue
        manifest_binding = run.get("slot_bindings", {}).get("run_manifest", {})
        if manifest_binding.get("kind") != "artifact":
            continue
        manifest = manifests.get(manifest_binding.get("artifact_id"))
        if not isinstance(manifest, dict):
            raise GateError("runner entry is missing its frozen manifest identity")
        try:
            manifest_value = json.loads(Path(manifest["path"]).read_bytes())
            framework = manifest_value.get("framework")
        except (OSError, json.JSONDecodeError) as error:
            raise GateError("runner manifest cannot be read while constructing durable successor") from error
        manifest_value["run_id"] = renamed_run_ids.get(manifest_value.get("run_id"), run["run_id"])
        training_digest = manifest_value.get("training_sha256")
        if not isinstance(training_digest, str):
            raise GateError("durable runner manifest is missing its training data digest")
        if not isinstance(manifest_value.get("training_artifact"), str) or not manifest_value["training_artifact"]:
            training_matches = [item["id"] for item in protocol["artifacts"]
                                if item.get("sha256") == training_digest]
            if len(training_matches) != 1:
                raise GateError("durable runner training artifact identity is ambiguous")
            manifest_value["training_artifact"] = training_matches[0]
        qualification_run_bindings[run["run_id"]] = manifest_value
        manifest_value["output_directory"] = str((destination / "outputs" / "raw" /
                                                   manifest_value["run_id"]).resolve())
        manifest_value["runtime"] = runtime
        framework = manifest_value.get("framework")
        profiles = {"Genetik": (30, 40, 36, 3), "PySR": (135, 205, 198, 8),
                    "PyOperon": (65, 90, 83, 8)}
        profile = profiles.get(framework)
        if profile is None:
            raise GateError(f"unsupported framework in durable run manifest: {framework!r}")
        (run["max_cpu_seconds"], run["max_wall_seconds"],
         run["max_supervisor_cpu_seconds"]) = profile[0], profile[1], profile[3]
        manifest_value["process_seconds"] = profile[2]
        relative = Path("inputs") / "run-manifests" / f"{run['run_id']}.json"
        rendered = canonical_json(manifest_value)
        manifest["path"] = str((destination / relative).resolve())
        manifest["sha256"] = sha256_bytes(rendered)
        if framework == "PySR":
            run["max_address_space_bytes"] = PYSR_ADDRESS_SPACE_BYTES
        else:
            run.pop("max_address_space_bytes", None)
    qualification_manifest = artifact_by_id.get("manifest-qualification-check")
    if not isinstance(qualification_manifest, dict):
        raise GateError("adapter qualification manifest identity is missing")
    try:
        qualification_value = json.loads(Path(qualification_manifest["path"]).read_bytes())
    except (OSError, json.JSONDecodeError) as error:
        raise GateError("adapter qualification manifest cannot be read") from error
    for candidate in qualification_value.get("runs", []):
        if not isinstance(candidate, dict) or not isinstance(candidate.get("run_id"), str):
            raise GateError("adapter qualification manifest contains a malformed candidate identity")
        predecessor_run_id = candidate["run_id"]
        candidate["run_id"] = renamed_run_ids.get(predecessor_run_id, predecessor_run_id)
        run_manifest = qualification_run_bindings.get(candidate["run_id"])
        if run_manifest is None:
            raise GateError("adapter qualification entry has no corresponding frozen runner manifest")
        training_sha256 = run_manifest.get("training_sha256")
        if not isinstance(training_sha256, str):
            raise GateError("adapter qualification runner manifest is missing training_sha256")
        training_artifact = run_manifest.get("training_artifact")
        if not isinstance(training_artifact, str) or not training_artifact:
            matches = [item["id"] for item in protocol["artifacts"]
                       if item.get("sha256") == training_sha256]
            if len(matches) != 1:
                raise GateError("adapter qualification training artifact identity is ambiguous")
            training_artifact = matches[0]
        candidate["training_artifact"] = training_artifact
        candidate["training_sha256"] = training_sha256
    qualification_relative = Path("inputs") / "run-manifests" / "qualification-check.json"
    qualification_bytes = canonical_json(qualification_value)
    qualification_manifest["path"] = str((destination / qualification_relative).resolve())
    qualification_manifest["sha256"] = sha256_bytes(qualification_bytes)
    return protocol


def _durable_manifest_payloads(predecessor: dict, successor: dict,
                               destination: Path) -> dict[Path, bytes]:
    """Materialize all runner manifests with runtime claims inside the package."""
    runtime = _durable_runtime_claims(predecessor, successor)
    old_artifacts = {item.get("id"): item for item in predecessor.get("artifacts", [])}
    new_artifacts = {item.get("id"): item for item in successor.get("artifacts", [])}
    renamed = {}
    for before, after in zip(predecessor["runs"], successor["runs"]):
        renamed[before["run_id"]] = after["run_id"]
    payloads = {}
    for run in successor["runs"]:
        if run.get("stage_id") != "runner":
            continue
        binding = run.get("slot_bindings", {}).get("run_manifest", {})
        if binding.get("kind") != "artifact":
            continue
        artifact_id = binding.get("artifact_id")
        old = old_artifacts.get(artifact_id)
        new = new_artifacts.get(artifact_id)
        if not isinstance(old, dict) or not isinstance(new, dict):
            raise GateError("runner entry is missing its frozen manifest identity")
        try:
            value = json.loads(Path(old["path"]).read_bytes())
        except (OSError, json.JSONDecodeError) as error:
            raise GateError("runner manifest cannot be read while materializing durable successor") from error
        value["run_id"] = renamed.get(value.get("run_id"), value.get("run_id"))
        training_digest = value.get("training_sha256")
        if not isinstance(training_digest, str):
            raise GateError("durable runner manifest is missing its training data digest")
        if not isinstance(value.get("training_artifact"), str) or not value["training_artifact"]:
            training_matches = [item["id"] for item in successor["artifacts"]
                                if item.get("sha256") == training_digest]
            if len(training_matches) != 1:
                raise GateError("durable runner training artifact identity is ambiguous")
            value["training_artifact"] = training_matches[0]
        value["output_directory"] = str((destination / "outputs" / "raw" / run["run_id"]).resolve())
        value["runtime"] = runtime
        profiles = {"Genetik": 36, "PySR": 198, "PyOperon": 83}
        framework = value.get("framework")
        if framework not in profiles:
            raise GateError(f"unsupported framework in durable run manifest: {framework!r}")
        value["process_seconds"] = profiles[framework]
        target = Path(new["path"]).resolve()
        try:
            relative = target.relative_to(destination.resolve())
        except ValueError as error:
            raise GateError("successor run manifest escaped its durable package") from error
        payloads[relative] = canonical_json(value)
    qualification_id = "manifest-qualification-check"
    old = old_artifacts.get(qualification_id)
    new = new_artifacts.get(qualification_id)
    if not isinstance(old, dict) or not isinstance(new, dict):
        raise GateError("adapter qualification manifest identity is missing")
    try:
        value = json.loads(Path(old["path"]).read_bytes())
    except (OSError, json.JSONDecodeError) as error:
        raise GateError("adapter qualification manifest cannot be read while materializing successor") from error
    runner_manifests = {}
    for before, after in zip(predecessor["runs"], successor["runs"]):
        binding = before.get("slot_bindings", {}).get("run_manifest", {})
        if before.get("stage_id") != "runner" or binding.get("kind") != "artifact":
            continue
        artifact = old_artifacts.get(binding.get("artifact_id"))
        if not isinstance(artifact, dict):
            raise GateError("adapter qualification entry has no frozen runner manifest")
        try:
            runner_manifest = json.loads(Path(artifact["path"]).read_bytes())
        except (OSError, json.JSONDecodeError) as error:
            raise GateError("adapter qualification runner manifest cannot be read") from error
        runner_manifests[after["run_id"]] = runner_manifest
    for candidate in value.get("runs", []):
        if not isinstance(candidate, dict) or not isinstance(candidate.get("run_id"), str):
            raise GateError("adapter qualification manifest contains a malformed candidate identity")
        candidate["run_id"] = renamed.get(candidate["run_id"], candidate["run_id"])
        runner_manifest = runner_manifests.get(candidate["run_id"])
        if runner_manifest is None:
            raise GateError("adapter qualification entry has no corresponding frozen runner manifest")
        training_sha256 = runner_manifest.get("training_sha256")
        if not isinstance(training_sha256, str):
            raise GateError("adapter qualification runner manifest is missing training_sha256")
        training_artifact = runner_manifest.get("training_artifact")
        if not isinstance(training_artifact, str) or not training_artifact:
            matches = [item["id"] for item in successor["artifacts"]
                       if item.get("sha256") == training_sha256]
            if len(matches) != 1:
                raise GateError("adapter qualification training artifact identity is ambiguous")
            training_artifact = matches[0]
        candidate["training_artifact"] = training_artifact
        candidate["training_sha256"] = training_sha256
    target = Path(new["path"]).resolve()
    try:
        relative = target.relative_to(destination.resolve())
    except ValueError as error:
        raise GateError("successor qualification manifest escaped its durable package") from error
    payloads[relative] = canonical_json(value)
    return payloads


def _check_durable_synthetic_successor(directory: Path, config: dict, digest: str,
                                       event: dict, events: list[dict]) -> None:
    protocol, observed = _read_frozen_program_unchecked(directory)
    try:
        saved = json.loads((directory / "SUCCESSOR.json").read_bytes())
    except (OSError, json.JSONDecodeError) as error:
        raise GateError("durable successor event file is missing or malformed") from error
    if (observed != digest or digest != event.get("successor_protocol_sha256")
            or protocol != config["protocol"] or saved != event
            or directory.resolve() != Path(event.get("successor_program_dir", "")).resolve()
            or event.get("program_id") != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM
            or protocol.get("program_budget", {}).get("max_lifetime_invocations")
            != SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS):
        raise GateError("durable successor package differs from the append-only activation")
    if any("/tmp/dry-recovery-check" in str(value) for value in (protocol, saved)):
        raise GateError("durable successor package still references the temporary predecessor")
    generated_paths = [Path(item["path"]).resolve() for item in protocol["artifacts"]
                       if item.get("role") == "run-manifest"
                       and Path(item["path"]).resolve().is_relative_to(directory / "inputs")]
    excluded = {path.relative_to(directory / "inputs").as_posix() for path in generated_paths}
    if _durable_payload_sha256(directory, excluded) != event.get("successor_payload_sha256"):
        raise GateError("durable successor input payload hash mismatch")
    recovery = next((row for row in events if row.get("event") ==
                     "completed_synthetic_preflight_recovery_authorized"), None)
    if (recovery is None or recovery.get("successor_protocol_sha256") != event.get("predecessor_protocol_sha256")
            or event.get("predecessor_ledger_head") != SYNTHETIC_PREFLIGHT_DURABLE_LEDGER_HEAD
            or event.get("predecessor_protocol_sha256") != SYNTHETIC_PREFLIGHT_DURABLE_PREDECESSOR
            or event.get("source_package_sha256") != event.get("predecessor_package_sha256")):
        raise GateError("durable successor does not bind the exact retained predecessor package")
    source_directory = Path(event.get("predecessor_program_dir", "")).resolve()
    if source_directory == directory.resolve() or source_directory.is_relative_to(Path("/tmp")):
        raise GateError("durable predecessor package is not on persistent storage")
    if _durable_package_sha256(source_directory) != event.get("source_package_sha256"):
        raise GateError("retained durable predecessor package changed after reconciliation")


def _reconcile_durable_synthetic_successor(directory: Path, config: dict, digest: str,
                                            event: dict) -> None:
    ledger = config["ledger_dir"]
    events = _read_process_ledger_events(ledger)
    position = event.get("event_index")
    if type(position) is not int or position >= len(events) or events[position] != event:
        raise GateError("durable successor is missing from its authenticated ledger position")
    _check_durable_synthetic_successor(directory, config, digest, event, events)
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = ledger / "process-budget.json"
        state = json.loads(state_path.read_bytes())
        events = _read_process_ledger_events(ledger)
        position = event.get("event_index")
        if (type(position) is not int or position >= len(events) or events[position] != event
                or event.get("previous_hash") != events[position - 1].get("event_sha256")
                or any(row.get("protocol_sha256") != digest for row in events[position + 1:])):
            raise GateError("durable successor is not followed exclusively by active-protocol events")
        predecessor_stale = (
            state.get("frozen_protocol_sha256") == event.get("predecessor_protocol_sha256")
            and state.get("event_count") == event.get("event_index")
            and state.get("ledger_head") == event.get("previous_hash")
            and state.get("max_lifetime_invocations") == SYNTHETIC_PREFLIGHT_DURABLE_OLD_INVOCATIONS
        )
        if predecessor_stale:
            state.update(frozen_protocol_sha256=digest,
                         max_lifetime_invocations=SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS,
                         event_count=len(events), ledger_head=events[-1]["event_sha256"])
            _replace_process_budget(ledger, state)
        elif (state.get("frozen_protocol_sha256") != digest
              or state.get("max_lifetime_invocations") != SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS
              or state.get("event_count") != len(events)
              or state.get("ledger_head") != events[-1]["event_sha256"]):
            raise GateError("durable successor activation cache is inconsistent; fail closed")
        _verify_process_ledger(ledger, state, digest, config.get("continuation_plan"))


def reconcile_durable_synthetic_successor(source_directory: Path, destination: Path,
                                           reviewed_protocol_sha256: str,
                                           ledger_snapshot: Path | None = None) -> str:
    """Append one durable-storage continuation after the reviewed synthetic recovery.

    The operation is deliberately bound to this campaign's exact active digest,
    ledger head, package snapshot, and invocation-only amendment. It does not
    authorize or run any scientific invocation.
    """
    source_directory = source_directory.resolve()
    destination = destination.resolve()
    ledger = (ledger_snapshot or PROCESS_LEDGER_ROOT /
              SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM).resolve()
    if source_directory.is_relative_to(Path("/tmp")) or destination.is_relative_to(Path("/tmp")):
        raise GateError("durable successor packages must not use temporary storage")
    try:
        source_directory.relative_to(RESEARCH_DATA_ROOT)
        destination.relative_to(RESEARCH_DATA_ROOT)
    except ValueError as error:
        raise GateError("durable successor packages must remain under Genetik-data") from error
    predecessor, predecessor_sha = _read_frozen_program_unchecked(source_directory)
    if predecessor_sha != SYNTHETIC_PREFLIGHT_DURABLE_PREDECESSOR:
        raise GateError("durable transition is not bound to the reviewed synthetic successor")
    if _durable_package_sha256(source_directory) != SYNTHETIC_PREFLIGHT_DURABLE_SNAPSHOT_SHA256:
        raise GateError("persistent predecessor snapshot differs from its reviewed complete manifest")
    successor = _durable_successor_protocol(predecessor, destination)
    successor_sha = sha256_bytes(canonical_json(successor))
    if successor_sha != reviewed_protocol_sha256:
        raise GateError("durable successor digest differs from the independently reviewed protocol")
    if destination.exists() and destination.resolve() != source_directory:
        existing, existing_sha = _read_frozen_program_unchecked(destination)
        if existing_sha != successor_sha or existing != successor:
            raise GateError("durable successor destination contains conflicting immutable evidence")

    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads((ledger / "process-budget.json").read_bytes())
        events = _read_process_ledger_events(ledger)
        durable_events = [event for event in events
                          if event.get("event") == "durable_synthetic_successor_authorized"]
        if durable_events:
            if (len(durable_events) != 1 or durable_events[0].get("successor_protocol_sha256") != successor_sha
                    or Path(durable_events[0].get("successor_program_dir", "")).resolve() != destination):
                raise GateError("a different durable successor has already been activated")
            successor_config = _validate_bounded_program(successor)
            if successor_config["ledger_dir"] != ledger:
                raise GateError("durable successor must preserve the exact lifetime ledger")
            fcntl.flock(lock, fcntl.LOCK_UN)
            _reconcile_durable_synthetic_successor(destination, successor_config, successor_sha,
                                                    durable_events[0])
            return successor_sha
        _verify_process_ledger(ledger, state, predecessor_sha)
        if (state.get("program_id") != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM
                or state.get("frozen_protocol_sha256") != predecessor_sha
                or state.get("ledger_head") != SYNTHETIC_PREFLIGHT_DURABLE_LEDGER_HEAD
                or state.get("event_count") != 20
                or state.get("max_lifetime_invocations") != SYNTHETIC_PREFLIGHT_DURABLE_OLD_INVOCATIONS
                or state.get("invocations_reserved") != 9 or state.get("pending") is not None
                or state.get("cpu_seconds_charged", 0) > SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING
                or state.get("wall_seconds_charged", 0) > SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING
                or any(row.get("event") == "qualified" for row in events)):
            raise GateError("durable successor predecessor state, accounting, or qualification is not exact")
        recovery = next((row for row in events if row.get("event") ==
                         "completed_synthetic_preflight_recovery_authorized"), None)
        if (recovery is None or recovery.get("successor_protocol_sha256") != predecessor_sha
                or predecessor.get("program_budget", {}).get("max_lifetime_invocations")
                != SYNTHETIC_PREFLIGHT_DURABLE_OLD_INVOCATIONS):
            raise GateError("durable successor is not the unique reviewed synthetic continuation")
        try:
            destination.relative_to(source_directory)
        except ValueError:
            pass
        else:
            raise GateError("durable successor cannot be nested inside its predecessor snapshot")
        source_sha = _durable_package_sha256(source_directory)
        payload_sha = _durable_payload_sha256(source_directory)
        event = {
            "schema": 1, "event": "durable_synthetic_successor_authorized",
            "program_id": SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM,
            "protocol_sha256": predecessor_sha,
            "predecessor_protocol_sha256": predecessor_sha,
            "successor_protocol_sha256": successor_sha,
            "predecessor_program_dir": str(source_directory),
            "successor_program_dir": str(destination),
            "predecessor_package_sha256": source_sha,
            "source_package_sha256": source_sha,
            "successor_payload_sha256": payload_sha,
            "predecessor_ledger_head": state["ledger_head"],
            "prior_invocation_ceiling": SYNTHETIC_PREFLIGHT_DURABLE_OLD_INVOCATIONS,
            "new_invocation_ceiling": SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS,
            "cpu_ceiling_seconds": SYNTHETIC_PREFLIGHT_RECOVERY_CPU_CEILING,
            "wall_ceiling_seconds": SYNTHETIC_PREFLIGHT_RECOVERY_WALL_CEILING,
            "event_index": len(events), "previous_hash": state["ledger_head"],
        }
        event["event_sha256"] = sha256_bytes(compact_json(event))
        manifest_payloads = _durable_manifest_payloads(predecessor, successor, destination)
        manifest_paths = set(manifest_payloads)
        if destination.exists():
            saved_protocol, saved_sha = _read_frozen_program_unchecked(destination)
            saved_event = json.loads((destination / "SUCCESSOR.json").read_bytes())
            excluded = {path.relative_to("inputs").as_posix() for path in manifest_paths}
            if (saved_protocol != successor or saved_sha != successor_sha or saved_event != event
                    or _durable_payload_sha256(destination, excluded) != payload_sha
                    or any((destination / relative).read_bytes() != payload
                           for relative, payload in manifest_payloads.items())):
                raise GateError("durable successor destination already contains different immutable evidence")
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            staging = Path(tempfile.mkdtemp(prefix=f".{destination.name}.staging-",
                                            dir=destination.parent))
            try:
                shutil.rmtree(staging)
                shutil.copytree(source_directory, staging, symlinks=False)
                os.chmod(staging / "program.json", 0o600)
                os.chmod(staging / "PROGRAM.sha256", 0o600)
                os.chmod(staging / "SUCCESSOR.json", 0o600)
                (staging / "program.json").write_bytes(canonical_json(successor))
                (staging / "PROGRAM.sha256").write_text(f"{successor_sha}  program.json\n", encoding="ascii")
                for relative, payload in manifest_payloads.items():
                    generated_path = staging / relative
                    generated_path.parent.mkdir(parents=True, exist_ok=True)
                    generated_path.write_bytes(payload)
                (staging / "SUCCESSOR.json").write_bytes(canonical_json(event))
                excluded = {path.relative_to("inputs").as_posix() for path in manifest_paths}
                if _durable_payload_sha256(staging, excluded) != payload_sha:
                    raise GateError("copied durable predecessor payload changed during reconciliation")
                _fsync_directory(staging)
                destination.parent.mkdir(parents=True, exist_ok=True)
                os.rename(staging, destination)
                _fsync_directory(destination.parent)
            except BaseException:
                if staging.exists():
                    shutil.rmtree(staging)
                raise
        successor_config = _validate_bounded_program(successor)
        if successor_config["ledger_dir"] != ledger:
            raise GateError("durable successor must preserve the exact lifetime ledger")
        _validate_durable_successor_resource_fit(successor_config, state)
        if json.loads((destination / "SUCCESSOR.json").read_bytes()) != event:
            raise GateError("durable package event differs from the event to be appended")
        line = compact_json(event) + b"\n"
        with (ledger / "process-events.jsonl").open("ab") as stream:
            stream.write(line)
            stream.flush()
            os.fsync(stream.fileno())
        _fsync_directory(ledger)
        state.update(frozen_protocol_sha256=successor_sha,
                     max_lifetime_invocations=SYNTHETIC_PREFLIGHT_DURABLE_NEW_INVOCATIONS,
                     event_count=len(events) + 1, ledger_head=event["event_sha256"])
        _replace_process_budget(ledger, state)
        _verify_process_ledger(ledger, state, successor_sha)
        return successor_sha


def _check_smoke_correction_package(directory: Path, config: dict, digest: str,
                                    event: dict, events: list[dict]) -> None:
    try:
        successor, saved_sha = _read_frozen_program_unchecked(directory)
        saved = json.loads((directory / "SUCCESSOR.json").read_bytes())
        predecessor_dir = Path(event["predecessor_program_dir"]).resolve()
        predecessor, predecessor_sha = _read_frozen_program_unchecked(predecessor_dir)
        if saved != event or saved_sha != digest or event.get("successor_protocol_sha256") != digest:
            raise GateError("smoke-correction package differs from the canonical activation record")
        spec_path = Path(event["correction_spec_path"])
        auth_path = Path(event["authorization_path"])
        review_path = Path(event["review_decision_path"])
        if (sha256_file(spec_path) != event["correction_spec_sha256"]
                or sha256_file(auth_path) != event["authorization_sha256"]
                or sha256_file(review_path) != event["review_decision_sha256"]):
            raise GateError("smoke-correction authorization/review evidence changed")
        spec, _, _, compatibility = _load_reviewed_smoke_correction(
            predecessor_dir, predecessor, predecessor_sha, successor, digest,
            spec_path, auth_path, review_path)
        if (compatibility != event.get("compatibility_sha256")
                or event.get("program_id") != config["program_id"]
                or event.get("predecessor_protocol_sha256") != predecessor_sha
                or event.get("allocation_amendment") != spec.get("allocation_amendment")
                or (event.get("allocation_amendment") is not None
                    and event.get("allocation_amendment_sha256") !=
                    sha256_bytes(canonical_json(event["allocation_amendment"])))
                or (event.get("allocation_amendment") is None and (
                    event.get("deadline_monotonic_ns") != spec.get("deadline_monotonic_ns")
                    or event.get("deadline_boot_id") != spec.get("deadline_boot_id")))
                or type(event.get("deadline_monotonic_ns")) is not int
                or event.get("deadline_monotonic_ns", 0) <= 0
                or not isinstance(event.get("deadline_boot_id"), str)):
            raise GateError("smoke-correction compatibility or predecessor binding is invalid")
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        raise GateError("smoke-correction package evidence is incomplete") from error

    ledger = config["ledger_dir"]
    state_path = ledger / "process-budget.json"
    state = json.loads(state_path.read_bytes())
    raw_events = [json.loads(line) for line in (ledger / "process-events.jsonl").read_bytes().splitlines()]
    position = event.get("event_index")
    if type(position) is not int or position < 1 or position > len(raw_events):
        raise GateError("smoke-correction activation position is invalid")
    prefix_state = dict(state)
    amendment = event.get("allocation_amendment")
    if amendment is not None:
        prefix_state.update(max_lifetime_invocations=amendment["prior_invocation_ceiling"],
                            max_lifetime_cpu_seconds=amendment["prior_cpu_ceiling_seconds"],
                            max_lifetime_wall_seconds=amendment["prior_wall_ceiling_seconds"])
    prefix_state.update(frozen_protocol_sha256=predecessor_sha,
                        event_count=position, ledger_head=event["previous_hash"])
    prefix_events = raw_events[:position]
    prefix_reserved = [item for item in prefix_events if item.get("event") == "reserved"]
    prefix_completed = [item for item in prefix_events if item.get("event") == "completed"]
    prefix_state["invocations_reserved"] = len(prefix_reserved)
    prefix_state["cpu_seconds_charged"] = sum(float(item["charged_cpu_seconds"]) for item in prefix_completed)
    prefix_state["wall_seconds_charged"] = sum(float(item["charged_wall_seconds"]) for item in prefix_completed)
    prefix_state["pending"] = None
    prefix_state["qualification_status"] = (
        "qualified" if any(item.get("event") == "qualified" for item in prefix_events)
        else "preflight_pending")
    _verify_process_ledger(ledger, prefix_state, predecessor_sha,
                           events_override=prefix_events)
    _validate_smoke_correction_prefix(predecessor_dir, predecessor, predecessor_sha,
                                      successor, spec, prefix_state, prefix_events,
                                      deadline_override=event.get("deadline_monotonic_ns"))
    successor_config = _validate_bounded_program(successor)
    _smoke_correction_remaining_fits(successor, successor_config, prefix_state,
                                     allocation_amendment=amendment)
    if event.get("predecessor_ledger_head") != event.get("previous_hash"):
        raise GateError("smoke-correction does not bind the exact predecessor ledger head")


def _reconcile_smoke_correction_active(directory: Path, config: dict, digest: str,
                                       event: dict) -> None:
    if Path(event.get("successor_program_dir", "")).resolve() != directory.resolve():
        raise GateError("frozen predecessor is inactive after smoke-correction activation")
    _check_smoke_correction_package(directory, config, digest, event,
                                    _read_process_ledger_events(config["ledger_dir"]))
    ledger = config["ledger_dir"]
    lock_fd = os.open(ledger / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = ledger / "process-budget.json"
        state = json.loads(state_path.read_bytes())
        events = _read_process_ledger_events(ledger)
        active = state.get("frozen_protocol_sha256") == digest
        predecessor_stale = (
            state.get("frozen_protocol_sha256") == event.get("predecessor_protocol_sha256")
            and state.get("event_count") == event.get("event_index")
            and state.get("ledger_head") == event.get("previous_hash")
        )
        if predecessor_stale:
            amendment = event.get("allocation_amendment")
            if amendment is not None:
                state.update(max_lifetime_invocations=amendment["new_invocation_ceiling"],
                             max_lifetime_cpu_seconds=amendment["new_cpu_ceiling_seconds"],
                             max_lifetime_wall_seconds=amendment["new_wall_ceiling_seconds"])
            state.update(frozen_protocol_sha256=digest, event_count=len(events),
                         ledger_head=events[-1]["event_sha256"])
            _replace_process_budget(ledger, state)
        elif not active or state.get("event_count") != len(events) or state.get("ledger_head") != events[-1]["event_sha256"]:
            raise GateError("smoke-correction activation cache is inconsistent; fail closed")
        _verify_process_ledger(ledger, state, digest, config.get("continuation_plan"))


def read_frozen_program(directory: Path, *, allow_legacy_predecessor: bool = False,
                        require_active: bool = True) -> tuple[dict, dict, str]:
    protocol, digest = _read_frozen_program_unchecked(directory)
    if require_active and digest == SYNTHETIC_PREFLIGHT_RECOVERY_PREDECESSOR:
        ledger = Path(protocol.get("program_budget", {}).get("ledger_dir", ""))
        successor_record = ledger / "protocol-successor.json"
        if successor_record.is_file():
            record = json.loads(successor_record.read_bytes())
            if record.get("event") == "completed_synthetic_preflight_recovery_authorized":
                raise GateError("synthetic preflight predecessor is inactive after its one-shot recovery")
    config = _validate_bounded_program(protocol, allow_legacy_predecessor=allow_legacy_predecessor)
    if require_active:
        _reconcile_active_protocol(directory, config, digest)
    return config["protocol"], config, digest


def resolve_active_successor_program(directory: Path) -> Path:
    """Resolve a frozen v7 anchor to its authenticated active successor.

    The anchor remains inactive and cannot be used directly. This explicit
    resolver is for pinned coordinator inputs that must survive the narrow
    software-only successor transition. It accepts only the exact predecessor
    path and SHA recorded in the same lifetime ledger, then validates the
    active successor package through the ordinary strict reader.
    """
    predecessor_dir = directory.resolve()
    predecessor_protocol, predecessor_sha = _read_frozen_program_unchecked(predecessor_dir)
    if predecessor_sha == SYNTHETIC_PREFLIGHT_RECOVERY_PREDECESSOR:
        ledger = Path(predecessor_protocol["program_budget"]["ledger_dir"]).resolve()
        events = _read_process_ledger_events(ledger)
        if _active_protocol_sha256(events) != predecessor_sha:
            durable = next((event for event in events if event.get("event") ==
                            "durable_synthetic_successor_authorized"), None)
            if durable is not None:
                successor_dir = Path(durable["successor_program_dir"]).resolve()
                _, durable_config, durable_sha = read_frozen_program(successor_dir)
                if (durable_sha != durable.get("successor_protocol_sha256")
                        or durable_config["ledger_dir"] != ledger
                        or durable_config["program_id"] != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM):
                    raise GateError("active durable synthetic successor identity is invalid")
                return successor_dir
            recovery = next((event for event in events if event.get("event") ==
                             "completed_synthetic_preflight_recovery_authorized"), None)
            if (recovery is None or recovery.get("predecessor_program_dir") != str(predecessor_dir)
                    or recovery.get("program_id") != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM):
                raise GateError("completed synthetic recovery predecessor has no valid active successor")
            successor_dir = Path(recovery["successor_program_dir"]).resolve()
            successor_protocol, successor_config, successor_sha = read_frozen_program(successor_dir)
            if (successor_sha != recovery.get("successor_protocol_sha256")
                    or successor_config["ledger_dir"] != ledger
                    or successor_config["program_id"] != SYNTHETIC_PREFLIGHT_RECOVERY_PROGRAM):
                raise GateError("active completed-synthetic recovery successor identity is invalid")
            return successor_dir
    predecessor_config = _validate_bounded_program(
        predecessor_protocol, allow_legacy_predecessor=True)
    ledger = predecessor_config["ledger_dir"]
    events = _read_process_ledger_events(ledger)
    active_sha = _active_protocol_sha256(events)

    durable = [event for event in events
               if event.get("event") == "durable_synthetic_successor_authorized"]
    if durable and predecessor_sha == SYNTHETIC_PREFLIGHT_DURABLE_PREDECESSOR:
        if (len(durable) != 1 or durable[0].get("predecessor_ledger_head")
                != SYNTHETIC_PREFLIGHT_DURABLE_LEDGER_HEAD
                or durable[0].get("predecessor_protocol_sha256") != predecessor_sha
                or durable[0].get("successor_protocol_sha256") != active_sha):
            raise GateError("durable successor does not authenticate this exact predecessor anchor")
        successor_dir = Path(durable[0]["successor_program_dir"]).resolve()
        _, successor_config, successor_sha = read_frozen_program(successor_dir)
        if (successor_sha != active_sha or successor_config["ledger_dir"] != ledger
                or successor_config["program_id"] != predecessor_config["program_id"]):
            raise GateError("active durable successor package identity is invalid")
        return successor_dir

    if active_sha == predecessor_sha:
        # Normal v7 operation remains valid before succession; fail closed if
        # the state cache or ledger identity disagrees.
        read_frozen_program(predecessor_dir, allow_legacy_predecessor=True)
        return predecessor_dir

    successors = [event for event in events
                  if event.get("event") in {"protocol_successor_authorized",
                                             "post_smoke_correction_authorized",
                                             "completed_synthetic_preflight_recovery_authorized"}]
    if len(successors) != 1:
        raise GateError("protocol anchor is inactive and has no unique authenticated successor")
    successor = successors[0]
    if (successor.get("predecessor_protocol_sha256") != predecessor_sha
            or Path(successor.get("predecessor_program_dir", "")).resolve() != predecessor_dir
            or successor.get("program_id") != predecessor_config["program_id"]
            or successor.get("successor_protocol_sha256") != active_sha):
        raise GateError("protocol anchor does not match the ledger-authenticated successor predecessor")

    successor_dir = Path(successor.get("successor_program_dir", "")).resolve()
    successor_protocol, successor_config, successor_sha = read_frozen_program(successor_dir)
    if successor.get("event") == "completed_synthetic_preflight_recovery_authorized":
        if (successor_sha != active_sha
                or successor_config["ledger_dir"] != ledger
                or successor_config["program_id"] != predecessor_config["program_id"]):
            raise GateError("active completed-synthetic recovery successor identity is invalid")
        return successor_dir
    if successor.get("event") == "post_smoke_correction_authorized":
        if (successor_sha != active_sha
                or successor_config["ledger_dir"] != ledger
                or successor_config["program_id"] != predecessor_config["program_id"]):
            raise GateError("active smoke-correction successor identity is invalid")
        return successor_dir
    if (successor_sha != active_sha
            or successor_config["ledger_dir"] != ledger
            or successor_config["program_id"] != predecessor_config["program_id"]
            or _validate_protocol_successor(
                predecessor_protocol, successor_protocol, predecessor_config, successor_config,
                *_successor_amendments_from_event(successor))
            != successor.get("compatibility_sha256")):
        raise GateError("active protocol successor does not preserve the authenticated predecessor scope")
    return successor_dir


def _completed_charged_run(directory: Path, events: list[dict], run_id: str) -> dict | None:
    for event in events:
        if event.get("event") == "completed" and event.get("run_id") == run_id:
            path = directory / "runs" / run_id / "receipt.json"
            if str(path.resolve()) != event["receipt_path"]:
                raise GateError("charged replay receipt path mismatch")
            receipt = json.loads(missed_law.read_pinned(path, event["receipt_sha256"]))
            if receipt["invocation_id"] != event["invocation_id"] or receipt["status"] != event["status"]:
                raise GateError("charged replay receipt identity mismatch")
            for output in receipt.get("output_slots", {}).values():
                if sha256_file(Path(output["path"])) != output["sha256"]:
                    raise GateError("charged replay output changed")
            return receipt
    return None


def _protocol_has_authenticated_qualification(events: list[dict], protocol: dict,
                                               protocol_sha256: str) -> bool:
    if any(event.get("event") in {"qualified", "charged_preflight_admitted"}
           and event.get("protocol_sha256") == protocol_sha256 for event in events):
        return True
    admission = protocol.get("successor_campaign_admission")
    if not isinstance(admission, dict):
        return False
    matches = [event for event in events
               if event.get("event") == "successor_campaign_admitted"
               and event.get("successor_protocol_sha256") == protocol_sha256]
    if len(matches) != 1:
        return False
    event = matches[0]
    return (event.get("proposal_sha256") == SUCCESSOR_PROPOSAL_SHA256
            and event.get("admission_policy_sha256") == SUCCESSOR_POLICY_SHA256
            and event.get("predecessor_event_chain_head")
            == SUCCESSOR_PREDECESSOR_EVENT_CHAIN_HEAD
            and event.get("predecessor_protocol_sha256") == admission.get("predecessor_protocol_sha256")
            and admission.get("proposal_sha256") == event.get("proposal_sha256")
            and admission.get("admission_policy_sha256") == event.get("admission_policy_sha256")
            and admission.get("predecessor_event_chain_head") == event.get("predecessor_event_chain_head")
            and admission.get("predecessor_receipts") == event.get("receipt_bindings")
            and event.get("prior_invocation_cap") == 13
            and event.get("successor_invocation_cap") == 16)


def _authorize_program_run(directory: Path, config: dict, protocol_sha: str, run_id: str) -> dict | None:
    """Authorize a phase before any input artifact is opened or hashed."""
    run = config["run_by_id"][run_id]
    ledger_dir = config["ledger_dir"]
    lock_fd = os.open(ledger_dir / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads((ledger_dir / "process-budget.json").read_text())
        events = _verify_process_ledger(ledger_dir, state, protocol_sha, config.get("continuation_plan"))
        protocol_events = [e for e in events if e.get("protocol_sha256") == protocol_sha]
        smoke_recovery = next((event for event in events
                               if event.get("event") == "post_smoke_correction_authorized"), None)
        if smoke_recovery is not None and (
                smoke_recovery.get("deadline_boot_id") != _kernel_boot_id()
                or time.monotonic_ns() >= smoke_recovery.get("deadline_monotonic_ns", 0)):
            raise GateError("smoke-correction monotonic deadline expired; no run reserved")
        continuation = config.get("continuation_plan")
        if ("charged_preflight_continuation" in config["protocol"]
                and "successor_campaign_admission" not in config["protocol"]):
            recorded = _completed_charged_run(directory, protocol_events, run_id)
            if recorded is not None:
                return recorded
        if continuation is not None:
            if _pending_coordinator_supervision(protocol_events):
                raise GateError("coordinator phase awaits its supervised-worker resource receipt")
            action = validate_continuation_events(continuation, protocol_events)
            if action["next_run_id"] != run_id:
                raise GateError(f"continuation phase gate refuses run; required state is {action['state']}")
            active_phase = state.get("active_coordinator_phase")
            expected_phase = _phase_id_for_state(continuation, action["state"])
            if (not isinstance(active_phase, dict) or active_phase.get("phase_id") != expected_phase
                    or active_phase.get("pid") != os.getpid()):
                raise GateError("continuation invocation requires its measured coordinator phase to be open")
        else:
            qualified = _protocol_has_authenticated_qualification(
                events, config["protocol"], protocol_sha)
            if config.get("pipeline_descriptor") is not None and run["phase_id"] != "preflight" and not qualified:
                raise GateError("campaign and later phases require successful preflight qualification")
        if state.get("pending") is not None:
            raise GateError("prior bounded-program invocation unresolved; fail closed")
        reserved = [e for e in protocol_events if e.get("event") == "reserved"]
        if continuation is None:
            ordered = [rid for phase in config["phase_plan"] for rid in phase["run_ids"]]
            if len(reserved) >= len(ordered) or ordered[len(reserved)] != run_id:
                raise GateError("bounded-program invocation is out of frozen phase-plan order")
        if any(e.get("run_id") == run_id for e in reserved):
            raise GateError("bounded-program run_id was already consumed")
        if continuation is not None:
            remaining_ids = continuation_remaining_run_ids(continuation, protocol_events)
            remaining = [config["run_by_id"][rid] for rid in remaining_ids]
        else:
            remaining = [config["run_by_id"][rid] for rid in ordered[len(reserved):]]
        invocation_cap, state_cpu_cap, state_wall_cap = _process_budget_caps(state)
        if state["invocations_reserved"] + len(remaining) > invocation_cap:
            raise GateError("complete remaining phase plan does not fit the persistent authorized invocation budget")
        completed = [e for e in protocol_events if e.get("event") == "completed"]
        local_cpu = sum(float(e["charged_cpu_seconds"]) for e in completed)
        local_wall = sum(float(e["charged_wall_seconds"]) for e in completed)
        limits = config["limits"]
        remaining_cpu = sum(float(x.get("max_cpu_seconds", limits["max_cpu_seconds"]))
                            + float(x.get("max_supervisor_cpu_seconds", BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS))
                            for x in remaining)
        remaining_wall = sum(float(x.get("max_wall_seconds", limits["max_wall_seconds"])) + BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS for x in remaining)
        if smoke_recovery is not None:
            deadline_remaining = (smoke_recovery["deadline_monotonic_ns"] - time.monotonic_ns()) / 1_000_000_000.0
            if remaining_wall > deadline_remaining:
                raise GateError("remaining corrected plan cannot fit before the original monotonic deadline")
        if (local_cpu + remaining_cpu > limits["max_total_cpu_seconds"]
                or state["cpu_seconds_charged"] + remaining_cpu > state_cpu_cap):
            raise GateError("remaining bounded-program CPU plan does not fit aggregate/lifetime budget")
        if (local_wall + remaining_wall > limits["max_total_wall_seconds"]
                or state["wall_seconds_charged"] + remaining_wall > state_wall_cap):
            raise GateError("remaining bounded-program wall plan does not fit aggregate/lifetime budget")


def _verify_program_runtime(config: dict, phase_id: str) -> None:
    if config.get("pipeline_descriptor") is not None:
        for command in config["commands_by_stage"].values():
            if sha256_file(Path(command["executable"])) != command["sha256"]:
                raise GateError("pinned pipeline executable changed after freeze")
            for item in command["runtime_files"]:
                if sha256_file(Path(item["path"]).resolve()) != item["sha256"]:
                    raise GateError("pinned pipeline dependency changed after freeze")
        return
    command = config["command"]
    if sha256_file(Path(command["executable"])) != command["sha256"]:
        raise GateError("bounded-program executable changed after freeze")
    for item in command["runtime_files"]:
        if sha256_file(Path(item["path"]).resolve()) != item["sha256"]:
            raise GateError("bounded-program runtime dependency changed after freeze")
    for item in config["artifacts"].values():
        if item.get("role") == "assessment" and phase_id != "scoring":
            continue
        if sha256_file(Path(item["path"])) != item["sha256"]:
            raise GateError("bounded-program input artifact changed after freeze")


def _resolve_authenticated_run_output(directory: Path, protocol_sha: str,
                                      ledger_events: list[dict], binding: dict) -> tuple[Path, str]:
    source_run, source_slot = binding["run_id"], binding["slot"]
    matching_events = [event for event in ledger_events
                       if event.get("event") == "completed"
                       and event.get("protocol_sha256") == protocol_sha
                       and event.get("run_id") == source_run]
    if len(matching_events) != 1:
        raise GateError("pipeline predecessor has no unique authenticated completion event")
    completion = matching_events[0]
    if completion.get("status") != "completed":
        raise GateError("pipeline predecessor completion event is not successful")
    source_receipt_path = directory / "runs" / source_run / "receipt.json"
    if not source_receipt_path.is_file():
        raise GateError("pipeline predecessor output is unavailable")
    if (Path(completion.get("receipt_path", "")).resolve() != source_receipt_path.resolve()
            or sha256_file(source_receipt_path) != completion.get("receipt_sha256")):
        raise GateError("pipeline predecessor receipt does not match its immutable ledger event")
    source_receipt = json.loads(source_receipt_path.read_text())
    if (not _same_json_value_with_types(source_receipt.get("protocol_sha256"), protocol_sha)
            or not _same_json_value_with_types(source_receipt.get("run_id"), source_run)
            or not _same_json_value_with_types(source_receipt.get("invocation_id"), completion.get("invocation_id"))
            or source_receipt.get("status") != completion.get("status")):
        raise GateError("pipeline predecessor receipt identity differs from its ledger event")
    slot_record = source_receipt.get("output_slots", {}).get(source_slot)
    if source_receipt.get("status") != "completed" or not isinstance(slot_record, dict):
        raise GateError("pipeline predecessor did not complete with the requested output")
    path = Path(slot_record.get("path", ""))
    expected_path = (directory / "runs" / source_run / "outputs" / f"{source_slot}.json").resolve()
    if path.resolve() != expected_path or not path.is_file():
        raise GateError("pipeline predecessor output path differs from its frozen run-owned slot")
    actual = sha256_file(path)
    if not _same_json_value_with_types(actual, slot_record.get("sha256")):
        raise GateError("pipeline predecessor output hash mismatch")
    return path.resolve(), actual


_FATAL_PIPELINE_RUNNER_STATUSES = {
    "harness_error", "supervisor_timeout", "supervisor_cpu_limit",
    "resource_accounting_unavailable", "launch_error", "orphaned_process_group",
    "stdin_closed_early", "input_limit", "signaled", "nonzero_exit",
}
_KNOWN_PIPELINE_RUNNER_STATUSES = _FATAL_PIPELINE_RUNNER_STATUSES | {
    "completed", "timed_out", "cpu_limit", "memory_limit", "output_limit",
}


def _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
    directory: Path, config: dict, protocol_sha: str,
    ledger_events: list[dict], run: dict,
) -> None:
    """Stop campaign admission after an authenticated runner infrastructure failure.

    Solver refusals and target resource exhaustion remain result records. A
    missing/unparseable output, failed wrapper, incomplete input delivery, or
    supervisor/accounting failure is different: no next target may be
    reserved until the campaign owner resolves it through a governed recovery.
    """
    if config.get("pipeline_descriptor") is None:
        return
    ordered_run_ids = [run_id for phase in config["phase_plan"] for run_id in phase.get("run_ids", [])]
    try:
        current_index = ordered_run_ids.index(run["run_id"])
    except ValueError as error:
        raise GateError("pipeline invocation is absent from the frozen phase order") from error
    run_by_id = config["run_by_id"]
    target_runner_ids = [run_id for run_id in ordered_run_ids[:current_index]
                         if run_by_id.get(run_id, {}).get("phase_id") == "campaign"
                         and run_by_id.get(run_id, {}).get("stage_id") == "runner"
                         and isinstance(run_by_id.get(run_id, {}).get("slot_bindings"), dict)
                         and "training_bundle" in run_by_id[run_id]["slot_bindings"]]
    current_is_target_runner = (run.get("phase_id") == "campaign"
                                and run.get("stage_id") == "runner"
                                and isinstance(run.get("slot_bindings"), dict)
                                and "training_bundle" in run["slot_bindings"])
    # This gate protects both the next target reservation and every later
    # verifier/scorer/aggregator reservation. The final target has no next
    # runner to check, so later stages authenticate all target outputs.
    if not target_runner_ids:
        return
    if not current_is_target_runner and run.get("stage_id") not in {"verifier", "scorer", "aggregator"}:
        return
    for predecessor_id in target_runner_ids:
        predecessor = run_by_id.get(predecessor_id, {})
        # Phase 3A target runners bind one manifest plus one training bundle
        # and emit exactly one per-target candidate disposition. Other
        # pipeline descriptors may use a runner stage for a different output
        # schema; leave their existing admission contracts untouched.
        if (predecessor.get("stage_id") != "runner"
                or not isinstance(predecessor.get("slot_bindings"), dict)
                or "training_bundle" not in predecessor["slot_bindings"]):
            continue
        completion_events = [event for event in ledger_events
                             if event.get("event") == "completed"
                             and event.get("protocol_sha256") == protocol_sha
                             and event.get("run_id") == predecessor_id]
        if len(completion_events) != 1:
            raise GateError(
                f"prior campaign runner {predecessor_id} lacks a unique completed receipt; "
                "next invocation was not reserved")
        output_path, _ = _resolve_authenticated_run_output(
            directory, protocol_sha, ledger_events,
            {"run_id": predecessor_id, "slot": "candidate_outputs"})
        try:
            records = json.loads(output_path.read_bytes())
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
            raise GateError(
                f"prior campaign runner {predecessor_id} has unreadable candidate output; "
                "next invocation was not reserved") from error
        if (not isinstance(records, list) or len(records) != 1
                or not isinstance(records[0], dict)
                or not _same_json_value_with_types(records[0].get("run_id"), predecessor_id)):
            raise GateError(
                f"prior campaign runner {predecessor_id} has missing, extra, or mismatched output; "
                "next invocation was not reserved")
        record = records[0]
        disposition = record.get("runner_disposition")
        status = disposition.get("status") if isinstance(disposition, dict) else None
        if type(status) is not str or status not in _KNOWN_PIPELINE_RUNNER_STATUSES:
            raise GateError(
                f"prior campaign runner {predecessor_id} has an unknown or missing runner disposition; "
                "next invocation was not reserved")
        if status in _FATAL_PIPELINE_RUNNER_STATUSES:
            diagnostic = (disposition.get("harness_diagnostic")
                          if isinstance(disposition, dict) else None)
            raise GateError(
                f"prior campaign runner {predecessor_id} failed infrastructure ({status}; "
                f"{diagnostic or 'no diagnostic retained'}); next invocation was not reserved")
        if not isinstance(disposition, dict) or disposition.get("stdin_delivery_complete") is not True:
            raise GateError(
                f"prior campaign runner {predecessor_id} did not receive complete input; "
                "next invocation was not reserved")
        if (type(disposition.get("returncode")) is not int
                or disposition.get("target_launch_status") != "confirmed_launched"):
            raise GateError(
                f"prior campaign runner {predecessor_id} lacks confirmed target launch or integer exit evidence; "
                "next invocation was not reserved")
        if status == "completed":
            if disposition.get("returncode") != 0:
                raise GateError(
                    f"prior campaign runner {predecessor_id} completed with an inconsistent return code; "
                    "next invocation was not reserved")
            if (record.get("export_parse_error") is not None
                    or record.get("binding_status") != "verified"
                    or type(record.get("candidate_returned")) is not bool):
                raise GateError(
                    f"prior campaign runner {predecessor_id} has missing/malformed/unbound adapter output; "
                    "next invocation was not reserved")


def _resolve_authenticated_run_receipt(directory: Path, protocol_sha: str,
                                       ledger_events: list[dict], binding: dict) -> tuple[Path, str]:
    """Resolve a runner receipt only through its immutable completion event."""
    source_run = binding["run_id"]
    matches = [event for event in ledger_events if event.get("event") == "completed"
               and event.get("protocol_sha256") == protocol_sha
               and event.get("run_id") == source_run]
    if len(matches) != 1:
        raise GateError("execution receipt has no unique authenticated completion event")
    event = matches[0]
    path = directory / "runs" / source_run / "receipt.json"
    if (event.get("status") != "completed" or not path.is_file()
            or Path(event.get("receipt_path", "")).resolve() != path.resolve()
            or sha256_file(path) != event.get("receipt_sha256")):
        raise GateError("execution receipt differs from its immutable ledger event")
    value = json.loads(path.read_bytes())
    if (value.get("protocol_sha256") != protocol_sha
            or value.get("run_id") != source_run
            or value.get("invocation_id") != event.get("invocation_id")
            or value.get("status") != "completed"):
        raise GateError("execution receipt identity differs from its ledger event")
    return path.resolve(), event["receipt_sha256"]


def _resolve_pipeline_inputs(
    directory: Path,
    config: dict,
    run: dict,
    run_dir: Path,
    protocol_sha: str,
    ledger_events: list[dict],
) -> tuple[list[str], dict[str, str], dict[str, str], dict[str, str]]:
    stage = config["pipeline_descriptor"]["stages"][run["stage_id"]]
    slots: dict[str, str | list[str]] = {}
    input_hashes: dict[str, object] = {}
    input_paths: dict[str, object] = {}
    for slot, binding in run["slot_bindings"].items():
        if isinstance(binding, list):
            if slot == "execution_receipts":
                references = validate_run_receipt_list_binding(
                    binding, run["run_id"], run["phase_id"], config["run_by_id"])
                resolved = [_resolve_authenticated_run_receipt(directory, protocol_sha, ledger_events, reference)
                            for reference in references]
                slots[slot] = [str(path) for path, _ in resolved]
                input_hashes[slot] = [digest for _, digest in resolved]
                input_paths[slot] = [str(path) for path, _ in resolved]
                continue
            references = validate_run_output_list_binding(binding, slot, run["run_id"], config["run_by_id"])
            resolved = [_resolve_authenticated_run_output(directory, protocol_sha, ledger_events, reference)
                        for reference in references]
            slots[slot] = [str(path) for path, _ in resolved]
            input_hashes[slot] = [digest for _, digest in resolved]
            input_paths[slot] = [str(path) for path, _ in resolved]
            continue
        if not isinstance(binding, dict):
            raise GateError(f"pipeline input slot {slot} must bind an object or supported ordered list")
        kind = binding.get("kind")
        if kind == "artifact":
            artifact = config["artifacts"][binding["artifact_id"]]
            if artifact.get("role") == "assessment" and (run["phase_id"] != "scoring" or slot != "assessment_bundle"):
                raise GateError("assessment artifacts are available only to the scoring stage")
            path = Path(artifact["path"])
            actual = sha256_file(path)
            if actual != artifact["sha256"]:
                raise GateError(f"pipeline input artifact {binding['artifact_id']} changed")
            input_hashes[slot] = actual
        elif kind == "controller_file":
            relative = Path(binding["path"])
            path = (directory / relative).resolve()
            if directory.resolve() not in path.parents or not path.is_file():
                raise GateError("controller input is missing or escapes the frozen protocol directory")
            actual = sha256_file(path)
            input_hashes[slot] = actual
        else:
            path, actual = _resolve_authenticated_run_output(directory, protocol_sha, ledger_events, binding)
            input_hashes[slot] = actual
        slots[slot] = str(path.resolve())
        input_paths[slot] = str(path.resolve())
    outputs = {}
    output_dir = run_dir / "outputs"
    for slot in stage["output_roles"]:
        outputs[slot] = str((output_dir / f"{slot}.json").resolve())
    slots.update(outputs)
    try:
        argv = expand_pipeline_argv(config["pipeline_descriptor"], run["stage_id"], slots)
    except PipelineDescriptorError as error:
        raise GateError(str(error)) from error
    return argv, input_hashes, outputs, input_paths


def _nonnegative_measurement(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return 0.0
    return max(0.0, float(value))


def charged_program_resources(outcome: dict, status: str, max_cpu: float, max_wall: float,
                              supervisor_cpu_allowance: float = BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS) -> tuple[bool, float, float]:
    """Reserve supervisor capacity without discarding measured consumption."""
    consume_full = (
        status in {"timed_out", "cpu_limit", "memory_limit", "output_limit",
                   "orphaned_process_group", "resource_accounting_unavailable",
                   "harness_error", "supervisor_timeout", "supervisor_cpu_limit",
                   "coordinator_limit"}
        or not outcome.get("process_group_rss_available", False)
    )
    target_cpu = _nonnegative_measurement(outcome.get("target_cpu_seconds"))
    target_wall = _nonnegative_measurement(outcome.get("target_wall_seconds"))
    observed_cpu = max(
        _nonnegative_measurement(outcome.get("cpu_seconds")),
        _nonnegative_measurement(outcome.get("worker_process_tree_cpu_seconds")),
    )
    observed_wall = _nonnegative_measurement(outcome.get("wall_seconds"))
    charged_cpu = max(target_cpu + supervisor_cpu_allowance, observed_cpu)
    charged_wall = max(target_wall + BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS, observed_wall)
    if consume_full:
        charged_cpu = max(charged_cpu, max_cpu + supervisor_cpu_allowance)
        charged_wall = max(charged_wall, max_wall + BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS)
    return consume_full, charged_cpu, charged_wall


def run_program(directory: Path, run_id: str) -> dict:
    coordinator_cpu_started = _self_cpu_seconds()
    coordinator_function_started = time.monotonic()
    coordinator_function_started_ns = time.monotonic_ns()
    protocol, config, protocol_sha = read_frozen_program(directory)
    _safe_program_id(run_id, "run_id")
    runs = {item["run_id"]: item for item in config["runs"]}
    if run_id not in runs:
        raise GateError("run_id is not allowlisted by the frozen bounded-program protocol")
    run = runs[run_id]
    # Refuse an unenforceable child limit before _authorize_program_run writes
    # a reservation. In particular, a coordinator worker with a 512 MiB hard
    # RLIMIT_AS cannot raise a child to a frozen 4 GiB request.
    _, inherited_hard = resource.getrlimit(resource.RLIMIT_AS)
    requested_address_space = _effective_run_address_space_limit(run, config["limits"])
    if (inherited_hard != resource.RLIM_INFINITY
            and requested_address_space > inherited_hard):
        raise GateError(
            "requested address-space limit "
            f"{requested_address_space} bytes exceeds inherited RLIMIT_AS hard limit "
            f"{inherited_hard} bytes; no invocation reserved")
    continuation = config.get("continuation_plan")
    if continuation is not None:
        active_guard = _ACTIVE_COORDINATOR_GUARD
        if not isinstance(active_guard, dict):
            raise GateError("continuation run-program requires the enforced coordinator_phase_guard")
    recorded = _authorize_program_run(directory, config, protocol_sha, run_id)
    if recorded is not None:
        return recorded
    pipeline_mode = config.get("pipeline_descriptor") is not None
    run_dir = directory / "runs" / run_id
    input_bytes = b""
    input_hashes, output_paths, input_paths = {}, {}, {}
    if pipeline_mode:
        command_config = config["commands_by_stage"][run["stage_id"]]
        argv = []
    else:
        command_config = config["command"]
        argv = [command_config["executable"], *command_config["args"], *run.get("args", [])]
    if not pipeline_mode and run["stdin_artifact"] is not None:
        artifact = config["artifacts"][run["stdin_artifact"]]
        if artifact.get("role") == "assessment" and run["phase_id"] != "scoring":
            raise GateError("assessment artifact may be opened only by the scoring phase")
        input_bytes = Path(artifact["path"]).read_bytes()
        if sha256_bytes(input_bytes) != artifact["sha256"]:
            raise GateError("bounded-program stdin changed after freeze")
    limits = config["limits"]
    if len(input_bytes) > limits["max_stdin_bytes"]:
        raise GateError("bounded-program stdin exceeds byte cap; no invocation consumed")
    _verify_program_runtime(config, run["phase_id"])

    ledger_dir = config["ledger_dir"]
    ledger_lock_fd = os.open(ledger_dir / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(ledger_lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = ledger_dir / "process-budget.json"
        state = json.loads(state_path.read_text())
        events = _verify_process_ledger(ledger_dir, state, protocol_sha, config.get("continuation_plan"))
        protocol_events = [e for e in events if e.get("protocol_sha256") == protocol_sha]
        continuation = config.get("continuation_plan")
        if "charged_preflight_continuation" in config["protocol"]:
            recorded = _completed_charged_run(directory, protocol_events, run_id)
            if recorded is not None:
                return recorded
        if continuation is not None:
            if state.get("terminal_status") is not None:
                raise GateError(f"continuation stopped after {state['terminal_status']}")
            boot_id = _kernel_boot_id()
            if state.get("overall_start_monotonic_ns") is None:
                raise GateError("continuation must start through a measured coordinator phase")
            if state.get("kernel_boot_id") != boot_id:
                raise GateError("continuation deadline is invalid after kernel boot identity changed")
            elapsed_before = (time.monotonic_ns() - state["overall_start_monotonic_ns"]) / 1_000_000_000.0
            if elapsed_before >= continuation["overall_deadline_seconds"]:
                _request_program_terminal(ledger_dir, state, protocol_sha,
                                          "overall_wall_deadline",
                                          "continuation overall hard wall deadline expired")
                raise GateError("continuation overall hard wall deadline expired")
            action = validate_continuation_events(continuation, protocol_events)
            if action["next_run_id"] != run_id:
                raise GateError(f"continuation phase gate refuses run; required state is {action['state']}")
            active_phase = state.get("active_coordinator_phase")
            expected_phase = _phase_id_for_state(continuation, action["state"])
            if (not isinstance(active_phase, dict) or active_phase.get("phase_id") != expected_phase
                    or active_phase.get("pid") != os.getpid()):
                raise GateError("continuation invocation requires its measured coordinator phase to be open")
        else:
            qualified = _protocol_has_authenticated_qualification(
                events, protocol, protocol_sha)
            if pipeline_mode and run["phase_id"] != "preflight" and not qualified:
                raise GateError("campaign and later phases require successful preflight qualification")
        if pipeline_mode:
            _assert_prior_campaign_runners_have_no_fatal_infrastructure_failure(
                directory, config, protocol_sha, events, run)
            # Authenticate predecessor receipts and resolve their output slots
            # while holding the same lock that protects the invocation
            # reservation. This closes the check-to-reservation mutation gap.
            argv, input_hashes, output_paths, input_paths = _resolve_pipeline_inputs(
                directory, config, run, run_dir, protocol_sha, events)
        if state.get("pending") is not None:
            raise GateError("prior bounded-program invocation unresolved; fail closed")
        prior_for_protocol = [e for e in protocol_events if e.get("event") == "reserved"]
        if any(e.get("run_id") == run_id for e in prior_for_protocol):
            raise GateError("bounded-program run_id was already consumed")
        if continuation is None:
            ordered_run_ids = [run_id for phase in config["phase_plan"] for run_id in phase["run_ids"]]
            if len(prior_for_protocol) >= len(ordered_run_ids) or ordered_run_ids[len(prior_for_protocol)] != run_id:
                raise GateError("bounded-program invocation is out of frozen phase-plan order")
        invocation_cap, state_cpu_cap, state_wall_cap = _process_budget_caps(state)
        if state["invocations_reserved"] >= invocation_cap:
            raise GateError("bounded-program authorized invocation budget exhausted")
        protocol_completed = [e for e in protocol_events if e.get("event") == "completed"]
        local_cpu = sum(float(e["charged_cpu_seconds"]) for e in protocol_completed)
        local_wall = sum(float(e["charged_wall_seconds"]) for e in protocol_completed)
        if len(prior_for_protocol) >= limits["max_invocations"]:
            raise GateError("bounded-program protocol invocation budget exhausted")
        if continuation is not None:
            remaining_ids = continuation_remaining_run_ids(continuation, protocol_events)
            remaining_runs = [config["run_by_id"][rid] for rid in remaining_ids]
        else:
            remaining_runs = [config["run_by_id"][rid] for rid in ordered_run_ids[len(prior_for_protocol):]]
        continuation_max_cpu = state_cpu_cap
        continuation_max_wall = state_wall_cap
        if state["invocations_reserved"] + len(remaining_runs) > invocation_cap:
            raise GateError("complete remaining phase plan does not fit the persistent authorized invocation budget")
        remaining_cpu = sum(float(item.get("max_cpu_seconds", limits["max_cpu_seconds"]))
                            + float(item.get("max_supervisor_cpu_seconds", BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS))
                            for item in remaining_runs)
        remaining_wall = sum(float(item.get("max_wall_seconds", limits["max_wall_seconds"])) + BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS for item in remaining_runs)
        if local_cpu + remaining_cpu > limits["max_total_cpu_seconds"] or state["cpu_seconds_charged"] + remaining_cpu > state_cpu_cap:
            raise GateError("remaining bounded-program phase-plan CPU allowance does not fit aggregate/lifetime budget")
        if local_wall + remaining_wall > limits["max_total_wall_seconds"] or state["wall_seconds_charged"] + remaining_wall > state_wall_cap:
            raise GateError("remaining bounded-program phase-plan wall allowance does not fit aggregate/lifetime budget")
        max_cpu = float(run.get("max_cpu_seconds", limits["max_cpu_seconds"]))
        max_wall = float(run.get("max_wall_seconds", limits["max_wall_seconds"]))
        supervisor_cpu_allowance = float(run.get(
            "max_supervisor_cpu_seconds", BOUNDED_SUPERVISOR_CPU_ALLOWANCE_SECONDS))
        effective_max_wall = max_wall
        if continuation is not None:
            phase_start = state.get("active_coordinator_phase")
            if not isinstance(phase_start, dict):
                raise GateError("continuation coordinator phase is not active")
            phase_name = phase_start["phase_id"]
            phase_ids = {"primary_preflight": set(continuation["slots"]["primary_preflight"]),
                         "recovery_preflight": set(continuation["slots"]["recovery_preflight"]),
                         "campaign_orchestration": set(continuation["slots"]["campaign"]),
                         "final_scoring_orchestration": set(continuation["slots"]["final_scoring"])}[phase_name]
            phase_completed = [event for event in events if event.get("event") == "completed"
                               and event.get("protocol_sha256") == protocol_sha
                               and event.get("run_id") in phase_ids]
            phase_run_coord = [event for event in events if event.get("event") == "coordinator_accounted"
                               and event.get("protocol_sha256") == protocol_sha
                               and event.get("run_id") in phase_ids]
            phase_raw_cpu = _self_cpu_seconds() - float(phase_start["start_cpu_seconds"])
            phase_residual_cpu = phase_raw_cpu - sum(float(event["coordinator_cpu_seconds"])
                                                     for event in phase_run_coord)
            phase_elapsed = (time.monotonic_ns() - int(phase_start["start_monotonic_ns"])) / 1e9
            phase_residual_wall = (phase_elapsed
                - sum(float(event["worker_span_seconds"]) for event in phase_completed
                      if isinstance(event.get("worker_span_seconds"), (int, float)))
                - sum(float(event["coordinator_exclusive_wall_seconds"]) for event in phase_run_coord))
            coordinator_cpu_used = (float(state["coordinator_cpu_seconds_charged"])
                                     + max(0.0, phase_residual_cpu))
            coordinator_wall_used = (float(state["coordinator_exclusive_wall_seconds_charged"])
                                     + max(0.0, phase_residual_wall))
            elapsed_before = (time.monotonic_ns() - state["overall_start_monotonic_ns"]) / 1_000_000_000.0
            if (not math.isfinite(coordinator_cpu_used) or coordinator_cpu_used < 0
                    or not math.isfinite(coordinator_wall_used) or coordinator_wall_used < 0):
                _request_program_terminal(ledger_dir, state, protocol_sha,
                                          "coordinator_measurement_unavailable",
                                          "continuation CPU/exclusive-wall accounting is unavailable")
                raise GateError("continuation CPU/exclusive-wall accounting is unavailable")
            if coordinator_cpu_used >= state["max_coordinator_cpu_seconds"]:
                _request_program_terminal(ledger_dir, state, protocol_sha,
                                          "coordinator_cpu_budget_exhausted",
                                          "continuation coordinator CPU allowance is exhausted")
                raise GateError("continuation coordinator CPU allowance is exhausted")
            coordinator_wall_remaining = state["max_coordinator_exclusive_wall_seconds"] - coordinator_wall_used
            future_ids = [rid for rid in remaining_ids if rid != run_id]
            future_worker_reserve = sum(
                float(config["run_by_id"][rid].get("max_wall_seconds", limits["max_wall_seconds"]))
                + BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS for rid in future_ids)
            available_current_total = (continuation["overall_deadline_seconds"] - elapsed_before
                                      - future_worker_reserve - coordinator_wall_remaining)
            effective_max_wall = min(max_wall, available_current_total - BOUNDED_SUPERVISOR_WALL_ALLOWANCE_SECONDS)
            if coordinator_wall_remaining <= 0 or effective_max_wall <= 0:
                _request_program_terminal(ledger_dir, state, protocol_sha,
                                          "coordinator_or_wall_budget_exhausted",
                                          "continuation has insufficient remaining coordinator/deadline allowance")
                raise GateError("continuation has insufficient remaining coordinator/deadline allowance")

        invocation_id = f"{state['invocations_reserved'] + 1:06d}-{uuid.uuid4().hex}"
        (directory / "runs").mkdir(exist_ok=True)
        run_dir.mkdir(exist_ok=False)
        if pipeline_mode:
            (run_dir / "outputs").mkdir()
        reservation = {"invocation_id": invocation_id, "run_id": run_id,
                       "phase_id": run["phase_id"],
                       "stage_id": run.get("stage_id"),
                       "protocol_sha256": protocol_sha, "command": argv,
                       "executable_sha256": command_config["sha256"],
                       "runtime_files": command_config["runtime_files"],
                       "stdin_artifact": run["stdin_artifact"], "stdin_sha256": sha256_bytes(input_bytes),
                       "max_supervisor_cpu_seconds": supervisor_cpu_allowance,
                       "input_slot_hashes": input_hashes,
                       "input_slot_paths": input_paths,
                       "output_slot_paths": output_paths,
                       "reserved_at_unix_ns": time.time_ns(),
                       "limits": {**limits, "max_address_space_bytes": requested_address_space},
                       **({"declared_max_wall_seconds": max_wall,
                           "effective_max_wall_seconds": effective_max_wall,
                           "continuation_amendment_id": continuation["amendment_id"]}
                          if continuation is not None else {})}
        write_exclusive(run_dir / "reservation.json", canonical_json(reservation))
        state["ledger_head"] = _process_ledger_event(
            ledger_dir / "process-events.jsonl", {"event": "reserved", **reservation}, state["ledger_head"])
        state["event_count"] += 1
        state["invocations_reserved"] += 1
        state["pending"] = invocation_id
        _replace_process_budget(ledger_dir, state)

        exec_limits = {"max_cpu_seconds": max_cpu,
                       "max_wall_seconds": effective_max_wall,
                       "supervisor_cpu_seconds": int(supervisor_cpu_allowance),
                       "max_address_space_bytes": requested_address_space,
                       "max_stdin_bytes": limits["max_stdin_bytes"],
                       "max_output_bytes": limits["max_output_bytes"],
                       "max_file_bytes": limits["max_file_bytes"]}
        try:
            with _pause_coordinator_exclusive_wall_timer():
                outcome = run_bounded_process(
                    reservation["command"], input_bytes, command_config["environment"],
                    run_dir, exec_limits)
        except BaseException as error:
            outcome = {"status": "harness_error", "returncode": None,
                       "wall_seconds": max_cpu * 0.0, "cpu_seconds": 0.0,
                       "stdout": b"", "stderr": f"{type(error).__name__}: {error}".encode(),
                       "process_group_rss_available": False, "peak_process_group_rss_bytes": None,
                       # The bounded call raised before returning authenticated
                       # launch evidence, so do not infer that the target ran.
                       "target_launch_status": "unknown",
                       "waited_child_peak_rss_bytes": None, "harness_diagnostic": str(error)}
        stdout = outcome.pop("stdout", b"")
        stderr = outcome.pop("stderr", b"")
        write_exclusive(run_dir / "stdout.bin", stdout)
        write_exclusive(run_dir / "stderr.bin", stderr)
        status = outcome.get("status", "harness_error")
        worker_span = outcome.get("total_invocation_wall_seconds", outcome.get("wall_seconds"))
        if continuation is not None and (isinstance(worker_span, bool) or not isinstance(worker_span, (int, float))
                                         or not math.isfinite(worker_span) or worker_span < 0):
            status = "resource_accounting_unavailable"
            outcome["harness_diagnostic"] = "bounded-process invocation wall span is unavailable"
            worker_span = None
        coordinator_cpu_total = _self_cpu_seconds() - coordinator_cpu_started
        prior_coordinator_wall = float(state["coordinator_exclusive_wall_seconds_charged"]) if continuation is not None else 0.0
        coordinator_exclusive_wall = None
        if continuation is not None and worker_span is not None:
            coordinator_exclusive_wall = time.monotonic() - coordinator_function_started - float(worker_span)
            if not math.isfinite(coordinator_exclusive_wall) or coordinator_exclusive_wall < -1e-6:
                status = "resource_accounting_unavailable"
                outcome["harness_diagnostic"] = "exclusive coordinator wall time could not be established"
                coordinator_exclusive_wall = None
            else:
                coordinator_exclusive_wall = max(0.0, coordinator_exclusive_wall)
        if continuation is not None and (coordinator_exclusive_wall is None
                                         or not math.isfinite(coordinator_cpu_total)
                                         or coordinator_cpu_total < 0):
            status = "resource_accounting_unavailable"
        if continuation is not None and (
            coordinator_cpu_total > state["max_coordinator_cpu_seconds"]
            or coordinator_exclusive_wall is None
            or coordinator_exclusive_wall > state["max_coordinator_exclusive_wall_seconds"]
        ):
            status = "coordinator_limit"
            outcome["harness_diagnostic"] = "coordinator CPU or exclusive-wall envelope exceeded/unavailable"
        output_records = {}
        if pipeline_mode and status == "completed":
            for slot, output_path in output_paths.items():
                path = Path(output_path)
                if not path.is_file() or path.stat().st_size > limits["max_file_bytes"]:
                    status = "output_contract_failure"
                    outcome["harness_diagnostic"] = f"missing or oversized declared output slot {slot}"
                    break
                path.chmod(0o444)
                output_records[slot] = {"path": str(path), "sha256": sha256_file(path), "bytes": path.stat().st_size}
        consume_full, charged_cpu, charged_wall = charged_program_resources(
            outcome, status, max_cpu, max_wall, supervisor_cpu_allowance)
        receipt = {**reservation, **outcome, "status": status,
                   "output_slots": output_records,
                   "stdout_sha256": sha256_bytes(stdout), "stderr_sha256": sha256_bytes(stderr),
                   "stdout_bytes": len(stdout), "stderr_bytes": len(stderr),
                   "charged_cpu_seconds": charged_cpu, "charged_wall_seconds": charged_wall,
                   "completed_at_unix_ns": time.time_ns()}
        write_exclusive(run_dir / "receipt.json", canonical_json(receipt))
        state["ledger_head"] = _process_ledger_event(
            ledger_dir / "process-events.jsonl",
            {"event": "completed", "invocation_id": invocation_id,
             "protocol_sha256": protocol_sha, "run_id": run_id,
             "receipt_path": str((run_dir / "receipt.json").resolve()),
             "receipt_sha256": sha256_file(run_dir / "receipt.json"),
             "status": status, "cpu_seconds": receipt.get("cpu_seconds", 0.0),
             "wall_seconds": receipt.get("wall_seconds", 0.0),
             "worker_span_seconds": worker_span,
             "charged_cpu_seconds": charged_cpu, "charged_wall_seconds": charged_wall},
            state["ledger_head"])
        state["event_count"] += 1
        state["cpu_seconds_charged"] += charged_cpu
        state["wall_seconds_charged"] += charged_wall
        state["pending"] = None
        if continuation is not None:
            # Sample after target and completion receipts are persisted. The
            # separately stored coordinator receipt records this boundary; its
            # own tiny append cost is reserved inside the fixed envelope.
            coordinator_cpu_total = _self_cpu_seconds() - coordinator_cpu_started
            coordinator_exclusive_wall = (
                time.monotonic() - coordinator_function_started
                - (float(worker_span) if worker_span is not None else 0.0)
                if worker_span is not None else None
            )
            coordinator_measurement_available = (
                worker_span is not None and coordinator_exclusive_wall is not None
                and math.isfinite(coordinator_cpu_total) and coordinator_cpu_total >= 0
                and math.isfinite(coordinator_exclusive_wall) and coordinator_exclusive_wall >= -1e-6
            )
            if coordinator_measurement_available:
                coordinator_exclusive_wall = max(0.0, coordinator_exclusive_wall)
                coordinator_receipt = {
                    "schema": 1,
                    "program_id": config["program_id"],
                    "amendment_id": continuation["amendment_id"],
                    "run_id": run_id,
                    "invocation_id": invocation_id,
                    "phase_id": run["phase_id"],
                    "stage_id": run.get("stage_id"),
                    "measurement_method": "RUSAGE_SELF_AND_EXCLUSIVE_WALL",
                    "cpu_seconds": coordinator_cpu_total,
                    "cpu_scope": "RUSAGE_SELF user+system; excludes child/worker accounting",
                    "exclusive_wall_seconds": coordinator_exclusive_wall,
                    "wall_formula": "program elapsed since first slot minus all worker invocation spans minus previously charged exclusive wall",
                    "overall_elapsed_seconds": (time.monotonic_ns() - state["overall_start_monotonic_ns"]) / 1_000_000_000.0,
                    "worker_span_seconds": worker_span,
                    "measured_before_receipt_write": True,
                    "recorded_at_unix_ns": time.time_ns(),
                }
                coordinator_path = run_dir / "coordinator-receipt.json"
                write_exclusive(coordinator_path, canonical_json(coordinator_receipt))
                coordinator_receipt_sha = sha256_file(coordinator_path)
                state["ledger_head"] = _process_ledger_event(
                    ledger_dir / "process-events.jsonl",
                    {"event": "coordinator_accounted", "protocol_sha256": protocol_sha,
                     "run_id": run_id, "invocation_id": invocation_id,
                     "receipt_path": str(coordinator_path.resolve()),
                     "receipt_sha256": coordinator_receipt_sha,
                     "coordinator_cpu_seconds": coordinator_cpu_total,
                     "coordinator_exclusive_wall_seconds": coordinator_exclusive_wall},
                    state["ledger_head"])
                state["event_count"] += 1
                state["coordinator_cpu_seconds_charged"] += coordinator_cpu_total
                state["coordinator_exclusive_wall_seconds_charged"] += coordinator_exclusive_wall
            else:
                status = "resource_accounting_unavailable"
                state["ledger_head"] = _process_ledger_event(
                    ledger_dir / "process-events.jsonl",
                    {"event": "coordinator_accounting_unavailable", "protocol_sha256": protocol_sha,
                     "run_id": run_id, "invocation_id": invocation_id,
                     "reason": "RUSAGE_SELF or worker wall span was unavailable"},
                    state["ledger_head"])
                state["event_count"] += 1
            if (state["coordinator_cpu_seconds_charged"] > state["max_coordinator_cpu_seconds"]
                    or state["coordinator_exclusive_wall_seconds_charged"] > state["max_coordinator_exclusive_wall_seconds"]):
                terminal_status = "coordinator_allowance_exhausted"
            elif status in {"resource_accounting_unavailable", "coordinator_limit"}:
                terminal_status = status
            elif time.monotonic_ns() >= state["overall_deadline_monotonic_ns"]:
                terminal_status = "overall_wall_deadline"
            else:
                terminal_status = None
            if terminal_status is not None:
                _request_program_terminal(ledger_dir, state, protocol_sha, terminal_status,
                                          f"continuation stopped after run {run_id}: {terminal_status}")
        _replace_process_budget(ledger_dir, state)
        return receipt


def _validate_bounded_receipt_input_evidence(receipt: dict) -> None:
    for slot, input_path in receipt.get("input_slot_paths", {}).items():
        expected_hashes = receipt.get("input_slot_hashes", {}).get(slot)
        if isinstance(input_path, list):
            # The preflight scorer intentionally has no execution receipts:
            # it runs before campaign searches. Preserve empty list evidence
            # only when the corresponding hash list is also empty; every
            # other list input must still bind at least one authenticated
            # artifact.
            if (not isinstance(expected_hashes, list)
                    or len(input_path) != len(expected_hashes)
                    or (not input_path and slot != "execution_receipts")):
                raise GateError(f"bounded-program input slot {slot} has malformed list path/hash evidence")
            for item_path, expected_hash in zip(input_path, expected_hashes):
                path = Path(item_path)
                if not path.is_file() or sha256_file(path) != expected_hash:
                    raise GateError(f"bounded-program input slot {slot} contains a missing or hash-mismatched item")
        else:
            if isinstance(expected_hashes, list):
                raise GateError(f"bounded-program input slot {slot} has scalar/list evidence mismatch")
            path = Path(input_path)
            if not path.is_file() or sha256_file(path) != expected_hashes:
                raise GateError(f"bounded-program input slot {slot} is missing or hash-mismatched")


def verify_program(directory: Path, *, _already_locked: bool = False) -> dict:
    # Qualification rechecks receipts while holding the ledger lock. Skip the
    # active-protocol reconciliation there: it would acquire the same flock
    # through a second file description and deadlock. The caller has already
    # authenticated the active protocol and holds the lock through append.
    protocol, config, protocol_sha = read_frozen_program(directory, require_active=not _already_locked)
    state = json.loads((config["ledger_dir"] / "process-budget.json").read_text())
    events = _verify_process_ledger(config["ledger_dir"], state, protocol_sha, config.get("continuation_plan"))
    relevant = [e for e in events if e.get("protocol_sha256") == protocol_sha and e.get("event") == "completed"]
    receipt_checks = []
    for event in relevant:
        path = Path(event["receipt_path"])
        if not path.is_file() or sha256_file(path) != event["receipt_sha256"]:
            raise GateError("bounded-program immutable receipt missing or hash-mismatched")
        receipt = json.loads(path.read_text())
        if receipt.get("invocation_id") != event.get("invocation_id") or receipt.get("status") != event.get("status"):
            raise GateError("bounded-program receipt/ledger mismatch")
        run_dir = path.parent
        for stream in ("stdout", "stderr"):
            stream_path = run_dir / f"{stream}.bin"
            if not stream_path.is_file() or sha256_file(stream_path) != receipt.get(f"{stream}_sha256"):
                raise GateError(f"bounded-program captured {stream} evidence is missing or hash-mismatched")
        for slot, output in receipt.get("output_slots", {}).items():
            output_path = Path(output.get("path", ""))
            if not output_path.is_file() or sha256_file(output_path) != output.get("sha256"):
                raise GateError(f"bounded-program output slot {slot} is missing or hash-mismatched")
        _validate_bounded_receipt_input_evidence(receipt)
        receipt_checks.append({"run_id": receipt["run_id"], "status": receipt["status"],
                               "receipt_sha256": event["receipt_sha256"]})
    protocol_qualified = _protocol_has_authenticated_qualification(events, protocol, protocol_sha)
    valid = state.get("pending") is None and (
        config.get("pipeline_descriptor") is None or protocol_qualified)
    if config.get("continuation_plan") is not None:
        valid = valid and state.get("terminal_status") is None and state.get("active_coordinator_phase") is None
        valid = valid and not _pending_coordinator_supervision(events)
    return {"status": "valid" if valid else "incomplete",
            "protocol_sha256": protocol_sha, "invocations_reserved": state["invocations_reserved"],
            "cpu_seconds_charged": state["cpu_seconds_charged"],
            "wall_seconds_charged": state["wall_seconds_charged"], "receipts": receipt_checks}


def qualify_program(directory: Path) -> dict:
    """Derive and append the one-shot qualification from frozen run outputs."""
    protocol, config, protocol_sha = read_frozen_program(directory)
    if config.get("pipeline_descriptor") is None:
        raise GateError("qualification events require descriptor-mode bounded protocol")
    if "charged_preflight_continuation" in protocol:
        raise GateError("charged continuation already binds the archived qualification")
    # Qualification must not trust mutable paths merely because an earlier
    # receipt once named them. Recheck the full captured evidence first.
    verify_program(directory)
    continuation = config.get("continuation_plan")
    phase_state = None
    if continuation is not None:
        ledger_state = json.loads((config["ledger_dir"] / "process-budget.json").read_text())
        phase_state = ledger_state.get("active_coordinator_phase", {}).get("phase_id")
    qualification_path = "recovery" if phase_state == "recovery_preflight" else "primary"
    qualification = (config["recovery_qualification"] if qualification_path == "recovery"
                     else config["preflight_qualification"])
    stage_run_ids = qualification["stage_run_ids"]
    ledger_dir = config["ledger_dir"]
    lock_fd = os.open(ledger_dir / "process-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = ledger_dir / "process-budget.json"
        state = json.loads(state_path.read_text())
        events = _verify_process_ledger(ledger_dir, state, protocol_sha, config.get("continuation_plan"))
        if state.get("pending") is not None or state.get("qualification_status") != "preflight_pending":
            raise GateError("preflight qualification is already consumed or has an unresolved invocation")
        completed = {e["run_id"]: e for e in events if e.get("event") == "completed" and e.get("protocol_sha256") == protocol_sha}
        stage_receipts = {}
        for stage_name, run_id in stage_run_ids.items():
            event = completed.get(run_id)
            if event is None or event.get("status") != "completed":
                raise GateError("all frozen preflight stage invocations must complete successfully before qualification")
            receipt_path = Path(event["receipt_path"])
            if not receipt_path.is_file() or sha256_file(receipt_path) != event.get("receipt_sha256"):
                raise GateError("preflight invocation receipt missing or changed")
            stage_receipts[stage_name] = json.loads(receipt_path.read_text())
        scorer_slots = stage_receipts["scorer"].get("output_slots", {})
        aggregator_slots = stage_receipts["aggregator"].get("output_slots", {})
        scores_record = scorer_slots.get("scores_output")
        report_record = aggregator_slots.get("report_output")
        if not isinstance(scores_record, dict) or not isinstance(report_record, dict):
            raise GateError("preflight scorer/aggregator outputs are not bound in run-owned receipts")
        scores_path, report_path = Path(scores_record["path"]), Path(report_record["path"])
        if sha256_file(scores_path) != scores_record["sha256"] or sha256_file(report_path) != report_record["sha256"]:
            raise GateError("preflight score/report output changed after stage completion")
        scores = json.loads(scores_path.read_text())
        report = json.loads(report_path.read_text())
        if continuation is not None:
            import base64
            from scientific_pipeline_preflight import PreflightError, _validate_fdi_synthetic_pipeline

            spec_artifact = config["artifacts"][qualification["spec_artifact_id"]]
            spec = json.loads(Path(spec_artifact["path"]).read_text())
            runner_receipt = stage_receipts["runner"]
            verifier_receipt = stage_receipts["verifier"]
            runner_output = runner_receipt.get("output_slots", {}).get("candidate_outputs")
            verifier_output = verifier_receipt.get("output_slots", {}).get("verified_receipts")
            if not isinstance(runner_output, dict) or not isinstance(verifier_output, dict):
                raise GateError("continuation preflight runner/verifier outputs are not receipt-bound")
            runner_manifest_path = Path(runner_receipt.get("input_slot_paths", {}).get("run_manifest", ""))
            training_bundle_path = Path(runner_receipt.get("input_slot_paths", {}).get("training_bundle", ""))
            scorer_manifest_path = Path(stage_receipts["scorer"].get("input_slot_paths", {}).get("run_manifest", ""))
            assessment_bundle_path = Path(stage_receipts["scorer"].get("input_slot_paths", {}).get("assessment_bundle", ""))
            aggregate_manifest_path = Path(stage_receipts["aggregator"].get("input_slot_paths", {}).get("run_manifest", ""))
            required_inputs = (runner_manifest_path, training_bundle_path, scorer_manifest_path,
                               assessment_bundle_path, aggregate_manifest_path)
            if any(not path.is_file() for path in required_inputs):
                raise GateError("continuation synthetic pipeline manifests/bundles are missing")
            runner_manifest_bytes = runner_manifest_path.read_bytes()
            runner_manifest = json.loads(runner_manifest_bytes)
            training_bundle = json.loads(training_bundle_path.read_bytes())
            scorer_manifest = json.loads(scorer_manifest_path.read_bytes())
            assessment_bundle = json.loads(assessment_bundle_path.read_bytes())
            aggregate_manifest = json.loads(aggregate_manifest_path.read_bytes())
            training_rows = {item.get("id"): item for item in training_bundle.get("artifacts", [])
                             if isinstance(item, dict)}
            assessment_rows = {item.get("id"): item for item in assessment_bundle.get("artifacts", [])
                               if isinstance(item, dict)}
            if len(training_rows) != len(training_bundle.get("artifacts", [])) or len(assessment_rows) != len(assessment_bundle.get("artifacts", [])):
                raise GateError("continuation bundle contains duplicate/malformed artifact identities")
            def decode_bundle(rows: dict, role: str) -> dict[str, bytes]:
                decoded = {}
                for artifact_id, artifact in rows.items():
                    try:
                        content = base64.b64decode(artifact.get("content_base64", ""), validate=True)
                    except Exception as error:
                        raise GateError(f"{role} bundle has invalid base64 content") from error
                    if sha256_bytes(content) != artifact.get("sha256"):
                        raise GateError(f"{role} bundle content hash mismatch")
                    decoded[artifact_id] = content
                return decoded
            training_by_id = decode_bundle(training_rows, "training")
            assessment_by_id = decode_bundle(assessment_rows, "assessment")
            training_path_by_control = {}
            training_bytes_by_control = {}
            assessment_bytes_by_control = {}
            for run in spec.get("runs", []):
                control_id = run.get("control_id")
                if control_id in training_path_by_control:
                    continue
                training_artifact_id = run.get("training_artifact")
                assessment_artifact_id = run.get("assessment_artifact")
                training_by_run = next((row for row in runner_manifest.get("runs", [])
                                        if row.get("run_id") == run.get("run_id")), None)
                if (training_artifact_id not in training_by_id or assessment_artifact_id not in assessment_by_id
                        or not isinstance(training_by_run, dict)):
                    raise GateError("continuation synthetic run is missing its control-specific bundle mapping")
                training_path_by_control[control_id] = training_by_run.get("training_path")
                training_bytes_by_control[control_id] = training_by_id[training_artifact_id]
                assessment_bytes_by_control[control_id] = assessment_by_id[assessment_artifact_id]
            try:
                _validate_fdi_synthetic_pipeline(
                    preflight_id=spec.get("preflight_id"), runner_manifest=runner_manifest,
                    runner_manifest_bytes=runner_manifest_bytes, scorer_manifest=scorer_manifest,
                    runs=spec.get("runs", []), training_bytes_by_control=training_bytes_by_control,
                    assessment_bytes_by_control=assessment_bytes_by_control,
                    training_path_by_control=training_path_by_control,
                    training_bundle=training_bundle, assessment_bundle=assessment_bundle,
                    aggregate_manifest=aggregate_manifest,
                    candidate_records=json.loads(Path(runner_output["path"]).read_text()),
                    verified_records=json.loads(Path(verifier_output["path"]).read_text()),
                    score_output=scores, report_output=report,
                    scores_sha256=sha256_file(scores_path))
            except PreflightError as error:
                raise GateError(f"continuation synthetic pipeline qualification failed: {error}") from error
            evidence_sha256 = sha256_bytes(canonical_json({
                "protocol_sha256": protocol_sha,
                "stage_receipt_sha256": {name: sha256_file(Path(completed[run_id]["receipt_path"]))
                                         for name, run_id in stage_run_ids.items()},
                "scores_sha256": scores_record["sha256"], "report_sha256": report_record["sha256"],
            }))
            active_phase = state.get("active_coordinator_phase")
            required_phase = "primary_preflight" if qualification_path == "primary" else "recovery_preflight"
            if not isinstance(active_phase, dict) or active_phase.get("phase_id") != required_phase:
                raise GateError("continuation qualification requires its measured preflight phase")
            payload = {"event": "qualification_prepared", "protocol_sha256": protocol_sha,
                       "amendment_id": continuation["amendment_id"],
                       "qualification_path": qualification_path, "evidence_sha256": evidence_sha256,
                       "prepared_at_unix_ns": time.time_ns()}
            state["ledger_head"] = _process_ledger_event(ledger_dir / "process-events.jsonl", payload, state["ledger_head"])
            state["event_count"] += 1
            _replace_process_budget(ledger_dir, state)
            return {"status": "qualification_prepared", "protocol_sha256": protocol_sha,
                    "preflight_evidence_sha256": evidence_sha256}
        expected_bindings = qualification["expected_score_bindings"]
        expected_ids = [row["run_id"] for row in expected_bindings]
        if not isinstance(scores, list) or len(scores) != len(expected_ids):
            raise GateError("preflight score output count differs from the frozen run set")
        spec_artifact = config["artifacts"][qualification["spec_artifact_id"]]
        spec = json.loads(Path(spec_artifact["path"]).read_text())
        if [
            {key: run.get(key) for key in ("run_id", "control_id", "method", "seed")}
            for run in spec.get("runs", [])
        ] != expected_bindings:
            raise GateError("pinned synthetic specification disagrees with frozen score bindings")
        controls = {control.get("id"): control for control in spec.get("controls", []) if isinstance(control, dict)}
        if len(controls) != qualification["expected_control_count"]:
            raise GateError("pinned synthetic specification has the wrong control set")
        scorer_manifest_path = Path(stage_receipts["scorer"].get("input_slot_paths", {}).get("run_manifest", ""))
        runner_manifest_path = Path(stage_receipts["runner"].get("input_slot_paths", {}).get("run_manifest", ""))
        if not scorer_manifest_path.is_file() or not runner_manifest_path.is_file():
            raise GateError("preflight runner/scorer input manifests are unavailable")
        scorer_manifest = json.loads(scorer_manifest_path.read_text())
        runner_manifest = json.loads(runner_manifest_path.read_text())
        def contains_assessment_key(value: object) -> bool:
            if isinstance(value, dict):
                return any("assessment" in str(key).lower() or contains_assessment_key(item)
                           for key, item in value.items())
            if isinstance(value, list):
                return any(contains_assessment_key(item) for item in value)
            return False
        if (contains_assessment_key(runner_manifest)
                or runner_manifest.get("preflight_id") != spec.get("preflight_id")):
            raise GateError("runner manifest must be bound to the synthetic spec and hide assessment data")
        synthetic_training_id_by_control = {
            control_id: control["training"]["id"] for control_id, control in controls.items()
        }
        expected_runner_runs = [
            {**{key: run[key] for key in ("run_id", "control_id", "method", "seed")},
             "training_artifact": synthetic_training_id_by_control[run["control_id"]]}
            for run in spec.get("runs", [])
        ]
        if runner_manifest.get("runs") != expected_runner_runs or scorer_manifest.get("runs") != spec.get("runs"):
            raise GateError("runner/scorer manifests do not match the pinned synthetic run matrix")
        synthetic_controls = {row.get("id"): row for row in scorer_manifest.get("controls", []) if isinstance(row, dict)}
        if set(synthetic_controls) != set(controls):
            raise GateError("scorer manifest control IDs differ from the pinned synthetic specification")
        runner_controls = {row.get("id"): row for row in runner_manifest.get("controls", []) if isinstance(row, dict)}
        if set(runner_controls) != set(controls):
            raise GateError("runner manifest control IDs differ from the pinned synthetic specification")
        for control_id, control in controls.items():
            runner_training = runner_controls[control_id].get("training", {})
            scorer_training = synthetic_controls[control_id].get("training", {})
            if (runner_training.get("id") != control["training"]["id"]
                    or runner_training.get("sha256") != scorer_training.get("sha256")
                    or runner_training.get("path") != scorer_training.get("path")):
                raise GateError("runner received a training artifact that differs from the pinned control mapping")
        runner_receipt = stage_receipts["runner"]
        verifier_receipt = stage_receipts["verifier"]
        runner_output = runner_receipt.get("output_slots", {}).get("candidate_outputs")
        verifier_output = verifier_receipt.get("output_slots", {}).get("verified_receipts")
        if not isinstance(runner_output, dict) or not isinstance(verifier_output, dict):
            raise GateError("preflight runner/verifier outputs are not bound to immutable receipts")
        candidates = json.loads(Path(runner_output["path"]).read_text())
        verifications = json.loads(Path(verifier_output["path"]).read_text())
        if not isinstance(candidates, list) or not isinstance(verifications, list) or len(candidates) != len(expected_bindings) or len(verifications) != len(expected_bindings):
            raise GateError("preflight candidate and verifier outputs do not cover the frozen run set")
        candidate_by_id = {row.get("run_id"): row for row in candidates if isinstance(row, dict)}
        verified_by_id = {row.get("run_id"): row for row in verifications if isinstance(row, dict)}
        score_by_id = {row.get("run_id"): row for row in scores if isinstance(row, dict)} if isinstance(scores, list) else {}
        if any(len(mapping) != len(expected_bindings) or set(mapping) != set(expected_ids)
               for mapping in (candidate_by_id, verified_by_id, score_by_id)):
            raise GateError("preflight stage outputs contain duplicate, missing or extra run identities")
        expected_per_control = {}
        for binding in expected_bindings:
            control = controls.get(binding["control_id"])
            if not isinstance(control, dict):
                raise GateError("frozen run refers to an unknown synthetic control")
            output = candidate_by_id[binding["run_id"]]
            verification = verified_by_id[binding["run_id"]]
            score = score_by_id[binding["run_id"]]
            training = control.get("training", {})
            assessment = control.get("assessment", {})
            materialized = synthetic_controls[binding["control_id"]]
            for record in (output, verification, score):
                if any(record.get(key) != binding[key] for key in ("run_id", "control_id", "method", "seed")):
                    raise GateError("preflight candidate, verifier or score has an incorrect run/control mapping")
            expected_assessment_bytes = compact_json({
                "control_id": binding["control_id"], "role": "assessment", "rows": assessment.get("synthetic_rows")}) + b"\n"
            expected_assessment_sha = sha256_bytes(expected_assessment_bytes)
            expected_training_bytes = compact_json({
                "control_id": binding["control_id"], "role": "training", "rows": training.get("synthetic_rows")}) + b"\n"
            expected_training_sha = sha256_bytes(expected_training_bytes)
            assessment_path = Path(materialized.get("assessment", {}).get("path", ""))
            training_path = Path(materialized.get("training", {}).get("path", ""))
            if (materialized.get("training", {}).get("id") != training.get("id")
                    or materialized.get("assessment", {}).get("id") != assessment.get("id")
                    or not training_path.is_file() or training_path.read_bytes() != expected_training_bytes
                    or not assessment_path.is_file() or assessment_path.read_bytes() != expected_assessment_bytes
                    or materialized.get("training", {}).get("sha256") != expected_training_sha
                    or materialized.get("assessment", {}).get("sha256") != expected_assessment_sha):
                raise GateError("synthetic assessment artifact differs from the pinned specification")
            training_values = [row.get("expected") for row in training["synthetic_rows"]]
            expected_values = [row.get("expected") for row in assessment["synthetic_rows"]]
            if (output.get("training_artifact") != training.get("id")
                    or output.get("training_sha256") != expected_training_sha
                    or not isinstance(output.get("predictions"), list)
                    or output["predictions"] != training_values):
                raise GateError("runner output does not match frozen training identity/predictions")
            if (verification.get("status") != "verified"
                    or verification.get("candidate_sha256") != sha256_bytes(compact_json(output))):
                raise GateError("verifier output does not verify the exact candidate record")
            if (score.get("assessment_artifact") != assessment.get("id")
                    or score.get("assessment_sha256") != expected_assessment_sha
                    or score.get("exact") is not True
                    or score.get("predictions") != expected_values
                    or score.get("checked_observations") != len(expected_values)):
                raise GateError("independent score does not match its frozen synthetic assessment")
            entry = expected_per_control.setdefault(binding["control_id"], {"run_count": 0, "exact_run_count": 0})
            entry["run_count"] += 1
            entry["exact_run_count"] += 1
        if (not isinstance(report, dict) or report.get("status") != "passed"
                or report.get("assessment_source") != "synthetic"
                or report.get("preflight_id") != spec.get("preflight_id")
                or report.get("run_count") != len(expected_ids)
                or report.get("scored_run_count") != len(expected_ids)
                or report.get("exact_run_count") != len(expected_ids)
                or report.get("per_control") != expected_per_control
                or report.get("run_ids") != expected_ids
                or report.get("run_bindings") != expected_bindings):
            raise GateError("preflight aggregator output does not match the independently checked synthetic results")
        # Recheck every receipt and referenced stage artifact immediately before
        # appending the one-shot event; do not bless a stale earlier read.
        verify_program(directory, _already_locked=True)
        evidence_sha256 = sha256_bytes(canonical_json({
            "protocol_sha256": protocol_sha,
            "stage_receipt_sha256": {name: sha256_file(Path(completed[run_id]["receipt_path"]))
                                     for name, run_id in stage_run_ids.items()},
            "scores_sha256": scores_record["sha256"], "report_sha256": report_record["sha256"],
        }))
        if continuation is None:
            payload = {"event": "qualified", "protocol_sha256": protocol_sha,
                       "preflight_evidence_sha256": evidence_sha256, "qualified_at_unix_ns": time.time_ns()}
        else:
            active_phase = state.get("active_coordinator_phase")
            required_phase = "primary_preflight" if qualification_path == "primary" else "recovery_preflight"
            if not isinstance(active_phase, dict) or active_phase.get("phase_id") != required_phase:
                raise GateError("continuation preflight qualification requires its measured coordinator phase")
            payload = {"event": "qualification_prepared", "protocol_sha256": protocol_sha,
                       "amendment_id": continuation["amendment_id"],
                       "qualification_path": qualification_path,
                       "evidence_sha256": evidence_sha256,
                       "prepared_at_unix_ns": time.time_ns()}
        state["ledger_head"] = _process_ledger_event(ledger_dir / "process-events.jsonl", payload, state["ledger_head"])
        if continuation is None:
            state["qualification_status"] = "qualified"
        state["event_count"] += 1
        _replace_process_budget(ledger_dir, state)
        return {"status": "qualified", "protocol_sha256": protocol_sha,
                "preflight_evidence_sha256": evidence_sha256}


def validate_protocol(protocol: dict) -> None:
    if protocol.get("schema") != 1:
        raise GateError("unsupported protocol schema")
    source_commit = protocol.get("source_commit")
    if not isinstance(source_commit, str) or len(source_commit) != 40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise GateError("source_commit must be a full lowercase Git SHA1")
    protocol_id = protocol.get("protocol_id")
    if not isinstance(protocol_id, str) or not protocol_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in protocol_id):
        raise GateError("protocol_id must be a nonempty safe identifier")
    limits = protocol.get("limits")
    if not isinstance(limits, dict) or not REQUIRED_LIMITS.issubset(limits):
        raise GateError("protocol must declare all query and resource limits")
    for name in REQUIRED_LIMITS:
        value = limits[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise GateError(f"limit {name} must be a finite number")
    if limits["max_solver_invocations"] < 0:
        raise GateError("max_solver_invocations must be nonnegative")
    if int(limits["max_solver_invocations"]) != limits["max_solver_invocations"]:
        raise GateError("max_solver_invocations must be integral")
    for name in ("max_address_space_bytes", "max_query_bytes", "max_output_bytes"):
        if limits[name] < 1:
            raise GateError(f"limit {name} must be positive")
        if int(limits[name]) != limits[name]:
            raise GateError(f"limit {name} must be integral")
    for name in ("max_query_wall_seconds", "max_query_cpu_seconds"):
        if limits[name] <= 0:
            raise GateError(f"limit {name} must be positive")
    if limits["max_solver_invocations"] and (limits["max_total_wall_seconds"] <= 0 or limits["max_total_cpu_seconds"] <= 0):
        raise GateError("aggregate time budgets must be positive when calls are permitted")
    if limits["max_solver_invocations"] and (limits["max_query_wall_seconds"] > limits["max_total_wall_seconds"] or limits["max_query_cpu_seconds"] > limits["max_total_cpu_seconds"]):
        raise GateError("aggregate time budgets must admit at least one complete query")
    program_budget = _validate_program_budget(protocol.get("program_budget"))
    if limits["max_solver_invocations"] > program_budget["max_lifetime_invocations"] - program_budget["historical_invocations"]:
        raise GateError("protocol invocation allowance exceeds program-wide remaining lifetime budget")
    if limits["max_query_cpu_seconds"] > program_budget["max_query_cpu_seconds"] or limits["max_query_wall_seconds"] > program_budget["max_query_wall_seconds"]:
        raise GateError("protocol per-query time limit exceeds program-wide ceiling")
    for limit, cap in (("max_address_space_bytes", "max_address_space_bytes"), ("max_query_bytes", "max_query_bytes"), ("max_output_bytes", "max_output_bytes")):
        if limits[limit] > program_budget[cap]:
            raise GateError(f"protocol {limit} exceeds program-wide ceiling")
    if limits["max_total_cpu_seconds"] > program_budget["max_new_cpu_seconds"] or limits["max_total_wall_seconds"] > program_budget["max_new_wall_seconds"]:
        raise GateError("protocol aggregate time budget exceeds program-wide prospective ceiling")
    if "execution_group" in protocol:
        execution_group = _validate_execution_group(protocol["execution_group"], program_budget)
    else:
        execution_group = None
    solver = protocol.get("solver")
    if not isinstance(solver, dict):
        raise GateError("solver identity is required")
    binary = Path(solver.get("executable", "")).resolve()
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise GateError("solver executable must exist and be executable")
    if solver.get("sha256") != sha256_file(binary):
        raise GateError("solver executable hash does not match frozen identity")
    if not isinstance(solver.get("version"), str) or not solver["version"].strip():
        raise GateError("solver version must be recorded without invoking it")
    fixed_args = solver.get("fixed_args", [])
    if not isinstance(fixed_args, list) or not all(isinstance(arg, str) for arg in fixed_args):
        raise GateError("solver.fixed_args must be a string array")
    environment = solver.get("environment")
    if not isinstance(environment, dict) or not all(isinstance(key, str) and isinstance(value, str) for key, value in environment.items()):
        raise GateError("solver.environment must be a fully specified string mapping")
    if not {"PATH", "LANG", "LC_ALL"}.issubset(environment):
        raise GateError("solver environment must pin PATH, LANG and LC_ALL")
    if protocol.get("subprocess_policy") != "forbidden":
        raise GateError("solver subprocesses must be explicitly forbidden")
    runtime_files = solver.get("runtime_files", [])
    if not isinstance(runtime_files, list):
        raise GateError("solver.runtime_files must be an array")
    for runtime_file in runtime_files:
        if not isinstance(runtime_file, dict) or not isinstance(runtime_file.get("path"), str):
            raise GateError("each solver runtime file needs a path and SHA256")
        library = Path(runtime_file["path"]).resolve()
        if not library.is_file() or runtime_file.get("sha256") != sha256_file(library):
            raise GateError("solver runtime file identity does not match frozen hash")
    if not isinstance(protocol.get("scope"), str) or not protocol["scope"].strip():
        raise GateError("protocol scope must be explicit")
    if not isinstance(protocol.get("hypothesis"), str) or not protocol["hypothesis"].strip():
        raise GateError("frozen falsifiable hypothesis is required")
    if not isinstance(protocol.get("grammar"), str) or not protocol["grammar"].strip():
        raise GateError("frozen candidate grammar is required")
    if not isinstance(protocol.get("acceptance_criteria"), list) or not protocol["acceptance_criteria"]:
        raise GateError("frozen advancement criteria are required")
    controls = protocol.get("controls")
    if not isinstance(controls, list) or len(controls) < 2:
        raise GateError("at least two independent controls are required for admission preflight")
    ids = set()
    for control in controls:
        if not isinstance(control, dict):
            raise GateError("each control must be an object")
        control_id = control.get("id")
        if not isinstance(control_id, str) or not control_id or control_id in ids:
            raise GateError("control IDs must be unique nonempty strings")
        ids.add(control_id)
        for key in ("training_sha256", "assessment_sha256"):
            checksum = control.get(key)
            if not isinstance(checksum, str) or len(checksum) != 64 or any(c not in "0123456789abcdef" for c in checksum):
                raise GateError(f"control {control_id} requires a SHA256 for {key}")
        if control["training_sha256"] == control["assessment_sha256"]:
            raise GateError(f"control {control_id} must separate training and assessment data")
    artifacts = protocol.get("frozen_artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise GateError("protocol and dataset evidence artifacts must be hash-pinned")
    artifact_ids = set()
    for artifact in artifacts:
        if not isinstance(artifact, dict) or not {"id", "path", "sha256", "role"}.issubset(artifact) or not isinstance(artifact.get("path"), str):
            raise GateError("each frozen artifact needs unique id, path, SHA256 and role")
        if not isinstance(artifact["id"], str) or not artifact["id"] or artifact["id"] in artifact_ids:
            raise GateError("frozen artifact IDs must be unique nonempty strings")
        artifact_ids.add(artifact["id"])
        artifact_path = Path(artifact["path"]).resolve()
        if not artifact_path.is_file() or artifact.get("sha256") != sha256_file(artifact_path):
            raise GateError("frozen artifact identity does not match declared hash")
    artifact_hashes = {artifact["sha256"] for artifact in artifacts}
    artifacts_by_id = {artifact["id"]: artifact for artifact in artifacts}
    artifacts_by_path_sha = {
        (Path(artifact["path"]).resolve(), artifact["sha256"]): artifact
        for artifact in artifacts
    }
    required_gate_artifacts = (
        ("admission-tool", Path(__file__).resolve().with_name("scientific_pipeline_preflight.py"), "admission-tool"),
        ("execution-gate", Path(__file__).resolve(), "execution-gate"),
    )
    for artifact_id, path, role in required_gate_artifacts:
        entry = artifacts_by_id.get(artifact_id)
        resolved = path.resolve()
        if (
            entry is None
            or Path(entry["path"]).resolve() != resolved
            or entry.get("role") != role
            or entry.get("sha256") != sha256_file(resolved)
        ):
            raise GateError(f"frozen {role} tool identity is missing or stale")
    if execution_group and "stages" in execution_group:
        for stage in execution_group["stages"]:
            checker_sha256 = stage.get("checker_sha256")
            if checker_sha256 is not None and checker_sha256 not in artifact_hashes:
                raise GateError(f"checker for stage {stage['stage_id']} is not a pinned frozen artifact")
            if execution_group["attestation_required"] and checker_sha256 is not None:
                checker_path = next(Path(entry["path"]).resolve() for entry in artifacts if entry["sha256"] == checker_sha256)
                if not os.access(checker_path, os.X_OK):
                    raise GateError(f"checker for stage {stage['stage_id']} must be executable")
    for control in controls:
        for role in ("training", "assessment"):
            artifact_id = control.get(f"{role}_artifact")
            artifact = artifacts_by_id.get(artifact_id)
            if not isinstance(artifact_id, str) or artifact is None:
                raise GateError(f"control {control['id']} must name a frozen {role} artifact ID")
            if artifact.get("sha256") != control[f"{role}_sha256"] or artifact.get("role") != role or artifact.get("control_id") != control["id"]:
                raise GateError(f"control {control['id']} {role} artifact ID/hash/role mapping is inconsistent")
        if control["training_artifact"] == control["assessment_artifact"]:
            raise GateError(f"control {control['id']} must separate training and assessment artifacts")
    run_matrix = protocol.get("run_matrix")
    if not isinstance(run_matrix, list) or not run_matrix:
        raise GateError("explicit run_matrix with control/method/seed/artifact identities is required")
    run_ids = set()
    run_tuples = set()
    controls_by_id = {control["id"]: control for control in controls}
    for run_spec in run_matrix:
        required_run = {"run_id", "control_id", "method", "seed", "training_artifact", "assessment_artifact"}
        if not isinstance(run_spec, dict) or not required_run.issubset(run_spec):
            raise GateError("run_matrix rows require run/control/method/seed/training/assessment identity")
        control = controls_by_id.get(run_spec["control_id"])
        if (not isinstance(run_spec["run_id"], str) or not run_spec["run_id"] or run_spec["run_id"] in run_ids
                or not isinstance(run_spec["method"], str) or not run_spec["method"] or type(run_spec["seed"]) is not int
                or control is None or run_spec["training_artifact"] != control["training_artifact"]
                or run_spec["assessment_artifact"] != control["assessment_artifact"]):
            raise GateError("run_matrix contains duplicate, missing, or misassociated run/artifact identity")
        run_ids.add(run_spec["run_id"])
        run_key = (run_spec["control_id"], run_spec["method"], run_spec["seed"])
        if run_key in run_tuples:
            raise GateError("run_matrix repeats a control/method/seed tuple")
        run_tuples.add(run_key)
    if {run["control_id"] for run in run_matrix} != set(controls_by_id):
        raise GateError("run_matrix must exercise every declared control")
    pipeline_identity = protocol.get("pipeline_identity")
    if not isinstance(pipeline_identity, dict) or set(pipeline_identity) != {"runner", "verifier", "scorer", "aggregator"}:
        raise GateError("pipeline_identity must pin runner, verifier, scorer and aggregator")
    for stage, identity in pipeline_identity.items():
        if not isinstance(identity, dict) or not {"version", "executable", "sha256", "identity_files", "runtime_identity"}.issubset(identity):
            raise GateError(f"pipeline_identity.{stage} is incomplete")
        if not isinstance(identity["version"], str) or not identity["version"].strip():
            raise GateError(f"pipeline_identity.{stage}.version must be explicit")
        _require_sha256(identity["sha256"], f"pipeline_identity.{stage}.sha256")
        executable = Path(identity["executable"]).resolve()
        if not executable.is_file() or not os.access(executable, os.X_OK) or sha256_file(executable) != identity["sha256"]:
            raise GateError(f"pipeline_identity.{stage} executable identity is missing or mismatched")
        executable_artifact = artifacts_by_path_sha.get((executable, identity["sha256"]))
        if executable_artifact is None or executable_artifact.get("role") != "pipeline-executable":
            raise GateError(f"pipeline_identity.{stage} executable must be an exact frozen pipeline-executable artifact")
        if not isinstance(identity["runtime_identity"], str) or not identity["runtime_identity"].strip() or not isinstance(identity["identity_files"], list) or not identity["identity_files"]:
            raise GateError(f"pipeline_identity.{stage} must pin runtime and dependency files")
        for dependency in identity["identity_files"]:
            if not isinstance(dependency, dict) or not isinstance(dependency.get("path"), str):
                raise GateError(f"pipeline_identity.{stage} dependency needs a path and SHA256")
            dependency_path = Path(dependency["path"]).resolve()
            frozen_dependency = artifacts_by_path_sha.get((dependency_path, dependency.get("sha256")))
            if frozen_dependency is None or frozen_dependency.get("role") != "pipeline-dependency":
                raise GateError(f"pipeline_identity.{stage} dependency must exactly match a frozen pipeline-dependency artifact")
        if not identity["identity_files"]:
            raise GateError(f"pipeline_identity.{stage} must pin at least one adapter/dependency file")
    try:
        admission = verify_admission(protocol)
    except (PreflightError, OSError, ValueError, json.JSONDecodeError) as error:
        raise GateError(f"end-to-end synthetic admission preflight failed: {error}") from error
    admission_artifacts = {
        (entry.get("role"), Path(entry["path"]).resolve(), entry["sha256"])
        for entry in artifacts
    }
    for role, path, checksum in (
        ("admission_preflight_spec", admission["spec_path"], admission["spec_sha256"]),
        ("admission_preflight_receipt", admission["receipt_path"], admission["receipt_sha256"]),
    ):
        if (role, path, checksum) not in admission_artifacts:
            raise GateError(f"{role} must be included in frozen_artifacts with its exact path and SHA256")
    queries = protocol.get("queries")
    if not isinstance(queries, list) or (not queries and limits["max_solver_invocations"] != 0):
        raise GateError("a runnable protocol must freeze an allowlist of exact solver queries")
    query_ids = set()
    allowed_uses = 0
    for query in queries:
        if not isinstance(query, dict) or not isinstance(query.get("id"), str) or not query["id"] or query["id"] in query_ids:
            raise GateError("solver query IDs must be unique nonempty strings")
        query_ids.add(query["id"])
        query_path = Path(query.get("path", "")).resolve()
        if not query_path.is_file() or query.get("sha256") != sha256_file(query_path):
            raise GateError(f"frozen solver query {query['id']} is missing or has a hash mismatch")
        max_uses = query.get("max_uses")
        if isinstance(max_uses, bool) or not isinstance(max_uses, int) or max_uses < 1:
            raise GateError(f"frozen solver query {query['id']} requires a positive max_uses")
        if query["sha256"] not in artifact_hashes:
            raise GateError(f"frozen solver query {query['id']} is not a pinned artifact")
        query_args = query.get("args", [])
        if not isinstance(query_args, list) or not all(isinstance(arg, str) for arg in query_args):
            raise GateError(f"frozen solver query {query['id']} args must be a string array")
        if execution_group and "stages" in execution_group:
            stage_id = query.get("stage_id")
            retry_attempt = query.get("retry_attempt")
            stages_by_id = {stage["stage_id"]: stage for stage in execution_group["stages"]}
            if not isinstance(stage_id, str) or stage_id not in stages_by_id:
                raise GateError(f"frozen solver query {query['id']} needs a declared execution stage")
            if isinstance(retry_attempt, bool) or not isinstance(retry_attempt, int) or retry_attempt not in (0, 1):
                raise GateError(f"frozen solver query {query['id']} retry_attempt must be 0 or 1")
            if retry_attempt == 1 and not stages_by_id[stage_id]["retryable"]:
                raise GateError(f"frozen solver query {query['id']} cannot retry a nonretryable stage")
            retry_of = query.get("retry_of_run_id")
            if retry_attempt == 1:
                if not isinstance(retry_of, str) or re.fullmatch(r"call-[0-9]+-[0-9a-f]{32}", retry_of) is None:
                    raise GateError(f"frozen solver query {query['id']} retry requires a valid retry_of_run_id")
            elif retry_of is not None:
                raise GateError(f"frozen solver query {query['id']} initial attempt cannot declare retry_of_run_id")
        elif "stage_id" in query or "retry_attempt" in query:
            raise GateError("stage metadata is only valid with a staged execution_group")
        allowed_uses += max_uses
    if allowed_uses > limits["max_solver_invocations"]:
        raise GateError("frozen query uses exceed protocol invocation budget")


def freeze_protocol(source: Path, destination: Path) -> str:
    raw = source.read_bytes()
    protocol = json.loads(raw)
    validate_protocol(protocol)
    # Keep the frozen JSON byte-for-byte equivalent to the validated source
    # model (apart from canonical key ordering). The validators return derived
    # runtime fields such as resolved paths and historical partial charges;
    # inserting those fields here would change the protocol binding after its
    # end-to-end preflight had already attested it.
    program_budget = _validate_program_budget(protocol["program_budget"])
    if "execution_group" in protocol:
        execution_group = _validate_execution_group(
            protocol["execution_group"], program_budget
        )
    else:
        execution_group = None
    _initialize_program_ledger(program_budget)
    if "execution_group" in protocol:
        _initialize_execution_group(
            execution_group, program_budget["program_id"]
        )
    destination.mkdir(parents=True, exist_ok=False)
    _fsync_directory(destination.parent)
    encoded = canonical_json(protocol)
    digest = sha256_bytes(encoded)
    write_exclusive(destination / "protocol.json", encoded)
    write_exclusive(destination / "PROTOCOL.sha256", f"{digest}  protocol.json\n".encode())
    write_exclusive(destination / "budget.json", canonical_json({
        "schema": 1,
        "protocol_sha256": digest,
        "invocations_reserved": 0,
        "cpu_seconds_charged": 0.0,
        "wall_seconds_charged": 0.0,
        "pending": None,
        "event_count": 0,
        "ledger_head": "0" * 64,
        "terminal_status": None,
    }), 0o600)
    write_exclusive(destination / "events.jsonl", b"", 0o600)
    return digest


def _initialize_program_ledger(config: dict) -> None:
    """Create the one lifetime ledger, importing history exactly once."""
    directory = Path(config["ledger_dir"])
    directory.mkdir(parents=True, exist_ok=True)
    lock_fd = os.open(directory / "program-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    lock = os.fdopen(lock_fd, "r+b")
    fcntl.flock(lock, fcntl.LOCK_EX)
    identity = {
        "schema": 1,
        "program_id": config["program_id"],
        "historical_invocations": config["historical_invocations"],
        "historical_limit": config["historical_limit"],
        "historical_overrun": config["historical_overrun"],
        "historical_partial_wall_seconds": config["historical_partial_wall_seconds"],
        "max_lifetime_invocations": config["max_lifetime_invocations"],
        "max_new_cpu_seconds": config["max_new_cpu_seconds"],
        "max_new_wall_seconds": config["max_new_wall_seconds"],
        "max_query_cpu_seconds": config["max_query_cpu_seconds"],
        "max_query_wall_seconds": config["max_query_wall_seconds"],
        "max_address_space_bytes": config["max_address_space_bytes"],
        "max_query_bytes": config["max_query_bytes"],
        "max_output_bytes": config["max_output_bytes"],
        "historical_evidence": config["historical_evidence"],
    }
    state_path = directory / "program-budget.json"
    events_path = directory / "program-events.jsonl"
    if state_path.exists() or events_path.exists():
        state = json.loads(state_path.read_text())
        if any(state.get(key) != value for key, value in identity.items()):
            raise GateError("existing program ledger identity/ceiling differs; cannot reset or amend")
        _verify_program_ledger(directory, state)
        return
    event = {"event": "historical_import", **identity, "previous_hash": "0" * 64}
    event_hash = sha256_bytes(compact_json(event))
    event["event_sha256"] = event_hash
    write_exclusive(events_path, compact_json(event) + b"\n", 0o600)
    state = {
        **identity,
        "invocations_reserved": config["historical_invocations"],
        "new_cpu_seconds_charged": 0.0,
        "new_wall_seconds_charged": 0.0,
        "historical_cpu_seconds": None,
        "historical_total_wall_seconds": None,
        "historical_partial_wall_seconds": config["historical_partial_wall_seconds"],
        "pending": None,
        "event_count": 1,
        "ledger_head": event_hash,
    }
    write_exclusive(state_path, canonical_json(state), 0o600)


def _initialize_execution_group(config: dict, program_id: str) -> None:
    """Create or verify an immutable group ledger shared by protocol versions."""
    directory = Path(config["ledger_dir"])
    directory.mkdir(parents=True, exist_ok=True)
    lock_fd = os.open(directory / "group-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        identity = {
            "schema": 1,
            "program_id": program_id,
            "group_id": config["group_id"],
            "ledger_dir": str(directory.resolve()),
            "max_invocations": config["max_invocations"],
        }
        if "stages" in config:
            identity["stages"] = config["stages"]
            identity["max_syntax_retries"] = config["max_syntax_retries"]
            identity["attestation_required"] = config["attestation_required"]
            if config["attestation_required"]:
                identity["checker_limits"] = config["checker_limits"]
        state_path = directory / "group-budget.json"
        events_path = directory / "group-events.jsonl"
        if state_path.exists() or events_path.exists():
            if not state_path.is_file() or not events_path.is_file():
                raise GateError("execution-group ledger is incomplete; fail closed")
            state = json.loads(state_path.read_text())
            if any(state.get(key) != value for key, value in identity.items()):
                raise GateError("execution-group identity/ceiling differs; cannot reset or amend")
            _verify_execution_group(directory, state)
            return
        event = {"event": "created", **identity, "previous_hash": "0" * 64}
        event_hash = sha256_bytes(compact_json(event))
        event["event_sha256"] = event_hash
        write_exclusive(events_path, compact_json(event) + b"\n", 0o600)
        state = {
            **identity,
            "invocations_reserved": 0,
            "pending": None,
            "event_count": 1,
            "ledger_head": event_hash,
        }
        if "stages" in config:
            state.update({
                "stage_index": 0,
                "syntax_retries_used": 0,
                "retry_pending": None,
                "terminal_status": None,
                "attestation_pending": None,
                "attestation_attempt": None,
                "checker_attempts": 0,
                "checker_wall_seconds_charged": 0.0,
                "checker_cpu_seconds_charged": 0.0,
                "checker_peak_rss_bytes": 0,
            })
        write_exclusive(state_path, canonical_json(state), 0o600)


def _admit_group_stage(
    state: dict,
    group_config: dict,
    stage_id: str,
    retry_attempt: int,
    retry_of_run_id: str | None,
    query_sha256: str,
) -> dict:
    stages = group_config["stages"]
    if not isinstance(stage_id, str):
        raise GateError("execution stage ID must be a string")
    if isinstance(retry_attempt, bool) or not isinstance(retry_attempt, int) or retry_attempt not in (0, 1):
        raise GateError("execution stage retry attempt must be 0 or 1")
    if state.get("terminal_status") is not None:
        raise GateError(f"execution group halted after {state['terminal_status']}")
    if state.get("attestation_pending") is not None:
        raise GateError("checker attestation is required before stage advancement")
    stage_index = state["stage_index"]
    if stage_index >= len(stages):
        raise GateError("execution group has no remaining stages")
    stage = stages[stage_index]
    if stage_id != stage["stage_id"]:
        raise GateError(f"execution stage out of order; next stage is {stage['stage_id']}")
    pending_retry = state.get("retry_pending")
    if pending_retry is not None:
        if pending_retry["stage_id"] != stage_id or retry_attempt != 1:
            raise GateError("execution group admits only the pending syntax retry")
    elif retry_attempt != 0:
        raise GateError("execution group has no pending syntax retry")
    if retry_attempt == 1:
        if not stage["retryable"] or state["syntax_retries_used"] >= group_config["max_syntax_retries"]:
            raise GateError("execution-group syntax retry allowance exhausted")
        if retry_of_run_id != pending_retry["run_id"]:
            raise GateError("syntax retry must identify the failed invocation it replaces")
        if query_sha256 == pending_retry["query_sha256"]:
            raise GateError("syntax retry query must differ from the failed query bytes")
        state["syntax_retries_used"] += 1
        state["retry_pending"] = None
    elif retry_of_run_id is not None:
        raise GateError("initial stage attempt cannot declare retry_of_run_id")
    return stage


def _complete_group_stage(
    state: dict,
    group_config: dict,
    stage: dict,
    retry_attempt: int,
    run_id: str,
    protocol_sha256: str,
    query_sha256: str,
    stdout_sha256: str,
    stderr_sha256: str,
    status: str,
    parser_diagnostic: bool,
    protocol_dir: str,
    call_dir: str,
) -> None:
    if status == stage["expected_status"]:
        state["retry_pending"] = None
        if group_config.get("attestation_required") and stage.get("checker_sha256") is not None:
            state["attestation_pending"] = {
                "stage_id": stage["stage_id"],
                "run_id": run_id,
                "protocol_sha256": protocol_sha256,
                "query_sha256": query_sha256,
                "stdout_sha256": stdout_sha256,
                "stderr_sha256": stderr_sha256,
                "checker_sha256": stage["checker_sha256"],
                "protocol_dir": protocol_dir,
                "call_dir": call_dir,
            }
        else:
            _advance_group_stage(state, group_config)
        return
    if (
        status == "malformed_input"
        and parser_diagnostic
        and stage["retryable"]
        and retry_attempt == 0
        and state["syntax_retries_used"] < group_config["max_syntax_retries"]
    ):
        state["retry_pending"] = {
            "stage_id": stage["stage_id"],
            "run_id": run_id,
            "query_sha256": query_sha256,
        }
        return
    state["terminal_status"] = f"unexpected_{status}"


def _advance_group_stage(state: dict, group_config: dict) -> None:
    state["stage_index"] += 1
    state["retry_pending"] = None
    if state["stage_index"] == len(group_config["stages"]):
        state["terminal_status"] = "all_stages_completed"


def _verify_attestation_event(directory: Path, state: dict, group_config: dict, event: dict) -> None:
    pending = state.get("attestation_pending")
    attempt = state.get("attestation_attempt")
    if pending is None or attempt is None:
        raise GateError("execution-group attestation event has no pending checker result")
    stage = group_config["stages"][state["stage_index"]]
    receipt_path = Path(event.get("receipt_path", ""))
    result_path = Path(event.get("result_artifact_path", ""))
    if receipt_path.is_absolute() or result_path.is_absolute():
        raise GateError("attestation artifacts must use group-relative paths")
    receipt_path = (directory / receipt_path).resolve()
    result_path = (directory / result_path).resolve()
    if directory.resolve() not in receipt_path.parents or directory.resolve() not in result_path.parents:
        raise GateError("attestation artifact escapes its execution-group ledger")
    if not receipt_path.is_file() or not result_path.is_file():
        raise GateError("attestation receipt or result artifact is missing")
    if receipt_path.stat().st_size > MAX_ATTESTATION_RECEIPT_BYTES or result_path.stat().st_size > MAX_ATTESTATION_RESULT_BYTES:
        raise GateError("attestation artifacts exceed their fixed size limits")
    receipt_bytes = receipt_path.read_bytes()
    result_bytes = result_path.read_bytes()
    if sha256_bytes(receipt_bytes) != event.get("receipt_sha256"):
        raise GateError("attestation receipt hash mismatch")
    receipt = json.loads(receipt_bytes)
    required = {
        "stage_id", "run_id", "protocol_sha256", "query_sha256", "stdout_sha256",
        "stderr_sha256", "checker_sha256", "attempt_id", "passed", "result_artifact_sha256", "checker_stderr_sha256",
    }
    if not isinstance(receipt, dict) or set(receipt) != required or not isinstance(receipt.get("passed"), bool):
        raise GateError("attestation receipt has an invalid schema")
    if sha256_bytes(result_bytes) != receipt.get("result_artifact_sha256"):
        raise GateError("attestation result artifact hash mismatch")
    if receipt.get("checker_stderr_sha256") != event.get("checker_stderr_sha256"):
        raise GateError("receipt checker-stderr hash mismatch")
    if event.get("checker_stdout_path") != event.get("result_artifact_path"):
        raise GateError("checker stdout must be the immutable result artifact")
    if sha256_bytes(result_bytes) != event.get("checker_stdout_sha256"):
        raise GateError("checker stdout hash differs from result artifact")
    _verify_checker_output_artifact(directory, event, "checker_stderr_path", "checker_stderr_sha256")
    expected = {
        "stage_id": pending["stage_id"],
        "run_id": pending["run_id"],
        "protocol_sha256": pending["protocol_sha256"],
        "query_sha256": pending["query_sha256"],
        "stdout_sha256": pending["stdout_sha256"],
        "stderr_sha256": pending["stderr_sha256"],
        "checker_sha256": pending["checker_sha256"],
    }
    if any(receipt.get(key) != value for key, value in expected.items()):
        raise GateError("attestation receipt does not match the pending run or pinned checker")
    if any(event.get(key) != value for key, value in expected.items()):
        raise GateError("attestation event does not match pending run metadata")
    if event.get("result_artifact_sha256") != receipt["result_artifact_sha256"] or event.get("passed") is not receipt["passed"]:
        raise GateError("attestation event does not match its receipt")
    if event.get("status") != ("successful" if receipt["passed"] else "failed"):
        raise GateError("attestation pass/fail classification disagrees with checker exit status")
    limits = group_config["checker_limits"]
    if (
        event["wall_seconds"] > limits["max_checker_wall_seconds"]
        or event["cpu_seconds"] > limits["max_checker_cpu_seconds"]
        or event["peak_rss_bytes"] > limits["max_process_group_rss_bytes"]
    ):
        raise GateError("successful checker exceeded an individual resource limit")
    if stage["stage_id"] != pending["stage_id"]:
        raise GateError("attestation stage differs from current group stage")
    if event.get("checker_stdout_sha256") != receipt["result_artifact_sha256"]:
        raise GateError("attestation result was not produced by the pinned checker")
    if event.get("attempt_id") != attempt["attempt_id"] or receipt.get("attempt_id") != attempt["attempt_id"]:
        raise GateError("attestation does not match its one-shot checker reservation")
    _charge_checker_result(state, event)
    state["attestation_pending"] = None
    state["attestation_attempt"] = None
    if receipt["passed"]:
        _advance_group_stage(state, group_config)
    else:
        state["terminal_status"] = "attestation_failed"


def _verify_checker_output_artifact(directory: Path, event: dict, path_key: str, hash_key: str) -> bytes:
    relative = Path(event.get(path_key, ""))
    if relative.is_absolute():
        raise GateError("checker output artifacts must use group-relative paths")
    path = (directory / relative).resolve()
    if directory.resolve() not in path.parents or not path.is_file():
        raise GateError("checker output artifact is missing or escapes the execution-group ledger")
    if path.stat().st_size > MAX_ATTESTATION_RESULT_BYTES:
        raise GateError("checker output artifact exceeds its fixed size limit")
    data = path.read_bytes()
    if sha256_bytes(data) != event.get(hash_key):
        raise GateError("checker output artifact hash mismatch")
    return data


def _charge_checker_result(state: dict, event: dict) -> None:
    for name in ("wall_seconds", "cpu_seconds", "charged_wall_seconds", "charged_cpu_seconds"):
        value = event.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0 or not math.isfinite(value):
            raise GateError("checker work event has invalid time accounting")
    rss = event.get("peak_rss_bytes")
    if isinstance(rss, bool) or not isinstance(rss, int) or rss < 0:
        raise GateError("checker work event has invalid RSS accounting")
    state["checker_wall_seconds_charged"] += float(event["charged_wall_seconds"])
    state["checker_cpu_seconds_charged"] += float(event["charged_cpu_seconds"])
    state["checker_peak_rss_bytes"] = max(state["checker_peak_rss_bytes"], rss)


def _reserve_checker_attempt(state: dict, event: dict, group_config: dict) -> None:
    pending = state.get("attestation_pending")
    if pending is None or state.get("attestation_attempt") is not None:
        raise GateError("checker reservation has no unique pending attestation")
    if state.get("terminal_status") is not None:
        raise GateError("checker reservation follows a terminal group result")
    expected = {
        "stage_id": pending["stage_id"], "run_id": pending["run_id"],
        "protocol_sha256": pending["protocol_sha256"], "query_sha256": pending["query_sha256"],
        "stdout_sha256": pending["stdout_sha256"], "stderr_sha256": pending["stderr_sha256"],
        "checker_sha256": pending["checker_sha256"],
    }
    if any(event.get(key) != value for key, value in expected.items()):
        raise GateError("checker reservation does not match its pending run")
    if state["checker_attempts"] >= group_config["checker_limits"]["max_attempts"]:
        raise GateError("checker attempt budget exhausted")
    state["checker_attempts"] += 1
    state["attestation_attempt"] = {"attempt_id": event["attempt_id"], **expected}


def _set_checker_limits(limits: dict) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (int(limits["max_address_space_bytes"]),) * 2)
    cpu = max(1, math.ceil(float(limits["max_checker_cpu_seconds"])))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    # stdout and stderr are drained through pipes; this also caps files a
    # checker might create in its private working directory.
    resource.setrlimit(resource.RLIMIT_FSIZE, (int(limits["max_output_bytes"]),) * 2)


def _sample_checker_group(pid: int, stop: threading.Event, result: dict, limits: dict) -> None:
    """Sample summed RSS/CPU for the checker process group, including bridge children."""
    ticks = os.sysconf("SC_CLK_TCK")
    rss_limit = int(limits["max_process_group_rss_bytes"])
    cpu_limit = float(limits["max_checker_cpu_seconds"])
    while not stop.is_set():
        total_rss = 0
        total_cpu = 0.0
        for stat_path in Path("/proc").glob("[0-9]*/stat"):
            try:
                stat_text = stat_path.read_text()
                tail = stat_text[stat_text.rfind(")") + 2 :].split()
                if int(tail[2]) != pid:
                    continue
                # utime/stime plus cutime/cstime account for descendants that
                # the parent has already reaped and which no longer appear in
                # /proc as members of this process group.
                total_cpu += sum(int(tail[index]) for index in (11, 12, 13, 14)) / ticks
                status = stat_path.parent.joinpath("status").read_text()
                for line in status.splitlines():
                    if line.startswith("VmRSS:"):
                        total_rss += int(line.split()[1]) * 1024
                        break
            except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError, IndexError):
                continue
        result["peak_process_group_rss_bytes"] = max(result.get("peak_process_group_rss_bytes", 0), total_rss)
        result["peak_process_group_cpu_seconds"] = max(result.get("peak_process_group_cpu_seconds", 0.0), total_cpu)
        if total_rss > rss_limit:
            result["memory_limit_reached"] = True
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            break
        if total_cpu >= cpu_limit:
            result["cpu_limit_reached"] = True
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            break
        stop.wait(0.01)


def _run_checker(command: list[str], context: bytes, env: dict, limits: dict) -> dict:
    started = time.monotonic()
    before_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    cap = int(limits["max_output_bytes"])
    output_total = [0]
    output_lock = threading.Lock()
    exceeded = threading.Event()
    captured: dict[str, bytes] = {}
    sampled: dict = {}
    proc = subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=env, cwd=Path(command[0]).resolve().parent,
        preexec_fn=lambda: _set_checker_limits(limits), start_new_session=True,
    )
    process_group = proc.pid
    stop = threading.Event()
    sampler = None
    readers = []
    writer = None
    started_threads = []
    completed = False
    failure = None
    timed_out = False
    orphaned = False
    try:
        stop = threading.Event()
        sampler = threading.Thread(
            target=_sample_checker_group,
            args=(proc.pid, stop, sampled, limits),
            daemon=True,
        )
        sampler.start()
        started_threads.append(sampler)

        def drain(name: str, pipe) -> None:
            data = bytearray()
            while True:
                chunk = pipe.read(65536)
                if not chunk:
                    break
                with output_lock:
                    accepted = min(len(chunk), max(0, cap - output_total[0]))
                    data.extend(chunk[:accepted])
                    output_total[0] += accepted
                    if accepted != len(chunk):
                        exceeded.set()
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                if exceeded.is_set():
                    break
            captured[name] = bytes(data)

        readers = [
            threading.Thread(target=drain, args=("stdout", proc.stdout), daemon=True),
            threading.Thread(target=drain, args=("stderr", proc.stderr), daemon=True),
        ]
        for reader in readers:
            reader.start()
            started_threads.append(reader)
        writer = threading.Thread(target=lambda: _write_pipe(proc.stdin, context), daemon=True)
        writer.start()
        started_threads.append(writer)
        try:
            proc.wait(timeout=float(limits["max_checker_wall_seconds"]))
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        deadline = started + float(limits["max_checker_wall_seconds"])
        for thread in [*readers, writer]:
            thread.join(timeout=max(0.0, deadline - time.monotonic()))
        if any(thread.is_alive() for thread in [*readers, writer]):
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            for thread in [*readers, writer]:
                thread.join()
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            if pipe is not None and not pipe.closed:
                pipe.close()
        if not timed_out:
            try:
                os.killpg(proc.pid, 0)
            except ProcessLookupError:
                pass
            else:
                orphaned = True
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        stop.set()
        sampler.join()
        after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
        wall = time.monotonic() - started
        cpu = max(
            0.0,
            (after_cpu.ru_utime + after_cpu.ru_stime) - (before_cpu.ru_utime + before_cpu.ru_stime),
            float(sampled.get("peak_process_group_cpu_seconds", 0.0)),
        )
        status = "successful" if proc.returncode == 0 else "failed" if proc.returncode == 1 else "resource_exhausted"
        if timed_out:
            status = "timed_out"
        elif exceeded.is_set() or sampled.get("cpu_limit_reached") or sampled.get("memory_limit_reached"):
            status = "resource_exhausted"
        elif orphaned:
            status = "invalid"
        cpu_limit = float(limits["max_checker_cpu_seconds"])
        wall_limit = float(limits["max_checker_wall_seconds"])
        if wall > wall_limit:
            status = "timed_out"
        elif cpu > cpu_limit:
            status = "resource_exhausted"
        charged_cpu = max(cpu, cpu_limit) if status in ("timed_out", "resource_exhausted") else cpu
        charged_wall = max(wall, wall_limit) if status in ("timed_out", "resource_exhausted") else wall
        result = {
            "status": status, "returncode": proc.returncode,
            "stdout": captured.get("stdout", b""), "stderr": captured.get("stderr", b""),
            "wall_seconds": wall, "cpu_seconds": cpu,
            "charged_wall_seconds": charged_wall, "charged_cpu_seconds": charged_cpu,
            "peak_rss_bytes": sampled.get("peak_process_group_rss_bytes") or 0,
            "orphaned_process_group": orphaned, "output_exceeded": exceeded.is_set(),
        }
        completed = True
        return result
    except Exception as error:
        failure = f"{type(error).__name__}: {error}"
    finally:
        if not completed:
            try:
                os.killpg(process_group, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                proc.wait()
            except Exception:
                pass
            stop.set()
            for thread in started_threads:
                thread.join(timeout=1)
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                if pipe is not None and not pipe.closed:
                    pipe.close()
    after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    wall = time.monotonic() - started
    cpu = max(
        0.0,
        (after_cpu.ru_utime + after_cpu.ru_stime) - (before_cpu.ru_utime + before_cpu.ru_stime),
        float(sampled.get("peak_process_group_cpu_seconds", 0.0)),
    )
    stderr = captured.get("stderr", b"")
    diagnostic = (failure or "post-launch checker harness failure").encode("utf-8", errors="replace")
    stderr = (stderr + b"\n" + diagnostic)[:cap]
    cpu_limit = float(limits["max_checker_cpu_seconds"])
    wall_limit = float(limits["max_checker_wall_seconds"])
    return {
        "status": "harness_error", "returncode": proc.returncode,
        "stdout": captured.get("stdout", b""), "stderr": stderr,
        "wall_seconds": wall, "cpu_seconds": cpu,
        "charged_wall_seconds": max(wall, wall_limit),
        "charged_cpu_seconds": max(cpu, cpu_limit),
        "peak_rss_bytes": sampled.get("peak_process_group_rss_bytes") or 0,
        "orphaned_process_group": True, "output_exceeded": exceeded.is_set(),
    }



def _write_pipe(pipe, data: bytes) -> None:
    try:
        pipe.write(data)
        pipe.close()
    except (BrokenPipeError, OSError):
        pass


def attest_group(protocol_dir: Path) -> dict:
    """Reserve and execute exactly one pinned checker for a pending stage."""
    protocol_dir = protocol_dir.resolve()
    protocol, digest = read_frozen_protocol(protocol_dir)
    group_config = protocol.get("execution_group")
    if not group_config or not group_config.get("attestation_required"):
        raise GateError("protocol has no checker-attested execution group")
    group_dir = Path(group_config["ledger_dir"]).resolve()
    lock_fd = os.open(group_dir / "group-budget.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = group_dir / "group-budget.json"
        state = json.loads(state_path.read_text())
        _verify_execution_group(group_dir, state)
        pending = state.get("attestation_pending")
        if pending is None:
            raise GateError("no checker result is pending attestation")
        if state.get("attestation_attempt") is not None:
            raise GateError("one-shot checker attempt is already reserved; refusing retry")
        if digest != pending["protocol_sha256"] or str(protocol_dir) != pending["protocol_dir"]:
            raise GateError("attestation must use the exact protocol version that produced the pending result")
        limits = group_config["checker_limits"]
        if state["checker_attempts"] >= limits["max_attempts"]:
            raise GateError("checker attempt budget exhausted")
        if state["checker_wall_seconds_charged"] + limits["max_checker_wall_seconds"] > limits["max_total_wall_seconds"]:
            raise GateError("checker aggregate wall budget exhausted")
        if state["checker_cpu_seconds_charged"] + limits["max_checker_cpu_seconds"] > limits["max_total_cpu_seconds"]:
            raise GateError("checker aggregate CPU budget exhausted")
        expected = {
            key: pending[key] for key in (
                "stage_id", "run_id", "protocol_sha256", "query_sha256", "stdout_sha256", "stderr_sha256", "checker_sha256",
            )
        }
        artifacts = {entry["sha256"]: Path(entry["path"]).resolve() for entry in protocol["frozen_artifacts"]}
        checker = artifacts.get(pending["checker_sha256"])
        if checker is None or not checker.is_file() or not os.access(checker, os.X_OK):
            raise GateError("pinned checker is missing or not executable")
        checker_bytes = checker.read_bytes()
        if sha256_bytes(checker_bytes) != pending["checker_sha256"]:
            raise GateError("pinned checker changed after protocol freeze")
        attempt_id = uuid.uuid4().hex
        reservation = {"event": "attestation_reserved", "attempt_id": attempt_id, **expected, "reserved_at_unix_ns": time.time_ns()}
        _reserve_checker_attempt(state, reservation, group_config)
        state["ledger_head"] = _append_event(group_dir / "group-events.jsonl", reservation, state["ledger_head"])
        state["event_count"] += 1
        _replace_execution_group(group_dir, state)

        checker_temp = tempfile.TemporaryDirectory(prefix="genetik-pinned-checker-")
        checker_copy = Path(checker_temp.name) / checker.name
        write_exclusive(checker_copy, checker_bytes, 0o500)
        call_dir = Path(pending["call_dir"]).resolve()
        context = {
            **expected,
            "stdout_path": str(call_dir / "stdout.bin"),
            "stderr_path": str(call_dir / "stderr.bin"),
            "query_path": str(call_dir / "query.bin"),
            "protocol_dir": str(protocol_dir),
            "group_dir": str(group_dir),
            "frozen_artifacts": protocol["frozen_artifacts"],
        }
        env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}
        try:
            checker_result = _run_checker([str(checker_copy)], canonical_json(context), env, limits)
        except OSError as error:
            checker_result = {
                "status": "launch_error", "returncode": None, "stdout": b"", "stderr": str(error).encode(),
                "wall_seconds": 0.0, "cpu_seconds": 0.0, "charged_wall_seconds": 0.0,
                "charged_cpu_seconds": 0.0, "peak_rss_bytes": 0,
            }
        except Exception as error:
            checker_result = {
                "status": "harness_error", "returncode": None, "stdout": b"", "stderr": str(error).encode(),
                "wall_seconds": 0.0, "cpu_seconds": 0.0, "charged_wall_seconds": 0.0,
                "charged_cpu_seconds": 0.0, "peak_rss_bytes": 0,
            }
        finally:
            checker_temp.cleanup()
        state = json.loads(state_path.read_text())
        _verify_execution_group(group_dir, state)
        if state.get("attestation_attempt", {}).get("attempt_id") != attempt_id:
            raise GateError("one-shot checker reservation changed during execution")
        if checker_result["status"] not in ("successful", "failed"):
            (group_dir / "attestations").mkdir(mode=0o700, exist_ok=True)
            stdout_rel = str(Path("attestations") / f"{pending['run_id']}.checker.stdout.bin")
            stderr_rel = str(Path("attestations") / f"{pending['run_id']}.checker.stderr.bin")
            write_exclusive(group_dir / stdout_rel, checker_result["stdout"], 0o444)
            write_exclusive(group_dir / stderr_rel, checker_result["stderr"], 0o444)
            failure = {
                "event": "attestation_failed", "attempt_id": attempt_id, **expected,
                "status": checker_result["status"], "wall_seconds": checker_result["wall_seconds"],
                "cpu_seconds": checker_result["cpu_seconds"],
                "charged_wall_seconds": checker_result["charged_wall_seconds"],
                "charged_cpu_seconds": checker_result["charged_cpu_seconds"],
                "peak_rss_bytes": checker_result["peak_rss_bytes"],
                "checker_stdout_path": stdout_rel,
                "checker_stdout_sha256": sha256_bytes(checker_result["stdout"]),
                "checker_stderr_path": stderr_rel,
                "checker_stderr_sha256": sha256_bytes(checker_result["stderr"]),
            }
            _charge_checker_result(state, failure)
            state["attestation_pending"] = None
            state["attestation_attempt"] = None
            state["terminal_status"] = "attestation_failed"
            state["ledger_head"] = _append_event(group_dir / "group-events.jsonl", failure, state["ledger_head"])
            state["event_count"] += 1
            _replace_execution_group(group_dir, state)
            return {"passed": False, "status": checker_result["status"], "attempt_id": attempt_id}

        if not checker_result["stdout"]:
            checker_result["status"] = "invalid"
            (group_dir / "attestations").mkdir(mode=0o700, exist_ok=True)
            stdout_rel = str(Path("attestations") / f"{pending['run_id']}.checker.stdout.bin")
            stderr_rel = str(Path("attestations") / f"{pending['run_id']}.checker.stderr.bin")
            write_exclusive(group_dir / stdout_rel, checker_result["stdout"], 0o444)
            write_exclusive(group_dir / stderr_rel, checker_result["stderr"], 0o444)
            failure = {
                "event": "attestation_failed", "attempt_id": attempt_id, **expected,
                "status": "invalid", "wall_seconds": checker_result["wall_seconds"],
                "cpu_seconds": checker_result["cpu_seconds"],
                "charged_wall_seconds": checker_result["charged_wall_seconds"],
                "charged_cpu_seconds": checker_result["charged_cpu_seconds"],
                "peak_rss_bytes": checker_result["peak_rss_bytes"],
                "checker_stdout_path": stdout_rel,
                "checker_stdout_sha256": sha256_bytes(checker_result["stdout"]),
                "checker_stderr_path": stderr_rel,
                "checker_stderr_sha256": sha256_bytes(checker_result["stderr"]),
            }
            _charge_checker_result(state, failure)
            state["attestation_pending"] = None
            state["attestation_attempt"] = None
            state["terminal_status"] = "attestation_failed"
            state["ledger_head"] = _append_event(group_dir / "group-events.jsonl", failure, state["ledger_head"])
            state["event_count"] += 1
            _replace_execution_group(group_dir, state)
            return {"passed": False, "status": "invalid", "attempt_id": attempt_id}

        passed = checker_result["status"] == "successful"
        result_bytes = checker_result["stdout"]
        result_hash = sha256_bytes(result_bytes)
        receipt = {
            **expected, "attempt_id": attempt_id, "passed": passed,
            "result_artifact_sha256": result_hash,
            "checker_stderr_sha256": sha256_bytes(checker_result["stderr"]),
        }
        receipt_bytes = canonical_json(receipt)
        relative_base = Path("attestations") / pending["run_id"]
        receipt_rel = str(relative_base.with_suffix(".receipt.json"))
        result_rel = str(relative_base.with_suffix(".result.bin"))
        (group_dir / "attestations").mkdir(mode=0o700, exist_ok=True)
        result_dest = group_dir / result_rel
        receipt_dest = group_dir / receipt_rel
        write_exclusive(result_dest, result_bytes, 0o444)
        checker_stderr_rel = str(Path("attestations") / f"{pending['run_id']}.checker.stderr.bin")
        write_exclusive(group_dir / checker_stderr_rel, checker_result["stderr"], 0o444)
        write_exclusive(receipt_dest, receipt_bytes, 0o444)
        event = {
            "event": "attested", **expected, "attempt_id": attempt_id, "passed": passed,
            "status": checker_result["status"],
            "result_artifact_sha256": result_hash, "checker_stdout_sha256": result_hash,
            "checker_stdout_path": result_rel,
            "checker_stderr_path": checker_stderr_rel,
            "checker_stderr_sha256": sha256_bytes(checker_result["stderr"]),
            "receipt_path": receipt_rel, "result_artifact_path": result_rel,
            "receipt_sha256": sha256_bytes(receipt_bytes),
            "wall_seconds": checker_result["wall_seconds"], "cpu_seconds": checker_result["cpu_seconds"],
            "charged_wall_seconds": checker_result["charged_wall_seconds"],
            "charged_cpu_seconds": checker_result["charged_cpu_seconds"],
            "peak_rss_bytes": checker_result["peak_rss_bytes"],
        }
        config_keys = ("stages", "max_syntax_retries", "attestation_required", "checker_limits")
        _verify_attestation_event(group_dir, state, {key: state[key] for key in config_keys}, event)
        state["ledger_head"] = _append_event(group_dir / "group-events.jsonl", event, state["ledger_head"])
        state["event_count"] += 1
        _replace_execution_group(group_dir, state)
        return {"passed": passed, "status": checker_result["status"], "attempt_id": attempt_id, "result_artifact_sha256": result_hash}


def _verify_execution_group(directory: Path, state: dict) -> None:
    events_path = directory / "group-events.jsonl"
    state_path = directory / "group-budget.json"
    if not events_path.is_file() or not state_path.is_file():
        raise GateError("execution-group ledger is incomplete; fail closed")
    previous = "0" * 64
    events = []
    for line in events_path.read_bytes().splitlines():
        event = json.loads(line)
        claimed = event.pop("event_sha256", None)
        if event.get("previous_hash") != previous or claimed != sha256_bytes(compact_json(event)):
            raise GateError("execution-group event hash-chain mismatch")
        previous = claimed
        event["event_sha256"] = claimed
        events.append(event)
    if len(events) != state.get("event_count") or previous != state.get("ledger_head"):
        raise GateError("execution-group state and events disagree")
    identity_fields = ["schema", "program_id", "group_id", "ledger_dir", "max_invocations"]
    if "stages" in state:
        identity_fields.extend(("stages", "max_syntax_retries", "attestation_required"))
        if state.get("attestation_required"):
            identity_fields.append("checker_limits")
    if (
        len(events) < 1
        or events[0].get("event") != "created"
        or any(state.get(key) != events[0].get(key) for key in identity_fields)
    ):
        raise GateError("execution-group identity is missing or inconsistent")
    reservations = [event for event in events if event.get("event") == "reserved"]
    completed = [event for event in events if event.get("event") == "completed"]
    reserved_ids = {event.get("run_id") for event in reservations}
    completed_ids = {event.get("run_id") for event in completed}
    if (
        len(reserved_ids) != len(reservations)
        or len(completed_ids) != len(completed)
        or not completed_ids.issubset(reserved_ids)
        or state.get("invocations_reserved") != len(reservations)
    ):
        raise GateError("execution-group invocation ledger is inconsistent")
    unresolved = reserved_ids - completed_ids
    expected_pending = next(iter(unresolved)) if len(unresolved) == 1 else None
    if len(unresolved) > 1 or state.get("pending") != expected_pending:
        raise GateError("execution-group invocation unresolved; fail closed")
    if state["invocations_reserved"] > state["max_invocations"]:
        raise GateError("execution-group invocation ceiling was exceeded")
    if "stages" in state:
        config_keys = ["stages", "max_syntax_retries", "attestation_required"]
        if state.get("attestation_required"):
            config_keys.append("checker_limits")
        group_config = {key: state[key] for key in config_keys}
        replay = {
            "stage_index": 0,
            "syntax_retries_used": 0,
            "retry_pending": None,
            "terminal_status": None,
            "attestation_pending": None,
            "attestation_attempt": None,
            "checker_attempts": 0,
            "checker_wall_seconds_charged": 0.0,
            "checker_cpu_seconds_charged": 0.0,
            "checker_peak_rss_bytes": 0,
        }
        pending_reservation = None
        for event in events[1:]:
            if event.get("event") == "reserved":
                if pending_reservation is not None:
                    raise GateError("execution-group contains overlapping staged reservations")
                _admit_group_stage(
                    replay,
                    group_config,
                    event.get("stage_id"),
                    event.get("retry_attempt"),
                    event.get("retry_of_run_id"),
                    event.get("query_sha256"),
                )
                pending_reservation = event
            elif event.get("event") == "completed":
                if pending_reservation is None or event.get("run_id") != pending_reservation.get("run_id"):
                    raise GateError("execution-group completion has no matching staged reservation")
                stage = group_config["stages"][replay["stage_index"]]
                if (
                    event.get("stage_id") != stage["stage_id"]
                    or event.get("retry_attempt") != pending_reservation.get("retry_attempt")
                    or event.get("retry_of_run_id") != pending_reservation.get("retry_of_run_id")
                    or event.get("query_sha256") != pending_reservation.get("query_sha256")
                    or event.get("protocol_sha256") != pending_reservation.get("protocol_sha256")
                    or not isinstance(event.get("stdout_sha256"), str)
                    or not isinstance(event.get("stderr_sha256"), str)
                    or event.get("checker_sha256") != stage.get("checker_sha256")
                    or not isinstance(event.get("protocol_dir"), str)
                    or not isinstance(event.get("call_dir"), str)
                ):
                    raise GateError("execution-group completion stage metadata is inconsistent")
                frozen_dir = Path(event["protocol_dir"]).resolve()
                call_dir = Path(event["call_dir"]).resolve()
                if frozen_dir.name != "" and frozen_dir not in call_dir.parents:
                    raise GateError("execution-group call output escapes its frozen protocol directory")
                if call_dir.name != pending_reservation["run_id"]:
                    raise GateError("execution-group call directory does not match its run ID")
                for output_name, expected_hash in (("stdout.bin", event["stdout_sha256"]), ("stderr.bin", event["stderr_sha256"])):
                    output_path = call_dir / output_name
                    if not output_path.is_file() or sha256_file(output_path) != expected_hash:
                        raise GateError("execution-group retained solver output hash mismatch")
                _complete_group_stage(
                    replay,
                    group_config,
                    stage,
                    pending_reservation["retry_attempt"],
                    pending_reservation["run_id"],
                    pending_reservation["protocol_sha256"],
                    pending_reservation["query_sha256"],
                    event.get("stdout_sha256"),
                    event.get("stderr_sha256"),
                    event.get("status"),
                    event.get("parser_diagnostic") is True,
                    event.get("protocol_dir"),
                    event.get("call_dir"),
                )
                pending_reservation = None
            elif event.get("event") == "attested":
                _verify_attestation_event(directory, replay, group_config, event)
            elif event.get("event") == "attestation_reserved":
                _reserve_checker_attempt(replay, event, group_config)
            elif event.get("event") == "attestation_failed":
                attempt = replay.get("attestation_attempt")
                if (
                    attempt is None
                    or event.get("attempt_id") != attempt["attempt_id"]
                    or event.get("status") not in {"timed_out", "resource_exhausted", "invalid", "launch_error", "harness_error"}
                    or any(event.get(key) != attempt.get(key) for key in (
                        "stage_id", "run_id", "protocol_sha256", "query_sha256", "stdout_sha256", "stderr_sha256", "checker_sha256",
                    ))
                ):
                    raise GateError("checker failure has no matching one-shot reservation")
                _verify_checker_output_artifact(directory, event, "checker_stdout_path", "checker_stdout_sha256")
                _verify_checker_output_artifact(directory, event, "checker_stderr_path", "checker_stderr_sha256")
                _charge_checker_result(replay, event)
                replay["attestation_pending"] = None
                replay["attestation_attempt"] = None
                replay["terminal_status"] = "attestation_failed"
            else:
                raise GateError("execution-group contains an unknown event")
        for key in ("stage_index", "syntax_retries_used", "retry_pending", "terminal_status", "attestation_pending", "attestation_attempt"):
            if state.get(key) != replay[key]:
                raise GateError("execution-group staged state disagrees with its event history")
        for key in ("checker_attempts", "checker_wall_seconds_charged", "checker_cpu_seconds_charged", "checker_peak_rss_bytes"):
            if state.get(key) != replay[key]:
                raise GateError("execution-group checker accounting disagrees with event history")
        attempt_events = [event for event in events if event.get("event") == "attestation_reserved"]
        if state.get("checker_attempts") != len(attempt_events):
            raise GateError("checker attempt count disagrees with event history")
        completed_checker_events = [event for event in events if event.get("event") in ("attested", "attestation_failed")]
        wall = sum(float(event.get("charged_wall_seconds", 0)) for event in completed_checker_events)
        cpu = sum(float(event.get("charged_cpu_seconds", 0)) for event in completed_checker_events)
        peak = max((int(event.get("peak_rss_bytes") or 0) for event in completed_checker_events), default=0)
        if not math.isclose(wall, float(state.get("checker_wall_seconds_charged", 0)), rel_tol=1e-12, abs_tol=1e-9):
            raise GateError("checker wall charges disagree with event history")
        if not math.isclose(cpu, float(state.get("checker_cpu_seconds_charged", 0)), rel_tol=1e-12, abs_tol=1e-9):
            raise GateError("checker CPU charges disagree with event history")
        if peak != state.get("checker_peak_rss_bytes"):
            raise GateError("checker RSS maximum disagrees with event history")
        checker_limits = group_config.get("checker_limits")
        if checker_limits and (
            state["checker_attempts"] > checker_limits["max_attempts"]
            or ((wall > checker_limits["max_total_wall_seconds"] or cpu > checker_limits["max_total_cpu_seconds"])
                and state.get("terminal_status") != "attestation_failed")
            or (peak > checker_limits["max_process_group_rss_bytes"] and state.get("terminal_status") != "attestation_failed")
        ):
            raise GateError("checker resource accounting exceeded its frozen aggregate limits")
        if (pending_reservation.get("run_id") if pending_reservation else None) != state.get("pending"):
            raise GateError("execution-group staged pending state disagrees with event history")


def _verify_program_ledger(directory: Path, state: dict) -> None:
    previous = "0" * 64
    events = []
    for line in (directory / "program-events.jsonl").read_bytes().splitlines():
        event = json.loads(line)
        claimed = event.pop("event_sha256", None)
        if event.get("previous_hash") != previous or claimed != sha256_bytes(compact_json(event)):
            raise GateError("program-wide event ledger hash-chain mismatch")
        previous = claimed
        event["event_sha256"] = claimed
        events.append(event)
    if len(events) != state.get("event_count") or previous != state.get("ledger_head"):
        raise GateError("program-wide ledger state and events disagree")
    imports = [event for event in events if event.get("event") == "historical_import"]
    identity_fields = (
        "schema", "program_id", "historical_invocations", "historical_limit", "historical_overrun", "max_lifetime_invocations",
        "historical_partial_wall_seconds",
        "max_new_cpu_seconds", "max_new_wall_seconds", "max_query_cpu_seconds",
        "max_query_wall_seconds", "max_address_space_bytes", "max_query_bytes",
        "max_output_bytes", "historical_evidence",
    )
    if len(imports) != 1 or any(state.get(key) != imports[0].get(key) for key in identity_fields):
        raise GateError("program-wide historical import is missing or inconsistent")
    reservations = sum(event.get("event") == "reserved" for event in events)
    completed_ids = {event.get("run_id") for event in events if event.get("event") == "completed"}
    reserved_ids = {event.get("run_id") for event in events if event.get("event") == "reserved"}
    if len(reserved_ids) != reservations or len(completed_ids) != sum(event.get("event") == "completed" for event in events) or not completed_ids.issubset(reserved_ids):
        raise GateError("program-wide invocation identity ledger is inconsistent")
    if state.get("invocations_reserved") != state.get("historical_invocations") + reservations:
        raise GateError("program-wide invocation count does not match history and reservations")
    unresolved = reserved_ids - completed_ids
    expected_pending = next(iter(unresolved)) if len(unresolved) == 1 else None
    if len(unresolved) > 1 or state.get("pending") != expected_pending:
        raise GateError("program-wide invocation is unresolved; fail closed")
    if state["invocations_reserved"] > state["max_lifetime_invocations"]:
        raise GateError("program-wide lifetime query ceiling was exceeded")
    cpu_charged = sum(float(event["charged_cpu_seconds"]) for event in events if event.get("event") == "completed")
    wall_charged = sum(float(event["charged_wall_seconds"]) for event in events if event.get("event") == "completed")
    if not math.isclose(cpu_charged, state["new_cpu_seconds_charged"], rel_tol=1e-12, abs_tol=1e-9):
        raise GateError("program-wide CPU charges do not match completion ledger")
    if not math.isclose(wall_charged, state["new_wall_seconds_charged"], rel_tol=1e-12, abs_tol=1e-9):
        raise GateError("program-wide wall charges do not match completion ledger")
    if cpu_charged > state["max_new_cpu_seconds"] or wall_charged > state["max_new_wall_seconds"]:
        raise GateError("program-wide prospective time budget was exceeded")


def read_frozen_protocol(directory: Path) -> tuple[dict, str]:
    data = (directory / "protocol.json").read_bytes()
    digest = sha256_bytes(data)
    marker = (directory / "PROTOCOL.sha256").read_text(encoding="ascii").split()
    if len(marker) != 2 or marker[0] != digest or marker[1] != "protocol.json":
        raise GateError("frozen protocol checksum mismatch")
    protocol = json.loads(data)
    validate_protocol(protocol)
    return protocol, digest


def _append_event(path: Path, event: dict, previous_hash: str) -> str:
    event = {**event, "previous_hash": previous_hash}
    event_hash = sha256_bytes(compact_json(event))
    event["event_sha256"] = event_hash
    fd = os.open(path, os.O_WRONLY | os.O_APPEND)
    with os.fdopen(fd, "ab") as stream:
        stream.write(compact_json(event) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    return event_hash


def _read_events(directory: Path) -> list[dict]:
    return [json.loads(line) for line in (directory / "events.jsonl").read_bytes().splitlines()]


def _verify_ledger(directory: Path, budget: dict) -> None:
    previous = "0" * 64
    events = []
    for line in (directory / "events.jsonl").read_bytes().splitlines():
        event = json.loads(line)
        claimed = event.pop("event_sha256", None)
        if event.get("previous_hash") != previous or claimed != sha256_bytes(compact_json(event)):
            raise GateError("event ledger hash-chain mismatch")
        previous = claimed
        event["event_sha256"] = claimed
        events.append(event)
    if len(events) != budget.get("event_count") or previous != budget.get("ledger_head"):
        raise GateError("budget state and append-only event ledger disagree")
    reservations = sum(event.get("event") == "reserved" for event in events)
    if reservations != budget.get("invocations_reserved"):
        raise GateError("solver invocation count does not match event ledger")
    completed = {event.get("run_id") for event in events if event.get("event") == "completed"}
    reserved = {event.get("run_id") for event in events if event.get("event") == "reserved"}
    if len(reserved) != reservations or len(completed) != sum(event.get("event") == "completed" for event in events):
        raise GateError("duplicate invocation identity in event ledger")
    if not completed.issubset(reserved):
        raise GateError("completion event has no matching reservation")
    charged_cpu = sum(float(event["charged_cpu_seconds"]) for event in events if event.get("event") == "completed")
    charged_wall = sum(float(event["charged_wall_seconds"]) for event in events if event.get("event") == "completed")
    if not math.isclose(charged_cpu, float(budget["cpu_seconds_charged"]), rel_tol=1e-12, abs_tol=1e-9):
        raise GateError("cumulative CPU charge disagrees with completed-call ledger")
    if not math.isclose(charged_wall, float(budget["wall_seconds_charged"]), rel_tol=1e-12, abs_tol=1e-9):
        raise GateError("cumulative wall charge disagrees with completed-call ledger")
    terminal = next((event.get("terminal_status") for event in reversed(events) if event.get("event") == "completed" and event.get("terminal_status")), None)
    if terminal != budget.get("terminal_status"):
        raise GateError("terminal stop state disagrees with completed-call ledger")
    unresolved = reserved - completed
    expected_pending = next(iter(unresolved)) if len(unresolved) == 1 else None
    if len(unresolved) > 1 or expected_pending != budget.get("pending"):
        raise GateError("interrupted or inconsistent invocation state; fail closed")


def _replace_budget(directory: Path, budget: dict) -> None:
    path = directory / "budget.json"
    temporary = directory / f"budget.{uuid.uuid4().hex}.tmp"
    write_exclusive(temporary, canonical_json(budget), 0o600)
    os.replace(temporary, path)
    _fsync_directory(directory)


def _set_limits(limits: dict) -> None:
    memory = int(limits["max_address_space_bytes"])
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    cpu = max(1, int(limits["max_query_cpu_seconds"] + 0.999999))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    file_size = int(limits["max_output_bytes"])
    resource.setrlimit(resource.RLIMIT_FSIZE, (file_size, file_size))


def _read_process_group_sample(proc_root: Path, process_group: int, ticks_per_second: int) -> tuple[int, float] | None:
    """Return summed RSS and CPU for visible group members, or None if none are readable."""
    total_rss = 0
    total_cpu_ticks = 0
    readable = 0
    for stat_path in proc_root.glob("[0-9]*/stat"):
        try:
            stat_text = stat_path.read_text()
            tail = stat_text[stat_text.rfind(")") + 2 :].split()
            if int(tail[2]) != process_group:
                continue
            status = stat_path.parent.joinpath("status").read_text()
            rss = next((int(line.split()[1]) * 1024 for line in status.splitlines() if line.startswith("VmRSS:")), None)
            if rss is None:
                continue
            # A live parent's cutime/cstime includes descendants it has already
            # reaped. Such descendants are no longer visible group members, so
            # these cumulative ticks do not double-count visible children.
            total_cpu_ticks += sum(int(tail[index]) for index in (11, 12, 13, 14))
            total_rss += rss
            readable += 1
        except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError, IndexError, StopIteration):
            continue
    if readable == 0:
        return None
    return total_rss, total_cpu_ticks / ticks_per_second


def _wait4_until(pid: int, timeout: float | None):
    """Reap one child with wait4 so its waited-child CPU/RSS are retained."""
    end = None if timeout is None else time.monotonic() + timeout
    while True:
        try:
            waited, status, usage = os.wait4(pid, os.WNOHANG)
        except InterruptedError:
            continue
        if waited:
            return os.waitstatus_to_exitcode(status), usage
        if end is not None and time.monotonic() >= end:
            return None
        time.sleep(0.005)


def _sample_resources(pid: int, stop: threading.Event, result: dict, cpu_limit: float) -> None:
    peak = int(result.get("peak_process_group_rss_bytes", 0))
    peak_cpu = float(result.get("peak_process_group_cpu_seconds", 0.0))
    samples = int(bool(result.get("process_group_rss_available")))
    ticks_per_second = os.sysconf("SC_CLK_TCK")
    while not stop.is_set():
        sample = _read_process_group_sample(Path("/proc"), pid, ticks_per_second)
        if sample is not None:
            rss, cpu = sample
            samples += 1
            peak = max(peak, rss)
            peak_cpu = max(peak_cpu, cpu)
            if cpu >= cpu_limit:
                result["cpu_limit_reached"] = True
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                break
        else:
            # The leader may exit between periodic samples. wait4 supplies its
            # own child accounting, but cannot establish a process-group RSS peak.
            pass
        stop.wait(0.01)
    result["peak_process_group_rss_bytes"] = peak if samples else None
    result["peak_process_group_cpu_seconds"] = peak_cpu if samples else None
    result["process_group_rss_available"] = samples > 0


def has_solver_timeout_diagnostic(stdout: bytes, stderr: bytes) -> bool:
    """Recognize a solver's own timeout report, independent of its exit code."""
    diagnostic = (stdout + b"\n" + stderr).decode("utf-8", "replace").lower()
    return any(
        re.search(r"(?m)^\s*cvc5 interrupted by timeout\.?\s*$", line) is not None
        for line in diagnostic.splitlines()
    )


def classify(returncode: int, stdout: bytes, stderr: bytes, timed_out: bool) -> str:
    """Classify process and solver outcomes from explicit evidence, not exit code alone.

    ``mathematical_invalid`` is emitted only when the solver output explicitly
    contains Genetik's invalid-result constructor. A generic solver error does
    not prove that the represented mathematical expression is invalid.
    """
    if timed_out:
        return "timed_out"
    if returncode in (-signal.SIGXCPU, -signal.SIGXFSZ):
        return "resource_exhausted"
    combined = (stdout + b"\n" + stderr).decode("utf-8", "replace")
    lines = [line.strip().lower() for line in combined.splitlines() if line.strip() and not line.lstrip().startswith(";")]
    diagnostic = combined.lower()
    if any(token in diagnostic for token in ("out of memory", "bad_alloc", "cannot allocate memory", "memory exhausted")):
        return "resource_exhausted"
    if has_parser_diagnostic(stdout, stderr) or any(
        line.startswith(("error", "(error", "fatal", "exception")) for line in lines
    ):
        return "malformed_input"
    if has_solver_timeout_diagnostic(stdout, stderr):
        return "timed_out"
    if any(re.search(r"(?<![a-z0-9_])mathematical_invalid(?![a-z0-9_])", line) for line in lines):
        return "mathematical_invalid"
    statuses = {line for line in lines if line in {"sat", "unsat", "unknown"}}
    if any(line.startswith("unknown ") or line == "fail" or line.startswith("fail ") for line in lines):
        statuses.add("unknown")
    if len(statuses) > 1:
        return "invalid_output"
    if statuses == {"unsat"}:
        return "unsatisfiable"
    if statuses == {"unknown"}:
        return "unknown"
    if statuses == {"sat"}:
        return "successful"
    if returncode < 0:
        return "externally_terminated"
    if returncode != 0 or not stdout.strip():
        return "invalid_output"
    return "successful"


def classify_execution(
    returncode: int,
    stdout: bytes,
    stderr: bytes,
    process_timed_out: bool,
    *,
    output_exceeded: bool = False,
    cpu_limit_reached: bool = False,
    orphaned_process_group: bool = False,
    process_group_rss_available: bool = True,
) -> dict:
    """Preserve solver/process evidence before applying harness limit overrides."""
    raw = classify(returncode, stdout, stderr, process_timed_out)
    solver_timeout = has_solver_timeout_diagnostic(stdout, stderr)
    overrides = []
    if output_exceeded:
        overrides.append("output_limit")
    if cpu_limit_reached:
        overrides.append("cpu_limit")
    if not process_group_rss_available:
        overrides.append("process_group_rss_unavailable")
    if orphaned_process_group:
        overrides.append("orphaned_process_group")
    status = raw
    if output_exceeded or cpu_limit_reached:
        status = "resource_exhausted"
    elif orphaned_process_group:
        status = "invalid_output"
    elif not process_group_rss_available and raw in {"successful", "unsatisfiable"}:
        status = "resource_accounting_unavailable"
    if process_timed_out and solver_timeout:
        timeout_source = "harness_and_solver_reported"
    elif process_timed_out:
        timeout_source = "harness"
    elif solver_timeout:
        timeout_source = "solver_reported"
    else:
        timeout_source = None
    return {
        "status": status,
        "raw_classification": raw,
        "classification_overrides": overrides,
        "process_timed_out": process_timed_out,
        "solver_reported_timeout": solver_timeout,
        "timed_out": process_timed_out or solver_timeout,
        "timeout_source": timeout_source,
    }


def charged_resource_time(status: str, cpu: float, wall: float,
                          cpu_limit: float, wall_limit: float,
                          accounting_unavailable: bool = False) -> tuple[float, float]:
    """Charge full declared allowances for timeout/resource terminal outcomes."""
    if accounting_unavailable or status in {"timed_out", "resource_exhausted", "resource_accounting_unavailable"}:
        return max(cpu, cpu_limit), max(wall, wall_limit)
    return cpu, wall


def terminal_status_for(status: str, accounting_unavailable: bool) -> str | None:
    """Keep primary failures while ensuring unavailable accounting blocks reuse."""
    if status in {"timed_out", "resource_exhausted"}:
        return status
    if accounting_unavailable:
        return "resource_accounting_unavailable"
    return None


def has_parser_diagnostic(stdout: bytes, stderr: bytes) -> bool:
    diagnostic = (stdout + b"\n" + stderr).decode("utf-8", "replace").lower()
    markers = (
        "parse error",
        "parser error",
        "syntax error",
        "expected smt-lib",
        "unexpected token",
        "unexpected character",
    )
    return any(marker in diagnostic for marker in markers)


def run_solver(directory: Path, query_id: str, query_path: Path) -> dict:
    protocol, digest = read_frozen_protocol(directory)
    limits = protocol["limits"]
    if limits["max_solver_invocations"] == 0:
        raise GateError("protocol solver invocation budget exhausted")
    query_specs = {entry["id"]: entry for entry in protocol["queries"]}
    if query_id not in query_specs:
        raise GateError("query ID is not present in the frozen protocol")
    query_spec = query_specs[query_id]
    if query_path.resolve() != Path(query_spec["path"]).resolve():
        raise GateError("query path does not match the frozen protocol entry")
    with query_path.open("rb") as query_stream:
        query = query_stream.read(int(limits["max_query_bytes"]) + 1)
    if len(query) > int(limits["max_query_bytes"]):
        raise GateError("query exceeds frozen byte limit; no invocation consumed")
    if sha256_bytes(query) != query_spec["sha256"]:
        raise GateError("query bytes changed after protocol freeze")
    solver = protocol["solver"]
    executable = str(Path(solver["executable"]).resolve())
    if sha256_file(Path(executable)) != solver["sha256"]:
        raise GateError("solver binary changed after protocol freeze")
    for runtime_file in solver.get("runtime_files", []):
        if sha256_file(Path(runtime_file["path"]).resolve()) != runtime_file["sha256"]:
            raise GateError("solver runtime file changed after protocol freeze")
    for artifact in protocol["frozen_artifacts"]:
        if sha256_file(Path(artifact["path"]).resolve()) != artifact["sha256"]:
            raise GateError("frozen protocol or dataset artifact changed after freeze")

    program_config = protocol["program_budget"]
    program_dir = Path(program_config["ledger_dir"])
    program_lock_path = program_dir / "program-budget.lock"
    local_lock_path = directory / "budget.lock"
    group_config = protocol.get("execution_group")
    if group_config is not None:
        group_config = _validate_execution_group(group_config, program_config)
    group_dir = Path(group_config["ledger_dir"]) if group_config else None
    group_lock_path = group_dir / "group-budget.lock" if group_dir else None
    lock_paths = [program_lock_path, local_lock_path]
    if group_lock_path:
        lock_paths.append(group_lock_path)
    with ExitStack() as locks:
        for lock_path in sorted(lock_paths, key=lambda item: str(item.resolve())):
            lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
            lock = locks.enter_context(os.fdopen(lock_fd, "r+b"))
            fcntl.flock(lock, fcntl.LOCK_EX)
        protocol_again, digest_again = read_frozen_protocol(directory)
        if digest_again != digest or protocol_again != protocol:
            raise GateError("protocol changed during admission")
        budget_path = directory / "budget.json"
        budget = json.loads(budget_path.read_text())
        _verify_ledger(directory, budget)
        program_state_path = program_dir / "program-budget.json"
        program_state = json.loads(program_state_path.read_text())
        _verify_program_ledger(program_dir, program_state)
        expected_identity = {
            "program_id": program_config["program_id"],
            "historical_invocations": program_config["historical_invocations"],
            "max_lifetime_invocations": program_config["max_lifetime_invocations"],
            "historical_evidence": program_config["historical_evidence"],
        }
        if any(program_state.get(key) != value for key, value in expected_identity.items()):
            raise GateError("program ledger identity differs from frozen protocol")
        group_state = None
        if group_config:
            assert group_dir is not None
            group_state_path = group_dir / "group-budget.json"
            group_state = json.loads(group_state_path.read_text())
            _verify_execution_group(group_dir, group_state)
            expected_group = {
                "program_id": program_config["program_id"],
                "group_id": group_config["group_id"],
                "ledger_dir": str(group_dir.resolve()),
                "max_invocations": group_config["max_invocations"],
            }
            if "stages" in group_config:
                expected_group["stages"] = group_config["stages"]
                expected_group["max_syntax_retries"] = group_config["max_syntax_retries"]
                expected_group["attestation_required"] = group_config["attestation_required"]
                if group_config["attestation_required"]:
                    expected_group["checker_limits"] = group_config["checker_limits"]
            if any(group_state.get(key) != value for key, value in expected_group.items()):
                raise GateError("execution-group identity differs from frozen protocol")
            if group_state.get("pending") is not None:
                raise GateError("execution-group prior invocation is unresolved; fail closed")
            if group_state.get("terminal_status") is not None:
                raise GateError(f"execution group halted after {group_state['terminal_status']}")
            if group_state["invocations_reserved"] >= group_state["max_invocations"]:
                raise GateError("execution-group invocation budget exhausted")
        if program_state.get("pending") is not None:
            raise GateError("program-wide prior invocation is unresolved; fail closed")
        if budget.get("pending") is not None:
            raise GateError("previous invocation is unresolved; fail closed")
        if budget.get("terminal_status") is not None:
            raise GateError(f"protocol halted after {budget['terminal_status']}")
        if budget["protocol_sha256"] != digest:
            raise GateError("budget ledger belongs to another protocol")
        if budget["invocations_reserved"] >= int(limits["max_solver_invocations"]):
            raise GateError("cumulative solver invocation budget exhausted")
        query_uses = sum(event.get("event") == "reserved" and event.get("query_id") == query_id for event in _read_events(directory))
        if query_uses >= query_spec["max_uses"]:
            raise GateError("frozen solver query use allowance exhausted")
        if program_state["invocations_reserved"] >= program_state["max_lifetime_invocations"]:
            raise GateError("program-wide cumulative solver invocation budget exhausted")
        per_wall = float(limits["max_query_wall_seconds"])
        per_cpu = float(limits["max_query_cpu_seconds"])
        if program_state["new_wall_seconds_charged"] + per_wall > float(program_state["max_new_wall_seconds"]):
            raise GateError("program-wide prospective solver wall-time budget exhausted")
        if program_state["new_cpu_seconds_charged"] + per_cpu > float(program_state["max_new_cpu_seconds"]):
            raise GateError("program-wide prospective solver CPU budget exhausted")
        if budget["wall_seconds_charged"] + per_wall > float(limits["max_total_wall_seconds"]):
            raise GateError("aggregate solver wall-time budget exhausted")
        if budget["cpu_seconds_charged"] + per_cpu > float(limits["max_total_cpu_seconds"]):
            raise GateError("aggregate solver CPU budget exhausted")
        stage = None
        retry_attempt = None
        retry_of_run_id = None
        if group_config and "stages" in group_config:
            retry_attempt = query_spec["retry_attempt"]
            retry_of_run_id = query_spec.get("retry_of_run_id")
            stage = _admit_group_stage(
                group_state,
                group_config,
                query_spec["stage_id"],
                retry_attempt,
                retry_of_run_id,
                sha256_bytes(query),
            )
        number = int(budget["invocations_reserved"]) + 1
        run_id = f"call-{number:04d}-{uuid.uuid4().hex}"
        run_dir = directory / "calls" / run_id
        (directory / "calls").mkdir(exist_ok=True)
        run_dir.mkdir(exist_ok=False)
        _fsync_directory(directory / "calls")
        command = [executable, *solver.get("fixed_args", []), *query_spec.get("args", [])]
        reservation = {
            "run_id": run_id,
            "protocol_sha256": digest,
            "query_id": query_id,
            "solver": {
                "executable": executable,
                "version": solver["version"],
                "sha256": solver["sha256"],
                "runtime_files": solver.get("runtime_files", []),
                "environment": solver["environment"],
            },
            "command": command,
            "query_sha256": sha256_bytes(query),
            "query_bytes": len(query),
            "reserved_at_unix_ns": time.time_ns(),
            "limits": {key: limits[key] for key in sorted(REQUIRED_LIMITS)},
        }
        if stage is not None:
            reservation["stage_id"] = stage["stage_id"]
            reservation["retry_attempt"] = retry_attempt
            if retry_of_run_id is not None:
                reservation["retry_of_run_id"] = retry_of_run_id
        write_exclusive(run_dir / "query.bin", query)
        write_exclusive(run_dir / "reservation.json", canonical_json(reservation))
        program_state["ledger_head"] = _append_event(
            program_dir / "program-events.jsonl",
            {"event": "reserved", "run_id": run_id, "protocol_sha256": digest, "protocol_dir": str(directory.resolve()), "call_dir": str(run_dir.resolve()), "query_id": query_id, "query_sha256": reservation["query_sha256"], "reserved_at_unix_ns": reservation["reserved_at_unix_ns"]},
            program_state["ledger_head"],
        )
        program_state["event_count"] += 1
        program_state["invocations_reserved"] += 1
        program_state["pending"] = run_id
        _replace_program_budget(program_dir, program_state)
        if group_state is not None:
            assert group_dir is not None
            group_state["ledger_head"] = _append_event(
                group_dir / "group-events.jsonl",
                {
                    "event": "reserved",
                    "run_id": run_id,
                    "protocol_sha256": digest,
                    "protocol_dir": str(directory.resolve()),
                    "call_dir": str(run_dir.resolve()),
                    "query_id": query_id,
                    "query_sha256": reservation["query_sha256"],
                    "reserved_at_unix_ns": reservation["reserved_at_unix_ns"],
                    **({"stage_id": stage["stage_id"], "retry_attempt": retry_attempt} if stage else {}),
                    **({"retry_of_run_id": retry_of_run_id} if retry_of_run_id is not None else {}),
                },
                group_state["ledger_head"],
            )
            group_state["event_count"] += 1
            group_state["invocations_reserved"] += 1
            group_state["pending"] = run_id
            _replace_execution_group(group_dir, group_state)
        # The lifetime reservation is first. If local persistence fails, the
        # program ledger still consumes the slot and leaves a fail-closed
        # pending record instead of letting another protocol omit the call.
        budget["ledger_head"] = _append_event(directory / "events.jsonl", {"event": "reserved", **reservation}, budget["ledger_head"])
        budget["event_count"] += 1
        budget["invocations_reserved"] = number
        budget["pending"] = run_id
        _replace_budget(directory, budget)
        started = time.monotonic()
        timed_out = False
        orphaned_process_group = False
        sampled: dict = {}
        process_launched = False
        child_usage = None
        output_exceeded = threading.Event()
        captured: dict[str, bytes] = {}
        try:
            proc = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=solver["environment"],
                preexec_fn=lambda: _set_limits(limits),
                start_new_session=True,
            )
            process_launched = True
            initial_sample = _read_process_group_sample(Path("/proc"), proc.pid, os.sysconf("SC_CLK_TCK"))
            if initial_sample is not None:
                sampled["peak_process_group_rss_bytes"], sampled["peak_process_group_cpu_seconds"] = initial_sample
                sampled["process_group_rss_available"] = True
            stop_sampling = threading.Event()
            sampler = threading.Thread(target=_sample_resources, args=(proc.pid, stop_sampling, sampled, per_cpu), daemon=True)
            sampler.start()
            output_lock = threading.Lock()
            output_total = [0]

            def drain(name: str, pipe) -> None:
                data = bytearray()
                cap = int(limits["max_output_bytes"])
                while True:
                    chunk = pipe.read(65536)
                    if not chunk:
                        break
                    with output_lock:
                        remaining = max(0, cap - output_total[0])
                        accepted = min(remaining, len(chunk))
                        data.extend(chunk[:accepted])
                        output_total[0] += accepted
                        exceeded = accepted < len(chunk)
                    if exceeded:
                        output_exceeded.set()
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        break
                captured[name] = bytes(data)

            stdout_reader = threading.Thread(target=drain, args=("stdout", proc.stdout), daemon=True)
            stderr_reader = threading.Thread(target=drain, args=("stderr", proc.stderr), daemon=True)
            stdout_reader.start()
            stderr_reader.start()

            def send_query() -> None:
                try:
                    proc.stdin.write(query)
                    proc.stdin.close()
                except (BrokenPipeError, OSError):
                    pass

            input_writer = threading.Thread(target=send_query, daemon=True)
            input_writer.start()
            deadline = started + per_wall
            waited = _wait4_until(proc.pid, max(0.0, deadline - time.monotonic()))
            if waited is None:
                timed_out = True
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                waited = _wait4_until(proc.pid, None)
            if waited is not None:
                proc.returncode, child_usage = waited
            for thread in (stdout_reader, stderr_reader, input_writer):
                thread.join(timeout=max(0.0, deadline - time.monotonic()))
            if any(thread.is_alive() for thread in (stdout_reader, stderr_reader, input_writer)):
                timed_out = True
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                for thread in (stdout_reader, stderr_reader, input_writer):
                    thread.join()
            if not timed_out:
                try:
                    os.killpg(proc.pid, 0)
                except ProcessLookupError:
                    pass
                else:
                    orphaned_process_group = True
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            stop_sampling.set()
            sampler.join()
            returncode = proc.returncode
            stdout, stderr = captured.get("stdout", b""), captured.get("stderr", b"")
        except OSError as error:
            stdout, stderr = b"", str(error).encode()
            returncode = 127
        wall = time.monotonic() - started
        cpu = float(child_usage.ru_utime + child_usage.ru_stime) if child_usage is not None else 0.0
        classification = classify_execution(
            returncode, stdout, stderr, timed_out,
            output_exceeded=output_exceeded.is_set(),
            cpu_limit_reached=(
                bool(sampled.get("cpu_limit_reached"))
                or (child_usage is not None and cpu >= per_cpu)
                or returncode == -signal.SIGXCPU
            ),
            orphaned_process_group=orphaned_process_group,
            process_group_rss_available=(
                bool(sampled.get("process_group_rss_available")) if process_launched else True
            ),
        )
        status = classification["status"]
        accounting_unavailable = process_launched and not bool(sampled.get("process_group_rss_available"))
        parser_diagnostic = has_parser_diagnostic(stdout, stderr)
        write_exclusive(run_dir / "stdout.bin", stdout)
        write_exclusive(run_dir / "stderr.bin", stderr)
        result = {
            **reservation,
            "status": status,
            "raw_classification": classification["raw_classification"],
            "classification_overrides": classification["classification_overrides"],
            "returncode": returncode,
            "wall_seconds": wall,
            "cpu_seconds": cpu,
            "waited_child_cpu_seconds": cpu,
            "sampled_resident_memory_high_water_bytes": sampled.get("peak_process_group_rss_bytes"),
            "process_group_cpu_seconds": sampled.get("peak_process_group_cpu_seconds"),
            "process_group_rss_bytes": sampled.get("peak_process_group_rss_bytes"),
            "process_group_rss_is_lower_bound": True,
            "process_group_cpu_is_lower_bound": True,
            "process_group_rss_available": (
                bool(sampled.get("process_group_rss_available")) if process_launched else None
            ),
            "resource_accounting_terminal_status": (
                "resource_accounting_unavailable" if accounting_unavailable else None
            ),
            "waited_child_peak_rss_bytes": (
                int(child_usage.ru_maxrss * 1024)
                if sys.platform.startswith("linux") and child_usage is not None else None
            ),
            "completed_at_unix_ns": time.time_ns(),
            "timed_out": classification["timed_out"],
            "process_timed_out": classification["process_timed_out"],
            "solver_reported_timeout": classification["solver_reported_timeout"],
            "timeout_source": classification["timeout_source"],
            "cpu_limit_reached": bool(sampled.get("cpu_limit_reached")),
            "output_limit_reached": output_exceeded.is_set(),
            "orphaned_process_group": orphaned_process_group,
            "parser_diagnostic": parser_diagnostic,
            "stdout_sha256": sha256_bytes(stdout),
            "stderr_sha256": sha256_bytes(stderr),
            "stdout_bytes": len(stdout),
            "stderr_bytes": len(stderr),
        }
        # A query that reached any per-process limit consumes that entire
        # declared allowance. This keeps aggregate limits conservative.
        charged_cpu, charged_wall = charged_resource_time(
            status, cpu, wall, per_cpu, per_wall,
            accounting_unavailable=accounting_unavailable,
        )
        result["charged_wall_seconds"] = charged_wall
        result["charged_cpu_seconds"] = charged_cpu
        projected_wall = budget["wall_seconds_charged"] + charged_wall
        projected_cpu = budget["cpu_seconds_charged"] + charged_cpu
        terminal_status = terminal_status_for(status, accounting_unavailable)
        if projected_wall >= float(limits["max_total_wall_seconds"]):
            terminal_status = terminal_status or "aggregate_wall_budget_exhausted"
        if projected_cpu >= float(limits["max_total_cpu_seconds"]):
            terminal_status = terminal_status or "aggregate_cpu_budget_exhausted"
        result["terminal_status"] = terminal_status
        write_exclusive(run_dir / "result.json", canonical_json(result))
        budget["ledger_head"] = _append_event(directory / "events.jsonl", {"event": "completed", **result}, budget["ledger_head"])
        budget["event_count"] += 1
        budget["wall_seconds_charged"] += charged_wall
        budget["cpu_seconds_charged"] += charged_cpu
        budget["pending"] = None
        budget["terminal_status"] = terminal_status
        _replace_budget(directory, budget)
        program_state["ledger_head"] = _append_event(
            program_dir / "program-events.jsonl",
            {"event": "completed", "run_id": run_id, "protocol_sha256": digest, "status": status, "wall_seconds": wall, "cpu_seconds": cpu, "charged_wall_seconds": charged_wall, "charged_cpu_seconds": charged_cpu},
            program_state["ledger_head"],
        )
        program_state["event_count"] += 1
        program_state["new_wall_seconds_charged"] += charged_wall
        program_state["new_cpu_seconds_charged"] += charged_cpu
        program_state["pending"] = None
        _replace_program_budget(program_dir, program_state)
        if group_state is not None:
            assert group_dir is not None
            if stage is not None:
                _complete_group_stage(
                    group_state,
                    group_config,
                    stage,
                    retry_attempt,
                    run_id,
                    digest,
                    reservation["query_sha256"],
                    result["stdout_sha256"],
                    result["stderr_sha256"],
                    status,
                    parser_diagnostic,
                    str(directory.resolve()),
                    str(run_dir.resolve()),
                )
            group_state["ledger_head"] = _append_event(
                group_dir / "group-events.jsonl",
                {
                    "event": "completed",
                    "run_id": run_id,
                    "protocol_sha256": digest,
                    "status": status,
                    "parser_diagnostic": parser_diagnostic,
                    "stdout_sha256": result["stdout_sha256"],
                    "stderr_sha256": result["stderr_sha256"],
                    "protocol_dir": str(directory.resolve()),
                    "call_dir": str(run_dir.resolve()),
                    "wall_seconds": wall,
                    "cpu_seconds": cpu,
                    **({"stage_id": stage["stage_id"], "retry_attempt": retry_attempt} if stage else {}),
                    **({"retry_of_run_id": retry_of_run_id} if retry_of_run_id is not None else {}),
                    **({"query_sha256": reservation["query_sha256"]} if stage else {}),
                    **({"checker_sha256": stage["checker_sha256"]} if stage and stage.get("checker_sha256") else {}),
                },
                group_state["ledger_head"],
            )
            group_state["event_count"] += 1
            group_state["pending"] = None
            _replace_execution_group(group_dir, group_state)
        return result


def _replace_program_budget(directory: Path, budget: dict) -> None:
    path = directory / "program-budget.json"
    temporary = directory / f"program-budget.{uuid.uuid4().hex}.tmp"
    write_exclusive(temporary, canonical_json(budget), 0o600)
    os.replace(temporary, path)
    _fsync_directory(directory)


def _replace_execution_group(directory: Path, budget: dict) -> None:
    path = directory / "group-budget.json"
    temporary = directory / f"group-budget.{uuid.uuid4().hex}.tmp"
    write_exclusive(temporary, canonical_json(budget), 0o600)
    os.replace(temporary, path)
    _fsync_directory(directory)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    freeze = commands.add_parser("freeze", help="write-once freeze a solver protocol")
    freeze.add_argument("--protocol", type=Path, required=True)
    freeze.add_argument("--destination", type=Path, required=True)
    run = commands.add_parser("run", help="run exactly one budgeted solver query")
    run.add_argument("--protocol-dir", type=Path, required=True)
    run.add_argument("--query", type=Path, required=True)
    run.add_argument("--query-id", required=True)
    attest = commands.add_parser("attest", help="execute a pinned checker for a pending execution-group stage")
    attest.add_argument("--protocol-dir", type=Path, required=True)
    freeze_program = commands.add_parser("freeze-program", help="freeze a pinned bounded C++/Python process protocol")
    freeze_program.add_argument("--protocol", type=Path, required=True)
    freeze_program.add_argument("--destination", type=Path, required=True)
    successor_program = commands.add_parser(
        "successor-program", help="append a validated successor to an unused bounded-program ledger")
    successor_program.add_argument("--predecessor-dir", type=Path, required=True)
    successor_program.add_argument("--protocol", type=Path, required=True)
    successor_program.add_argument("--destination", type=Path, required=True)
    successor_program.add_argument("--resource-reduction-refusal", type=Path,
                                   help="preserved pre-target refusal authorizing a lower address-space ceiling")
    successor_program.add_argument("--preflight-limits-refusal", type=Path,
                                   help="retained rational-seeded refusal authorizing the preflight limits-only correction")
    successor_program.add_argument("--preflight-limits-source", type=Path,
                                   help="hash-pinned passing rehearsal supplying the preflight limits object")
    smoke_correction = commands.add_parser(
        "continue-smoke-correction",
        help="append one reviewed correction after a failed premeasurement bounded smoke")
    smoke_correction.add_argument("--predecessor-dir", type=Path, required=True)
    smoke_correction.add_argument("--protocol", type=Path, required=True)
    smoke_correction.add_argument("--destination", type=Path, required=True)
    smoke_correction.add_argument("--correction-spec", type=Path, required=True)
    smoke_correction.add_argument("--authorization", type=Path, required=True)
    smoke_correction.add_argument("--review-decision", type=Path, required=True)
    smoke_correction.add_argument("--dry-run", action="store_true",
                                  help="validate the exact correction and resource envelope without writing")
    smoke_correction.add_argument("--ledger-snapshot", type=Path,
                                  help="separate byte-identical ledger copy required by --dry-run")
    synthetic_recovery = commands.add_parser(
        "recover-completed-synthetic-preflight",
        help="append one correction after the exact completed but invalid synthetic benchmark preflight")
    synthetic_recovery.add_argument("--predecessor-dir", type=Path, required=True)
    synthetic_recovery.add_argument("--protocol", type=Path, required=True)
    synthetic_recovery.add_argument("--destination", type=Path, required=True)
    synthetic_recovery.add_argument("--recovery-spec", type=Path, required=True)
    synthetic_recovery.add_argument("--authorization", type=Path, required=True)
    synthetic_recovery.add_argument("--review-decision", type=Path, required=True)
    synthetic_recovery.add_argument("--ledger-snapshot", type=Path,
                                    help="byte-identical disposable ledger for isolated replay only")
    for operation in ("plan-charged-program", "admit-charged-program"):
        charged = commands.add_parser(operation, help="validate or admit the missed-law charged continuation")
        charged.add_argument("--predecessor-dir", type=Path, required=True)
        charged.add_argument("--adapter", type=Path, required=True)
        if operation == "admit-charged-program":
            charged.add_argument("--destination", type=Path, required=True)
            charged.add_argument("--reviewed-sha256", required=True)
        else:
            charged.add_argument("--write-proposal", type=Path, help="write the exact reviewable protocol bytes")
    campaign_successor = commands.add_parser(
        "admit-successor-campaign", help="append the reviewed nine-slot missed-law successor to its charged ledger")
    campaign_successor.add_argument("--predecessor-dir", type=Path, required=True)
    campaign_successor.add_argument("--destination", type=Path, required=True)
    campaign_successor.add_argument("--reviewed-proposal-sha256", required=True)
    durable_successor = commands.add_parser(
        "reconcile-durable-successor",
        help="append the one-shot persistent-storage continuation for the post-PR #133 benchmark")
    durable_successor.add_argument("--source-dir", type=Path, required=True,
                                   help="complete persistent copy of the active synthetic successor")
    durable_successor.add_argument("--destination", type=Path, required=True)
    durable_successor.add_argument("--reviewed-protocol-sha256", required=True)
    run_program_parser = commands.add_parser("run-program", help="execute one allowlisted bounded-program invocation")
    run_program_parser.add_argument("--protocol-dir", type=Path, required=True)
    run_program_parser.add_argument("--run-id", required=True)
    verify_program_parser = commands.add_parser("verify-program", help="verify bounded-program receipts and ledger")
    verify_program_parser.add_argument("--protocol-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "freeze":
            digest = freeze_protocol(args.protocol, args.destination)
            print(digest)
        elif args.command == "run":
            result = run_solver(args.protocol_dir, args.query_id, args.query)
            print(json.dumps(result, sort_keys=True))
            return 0 if result["status"] == "successful" else 2
        elif args.command == "freeze-program":
            digest = freeze_program_protocol(args.protocol, args.destination)
            print(digest)
        elif args.command == "successor-program":
            digest = successor_program_protocol(args.predecessor_dir, args.protocol, args.destination,
                                                args.resource_reduction_refusal,
                                                args.preflight_limits_refusal,
                                                args.preflight_limits_source)
            print(digest)
        elif args.command == "continue-smoke-correction":
            digest = recover_smoke_correction(
                args.predecessor_dir, args.protocol, args.destination,
                args.correction_spec, args.authorization, args.review_decision,
                args.dry_run, args.ledger_snapshot)
            print(digest)
        elif args.command == "recover-completed-synthetic-preflight":
            digest = recover_completed_synthetic_preflight(
                args.predecessor_dir, args.protocol, args.destination, args.recovery_spec,
                args.authorization, args.review_decision, args.ledger_snapshot)
            print(digest)
        elif args.command in {"plan-charged-program", "admit-charged-program"}:
            print(charged_program_protocol(args.predecessor_dir, args.adapter,
                                          getattr(args, "destination", None),
                                          getattr(args, "reviewed_sha256", None),
                                          getattr(args, "write_proposal", None)))
        elif args.command == "admit-successor-campaign":
            print(successor_campaign_protocol(args.predecessor_dir, args.destination,
                                              args.reviewed_proposal_sha256))
        elif args.command == "reconcile-durable-successor":
            print(reconcile_durable_synthetic_successor(
                args.source_dir, args.destination, args.reviewed_protocol_sha256))
        elif args.command == "run-program":
            result = run_program(args.protocol_dir, args.run_id)
            print(json.dumps(result, sort_keys=True))
            return 0 if result["status"] == "completed" else 2
        elif args.command == "verify-program":
            result = verify_program(args.protocol_dir)
            print(json.dumps(result, sort_keys=True))
            return 0 if result["status"] == "valid" else 2
        else:
            result = attest_group(args.protocol_dir)
            print(json.dumps(result, sort_keys=True))
            return 0 if result["passed"] else 2
    except (GateError, OSError, ValueError, json.JSONDecodeError) as error:
        print(f"research-execution: refused: {error}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
