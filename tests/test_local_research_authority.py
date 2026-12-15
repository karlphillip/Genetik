#!/usr/bin/env python3
"""Deterministic tests for local delegated resource accounting."""

import json
import io
import os
import pwd
import shutil
import socket
import subprocess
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
import qualify_installed_local_research_authority as qualification
import research_execution
import submit_local_research_invocation as authority_client
import bounded_process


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
        "deadline_boot_id": BOOT, "deadline_boottime_ns": 100_000_000_000,
        "access_allowlist": ["synthetic-only"],
        "scope_allowlist": ["jacobian-investigation"],
        "repair_path_allowlist": ["research/profile.cpp"],
        "source_path_allowlist": ["genetik"],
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

    def test_partial_qualification_unit_setup_rolls_back_only_created_files(self):
        root = Path(self.tmp.name)
        unit_dir = root / "systemd"
        unit_dir.mkdir()
        unit_dir.chmod(0o755)
        socket_template = root / "authority.socket"
        service_template = root / "authority.service"
        socket_template.write_text("[Socket]\nListenStream=/run/genetik-research-authority.sock\n")
        service_template.write_text(
            "[Service]\nExecStart=/usr/bin/python3 -B "
            "/usr/lib/genetik-authority/scripts/local_research_authority_service.py\n"
            "ReadWritePaths=/var/lib/genetik-authority\n")
        policy_path = root / "policy.json"
        state_root = root / "state"
        socket_path = root / "qual.sock"
        with mock.patch.object(qualification, "SYSTEM_UNIT_DIR", unit_dir), \
             mock.patch.object(qualification, "_require_protected_unit_directory"), \
             mock.patch.object(qualification, "SOCKET_UNIT", socket_template), \
             mock.patch.object(qualification, "SERVICE_UNIT", service_template), \
             mock.patch.object(qualification.subprocess, "run") as run:
            run.side_effect = [subprocess.CalledProcessError(1, "daemon-reload"),
                               subprocess.CompletedProcess([], 0),
                               subprocess.CompletedProcess([], 0)]
            with self.assertRaises(subprocess.CalledProcessError):
                qualification._qualification_units(
                    root, socket_path, "genetik-test-qual", policy_path, state_root)
        self.assertEqual(list(unit_dir.iterdir()), [])
        self.assertEqual([call.args[0][1] for call in run.call_args_list],
                         ["daemon-reload", "stop", "daemon-reload"])

    def test_qualification_cleanup_preserves_replaced_unit_path(self):
        root = Path(self.tmp.name)
        unit_dir = root / "systemd"
        unit_dir.mkdir()
        unit_dir.chmod(0o755)
        socket_template = root / "authority.socket"
        service_template = root / "authority.service"
        socket_template.write_text("[Socket]\nListenStream=/run/genetik-research-authority.sock\n")
        service_template.write_text(
            "[Service]\nExecStart=/usr/bin/python3 -B "
            "/usr/lib/genetik-authority/scripts/local_research_authority_service.py\n"
            "ReadWritePaths=/var/lib/genetik-authority\n")
        with mock.patch.object(qualification, "SYSTEM_UNIT_DIR", unit_dir), \
             mock.patch.object(qualification, "_require_protected_unit_directory"), \
             mock.patch.object(qualification, "SOCKET_UNIT", socket_template), \
             mock.patch.object(qualification, "SERVICE_UNIT", service_template), \
             mock.patch.object(qualification.subprocess, "run", return_value=
                               subprocess.CompletedProcess([], 0)):
            socket_file, service_file = qualification._qualification_units(
                root, root / "qual.sock", "genetik-test-owned", root / "policy.json",
                root / "state")
        socket_file.path.unlink()
        socket_file.path.write_text("replacement owned by another operation\n")
        self.assertFalse(qualification._remove_owned_unit_file(socket_file))
        self.assertEqual(socket_file.path.read_text(), "replacement owned by another operation\n")
        self.assertTrue(qualification._remove_owned_unit_file(service_file))
        socket_file.path.unlink()

    def test_qualification_rejects_non_root_owned_unit_directory(self):
        unit_dir = Path(self.tmp.name)
        unit_dir.chmod(0o755)
        with self.assertRaisesRegex(RuntimeError, "must be root-owned"):
            qualification._require_protected_unit_directory(unit_dir)

    def reserve(self, invocation="i-1"):
        return authority.reserve_invocation(
            self.ledger, self.lock, self.delegation,
            invocation_id=invocation, boot_id=BOOT, boottime_ns=100)

    def activate(self, correction_id, head, *, predecessor=PROTO, current=PROTO,
                 verified=None, bound_head=None):
        recovered = self.delegation
        if "recovery" not in recovered:
            recovered = dict(self.delegation, max_repair_attempts=1,
                         protocol_sha256=SUCCESSOR, recovery={
                             "schema": 1, "correction_id": correction_id,
                             "predecessor_protocol_dir": "/protected/predecessor",
                             "predecessor_protocol_sha256": predecessor,
                             "predecessor_ledger_head": head if bound_head is None else bound_head,
                             "failed_receipt_sha256": RECEIPT,
                             "predecessor_outputs_sha256": OUTPUTS,
                             "correction_spec_path": "/protected/spec.json",
                             "correction_spec_sha256": SPEC,
                             "authorization_path": "/protected/authorization.json",
                             "authorization_sha256": REVIEW_DECISION,
                             "review_decision_path": "/protected/review.json",
                             "review_decision_sha256": REVIEW_DECISION,
                             "review_events_path": "/protected/review.jsonl",
                             "review_events_sha256": REVIEW_EVENTS,
                             "activation_cpu_seconds": 10.0,
                             "activation_elapsed_seconds": 20.0,
                             "activation_attempts": 2,
                         })
        self.delegation = recovered
        current_head = authority.replay_ledger(self.ledger, recovered).head
        reservation_head = authority.reserve_correction_activation(
            self.ledger, self.lock, recovered, correction_id=correction_id,
            expected_head=current_head)
        activation_head = authority.mark_correction_activation_started(
            self.ledger, self.lock, recovered, correction_id=correction_id)
        unit = "genetik-research-correction-test-1.service"
        authority.begin_correction_activation_attempt(
            self.ledger, self.lock, recovered, correction_id=correction_id,
            attempt_id=f"{correction_id}-1", unit=unit,
            cpu_cap_seconds=5.0, elapsed_cap_seconds=10.0)
        authority.finish_correction_activation_attempt(
            self.ledger, self.lock, recovered, attempt_id=f"{correction_id}-1",
            unit=unit, charged_cpu_seconds=1.0, charged_elapsed_seconds=2.0,
            outcome="success")
        activation_head = authority.replay_ledger(self.ledger, recovered).head
        return authority.activate_correction(
            self.ledger, self.lock, recovered, correction_id=correction_id,
            predecessor_protocol_sha256=predecessor,
            successor_protocol_sha256=SUCCESSOR,
            predecessor_ledger_head=head, current_protocol_sha256=current,
            verified_ledger_head=head if verified is None else verified,
            failed_receipt_sha256=RECEIPT, predecessor_outputs_sha256=OUTPUTS,
            correction_spec_sha256=SPEC, review_events_sha256=REVIEW_EVENTS,
            authorization_sha256=REVIEW_DECISION,
            review_decision_sha256=REVIEW_DECISION,
            expected_authority_head=activation_head,
            successor_program_dir="/protected/successor",
            activation_cpu_seconds=1.0, activation_elapsed_seconds=2.0)

    def test_policy_accepts_delegated_envelope_and_rejects_unknown_authority_fields(self):
        self.assertEqual(authority.validate_policy(policy()), policy())
        empty = policy()
        empty["delegations"] = []
        self.assertEqual(authority.validate_policy(empty), empty)
        invalid = policy()
        invalid["max_cpu_seconds"] = 1_000_000
        with self.assertRaisesRegex(authority.AuthorityError, "unknown or missing"):
            authority.validate_policy(invalid)

    def test_deadline_is_bound_to_boot_and_monotonic_time(self):
        with self.assertRaisesRegex(authority.AuthorityError, "different kernel boot"):
            authority.validate_policy(policy(), now_boot_id="other-boot")
        with self.assertRaisesRegex(authority.AuthorityError, "expired"):
            authority.validate_policy(policy(delegation(deadline_boottime_ns=10_000_000_000)), now_boot_id=BOOT,
                                     now_boottime_ns=10_000_000_000)

    def test_invocation_admission_requires_slot_and_termination_margin_before_deadline(self):
        entry = delegation(deadline_boottime_ns=6_000_000_000)
        with self.assertRaisesRegex(authority.AuthorityError, "cannot fit this reservation"):
            authority.reserve_invocation(self.ledger, self.lock, entry,
                                        invocation_id="i-1", boot_id=BOOT,
                                        boottime_ns=5_000_000_000)
        entry = delegation(deadline_boottime_ns=24_000_000_000)
        with self.assertRaisesRegex(authority.AuthorityError, "cannot fit this reservation"):
            authority.reserve_invocation(self.ledger, self.lock, entry,
                                        invocation_id="i-1", boot_id=BOOT,
                                        boottime_ns=0)
        entry = delegation(deadline_boottime_ns=36_000_000_000)
        authority.reserve_invocation(self.ledger, self.lock, entry,
                                     invocation_id="i-1", boot_id=BOOT,
                                     boottime_ns=0)

    def test_worker_binding_rejects_missing_malformed_incomplete_and_wrong_identity(self):
        expected_uid, expected_gid = 47001, 47002
        with (mock.patch.object(authority_service.pwd, "getpwnam",
                                return_value=mock.Mock(pw_uid=expected_uid)),
              mock.patch.object(authority_service.grp, "getgrnam",
                                return_value=mock.Mock(gr_gid=expected_gid))):
            for value, message in (
                    ({}, "missing"),
                    ({"GENETIK_RESEARCH_WORKER_UID": str(expected_uid)}, "incomplete"),
                    ({"GENETIK_RESEARCH_WORKER_UID": "047001",
                      "GENETIK_RESEARCH_WORKER_GID": str(expected_gid),
                      "GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": "/var/lib/test"}, "malformed"),
                    ({"GENETIK_RESEARCH_WORKER_UID": "47003",
                      "GENETIK_RESEARCH_WORKER_GID": str(expected_gid),
                      "GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": "/var/lib/test"}, "does not match")):
                with self.subTest(value=value), self.assertRaisesRegex(
                        authority.AuthorityError, message):
                    authority_service._worker_identity_environment(environ=value)
            valid = {"GENETIK_RESEARCH_WORKER_UID": str(expected_uid),
                     "GENETIK_RESEARCH_WORKER_GID": str(expected_gid),
                     "GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": "/var/lib/test"}
            self.assertEqual(authority_service._worker_identity_environment(environ=valid), valid)

    def test_authority_gate_mode_never_falls_back_to_root_execution(self):
        with mock.patch.dict(os.environ, {"GENETIK_RESEARCH_AUTHORITY_MODE": "1"}, clear=True), \
             mock.patch.object(research_execution.os, "geteuid", return_value=0), \
             self.assertRaisesRegex(research_execution.GateError, "missing, incomplete"):
            research_execution._authority_worker_binding()
        with mock.patch.dict(os.environ, {"GENETIK_RESEARCH_WORKER_UID": "47001"}, clear=True), \
             self.assertRaisesRegex(research_execution.GateError, "unmarked"):
            research_execution._authority_worker_binding()
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(research_execution._authority_worker_binding())
        with mock.patch.dict(os.environ,
                             {"GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": "/tmp/ordinary-ledgers"},
                             clear=True):
            self.assertIsNone(research_execution._authority_worker_binding())
        with mock.patch.dict(os.environ,
                             {"GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": "/tmp/ordinary-ledgers",
                              "GENETIK_RESEARCH_WORKER_UID": "47001"}, clear=True), \
             self.assertRaisesRegex(research_execution.GateError, "unmarked"):
            research_execution._authority_worker_binding()

    def test_authority_marker_requires_complete_identity_in_bounded_supervisor(self):
        with mock.patch.dict(os.environ, {"GENETIK_RESEARCH_AUTHORITY_MODE": "1"}, clear=True), \
             mock.patch.object(bounded_process.os, "geteuid", return_value=0), \
             self.assertRaisesRegex(RuntimeError, "identity is incomplete"):
            bounded_process.run_bounded_process(
                [sys.executable, "-c", "pass"], b"", {}, Path.cwd(),
                {"max_address_space_bytes": 1024 * 1024, "max_cpu_seconds": 1,
                 "max_output_bytes": 1024, "max_wall_seconds": 1})

    def test_systemd_transient_gate_sets_authority_environment_explicitly(self):
        captured = {}
        class Captured(Exception):
            pass
        def capture(argv, **kwargs):
            captured["argv"] = argv
            captured["env"] = kwargs["env"]
            raise Captured()
        with (mock.patch.object(authority_service, "_is_root_authority", return_value=True),
              mock.patch.object(authority_service, "_worker_identity_environment", return_value={
                  "GENETIK_RESEARCH_WORKER_UID": "47001",
                  "GENETIK_RESEARCH_WORKER_GID": "47002",
                  "GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": "/var/lib/genetik-authority/ledger"}),
              mock.patch.object(authority_service.subprocess, "Popen", side_effect=capture),
              self.assertRaises(Captured)):
            authority_service._execute_gate(
                ["/usr/bin/python3", "-c", "pass"], cpu_cap=20, elapsed_cap=30,
                state_root=Path("/var/lib/genetik-authority"), unit="genetik-research-test.service")
        args = captured["argv"]
        self.assertIn("--setenv=GENETIK_RESEARCH_AUTHORITY_MODE=1", args)
        self.assertIn("--setenv=GENETIK_RESEARCH_WORKER_UID=47001", args)
        self.assertIn("--setenv=GENETIK_RESEARCH_WORKER_GID=47002", args)
        self.assertIn("--setenv=GENETIK_RESEARCH_PROCESS_LEDGER_ROOT=/var/lib/genetik-authority/ledger", args)
        self.assertIn("--property=ProtectHome=tmpfs", args)
        self.assertIn("--property=ProcSubset=pid", args)
        self.assertNotIn("--property=ProtectProc=invisible", args)
        self.assertIn("--property=CPUQuota=88.889%", args)
        self.assertNotIn("GENETIK_RESEARCH_WORKER_UID", captured["env"])

    def test_deadline_helpers_require_same_boot_and_termination_margin(self):
        with self.assertRaisesRegex(authority.AuthorityError, "different kernel boot"):
            authority_service._deadline_remaining(
                {"deadline_boot_id": "boot-a", "deadline_boottime_ns": 20_000_000_000},
                boot_id="boot-b", boottime_ns=1)
        with (mock.patch.object(authority_service, "_deadline_remaining", return_value=4.9),
              self.assertRaisesRegex(authority.AuthorityError, "termination margin")):
            authority_service._require_snapshot_deadline({})
        with mock.patch.object(authority_service, "_deadline_remaining", return_value=5.1):
            authority_service._require_snapshot_deadline({})

    def test_installed_service_has_narrow_proc_and_home_access_for_boot_and_workspace(self):
        root = Path(__file__).resolve().parents[1]
        unit = (root / "scripts/systemd/genetik-research-authority.service").read_text()
        self.assertIn("ProcSubset=pid", unit)
        self.assertIn("BindReadOnlyPaths=/proc/sys/kernel/random/boot_id", unit)
        self.assertIn("ProtectHome=read-only", unit)
        service = (root / "scripts/local_research_authority_service.py").read_text()
        self.assertIn('"--property=ProtectHome=tmpfs"', service)
        self.assertIn('"--property=BindReadOnlyPaths=" + boot_identity_bind', service)

    def test_installer_rolls_back_only_current_install_and_preserves_authority_state(self):
        root = Path(__file__).resolve().parents[1]
        installer = (root / "scripts/install_local_research_authority.sh").read_text()
        self.assertIn("trap rollback_install EXIT", installer)
        self.assertIn("created_files=\"$target_path $created_files\"", installer)
        self.assertIn("created_worker_now", installer)
        self.assertIn("created_group_now", installer)
        self.assertIn("added_submitter_now", installer)
        self.assertIn('if [ "$socket_was_active" -eq 0 ]', installer)
        self.assertIn('if [ "$socket_was_enabled" -eq 0 ]', installer)
        self.assertIn("systemctl is-active --quiet genetik-research-authority.socket", installer)
        self.assertIn("systemctl is-enabled --quiet genetik-research-authority.socket", installer)
        self.assertIn("systemd_reload_needed_now", installer)
        self.assertNotIn("rm -rf -- /var/lib/genetik-authority", installer)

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

    def test_submitter_client_sends_only_the_declared_request_object(self):
        root = Path(self.tmp.name)
        socket_path = root / "authority.sock"
        request_path = root / "request.json"
        request = {"schema": 1, "request_id": "r1", "delegation_id": "delegation-a",
                   "program_id": "program-a", "protocol_sha256": PROTO,
                   "objective_sha256": OBJECTIVE, "scope": "jacobian-investigation",
                   "access": "synthetic-only", "invocation_id": "i-1"}
        request_path.write_bytes(json.dumps(request).encode())
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(str(socket_path))
        listener.listen(1)

        def respond():
            connection, _ = listener.accept()
            with connection:
                received = bytearray()
                while b"\n" not in received:
                    received.extend(connection.recv(4096))
                self.assertEqual(json.loads(received), request)
                connection.sendall(b'{"outcome":"completed"}\n')

        thread = threading.Thread(target=respond)
        thread.start()
        try:
            result = authority_client.submit(request_path, socket_path=socket_path)
            self.assertEqual(result, {"outcome": "completed"})
        finally:
            listener.close()
            thread.join(timeout=2)
        self.assertFalse(thread.is_alive())

    def test_submitter_cli_reports_successful_protected_correction_activation(self):
        request = {"schema": 1, "operation": "activate-correction",
                   "request_id": "activate-1", "delegation_id": "delegation-a",
                   "program_id": "program-a", "correction_id": "correction-a"}
        request_path = Path(self.tmp.name) / "activation.json"
        request_path.write_text(json.dumps(request))
        with mock.patch.object(authority_client, "submit",
                               return_value={"status": "correction_activated"}), \
             mock.patch("builtins.print"):
            self.assertEqual(authority_client.main([str(request_path)]), 0)

    def test_submitter_stdin_expected_failure_exit_is_classified_from_structured_reply(self):
        root = Path(self.tmp.name)
        socket_path = root / "stdin.sock"
        request = {"schema": 1, "request_id": "expected-failure", "invocation_id": "cpu-enforcement"}
        response = {"schema": 1, "outcome": "failed", "peer": {"uid": os.getuid()}}
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(str(socket_path))
        listener.listen(1)

        def respond():
            connection, _ = listener.accept()
            with connection:
                while True:
                    frame = connection.recv(4096)
                    if b"\n" in frame:
                        break
                connection.sendall(json.dumps(response).encode() + b"\n")

        thread = threading.Thread(target=respond)
        thread.start()
        stdin = io.TextIOWrapper(io.BytesIO(json.dumps(request).encode()))
        try:
            with mock.patch.object(sys, "stdin", stdin), mock.patch("builtins.print"):
                exit_code = authority_client.main(["-", "--socket", str(socket_path)])
            self.assertEqual(exit_code, 1)  # ordinary CLI semantics for non-completed work
            envelope = {"returncode": exit_code, "stdout": json.dumps(response), "stderr": ""}
            decoded, client_exit = qualification._decode_submitter_envelope(
                json.dumps(envelope).encode(), 0, os.getuid())
            qualification._require_expected_outcome("cpu-enforcement", decoded, client_exit, os.getuid())
        finally:
            listener.close()
            thread.join(timeout=2)
        self.assertFalse(thread.is_alive())

    def test_submitter_cli_structured_failure_exit_can_be_validated_without_socket_access(self):
        request = {"schema": 1, "request_id": "sandbox-independent", "invocation_id": "cpu-enforcement"}
        response = {"schema": 1, "outcome": "failed", "peer": {"uid": os.getuid()}}
        stdin = io.TextIOWrapper(io.BytesIO(json.dumps(request).encode()))
        received = {}

        def submit(path, *, socket_path, request_bytes):
            received.update(json.loads(request_bytes))
            return response

        with mock.patch.object(sys, "stdin", stdin), \
             mock.patch.object(authority_client, "submit", side_effect=submit), \
             mock.patch("builtins.print"):
            exit_code = authority_client.main(["-", "--socket", "/disposable/socket"])
        self.assertEqual(received, request)
        self.assertEqual(exit_code, 1)
        qualification._require_expected_outcome("cpu-enforcement", response, exit_code, os.getuid())

    def test_qualification_rejects_transport_refusal_and_wrong_expected_outcomes(self):
        response = {"schema": 1, "outcome": "completed", "peer": {"uid": os.getuid()}}
        with self.assertRaisesRegex(RuntimeError, "unexpected qualification result"):
            qualification._require_expected_outcome("cpu-enforcement", response, 0, os.getuid())
        refused = {"schema": 1, "status": "refused", "peer": {"uid": os.getuid()}}
        with self.assertRaisesRegex(RuntimeError, "refused the request"):
            qualification._require_expected_outcome("cpu-enforcement", refused, 1, os.getuid())
        with self.assertRaisesRegex(RuntimeError, "unexpected socket peer"):
            qualification._require_expected_outcome("identity-check", response, 0, os.getuid() + 1)

    def test_real_gate_qualification_workloads_replay_order_and_reject_bad_evidence(self):
        root = Path(self.tmp.name)
        ledger_root = root / "process-ledgers"
        ledger_root_patch = mock.patch.object(research_execution, "PROCESS_LEDGER_ROOT", ledger_root.resolve())
        ledger_root_patch.start()
        self.addCleanup(ledger_root_patch.stop)
        with mock.patch.dict(os.environ, {"GENETIK_RESEARCH_PROCESS_LEDGER_ROOT": str(ledger_root)}):
            frozen, protocol_sha, protocol = qualification._build_protocol(
                root, research_execution, pwd.getpwuid(os.getuid()),
                Path(research_execution.__file__).resolve())
        expected = {"cpu-enforcement": "cpu_limit", "wall-enforcement": "timed_out",
                    "identity-check": "completed"}
        ledger = Path(protocol["program_budget"]["ledger_dir"])

        # A valid genesis-only ledger must not pass as completed qualification.
        empty_result = research_execution.verify_program(frozen)
        empty_events = research_execution._read_process_ledger_events(ledger)
        with self.assertRaisesRegex(RuntimeError, "execution order"):
            qualification._require_complete_workload_replay(empty_result, empty_events, expected)

        for run_id, expected_status in expected.items():
            gate_env = os.environ.copy()
            gate_env["GENETIK_RESEARCH_PROCESS_LEDGER_ROOT"] = str(ledger_root.resolve())
            result = subprocess.run(
                [sys.executable, "-B", str(Path(research_execution.__file__).resolve()),
                 "run-program", "--protocol-dir", str(frozen), "--run-id", run_id],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=30, check=False,
                env=gate_env)
            self.assertIn(result.returncode, (0, 2), result.stderr)
            receipt = json.loads((frozen / "runs" / run_id / "receipt.json").read_text())
            self.assertEqual(receipt["status"], expected_status, result.stderr)
            self.assertEqual(result.returncode, 0 if expected_status == "completed" else 2,
                             result.stderr)

        result = research_execution.verify_program(frozen)
        events = research_execution._read_process_ledger_events(ledger)
        qualification._require_complete_workload_replay(result, events, expected)

        protected_program = root / "protected" / "program"
        protected_ledger = root / "protected" / "canonical-ledger"
        shutil.copytree(frozen, protected_program)
        shutil.copytree(ledger, protected_ledger)
        replay = research_execution.verify_program(
            frozen, ledger_snapshot=protected_ledger,
            path_remap=(frozen, protected_program))
        replay_events = research_execution._read_process_ledger_events(protected_ledger)
        qualification._require_complete_workload_replay(replay, replay_events, expected)

        capture = protected_program / "runs" / "identity-check" / "stdout.bin"
        original_capture = capture.read_bytes()
        capture.chmod(0o644)
        capture.write_bytes(original_capture + b"tampered")
        with self.assertRaisesRegex(research_execution.GateError, "captured stdout"):
            research_execution.verify_program(
                frozen, ledger_snapshot=protected_ledger,
                path_remap=(frozen, protected_program))

    def test_git_source_snapshot_uses_the_frozen_commit_and_read_only_modes(self):
        root = Path(self.tmp.name)
        repository = root / "source"
        repository.mkdir()
        subprocess.run(["git", "init", "-q", str(repository)], check=True)
        subprocess.run(["git", "-C", str(repository), "config", "user.name", "fixture"], check=True)
        subprocess.run(["git", "-C", str(repository), "config", "user.email", "fixture@example.invalid"], check=True)
        source_file = repository / "src" / "profile.py"
        source_file.parent.mkdir()
        source_file.write_text("print('frozen')\n")
        subprocess.run(["git", "-C", str(repository), "add", "src/profile.py"], check=True)
        subprocess.run(["git", "-C", str(repository), "commit", "-qm", "fixture"], check=True)
        commit = subprocess.run(["git", "-C", str(repository), "rev-parse", "HEAD"],
                                check=True, capture_output=True, text=True).stdout.strip()
        gate = root / "gate.py"
        gate.write_text("print('gate')\n")
        canonical_ledger = root / "canonical"
        canonical_ledger.mkdir()
        (canonical_ledger / "process-events.jsonl").write_text("{}\n")
        (canonical_ledger / "process-budget.json").write_text("{}\n")
        (canonical_ledger / "process-budget.lock").write_bytes(b"")
        program_dir = root / "program"
        program_dir.mkdir()
        package = {
            "schema": 1, "source_commit": commit,
            "artifacts": [
                {"id": "source", "path": str(source_file), "role": "source",
                 "sha256": authority.sha256_bytes(source_file.read_bytes())},
                {"id": "gate", "path": str(gate), "role": "execution-gate",
                 "sha256": authority.sha256_bytes(gate.read_bytes())}],
            "program_budget": {"ledger_dir": str(canonical_ledger), "program_id": "snapshot-test"},
            "phase_plan": [{"phase_id": "test", "run_ids": ["run-1"]}],
            "runs": [],
        }
        raw = authority.canonical_json(package)
        digest = authority.sha256_bytes(raw)
        (program_dir / "program.json").write_bytes(raw)
        (program_dir / "PROGRAM.sha256").write_text(f"{digest}  program.json\n")
        with mock.patch.object(authority, "require_protected_file", return_value=None):
            snapshot = authority_service._snapshot_protocol(
                program_dir, root / "state", digest, "a" * 64, ["src"])
        frozen_source = next((root / "state/snapshots" / digest / ("a" * 64) / "source-tree").rglob("profile.py"))
        self.assertEqual(frozen_source.read_text(), "print('frozen')\n")
        self.assertEqual(frozen_source.parent.stat().st_mode & 0o777, 0o555)
        self.assertEqual(snapshot.snapshot_program_directory.stat().st_mode & 0o777, 0o555)
        self.assertTrue(any(str(repository) in bind for bind in snapshot.bind_configuration),
                        snapshot.bind_configuration)
        self.assertEqual(snapshot.original_ledger_root, root)
        self.assertEqual(snapshot.canonical_ledger_directory, canonical_ledger)
        self.assertEqual(snapshot.protected_ledger_directory,
                         root / "state/canonical-ledgers/snapshot-test")
        self.assertTrue((snapshot.protected_ledger_directory / "process-events.jsonl").is_file())
        self.assertNotIn(root / "state", snapshot.gate_writable_paths)
        self.assertTrue(all(path.is_relative_to(root / "state") or path == program_dir
                            for path in snapshot.gate_writable_paths))

    def test_fixed_gate_driver_is_valid_python_and_runs_verification_before_admission(self):
        source = authority_service._gate_driver()
        compile(source, "<authority-gate-driver>", "exec")
        self.assertLess(source.index("verify-program"), source.index("run-program"))
        self.assertIn("e.get('run_id')==run_id", source)
        self.assertIn("GENETIK_RESEARCH_AUTHORITY_MODE", source)
        self.assertIn("genetik-worker", source)

    def test_socket_request_reserves_only_the_predeclared_invocation(self):
        root = Path(self.tmp.name)
        program_dir = root / "program"
        program_dir.mkdir(mode=0o700)
        fake_gate = root / "fake-gate.py"
        fake_gate.write_text("import sys\nprint('bounded fixture ran')\n")
        canonical_ledger = root / "canonical-ledger"
        canonical_ledger.mkdir()
        package = {"schema": 1, "artifacts": [
                       {"id": "gate", "path": str(fake_gate), "role": "execution-gate",
                        "sha256": authority.sha256_bytes(fake_gate.read_bytes())}],
                   "program_budget": {"ledger_dir": str(canonical_ledger),
                                      "program_id": "program-a"},
                   "phase_plan": [{"phase_id": "p", "run_ids": ["i-1"]}]}
        package_bytes = authority.canonical_json(package)
        (program_dir / "program.json").write_bytes(package_bytes)
        (program_dir / "PROGRAM.sha256").write_text(
            f"{authority.sha256_bytes(package_bytes)}  program.json\n")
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
            mock_result = {"returncode": 0, "reason": None,
                           "elapsed_seconds": 0.1, "cpu_seconds": 0.05,
                           "worker_cgroup_cpu_seconds": 0.04,
                           "authority_service_cpu_seconds": 0.01,
                           "output": b"bounded fixture prepared\n"}
            with (mock.patch.object(authority, "load_protected_policy", return_value=policy_value),
                  mock.patch.object(authority, "require_protected_file", return_value=None),
                  mock.patch.object(authority_service, "_is_root_authority", return_value=True),
                  mock.patch.object(authority_service, "_execute_gate", return_value=mock_result) as execute):
                result = authority_service.serve_connection(right, state_root=root / "state",
                                                           cpu_reader=lambda: 100)
            self.assertEqual(result["outcome"], "completed")
            self.assertIn("bounded fixture prepared", result["output"])
            self.assertEqual(result["authority_service_cpu_seconds"], 0.01)
            execute.assert_called_once()
            write_property = execute.call_args.kwargs["unit_properties"][0]
            self.assertTrue(write_property.startswith("--property=ReadWritePaths="))
            self.assertNotIn(str(root / "state"), write_property.split("=", 1)[1].split())
            self.assertNotIn(str(root / "state/accounting"), write_property)
            snapshots = list((root / "state/snapshots").glob("*/*/program"))
            self.assertEqual(len(snapshots), 1)
            self.assertEqual(snapshots[0].stat().st_mode & 0o777, 0o555)
            self.assertEqual((snapshots[0] / "runs").stat().st_mode & 0o777, 0o711)
            state = authority.replay_ledger(root / "state/accounting/program-a/events.jsonl", entry)
            self.assertEqual(state.invocations, 1)
            self.assertIsNone(state.pending)
        finally:
            left.close()
            right.close()

    def test_worker_identity_cannot_be_requested_by_an_unprivileged_gate(self):
        limits = {"max_address_space_bytes": 1024 * 1024,
                  "max_cpu_seconds": 1, "max_output_bytes": 1024,
                  "max_wall_seconds": 1}
        with mock.patch.dict(os.environ, {"GENETIK_RESEARCH_WORKER_UID": "1234",
                                          "GENETIK_RESEARCH_WORKER_GID": "1234"}), \
             self.assertRaisesRegex(RuntimeError, "caller-controlled"):
            bounded_process.run_bounded_process(
                [sys.executable, "-c", "pass"], b"", {}, Path.cwd(), limits)

    def test_privileged_worker_drop_sequence_is_explicit_but_not_kernel_qualification(self):
        limits = {"max_address_space_bytes": 1024 * 1024,
                  "max_cpu_seconds": 1, "max_output_bytes": 1024,
                  "max_wall_seconds": 1, "authority_worker_uid": 1234,
                  "authority_worker_gid": 1234}
        fake_libc = mock.Mock()
        fake_libc.prctl.return_value = 0
        with (mock.patch.object(bounded_process.os, "geteuid", return_value=0),
              mock.patch.object(bounded_process.os, "setgroups") as setgroups,
              mock.patch.object(bounded_process.os, "setgid") as setgid,
              mock.patch.object(bounded_process.os, "setuid") as setuid,
              mock.patch.object(bounded_process.resource, "setrlimit"),
              mock.patch.object(bounded_process.ctypes, "CDLL", return_value=fake_libc)):
            bounded_process._set_child_limits(limits)
        setgroups.assert_called_once_with([])
        setgid.assert_called_once_with(1234)
        setuid.assert_called_once_with(1234)
        fake_libc.prctl.assert_called_once_with(38, 1, 0, 0, 0)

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

    def test_service_recovers_only_a_proven_absent_transient_unit(self):
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        entry = delegation(
            deadline_boot_id=boot,
            deadline_boottime_ns=time.clock_gettime_ns(time.CLOCK_BOOTTIME) + 60_000_000_000)
        authority.reserve_invocation(self.ledger, self.lock, entry,
                                     invocation_id="i-1", boot_id=boot,
                                     boottime_ns=time.clock_gettime_ns(time.CLOCK_BOOTTIME))
        with mock.patch.object(authority_service, "_unit_processes",
                               return_value=("absent", [])):
            recovered = authority_service._recover_interrupted_reservation(
                self.ledger, self.lock, entry)
        self.assertEqual(recovered, "i-1")
        state = authority.replay_ledger(self.ledger, entry)
        self.assertIsNone(state.pending)
        self.assertEqual(state.invocations, 1)

    def test_service_refuses_interrupted_unit_without_provable_descendant_cleanup(self):
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        entry = delegation(
            deadline_boot_id=boot,
            deadline_boottime_ns=time.clock_gettime_ns(time.CLOCK_BOOTTIME) + 60_000_000_000)
        authority.reserve_invocation(self.ledger, self.lock, entry,
                                     invocation_id="i-1", boot_id=boot,
                                     boottime_ns=time.clock_gettime_ns(time.CLOCK_BOOTTIME))
        with mock.patch.object(authority_service, "_unit_processes",
                               return_value=("unknown", [43210])):
            with self.assertRaisesRegex(authority.AuthorityError, "without a readable systemd unit"):
                authority_service._recover_interrupted_reservation(
                    self.ledger, self.lock, entry)
        self.assertEqual(authority.replay_ledger(self.ledger, entry).pending, "i-1")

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
        self.reserve("i-1")
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-1", outcome="completed",
                                    measured_cpu_seconds=1, measured_elapsed_seconds=1)
        self.reserve("i-2")
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-2", outcome="completed",
                                    measured_cpu_seconds=1, measured_elapsed_seconds=1)
        self.reserve("m-1")
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="m-1", outcome="completed",
                                    measured_cpu_seconds=3, measured_elapsed_seconds=4)
        with self.assertRaisesRegex(authority.AuthorityError, "duplicate|measurements have started"):
            self.activate("corr-1", authority.replay_ledger(
                self.ledger, self.delegation).head)

    def test_out_of_order_and_failed_qualification_block_measurement(self):
        with self.assertRaisesRegex(authority.AuthorityError, "out of order"):
            self.reserve("m-1")
        self.reserve("i-1")
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-1", outcome="failed",
                                    measured_cpu_seconds=1, measured_elapsed_seconds=1)
        self.reserve("i-2")
        authority.finish_invocation(self.ledger, self.lock, self.delegation,
                                    invocation_id="i-2", outcome="completed",
                                    measured_cpu_seconds=1, measured_elapsed_seconds=1)
        with self.assertRaisesRegex(authority.AuthorityError, "every prior planned invocation"):
            self.reserve("m-1")

    def test_stale_correction_and_duplicate_invocation_refuse(self):
        with self.assertRaisesRegex(authority.AuthorityError, "stale"):
            self.activate("corr-1", "4" * 64, bound_head=authority.ZERO_HASH)
        with self.assertRaisesRegex(authority.AuthorityError, "blocked until"):
            self.reserve()

    def test_interrupted_correction_activation_remains_charged_and_restart_safe(self):
        recovered = dict(self.delegation, protocol_sha256=SUCCESSOR, recovery={
            "schema": 1, "correction_id": "corr-1",
            "predecessor_protocol_dir": "/protected/predecessor",
            "predecessor_protocol_sha256": PROTO,
            "predecessor_ledger_head": authority.ZERO_HASH,
            "failed_receipt_sha256": RECEIPT,
            "predecessor_outputs_sha256": OUTPUTS,
            "correction_spec_path": "/protected/spec.json",
            "correction_spec_sha256": SPEC,
            "authorization_path": "/protected/authorization.json",
            "authorization_sha256": REVIEW_DECISION,
            "review_decision_path": "/protected/review.json",
            "review_decision_sha256": REVIEW_DECISION,
            "review_events_path": "/protected/review.jsonl",
            "review_events_sha256": REVIEW_EVENTS,
            "activation_cpu_seconds": 10.0,
            "activation_elapsed_seconds": 20.0,
            "activation_attempts": 2,
        })
        head = authority.reserve_correction_activation(
            self.ledger, self.lock, recovered, correction_id="corr-1",
            expected_head=authority.ZERO_HASH)
        interrupted = authority.replay_ledger(self.ledger, recovered)
        self.assertEqual(interrupted.activation_pending, "corr-1")
        self.assertEqual(interrupted.activation_reservation_head, head)
        self.assertEqual(interrupted.cpu_reserved_seconds, 10.0)
        self.assertEqual(interrupted.elapsed_reserved_seconds, 20.0)
        authority.mark_correction_activation_started(
            self.ledger, self.lock, recovered, correction_id="corr-1")
        first_unit = "genetik-research-correction-corr-1-a1.service"
        authority.begin_correction_activation_attempt(
            self.ledger, self.lock, recovered, correction_id="corr-1",
            attempt_id="corr-1-1", unit=first_unit,
            cpu_cap_seconds=5.0, elapsed_cap_seconds=10.0)
        interrupted = authority.replay_ledger(self.ledger, recovered)
        self.assertTrue(interrupted.activation_started)
        self.assertEqual(interrupted.activation_attempt_pending, "corr-1-1")
        self.assertEqual(interrupted.activation_attempt_unit, first_unit)
        with self.assertRaisesRegex(authority.AuthorityError, "already started"):
            authority.mark_correction_activation_started(
                self.ledger, self.lock, recovered, correction_id="corr-1")
        self.assertEqual(authority.reserve_correction_activation(
            self.ledger, self.lock, recovered, correction_id="corr-1",
            expected_head=interrupted.head), head)
        authority.finish_correction_activation_attempt(
            self.ledger, self.lock, recovered, attempt_id="corr-1-1", unit=first_unit,
            charged_cpu_seconds=5.0, charged_elapsed_seconds=10.0,
            outcome="interrupted-conservative-recovery")
        state = authority.replay_ledger(self.ledger, recovered)
        self.assertEqual(state.activation_used_cpu_seconds, 5.0)
        self.assertEqual(state.activation_used_elapsed_seconds, 10.0)
        second_unit = "genetik-research-correction-corr-1-a2.service"
        authority.begin_correction_activation_attempt(
            self.ledger, self.lock, recovered, correction_id="corr-1",
            attempt_id="corr-1-2", unit=second_unit,
            cpu_cap_seconds=5.0, elapsed_cap_seconds=10.0)
        authority.finish_correction_activation_attempt(
            self.ledger, self.lock, recovered, attempt_id="corr-1-2", unit=second_unit,
            charged_cpu_seconds=1.0, charged_elapsed_seconds=2.0, outcome="success")
        state = authority.replay_ledger(self.ledger, recovered)
        self.assertEqual(state.activation_attempt_count, 2)
        self.assertEqual(state.activation_used_cpu_seconds, 6.0)
        self.assertEqual(state.activation_used_elapsed_seconds, 12.0)
        with self.assertRaisesRegex(authority.AuthorityError, "no available bounded attempt"):
            authority.begin_correction_activation_attempt(
                self.ledger, self.lock, recovered, correction_id="corr-1",
                attempt_id="corr-1-3", unit="genetik-research-correction-corr-1-a3.service",
                cpu_cap_seconds=1.0, elapsed_cap_seconds=1.0)
        with self.assertRaisesRegex(authority.AuthorityError, "blocked until"):
            authority.reserve_invocation(self.ledger, self.lock, recovered,
                                         invocation_id="i-1", boot_id=BOOT,
                                         boottime_ns=100)

    def test_interrupted_activation_reconciliation_charges_unknown_attempt_once(self):
        recovered = dict(self.delegation, protocol_sha256=SUCCESSOR, recovery={
            "schema": 1, "correction_id": "corr-retry",
            "predecessor_protocol_dir": "/protected/predecessor",
            "predecessor_protocol_sha256": PROTO,
            "predecessor_ledger_head": authority.ZERO_HASH,
            "failed_receipt_sha256": RECEIPT,
            "predecessor_outputs_sha256": OUTPUTS,
            "correction_spec_path": "/protected/spec.json",
            "correction_spec_sha256": SPEC,
            "authorization_path": "/protected/authorization.json",
            "authorization_sha256": REVIEW_DECISION,
            "review_decision_path": "/protected/review.json",
            "review_decision_sha256": REVIEW_DECISION,
            "review_events_path": "/protected/review.jsonl",
            "review_events_sha256": REVIEW_EVENTS,
            "activation_cpu_seconds": 10.0,
            "activation_elapsed_seconds": 20.0,
            "activation_attempts": 2,
        })
        authority.reserve_correction_activation(
            self.ledger, self.lock, recovered, correction_id="corr-retry",
            expected_head=authority.ZERO_HASH)
        authority.mark_correction_activation_started(
            self.ledger, self.lock, recovered, correction_id="corr-retry")
        unit = "genetik-research-correction-attempt-recovery.service"
        attempt = "corr-retry-1"
        authority.begin_correction_activation_attempt(
            self.ledger, self.lock, recovered, correction_id="corr-retry",
            attempt_id=attempt, unit=unit, cpu_cap_seconds=5, elapsed_cap_seconds=10)
        state = authority.replay_ledger(self.ledger, recovered)
        with (mock.patch.object(authority_service, "_systemd_unit_load_and_active",
                                return_value=("loaded", "inactive")),
              mock.patch.object(authority_service, "_systemd_cpu_usec", return_value=2_000_000)):
            state = authority_service._close_interrupted_activation_attempt(
                self.ledger, self.lock, recovered, state, cpu_reader=lambda: 0)
        self.assertEqual(state.activation_attempt_count, 1)
        self.assertIsNone(state.activation_attempt_pending)
        self.assertEqual(state.activation_used_cpu_seconds, 2)
        second = "genetik-research-correction-attempt-recovery-2.service"
        authority.begin_correction_activation_attempt(
            self.ledger, self.lock, recovered, correction_id="corr-retry",
            attempt_id="corr-retry-2", unit=second,
            cpu_cap_seconds=8, elapsed_cap_seconds=15)
        self.assertEqual(authority.replay_ledger(self.ledger, recovered).activation_attempt_count, 2)

    def test_interrupted_activation_waits_for_live_unit_before_retry(self):
        recovered = dict(self.delegation, protocol_sha256=SUCCESSOR, recovery={
            "schema": 1, "correction_id": "corr-live",
            "predecessor_protocol_dir": "/protected/predecessor",
            "predecessor_protocol_sha256": PROTO,
            "predecessor_ledger_head": authority.ZERO_HASH,
            "failed_receipt_sha256": RECEIPT,
            "predecessor_outputs_sha256": OUTPUTS,
            "correction_spec_path": "/protected/spec.json",
            "correction_spec_sha256": SPEC,
            "authorization_path": "/protected/authorization.json",
            "authorization_sha256": REVIEW_DECISION,
            "review_decision_path": "/protected/review.json",
            "review_decision_sha256": REVIEW_DECISION,
            "review_events_path": "/protected/review.jsonl",
            "review_events_sha256": REVIEW_EVENTS,
            "activation_cpu_seconds": 10.0,
            "activation_elapsed_seconds": 20.0,
            "activation_attempts": 2,
        })
        authority.reserve_correction_activation(
            self.ledger, self.lock, recovered, correction_id="corr-live",
            expected_head=authority.ZERO_HASH)
        authority.mark_correction_activation_started(
            self.ledger, self.lock, recovered, correction_id="corr-live")
        unit = "genetik-research-correction-still-live.service"
        authority.begin_correction_activation_attempt(
            self.ledger, self.lock, recovered, correction_id="corr-live",
            attempt_id="corr-live-1", unit=unit,
            cpu_cap_seconds=5, elapsed_cap_seconds=10)
        state = authority.replay_ledger(self.ledger, recovered)
        with mock.patch.object(authority_service, "_systemd_unit_load_and_active",
                               return_value=("loaded", "active")):
            with self.assertRaisesRegex(authority.AuthorityError, "remains active"):
                authority_service._close_interrupted_activation_attempt(
                    self.ledger, self.lock, recovered, state, cpu_reader=lambda: 0)
        self.assertEqual(authority.replay_ledger(self.ledger, recovered).activation_attempt_pending,
                         "corr-live-1")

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
