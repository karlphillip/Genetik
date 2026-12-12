#!/usr/bin/env python3
"""Deterministic regressions for durable deadline-bound candidate exports."""
from __future__ import annotations

import hashlib
import json
import pathlib
import tempfile
import time

import export_handoff
from export_handoff import DurableBestExporter, compare_runner_return, selection_key, validate_export_candidate


def event(candidate_id, expression, mse):
    return {"candidate_id": candidate_id, "generation": 0, "stage": "committed",
            "fitness_state": "valid", "training_mse": mse, "expression": expression}


def line(row):
    return (json.dumps(row, separators=(",", ":")) + "\n").encode()


def main():
    with tempfile.TemporaryDirectory(prefix="export-handoff-tests-") as temp:
        root = pathlib.Path(temp)
        trace = root / "trace.jsonl"
        out = root / "out"
        run = "test-run"
        start = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
        cutoff = start + 5_000_000_000
        tracker = DurableBestExporter(trace, out, run, "baseline", "a" * 64, start, cutoff)

        # A true training-score tie resolves by node count, then expression text.
        tied = [{"candidate_id": 2, "expression": "x0", "nodes": 1, "training_mse": 0.5},
                {"candidate_id": 1, "expression": "(x0+x1)", "nodes": 3, "training_mse": 0.5}]
        assert min(tied, key=selection_key)["candidate_id"] == 2
        assert min(tied, key=selection_key)["expression"] == "x0"
        compare_runner_return({"candidate_id": 9, "expression": "x0", "nodes": 1, "training_mse": 0.5},
                              {"2": tied[0], "9": {**tied[0], "candidate_id": 9}})

        # An actually accurate candidate is valid for export. The 1e-24
        # threshold belongs only to the separate budget-exhaustion fixture.
        accurate = {"run_id": run, "candidate_id": 3, "expression": "x0", "nodes": 1,
                    "training_mse": 0.0, "status": "runner_returned"}
        validate_export_candidate(accurate)

        trace.write_bytes(line(event(11, "(x0+x1)", 0.4)))
        tracker.observe()
        previous = tracker.eligible_best
        assert previous and previous["candidate"]["candidate_id"] == 11

        # Start a better candidate write before cutoff and hold it between
        # rename and directory fsync until after the same monotonic deadline.
        late_cutoff = time.clock_gettime_ns(time.CLOCK_MONOTONIC) + 250_000_000
        tracker.cutoff_ns = late_cutoff
        with trace.open("ab") as stream:
            stream.write(line(event(12, "x0", 0.1)))
        write_started = []
        def finish_after_cutoff():
            remaining = late_cutoff - time.clock_gettime_ns(time.CLOCK_MONOTONIC)
            if remaining > 0:
                time.sleep(remaining / 1e9 + 0.025)
        original_atomic_write = export_handoff.atomic_write
        def delayed_candidate_write(path, payload, *, before_directory_fsync=None):
            if path.name.startswith("candidate-") and not path.name.endswith(".ack.json"):
                write_started.append(time.clock_gettime_ns(time.CLOCK_MONOTONIC))
                before_directory_fsync = finish_after_cutoff
            return original_atomic_write(path, payload, before_directory_fsync=before_directory_fsync)
        export_handoff.atomic_write = delayed_candidate_write
        tracker.observe()
        export_handoff.atomic_write = original_atomic_write
        late = tracker.acknowledgements[-1]
        assert write_started and write_started[0] < late_cutoff
        assert late["candidate_durable_monotonic_ns"] > late_cutoff
        assert late["acknowledgement_complete_monotonic_ns"] > late_cutoff
        assert late["candidate_sha256"] != previous["ack"]["candidate_sha256"]
        assert tracker.eligible_best["candidate"]["candidate_id"] == 11
        assert tracker.eligible_best["ack"]["eligible_by_cutoff"]
        assert tracker.eligible_best["path"].is_file()
        preserved_sha = hashlib.sha256(tracker.eligible_best["path"].read_bytes()).hexdigest()
        assert preserved_sha == previous["ack"]["candidate_sha256"]

        # A trace cut through a JSON line is explicitly an incomplete prefix;
        # only whole newline-terminated events are eligible observations.
        partial_trace = root / "partial.jsonl"
        partial_out = root / "partial-out"
        partial_trace.write_bytes(line(event(20, "x0", 0.2)) + b'{"candidate_id":21,"stage":"comm')
        partial = DurableBestExporter(partial_trace, partial_out, "partial-run", "baseline",
                                      "b" * 64, start, cutoff)
        partial.observe()
        assert partial.best and partial.best["candidate_id"] == 20
        assert "21" not in partial.rows
        assert partial.partial
        assert partial.complete_lines == 1
        assert partial.eligible_best and partial.eligible_best["candidate"]["candidate_id"] == 20

    print(json.dumps({"status":"passed","checks":["tie resolution","late durable write","prior eligible candidate preserved","truncated trace prefix","exact-score acceptance"],
                      "late_write_started_monotonic_ns":write_started[0],
                      "cutoff_monotonic_ns":late_cutoff,
                      "late_candidate_acknowledgement_monotonic_ns":late["acknowledgement_complete_monotonic_ns"],
                      "late_candidate_sha256":late["candidate_sha256"],
                      "preserved_eligible_candidate_sha256":preserved_sha,
                      "preserved_candidate_id":tracker.eligible_best["candidate"]["candidate_id"]},sort_keys=True))


if __name__ == "__main__":
    main()
