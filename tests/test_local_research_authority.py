#!/usr/bin/env python3
"""Deterministic tests for local delegated resource accounting."""

import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import local_research_authority as authority
import local_research_authority_service as authority_service


BOOT = "fixture-boot-id"
PROTO = "1" * 64
OBJECTIVE = "2" * 64
SUCCESSOR = "3" * 64
RECEIPT = "4" * 64
OUTPUTS = "5" * 64
SPEC = "6" * 64
REVIEW_EVENTS = "7" * 64
REVIEW_DECISION = "8" * 64


def delegation(**updates):
    value = {
        "delegation_id": "delegation-a", "program_id": "program-a",
        "protocol_sha256": PROTO, "objective_sha256": OBJECTIVE,
        "max_cpu_seconds": 100.0, "max_elapsed_seconds": 120.0,
        "max_invocations": 4, "max_repair_attempts": 1,
        "max_measurement_attempts": 2, "max_parallel": 1,
        "deadline_boot_id": BOOT, "deadline_boottime_ns": 10_000_000_000,
        "access_allowlist": ["synthetic-only"],
        "scope_allowlist": ["jacobian-investigation"],
        "repair_path_allowlist": ["research/profile.cpp"],
        "protocol_dir": "/var/lib/genetik-authority/programs/program-a",
        "gate_path": "/usr/libexec/genetik-authority/research_execution.py",
        "gate_sha256": "9" * 64,
        "run_plan": [
            {"invocation_id": "i-1", "role": "qualification", "cpu_seconds": 20, "elapsed_seconds": 30},
            {"invocation_id": "i-2", "role": "repair", "cpu_seconds": 1, "elapsed_seconds": 1},
            {"invocation_id": "m-1", "role": "measurement", "cpu_seconds": 5, "elapsed_seconds": 5},
            {"invocation_id": "m-2", "role": "measurement", "cpu_seconds": 5, "elapsed_seconds": 5},
        ],
    }
    value.update(updates)
    return value


def policy(entry=None):
    return {"schema": 1, "authority_id": "jetson-local",
            "policy_revision": 1, "submitter_uids": [os.getuid()],
            "delegations": [entry or delegation()]}


class LocalAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="genetik-authority-test-")
        root = Path(self.tmp.name)
        self.ledger = root / "events.jsonl"
        self.lock = root / "events.lock"
        self.delegation = delegation()

    def tearDown(self):
        self.tmp.cleanup()

    def reserve(self, invocation="i-1"):
        return authority.reserve_invocation(
            self.ledger, self.lock, self.delegation,
            invocation_id=invocation, boot_id=BOOT, boottime_ns=100)

    def activate(self, correction_id, head, *, predecessor=PROTO, current=PROTO,
                 verified=None):
        return authority.activate_correction(
            self.ledger, self.lock, self.delegation, correction_id=correction_id,
            predecessor_protocol_sha256=predecessor,
            successor_protocol_sha256=SUCCESSOR,
            predecessor_ledger_head=head, current_protocol_sha256=current,
            verified_ledger_head=head if verified is None else verified,
            failed_receipt_sha256=RECEIPT, predecessor_outputs_sha256=OUTPUTS,
            correction_spec_sha256=SPEC, review_events_sha256=REVIEW_EVENTS,
            review_decision_sha256=REVIEW_DECISION)

    def test_policy_accepts_delegated_envelope_and_rejects_unknown_authority_fields(self):
        self.assertEqual(authority.validate_policy(policy()), policy())
        invalid = policy()
        invalid["max_cpu_seconds"] = 1_000_000
        with self.assertRaisesRegex(authority.AuthorityError, "unknown or missing"):
            authority.validate_policy(invalid)

    def test_deadline_is_bound_to_boot_and_monotonic_time(self):
        with self.assertRaisesRegex(authority.AuthorityError, "different kernel boot"):
            authority.validate_policy(policy(), now_boot_id="other-boot")
        with self.assertRaisesRegex(authority.AuthorityError, "expired"):
            authority.validate_policy(policy(), now_boot_id=BOOT,
                                     now_boottime_ns=10_000_000_000)

    def test_request_cannot_supply_or_expand_resource_policy(self):
        request = {"schema": 1, "request_id": "r1", "delegation_id": "delegation-a",
                   "program_id": "program-a", "protocol_sha256": PROTO,
                   "objective_sha256": OBJECTIVE, "scope": "jacobian-investigation",
                   "access": "synthetic-only"}
        self.assertEqual(authority.validate_request(request, policy()), delegation())
        invocation_request = dict(request, invocation_id="i-1")
        self.assertEqual(authority.validate_invocation_request(
            invocation_request, policy()), (delegation(), delegation()["run_plan"][0]))
        for field, value in (("cpu_seconds", 100000), ("max_invocations", 999),
                             ("approved", True)):
            altered = dict(request, **{field: value})
            with self.subTest(field=field), self.assertRaisesRegex(
                    authority.AuthorityError, "unknown fields"):
                authority.validate_request(altered, policy())
        altered = dict(request, scope="sealed-assessment")
        with self.assertRaisesRegex(authority.AuthorityError, "scope is outside"):
            authority.validate_request(altered, policy())

    def test_kernel_peer_credentials_accept_only_policy_uid(self):
        client, server = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            pid, uid, gid = authority.require_peer_uid(server, policy())
            self.assertEqual(pid, os.getpid())
            self.assertEqual(uid, os.getuid())
            denied = policy()
            denied["submitter_uids"] = [os.getuid() + 100000]
            with self.assertRaisesRegex(authority.AuthorityError, "not an authorized"):
                authority.require_peer_uid(server, denied)
        finally:
            client.close()
            server.close()

    def test_socket_request_runs_only_the_pinned_predeclared_invocation(self):
        root = Path(self.tmp.name)
        program_dir = root / "program"
        program_dir.mkdir(mode=0o700)
        package = {"schema": 1, "phase_plan": [{"phase_id": "p", "run_ids": ["i-1"]}]}
        (program_dir / "program.json").write_bytes(authority.canonical_json(package))
        fake_gate = root / "fake-gate.py"
        fake_gate.write_text("import sys\nprint('bounded fixture ran')\n")
        entry = delegation(
            protocol_sha256=authority.sha256_bytes(authority.canonical_json(package)),
            gate_path=str(fake_gate),
            gate_sha256=authority.sha256_bytes(fake_gate.read_bytes()),
            protocol_dir=str(program_dir),
            deadline_boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            deadline_boottime_ns=time.clock_gettime_ns(time.CLOCK_BOOTTIME) + 60_000_000_000)
        policy_value = policy(entry)
        request = {"schema": 1, "request_id": "r1", "delegation_id": entry["delegation_id"],
                   "program_id": entry["program_id"], "protocol_sha256": entry["protocol_sha256"],
                   "objective_sha256": entry["objective_sha256"], "scope": "jacobian-investigation",
                   "access": "synthetic-only", "invocation_id": "i-1"}
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            left.sendall(authority.canonical_json(request) + b"\n")
            with (mock.patch.object(authority, "load_protected_policy", return_value=policy_value),
                  mock.patch.object(authority, "require_protected_file", return_value=None),
                  mock.patch.object(authority_service, "SYSTEMD_RUNNER", sys.executable)):
                result = authority_service.serve_connection(right, state_root=root / "state",
                                                           cpu_reader=lambda: 100)
            self.assertEqual(result["outcome"], "completed")
            self.assertIn("bounded fixture ran", result["output"])
            state = authority.replay_ledger(root / "state/accounting/program-a/events.jsonl", entry)
            self.assertEqual(state.invocations, 1)
            self.assertIsNone(state.pending)
        finally:
            left.close()
            right.close()

    def test_failed_attempt_stays_charged_after_completion(self):
        self.reserve()
        state = authority.replay_ledger(self.ledger, self.delegation)
        self.assertEqual(state.invocations, 1)
        self.assertEqual(state.cpu_reserved_seconds, 20)
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-1", outcome="failed",
                                    measured_cpu_seconds=2.5, measured_elapsed_seconds=4)
        state = authority.replay_ledger(self.ledger, self.delegation)
        self.assertEqual(state.cpu_reserved_seconds, 20)
        self.assertEqual(state.elapsed_reserved_seconds, 30)
        self.assertIsNone(state.pending)

    def test_interrupted_reservation_is_persistent_and_blocks_restart_admission(self):
        self.reserve()
        reopened = authority.replay_ledger(self.ledger, self.delegation)
        self.assertEqual(reopened.pending, "i-1")
        with self.assertRaisesRegex(authority.AuthorityError, "unfinished reservation"):
            self.reserve("i-2")

    def test_concurrent_admission_serializes_to_one_durable_reservation(self):
        barrier = threading.Barrier(2)

        def attempt(invocation):
            barrier.wait()
            try:
                self.reserve(invocation)
                return "accepted"
            except authority.AuthorityError:
                return "refused"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, ("i-1", "i-2")))
        self.assertCountEqual(results, ["accepted", "refused"])
        state = authority.replay_ledger(self.ledger, self.delegation)
        self.assertEqual(state.invocations, 1)
        self.assertIsNotNone(state.pending)

    def test_cpu_elapsed_invocation_and_repair_ceilings_refuse_excess(self):
        altered = delegation(max_cpu_seconds=30, max_elapsed_seconds=40)
        with self.assertRaisesRegex(authority.AuthorityError, "run_plan reservations exceed"):
            authority.validate_policy(policy(altered))
        self.reserve()
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-1", outcome="failed",
                                    measured_cpu_seconds=2, measured_elapsed_seconds=4)
        with self.assertRaisesRegex(authority.AuthorityError, "not in the protected reviewed plan"):
            authority.reserve_invocation(self.ledger, self.lock, self.delegation,
                invocation_id="unplanned", boot_id=BOOT, boottime_ns=100)
        self.reserve("i-2")
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-2", outcome="repair-failed",
                                    measured_cpu_seconds=None, measured_elapsed_seconds=None)
        with self.assertRaisesRegex(authority.AuthorityError, "not in the protected reviewed plan"):
            self.reserve("unplanned-repair-2")

    def test_measurement_limit_and_correction_boundary(self):
        state = authority.replay_ledger(self.ledger, self.delegation)
        predecessor_head = state.head
        self.activate("corr-1", predecessor_head)
        with self.assertRaisesRegex(authority.AuthorityError, "duplicate"):
            self.activate("corr-1", predecessor_head)
        self.reserve("m-1")
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="m-1", outcome="completed",
                                    measured_cpu_seconds=3, measured_elapsed_seconds=4)
        with self.assertRaisesRegex(authority.AuthorityError, "measurements have started"):
            self.activate("corr-2", authority.replay_ledger(
                self.ledger, self.delegation).head)

    def test_stale_correction_and_duplicate_invocation_refuse(self):
        with self.assertRaisesRegex(authority.AuthorityError, "stale"):
            self.activate("corr-1", "4" * 64)
        self.reserve()
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-1", outcome="failed",
                                    measured_cpu_seconds=1, measured_elapsed_seconds=1)
        with self.assertRaisesRegex(authority.AuthorityError, "already been consumed"):
            self.reserve("i-1")

    def test_tampered_ledger_fails_closed(self):
        self.reserve()
        lines = self.ledger.read_text().splitlines()
        first = json.loads(lines[0])
        first["reserved_cpu_seconds"] = 0.01
        self.ledger.write_text(json.dumps(first) + "\n")
        with self.assertRaisesRegex(authority.AuthorityError, "digest mismatch"):
            authority.replay_ledger(self.ledger, self.delegation)

    def test_measured_overrun_keeps_reservation_pending(self):
        self.reserve()
        with self.assertRaisesRegex(authority.AuthorityError, "exceeded its reservation"):
            authority.finish_invocation(
                self.ledger, self.lock, self.delegation, invocation_id="i-1",
                outcome="success", measured_cpu_seconds=21,
                measured_elapsed_seconds=30)
        state = authority.replay_ledger(self.ledger, self.delegation)
        self.assertEqual(state.pending, "i-1")

    def test_root_policy_requires_unwritable_regular_file_and_directories(self):
        root = Path(self.tmp.name)
        policy_path = root / "policy.json"
        policy_path.write_bytes(b"{}")
        with self.assertRaisesRegex(authority.AuthorityError, "not be writable|group/world writable|authority-owned directory"):
            authority.require_protected_file(policy_path, owner_uid=os.getuid())

    def test_stage_d_request_reconciles_invocations_and_full_allocation(self):
        path = Path(__file__).resolve().parents[1] / "docs/STAGE_D_LOCAL_AUTHORIZATION_REQUEST.json"
        request = json.loads(path.read_text())
        self.assertFalse(request["scientific_execution_authorized_by_this_request"])
        self.assertEqual(sum(row["count"] for row in request["invocation_plan"]), 10)
        invocation_cpu = sum(row["cpu_seconds"] for row in request["invocation_plan"])
        invocation_wall = sum(row["elapsed_seconds"] for row in request["invocation_plan"])
        other = request["non_invocation_reservations"]
        self.assertEqual(invocation_cpu, request["execution_invocation_reservations_including_supervisor"]["new_cpu_seconds"])
        self.assertEqual(invocation_wall, request["execution_invocation_reservations_including_supervisor"]["new_elapsed_seconds"])
        self.assertEqual(invocation_cpu + other["cpu_seconds"],
                         request["full_allocation_including_orchestration_analysis_reporting_and_contingency"]["new_cpu_seconds"])
        self.assertEqual(invocation_wall + other["elapsed_seconds"],
                         request["full_allocation_including_orchestration_analysis_reporting_and_contingency"]["new_elapsed_seconds"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
