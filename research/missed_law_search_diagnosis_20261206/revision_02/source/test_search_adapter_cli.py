#!/usr/bin/env python3
"""Compile and exercise the real research adapter CLI with distinct inputs."""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[4]
STUDY = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).resolve().with_name("search_adapter.cpp")


def main():
    with tempfile.TemporaryDirectory(prefix="genetik-adapter-cli-") as temp_name:
        temp = Path(temp_name)
        binary = Path(os.environ.get("GENETIK_ADAPTER_TEST_BINARY", temp / "search_adapter")).resolve()
        training = temp / "training.csv"
        config = temp / "distinct-run-config.tsv"
        result = temp / "result.json"
        trace = temp / "trace.jsonl"
        snapshots = temp / "snapshots.jsonl"

        with training.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["x0", "y"])
            for i in range(32):
                x = (i - 16) / 8.0
                writer.writerow([repr(x), repr(1.0 + 2.0 * x)])

        if "GENETIK_ADAPTER_TEST_BINARY" not in os.environ:
            compiler = shlex.split(os.environ.get("CXX", "c++"))
            subprocess.run(compiler + ["-std=c++20", "-O2", "-pthread",
                                       "-fno-fast-math", "-ffp-contract=off",
                                       "-I", str(ROOT / "genetik"), str(SOURCE),
                                       "-o", str(binary)], check=True)
        config.write_text("\n".join(["610001", str(training), "30", str(trace),
                                     str(snapshots), "cli-regression", "128", ""]) )
        assert config.resolve() != training.resolve()

        completed = subprocess.run([str(binary), "--config", str(config),
                                    "--candidate-output", str(result)],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   timeout=45)
        if completed.returncode != 0:
            raise RuntimeError(f"{completed.stderr.decode(errors='replace')}\n"
                               f"config={config.read_text()!r}\n"
                               f"training_header={training.read_text().splitlines()[0]!r}")

        # The result file is the public CLI output contract. Parsing it catches
        # fields accidentally written to stdout instead of the candidate file.
        model = json.loads(result.read_text())
        assert model["run_id"] == "cli-regression"
        assert model["candidate_evaluations"] == 128
        assert "best_generation" in model
        assert model["best_generation"] is None or type(model["best_generation"]) is int
        assert isinstance(model["equation"], str) and model["equation"]
        assert isinstance(model["training_mse"], (int, float))
        assert math.isfinite(model["training_mse"])
        assert model["training_mse"] < 1e-10
        evidence = {"status": "passed", "config_path": config.name, "training_csv_path": training.name,
                    "paths_distinct": config.resolve() != training.resolve(),
                    "compiled_by_test": "GENETIK_ADAPTER_TEST_BINARY" not in os.environ,
                    "adapter_binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                    "adapter_source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                    "result_file_sha256": hashlib.sha256(result.read_bytes()).hexdigest(),
                    "equation": model["equation"], "training_mse": model["training_mse"],
                    "best_generation": model["best_generation"],
                    "candidate_evaluations": model["candidate_evaluations"],
                    "training_loss_attempts": model["training_loss_attempts"],
                    "cpu_seconds": model["cpu_seconds"],
                    "invocation_wall_seconds": model["invocation_wall_seconds"]}
        evidence_path = os.environ.get("GENETIK_ADAPTER_TEST_EVIDENCE")
        if evidence_path:
            Path(evidence_path).write_text(json.dumps(evidence, sort_keys=True, indent=2) + "\n")
        print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
