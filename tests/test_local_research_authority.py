#!/usr/bin/env python3
"""Deterministic tests for local delegated resource accounting."""

import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import local_research_authority as authority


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

    def reserve(self, invocation="i-1", role="qualification", cpu=20, wall=30):
        return authority.reserve_invocation(
            self.ledger, self.lock, self.delegation,
            invocation_id=invocation, role=role, cpu_seconds=cpu,
            elapsed_seconds=wall, boot_id=BOOT, boottime_ns=100)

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
            results = list(pool.map(attempt, ("parallel-a", "parallel-b")))
        self.assertCountEqual(results, ["accepted", "refused"])
        state = authority.replay_ledger(self.ledger, self.delegation)
        self.assertEqual(state.invocations, 1)
        self.assertIsNotNone(state.pending)

    def test_cpu_elapsed_invocation_and_repair_ceilings_refuse_excess(self):
        self.reserve(cpu=80, wall=90)
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-1", outcome="failed",
                                    measured_cpu_seconds=50, measured_elapsed_seconds=50)
        with self.assertRaisesRegex(authority.AuthorityError, "CPU capacity exhausted"):
            self.reserve("i-2", cpu=21, wall=1)
        with self.assertRaisesRegex(authority.AuthorityError, "elapsed capacity exhausted"):
            self.reserve("i-2", cpu=1, wall=31)
        self.reserve("i-2", role="repair", cpu=1, wall=1)
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-2", outcome="repair-failed",
                                    measured_cpu_seconds=None, measured_elapsed_seconds=None)
        with self.assertRaisesRegex(authority.AuthorityError, "repair capacity exhausted"):
            self.reserve("i-3", role="repair", cpu=1, wall=1)

    def test_measurement_limit_and_correction_boundary(self):
        state = authority.replay_ledger(self.ledger, self.delegation)
        predecessor_head = state.head
        self.activate("corr-1", predecessor_head)
        with self.assertRaisesRegex(authority.AuthorityError, "duplicate"):
            self.activate("corr-1", predecessor_head)
        self.reserve("m-1", role="measurement", cpu=5, wall=5)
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

    def test_root_policy_requires_unwritable_regular_file_and_directories(self):
        root = Path(self.tmp.name)
        policy_path = root / "policy.json"
        policy_path.write_bytes(b"{}")
        with self.assertRaisesRegex(authority.AuthorityError, "group/world writable|authority-owned directory"):
            authority.require_protected_file(policy_path, owner_uid=os.getuid())


if __name__ == "__main__":
    unittest.main(verbosity=2)
