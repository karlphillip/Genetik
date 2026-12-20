"""Offline qualification with real Git objects, a simulated CLI and no network."""

import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
import check_evidence
import engineering as eng
import engineering_hosted as hosted
import research_execution as research_gate
from research_pipeline import descriptor_digest, expand_argv


def git(cwd, *args):
    return eng.git(cwd, *args)


def save(repo, message):
    git(repo, "add", "-A")
    git(repo, "commit", "-m", message)
    return git(repo, "rev-parse", "HEAD")


class Repository(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.email", "test@example.invalid")
        git(self.repo, "config", "user.name", "Test")
        (self.repo / "file").write_text("original")
        (self.repo / ".gitignore").write_text("out/\n")
        self.base = save(self.repo, "initial")
        git(self.root, "clone", "--bare", str(self.repo), "remote.git")
        git(self.repo, "remote", "add", "origin", str(self.root / "remote.git"))


class Evidence(Repository):
    def setUp(self):
        super().setUp()
        self.archive = self.repo / "research/sample"
        self.archive.mkdir(parents=True)
        self.name = "research/sample/EVIDENCE.SHA256"
        self.manifest = self.repo / self.name
        self.payload = self.archive / "sample.txt"
        self.payload.write_text("test")
        self.digest = hashlib.sha256(b"test").hexdigest()
        self.manifest.write_text(self.digest + "  ./sample.txt\n")
        self.first = save(self.repo, "evidence")

    def test_committed_bytes_only(self):
        self.payload.write_text("new")
        self.assertEqual(check_evidence.verify(self.repo, base=self.base), (1, []))
        save(self.repo, "stale hash")
        self.assertIn("mismatch", check_evidence.verify(self.repo, base=self.first)[1][0])
        self.assertEqual(check_evidence.verify(self.repo), (1, []))

    def test_repository_relative_and_pinned(self):
        self.manifest.write_text(self.digest + "  research/sample/sample.txt\n" +
                                 hashlib.sha256(b"original").hexdigest() + "  file\n")
        rev = save(self.repo, "include shared dependency")
        (self.repo / "file").write_text("later")
        save(self.repo, "change shared file")
        self.assertEqual(check_evidence.verify(self.repo), (2, []))
        self.assertEqual(check_evidence.verify(self.repo, base=rev), (0, []))
        self.assertTrue(check_evidence.verify(self.repo, manifest=self.name)[1])

    def test_removed_manifest(self):
        self.manifest.unlink()
        save(self.repo, "dropped")
        self.assertIn("removed", check_evidence.verify(self.repo, base=self.first)[1][0])

    def test_missing_and_symlink(self):
        self.payload.unlink()
        self.payload.symlink_to("../../file")
        self.manifest.write_text(self.digest + "  sample.txt\n" + self.digest + "  __pycache__/missing.pyc\n")
        save(self.repo, "unreproducible")
        self.assertEqual(len(check_evidence.verify(self.repo, base=self.first)[1]), 2)

    def test_unsafe_duplicate_empty_and_malformed(self):
        for name in ("../secrets", "/tmp/file", "test\\file", "a//b", "."):
            with self.assertRaises(ValueError):
                check_evidence.entries(self.name, f"{self.digest}  {name}".encode())
        for data in (b"", b"bad", (f"{self.digest}  sample.txt\n" * 2).encode()):
            with self.assertRaises(ValueError):
                check_evidence.entries(self.name, data)


FAKE = r'''#!/usr/bin/env python3
import json, os, re, shlex, subprocess, sys
from pathlib import Path
prompt = sys.stdin.read()
out = Path(sys.argv[sys.argv.index("--output-last-message") + 1])
mode = sys.argv[sys.argv.index("--sandbox") + 1]
scenario = os.environ.get("SCENARIO")
if scenario == "crash":
    sys.exit(12)
if scenario == "invalid":
    out.write_text("{}")
    sys.exit(0)
if mode == "workspace-write":
    assert "--ephemeral" in sys.argv
    path = Path("file")
    if scenario == "scope":
        Path("other").write_text("unexpected")
    if scenario == "oscillate" and path.read_text() != "original":
        path.write_text("original")
    elif scenario == "repeat":
        path.write_text(path.read_text() + "x")
    elif scenario != "noop":
        path.write_text("fixed" if "returned 1" in prompt else "first")
    decision, evidence = "edited", "private developer opinion"
else:
    assert mode == "read-only" and "private developer opinion" not in prompt
    decision = "pass"
    print("diagnostic", file=sys.stderr)
    if scenario == "empty" or (scenario == "recover" and "no command events" not in prompt):
        decision = "blocked"
    elif scenario not in ("blindpass", "blindrepair"):
        command = re.search(r"^git --no-pager diff .*", prompt, re.M)[0]
        if scenario == "unrelated":
            command = "git status"
        if scenario == "stale":
            command = command.rsplit(" ", 1)[0] + " HEAD"
        proc = subprocess.run(shlex.split(command), capture_output=True, text=True, check=True)
        item = dict(type="command_execution", command="/bin/bash -lc " + shlex.quote(command),
                    exit_code=0, status="completed", aggregated_output=proc.stdout)
        if scenario == "failed":
            item.update(exit_code=1, status="failed")
        if scenario == "emptydiff":
            item.update(aggregated_output="")
        if scenario == "malformed":
            print("broken")
        if scenario == "started":
            print(json.dumps(dict(type="item.started", item=dict(type="command_execution"))))
        else:
            print(json.dumps(dict(type="item.completed", item=item)))
        if scenario == "substantive":
            decision = "blocked"
    if scenario == "blindrepair":
        decision = "repair"
    if scenario == "review" and Path("file").read_text().startswith("first"):
        decision = "repair"
    if scenario == "mutate":
        Path("file").write_text("sneaky")
    evidence = "counterexample returned 1" if decision == "repair" else "checked"
    if scenario == "empty":
        evidence = "sandbox startup failed before command event"
if scenario != "incomplete":
    print(json.dumps(dict(type="turn.completed", usage=dict(
        input_tokens=103, cached_input_tokens=80, output_tokens=7))))
out.write_text(json.dumps(dict(decision=decision, evidence=evidence, compatible=True)))
'''


class Workflow(Repository):
    def setUp(self):
        super().setUp()
        fake = self.root / "codex"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        env = patch.dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"], SCENARIO="")
        env.start()
        self.addCleanup(env.stop)
        self.queue = eng.Queue(self.repo)
        self.addCleanup(self.queue.db.close)
        self.spec = dict(title="Repair a file", kind="maintenance", objective="edit file",
                         paths=["file"], acceptance="fixed", checks=[[sys.executable, "-c",
                         "from pathlib import Path; assert Path('file').read_text() == 'fixed'"]])

    def task(self, scenario="", simple=False, name="demo"):
        os.environ["SCENARIO"] = scenario
        if simple:
            self.spec["checks"] = [[sys.executable, "-c", "print('ok')"]]
        self.queue.add(name, self.spec)
        return self.queue.run(name)

    def test_failed_check_repair_resume_and_review(self):
        task = self.task()
        self.assertEqual((task["state"], task["round"]), ("ready", 2), task)
        self.assertEqual(task["reviewed"], task["tested"])
        self.assertEqual(task["tested"], task["head"])
        self.assertEqual((Path(task["path"]) / "file").read_text(), "fixed")
        self.assertEqual((self.repo / "file").read_text(), "original")
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), self.base)
        self.assertEqual(git(self.repo, "ls-remote", "--heads", "origin").count("refs/heads/"), 1)
        restarted = eng.Queue(self.repo)
        self.addCleanup(restarted.db.close)
        self.assertEqual(restarted.run("demo"), task)
        self.assertFalse(any(t["state"] == "running" for t in restarted.tasks()))

    def test_independent_reviewer_rejects(self):
        task = self.task("review", simple=True)
        self.assertEqual((task["state"], task["round"]), ("ready", 2))
        self.assertIn("counterexample", task["feedback"])

    def test_no_commands_retries_once_on_same_tested_candidate(self):
        task = self.task("recover", simple=True)
        self.assertEqual(task["state"], "ready", task)
        self.assertEqual(task["head"], task["tested"])
        self.assertEqual(task["head"], task["reviewed"])
        self.assertEqual(task["head"], task["inspection_retry"])
        metrics = self.queue.metrics()["demo"]
        self.assertEqual(metrics["actions"], dict(queued=1, develop=1, verify=1, review=2))
        self.assertEqual(metrics["activity"]["review"], dict(
            invocations=2, inspected=1, commands=1, missing_usage=0,
            input_tokens=206, cached_input_tokens=160, output_tokens=14))
        self.assertEqual(metrics["activity"]["develop"]["input_tokens"], 103)
        self.assertTrue((Path(task["log"]) / "activity.json").is_file())
        self.assertIn("diagnostic", (Path(task["log"]) / "codex.stderr").read_text())

    def test_no_commands_never_grants_pass_or_repair(self):
        for scenario in ("empty", "blindpass", "blindrepair"):
            with self.subTest(scenario=scenario):
                task = self.task(scenario, simple=True, name=scenario)
                self.assertEqual(task["state"], "blocked")
                self.assertIn("no command events after review retry", task["detail"])
                if scenario == "empty":
                    self.assertIn("sandbox startup failed", task["detail"])
                self.assertEqual(task["round"], 1)
                self.assertNotIn("reviewed", task)
                self.assertEqual(self.queue.metrics()[scenario]["actions"]["review"], 2)

    def test_silent_command_failure_keeps_decision_unverified(self):
        log = self.root / "no-events.jsonl"
        log.write_text('\n'.join(json.dumps(event) for event in [
            {"type": "thread.started", "thread_id": "test"},
            {"type": "turn.started"},
            {"type": "item.completed", "item": {"type": "agent_message",
                                               "text": "diff --git a/file b/file"}},
            {"type": "turn.completed", "usage": {"input_tokens": 112, "cached_input_tokens": 8,
                                                 "output_tokens": 22, "reasoning_output_tokens": 0}},
        ]))
        summary = eng.events.summarize(log, "git diff")
        self.assertTrue(summary["completed"])
        self.assertFalse(summary["command_event"])
        self.assertFalse(summary["inspected"])
        self.assertEqual(summary["usage"]["input_tokens"], 112)

    def test_unverified_review_events_stop_without_automatic_retry(self):
        for scenario in ("unrelated", "stale", "failed", "emptydiff", "incomplete", "malformed",
                         "started", "substantive"):
            with self.subTest(scenario=scenario):
                task = self.task(scenario, simple=True, name=scenario)
                self.assertEqual(task["state"], "blocked")
                self.assertNotIn("reviewed", task)
                self.assertEqual(self.queue.metrics()[scenario]["actions"]["review"], 1)

    def test_cli_failure_is_not_an_empty_review(self):
        self.spec["checks"] = [[sys.executable, "-c", "print(1)"]]
        task = self.queue.add("broken", self.spec)
        for _ in range(3):
            self.queue.step(task)
        self.assertEqual(task["state"], "review")
        os.environ["SCENARIO"] = "crash"
        task = self.queue.run("broken")
        self.assertEqual(task["state"], "blocked")
        self.assertIn("Codex exit 12", task["detail"])
        self.assertEqual(task["activity"]["review"]["missing_usage"], 1)
        self.assertEqual(task["activity"]["review"]["invocations"], 1)

    def test_diff_evidence_requires_the_standalone_command(self):
        command = eng.events.diff_command(dict(base="a" * 40, head="b" * 40))
        for wrapper in (command, "/bin/bash -lc '" + command + "'", 'sh -c "' + command + '"'):
            self.assertTrue(eng.events.matches(wrapper, command))
        for other in (command + " | head", "/bin/sh -c '" + command + " > /dev/null'",
                      "echo " + command, "git diff", command + " --stat", None):
            self.assertFalse(eng.events.matches(other, command))

    def test_round_grant_preserves_published_task_and_requalifies(self):
        self.spec["rounds"] = 2
        task = self.task(simple=True)
        old = task["head"]
        git(self.repo, "push", "origin", old + ":refs/heads/" + task["branch"])
        with patch.object(hosted, "publish", return_value=125):
            self.queue.approval(task, "publish", old)
        with patch.object(hosted, "inspect", return_value=("qualified", "clear")):
            task = self.queue.run("demo")
        self.queue.control(task, "revise", "new evidence")
        os.environ["SCENARIO"] = "repeat"
        self.queue.step(task)
        self.queue.step(task)
        os.environ["SCENARIO"] = "review"
        self.queue.step(task)
        self.assertEqual(task["state"], "blocked", task)
        head = task["head"]
        with self.assertRaises(ValueError):
            self.queue.control(task, "retry")
        cli = [sys.executable, "-B", str(Path(eng.__file__).resolve()), "continue-repair",
               "demo", "--head", head, "--rounds", "1", "address review finding"]
        subprocess.run(cli, cwd=self.repo, check=True, capture_output=True)
        self.assertNotEqual(subprocess.run(cli, cwd=self.repo, capture_output=True).returncode, 0)
        continued = self.queue.load("demo")
        self.assertEqual(continued["round"], 2)
        self.assertEqual(continued["spec"]["rounds"], 3)
        self.assertEqual(continued["seconds"], task["seconds"])
        self.assertEqual(continued["spec"]["minutes"], task["spec"]["minutes"])
        self.assertIn("counterexample", continued["feedback"])
        final = self.queue.run("demo")
        self.assertEqual(final["state"], "ready", final)
        self.assertEqual(final["pr"], 125)
        self.assertEqual(final["published"], old)
        self.assertEqual(final["head"], final["tested"])
        self.assertEqual(final["head"], final["reviewed"])
        self.assertNotEqual(final["head"], head)
        git(self.repo, "merge-base", "--is-ancestor", head, final["head"])
        self.assertNotIn("qualified_base", final)
        self.assertEqual(git(self.repo, "ls-remote", "--heads", "origin", final["branch"]).split()[0], old)

    def test_round_grant_refuses_stale_or_unsafe_requests(self):
        self.spec["rounds"] = 1
        task = self.task()
        self.assertEqual(task["state"], "blocked")
        head = task["head"]
        dirty = Path(task["path"]) / "extra"
        dirty.write_text("keep")
        with self.assertRaisesRegex(ValueError, "unexpected worktree edits"):
            self.queue.continue_repair(task, head, 1, "fix")
        self.assertEqual(dirty.read_text(), "keep")
        dirty.unlink()
        for sha, extra, reason in [(self.base, 1, "wrong head"), (head, 0, "none"),
                                   (head, -1, "negative"), (head, 1, " ")]:
            with self.assertRaises(ValueError):
                self.queue.continue_repair(task, sha, extra, reason)
        for override in [dict(seconds=5400), dict(action="publish"), dict(action="program"),
                         dict(published=head), dict(pending_repair=None)]:
            with self.assertRaises(ValueError):
                self.queue.continue_repair(dict(task, **override), head, 1, "fix")
        git(self.repo, "push", "origin", head + ":refs/heads/main")
        with self.assertRaisesRegex(ValueError, "main advanced"):
            self.queue.continue_repair(task, head, 1, "fix")
        self.assertEqual(self.queue.load("demo"), task)

    def test_stop_conditions(self):
        for scenario, reason in [("noop", "no progress"), ("invalid", "invalid agent"),
                                 ("crash", "exit 12"), ("scope", "outside approved"),
                                 ("repeat", "repeated finding"), ("oscillate", "oscillation"),
                                 ("mutate", "unexpected worktree edits")]:
            with self.subTest(scenario=scenario):
                task = self.task(scenario, name=scenario)
                self.assertEqual(task["state"], "blocked")
                self.assertIn(reason, task["detail"])

    def test_empty_suite(self):
        self.spec.update(checks=[[sys.executable, "-c", "print('Ran 0 tests in 0s')"]], rounds=1)
        task = self.task()
        self.assertEqual(task["state"], "blocked")
        self.assertIn("no tests", task["detail"])

    def test_empty_suite_before_long_diagnostics(self):
        check = "print('Ran 0 tests in 0s'); print('x' * 8192)"
        self.spec.update(checks=[[sys.executable, "-c", check]], rounds=1)
        task = self.task()
        self.assertEqual(task["state"], "blocked")
        self.assertIn("no tests", task["detail"])

    def test_pause_resume_and_interruption(self):
        paused = self.queue.add("hold", self.spec, paused=True)
        self.assertIsNone(self.queue.run())
        self.queue.control(paused, "resume")
        self.queue.step(paused)
        self.queue.start(paused, "develop")
        self.queue.recover()
        self.assertIsNone(self.queue.run())
        task = self.queue.load("hold")
        self.assertEqual(task["state"], "interrupted")
        self.assertEqual(task["round"], 1)
        self.queue.control(task, "retry")
        self.assertEqual(self.queue.run()["state"], "ready")

    def test_dirty_interruption_never_replayed(self):
        task = self.queue.add("example", self.spec)
        self.queue.step(task)
        self.queue.start(task, "develop")
        (Path(task["path"]) / "file").write_text("uncommitted")
        self.queue.recover()
        with self.assertRaises(ValueError):
            self.queue.control(self.queue.load(task["id"]), "retry")

    def test_main_drift(self):
        task = self.queue.add("drift", self.spec)
        self.queue.step(task)
        (self.repo / "new").write_text("new")
        save(self.repo, "advance")
        git(self.repo, "push", "origin", "main")
        task = self.queue.run()
        self.assertEqual(task["state"], "blocked")
        self.assertIn("main advanced", task["detail"])

    def test_explicit_approval_exact_head_and_merge(self):
        task = self.task()
        with patch.object(hosted, "publish", return_value=7) as publish:
            with self.assertRaises(ValueError):
                self.queue.approval(task, "publish", self.base)
            publish.assert_not_called()
            self.queue.approval(task, "publish", task["head"])
            self.assertEqual(task["state"], "ci")
        with patch.object(hosted, "inspect", return_value=("qualified", "clear")):
            task = self.queue.run("demo")
        self.assertEqual(task["state"], "qualified")
        with patch.object(hosted, "merge") as merge:
            with self.assertRaises(ValueError):
                self.queue.approval(task, "merge", self.base)
            merge.assert_not_called()
            git(self.repo, "merge", "--no-ff", task["head"], "-m", "approved merge")
            git(self.repo, "push", "origin", "main")
            self.assertEqual(eng.integrated(task, git(self.repo, "rev-parse", "HEAD"))[0], "integrated")

    def test_input_rejection(self):
        for change in ({"rounds": True}, {"checks": []}, {"paths": ["../root"]},
                       {"kind": "research-plan"}, {"publish": True}, {"checks": ["sh"]}):
            with self.assertRaises(ValueError):
                eng.validate(dict(self.spec, **change))

    def test_timeout(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            eng.execute(self.root, [sys.executable, "-c", "import time; time.sleep(20)"],
                        self.root / "timeout.log", 0.1)


    def test_interrupted_publication_never_automatically_repeats(self):
        task = self.task()
        with patch.object(hosted, "publish", side_effect=ValueError("ambiguous response")) as publish:
            self.queue.approval(task, "publish", task["head"])
            self.assertEqual(task["state"], "interrupted")
            self.assertIsNone(self.queue.run())
            with self.assertRaises(ValueError):
                self.queue.control(task, "retry")
            publish.assert_called_once()

    def test_hosted_repair_needs_fresh_approval(self):
        task = self.task(simple=True)
        old = task["head"]
        with patch.object(hosted, "publish", return_value=7) as publish:
            self.queue.approval(task, "publish", old)
            with patch.object(hosted, "inspect", return_value=("failed", "test returned 1")):
                task = self.queue.run("demo")
            self.assertEqual(task["state"], "ready")
            self.assertNotEqual(old, task["head"])
            self.assertEqual(self.queue.metrics()["demo"]["repairs"], 1)
            with self.assertRaises(ValueError):
                self.queue.approval(task, "publish", old)
            publish.assert_called_once()

    def test_waiting_ci_does_not_starve_queue(self):
        task = self.task(simple=True)
        with patch.object(hosted, "publish", return_value=7):
            self.queue.approval(task, "publish", task["head"])
        self.queue.add("second", self.spec)
        with patch.object(hosted, "inspect", return_value=("waiting", "pending")):
            self.assertEqual(self.queue.run()["state"], "ci")
            self.assertEqual(self.queue.run()["id"], "second")

    def test_cli_lock_and_persistent_pause(self):
        path = self.root / "spec.json"
        path.write_text(json.dumps(self.spec))
        cli = [sys.executable, "-B", str(Path(eng.__file__).resolve())]
        subprocess.run(cli + ["add", "hold", str(path), "--paused"], cwd=self.repo,
                       check=True, capture_output=True)
        with (self.queue.home / "lock").open("a") as lock:
            eng.fcntl.flock(lock, eng.fcntl.LOCK_EX)
            outcome = subprocess.run(cli + ["run"], cwd=self.repo, capture_output=True)
            self.assertNotEqual(outcome.returncode, 0)
            self.assertIn(b"another coordinator holds the queue lock", outcome.stderr)
            status = subprocess.check_output(cli + ["status", "hold"], cwd=self.repo)
            self.assertEqual(json.loads(status)["state"], "paused")
        self.assertIsNone(self.queue.run())

    def test_cpp_scope_adds_release_and_ctest(self):
        self.spec["paths"] = ["source.cpp"]
        task = self.queue.add("cpp", self.spec)
        self.queue.step(task)
        path = Path(task["path"])
        (path / "source.cpp").write_text("int answer() { return 42; }\n")
        eng.commit_edits(task)
        seen = []

        def observe(cwd, args, log, timeout):
            log.touch()
            seen.append(args)
            return 0

        with patch.object(eng, "execute", observe):
            task["deadline"] = eng.time.time() + 60
            self.assertIsNone(eng.verify(task, self.root))
        self.assertEqual([cmd[0] for cmd in seen[-3:]], ["cmake", "cmake", "ctest"])
        self.assertIn("--no-tests=error", seen[-1])


class Program(Repository):
    def setUp(self):
        super().setUp()
        import engineering_program as program
        self.queue = eng.Queue(self.repo)
        self.addCleanup(self.queue.db.close)
        self.digest = "a" * 64
        self.verified = dict(protocol_sha256=self.digest, status="valid", receipts=[])
        self.config = dict(pipeline_descriptor={"stages": {}}, runs=[
            dict(run_id="a", phase_id="campaign"), dict(run_id="b", phase_id="verification")])
        self.canonical_json = program.gate.canonical_json
        self.gate = patch.object(program, "gate").start()
        self.gate.canonical_json = self.canonical_json
        self.addCleanup(patch.stopall)
        self.gate.read_frozen_program.return_value = (dict(source_commit=self.base), self.config, self.digest)
        self.gate.verify_program.side_effect = lambda _: copy.deepcopy(self.verified)

    def plan(self, ids):
        return self.queue.program("batch", self.root, self.digest, ids)

    def test_run_memory_override_is_opt_in_and_bounded_by_frozen_program_cap(self):
        default = {"max_address_space_bytes": 512 * 1024 * 1024}
        run = {"run_id": "ordinary"}
        self.assertEqual(research_gate._effective_run_address_space_limit(run, default),
                         512 * 1024 * 1024)
        large_cap = {**default, "max_run_address_space_bytes": 4 * 1024 * 1024 * 1024}
        self.assertEqual(research_gate._effective_run_address_space_limit(
            {"run_id": "pysr", "max_address_space_bytes": 4 * 1024 * 1024 * 1024},
            large_cap), 4 * 1024 * 1024 * 1024)
        with self.assertRaises(research_gate.GateError):
            research_gate._effective_run_address_space_limit(
                {"run_id": "ordinary", "max_address_space_bytes": 4 * 1024 * 1024 * 1024},
                default)
        with self.assertRaises(research_gate.GateError):
            research_gate._effective_run_address_space_limit(
                {"run_id": "unbounded", "max_address_space_bytes": 8 * 1024 * 1024 * 1024},
                large_cap)

    def test_ledger_verified_after_each_slot(self):
        def run(directory, slot):
            receipt = dict(run_id=slot, status="completed", protocol_sha256=self.digest)
            self.verified["receipts"].append(dict(
                run_id=slot, status="completed",
                receipt_sha256=hashlib.sha256(self.canonical_json(receipt)).hexdigest()))
            return receipt
        self.gate.run_program.side_effect = run
        self.plan(["a", "b"])
        task = self.queue.run()
        self.assertEqual(task["state"], "assessment_required", task)
        self.assertEqual(task["remaining"], [])
        self.assertEqual(self.gate.run_program.call_count, 2)
        self.assertIsNone(self.queue.run())

    def test_incomplete_receipt_stops_batch(self):
        self.gate.run_program.return_value = dict(run_id="a", status="completed", protocol_sha256=self.digest)
        self.plan(["a", "b"])
        task = self.queue.run()
        self.assertEqual(task["state"], "blocked")
        with self.assertRaises(ValueError):
            self.queue.control(task, "retry")
        self.gate.run_program.assert_called_once()


    def test_scoring_can_only_receive_all_authenticated_prior_runner_receipts(self):
        root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(lambda: __import__("shutil").rmtree(root))
        runs = {
            "search-a": {"run_id": "search-a", "stage_id": "runner", "phase_id": "campaign"},
            "search-b": {"run_id": "search-b", "stage_id": "runner", "phase_id": "campaign"},
            "scorer": {"run_id": "scorer", "stage_id": "scorer", "phase_id": "scoring"},
        }
        binding = [{"kind": "run_receipt", "run_id": run_id}
                   for run_id in ("search-a", "search-b")]
        self.assertEqual(research_gate.validate_run_receipt_list_binding(
            binding, "scorer", "scoring", runs), binding)
        with self.assertRaises(research_gate.GateError):
            research_gate.validate_run_receipt_list_binding(binding[:1], "scorer", "scoring", runs)
        with self.assertRaises(research_gate.GateError):
            research_gate.validate_run_receipt_list_binding(
                [binding[0], binding[0]], "scorer", "scoring", runs)

        protocol_sha = "a" * 64
        events = []
        for ordinal, run_id in enumerate(("search-a", "search-b")):
            run_dir = root / "runs" / run_id
            run_dir.mkdir(parents=True)
            receipt_path = run_dir / "receipt.json"
            receipt = {"protocol_sha256": protocol_sha, "run_id": run_id,
                "invocation_id": f"inv-{ordinal}", "status": "completed",
                "worker_process_tree_cpu_seconds": ordinal + 1.0,
                "charged_cpu_seconds": ordinal + 1.25,
                "target_wall_seconds": ordinal + 2.0,
                "charged_wall_seconds": ordinal + 2.25,
                "output_slots": {}}
            receipt_path.write_bytes(research_gate.canonical_json(receipt) + b"\n")
            events.append({"event": "completed", "protocol_sha256": protocol_sha,
                "run_id": run_id, "invocation_id": receipt["invocation_id"],
                "receipt_path": str(receipt_path), "receipt_sha256": research_gate.sha256_file(receipt_path),
                "status": "completed"})

        descriptor = {"schema": 1, "stages": {"scorer": {
            "argv": ["/usr/bin/python3", "--receipts", "{execution_receipts}"],
            "input_roles": ["execution_receipts"], "output_roles": []}}}
        descriptor["sha256"] = descriptor_digest(descriptor)
        config = {"pipeline_descriptor": descriptor, "run_by_id": runs}
        target = {"run_id": "scorer", "stage_id": "scorer", "phase_id": "scoring",
            "slot_bindings": {"execution_receipts": binding}}
        target_dir = root / "runs" / "scorer"
        target_dir.mkdir()
        argv, hashes, outputs, paths = research_gate._resolve_pipeline_inputs(
            root, config, target, target_dir, protocol_sha, events)
        self.assertEqual(len(argv), 4)
        self.assertEqual(len(hashes["execution_receipts"]), 2)
        self.assertEqual(len(paths["execution_receipts"]), 2)
        self.assertEqual(argv, expand_argv(descriptor, "scorer", {
            "execution_receipts": paths["execution_receipts"]}))
        loaded = json.loads(Path(paths["execution_receipts"][1]).read_text())
        self.assertEqual(loaded["charged_cpu_seconds"], 2.25)

        receipt_path = Path(paths["execution_receipts"][0])
        receipt_path.chmod(0o644)
        receipt_path.write_text("tampered")
        with self.assertRaises(research_gate.GateError):
            research_gate._resolve_pipeline_inputs(root, config, target, target_dir,
                                                   protocol_sha, events)

    def test_preflight_scorer_empty_execution_receipt_list_verifies(self):
        root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(lambda: __import__("shutil").rmtree(root))
        manifest = root / "manifest.json"
        manifest.write_text("{}\n")
        research_gate._validate_bounded_receipt_input_evidence({
            "input_slot_paths": {"run_manifest": str(manifest), "execution_receipts": []},
            "input_slot_hashes": {
                "run_manifest": research_gate.sha256_file(manifest), "execution_receipts": []},
        })
        with self.assertRaises(research_gate.GateError):
            research_gate._validate_bounded_receipt_input_evidence({
                "input_slot_paths": {"candidate_outputs": []},
                "input_slot_hashes": {"candidate_outputs": []},
            })
        with self.assertRaises(research_gate.GateError):
            research_gate._validate_bounded_receipt_input_evidence({
                "input_slot_paths": {"execution_receipts": []},
                "input_slot_hashes": {"execution_receipts": ["a" * 64]},
            })

    def test_wrong_receipt_for_same_slot_stops_dispatch(self):
        def run(directory, slot):
            self.verified["receipts"].append(dict(
                run_id=slot, status="completed", receipt_sha256="0" * 64))
            return dict(run_id=slot, status="completed", protocol_sha256=self.digest)
        self.gate.run_program.side_effect = run
        self.plan(["a", "b"])
        task = self.queue.run()
        self.assertEqual(task["state"], "blocked")
        self.gate.run_program.assert_called_once()

    def test_only_exact_approved_slots(self):
        for ids in (["b"], ["a", "a"], [], ["extra"]):
            with self.assertRaises(ValueError):
                self.plan(ids)
        with self.assertRaises(ValueError):
            self.queue.program("batch", self.root, "b" * 64, ["a"])
        self.verified["status"] = "incomplete"
        with self.assertRaises(ValueError):
            self.plan(["a"])
        self.gate.run_program.assert_not_called()

    def test_interrupted_does_not_replay(self):
        task = self.plan(["a"])
        self.queue.start(task, "program")
        self.queue.recover()
        self.assertIsNone(self.queue.run())
        self.gate.run_program.assert_not_called()


class Hosted(unittest.TestCase):
    def setUp(self):
        self.task = dict(path=".", branch="engineering/demo", pr=23, base="a", head="b")
        self.pr = dict(head=dict(sha="b", ref=self.task["branch"], repo=dict(full_name=hosted.REPO)),
                       base=dict(sha="a", ref="main"), mergeable=True, mergeable_state="clean",
                       state="open", merged=False, draft=False)
        self.run_data = dict(id=1, head_sha="b", head_branch=self.task["branch"],
                             status="completed", conclusion="success", html_url="run",
                             pull_requests=[dict(number=23, base=dict(sha="a"))])
        self.jobs = [dict(name=name, conclusion="success", steps=[], html_url="job") for name in hosted.JOBS]
        self.review = dict(headRefOid="b", baseRefOid="a", reviewDecision=None,
                           reviewThreads=dict(pageInfo=dict(hasNextPage=False), nodes=[]))

    def api(self, task, path):
        if path.startswith("pulls/"):
            return self.pr
        if "/jobs?" in path:
            return dict(jobs=self.jobs, total_count=len(self.jobs))
        event = "pull_request" if "event=pull_request" in path else "push"
        run = dict(self.run_data, event=event, head_repository=dict(full_name=hosted.REPO))
        return dict(workflow_runs=[run], total_count=1)

    def inspect(self):
        data = {"data": {"repository": {"pullRequest": self.review}}}
        with patch.object(hosted, "api", self.api), patch.object(hosted, "command", return_value=json.dumps(data)):
            return hosted.inspect(self.task)[0]

    def test_stale_and_incomplete(self):
        self.assertEqual(self.inspect(), "qualified")
        self.run_data["head_sha"] = "old"
        self.assertEqual(self.inspect(), "waiting")
        self.run_data["head_sha"] = "b"
        self.jobs.pop()
        with self.assertRaises(ValueError):
            self.inspect()
        self.pr["head"]["sha"] = "other"
        with self.assertRaises(ValueError):
            self.inspect()

    def test_merge_requires_exact_approval_and_compatible_maintenance(self):
        self.task.update(published="b", tested="b", reviewed="b", qualified_base="a",
                         compatible=True, spec={"kind": "maintenance"})
        with patch.object(hosted, "inspect", return_value=("qualified", "clear")) as inspect, \
                patch.object(hosted, "command") as command:
            with self.assertRaises(ValueError):
                hosted.merge(self.task, "stale")
            self.task["compatible"] = False
            with self.assertRaises(ValueError):
                hosted.merge(self.task, "b")
            command.assert_not_called()
            self.task["compatible"] = True
            inspect.side_effect = [("qualified", "clear"), ("merged", "merge-sha")]
            self.assertEqual(hosted.merge(self.task, "b"), "merge-sha")
            self.assertEqual(command.call_args.args[-2:], ("--match-head-commit", "b"))

    def test_publication_refuses_unknown_remote_tip(self):
        with patch.object(hosted, "command", side_effect=[
                "https://github.com/karlphillip/Genetik.git", "unexpected refs/heads/engineering/demo",
        ]) as command:
            with self.assertRaisesRegex(ValueError, "remote branch changed"):
                hosted.publish(self.task)
            self.assertEqual(command.call_count, 2)

    def test_failure_and_unresolved_review(self):
        self.jobs[0]["conclusion"] = "failure"
        self.assertEqual(self.inspect(), "failed")
        self.jobs[0]["conclusion"] = "success"
        self.review["reviewThreads"]["nodes"] = [dict(isResolved=False, comments=dict(nodes=[]))]
        self.assertEqual(self.inspect(), "attention")


if __name__ == "__main__":
    unittest.main()
