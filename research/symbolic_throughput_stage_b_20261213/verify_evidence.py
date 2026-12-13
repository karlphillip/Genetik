#!/usr/bin/env python3
"""Verify the published Stage B evidence capsule without running science.

With --study-root/--source-dir/--ledger-dir, also replay the retained raw
archive through the reviewed offline adapter and the read-only research gate.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
CAPSULE = ROOT / "evidence"
# Root digest for the published provenance manifest at the reviewed PR #128
# head. This pins the original receipt/output bindings while the capsule is
# intentionally path-redacted and cannot publish raw private receipts.
PINNED_PROVENANCE_SHA256 = "63a310a936c496e00f64553532b432d441bf9efd15248b7e6516d70dd249e762"
SEEDS = (7101, 7102, 7103)
CLASSES = ("first_seen_B", "known_B_new_A", "exact_A_duplicate")
RUNS = (["build-stageb-correction-20261213", "smoke-stageb-correction-20261213"]
        + [f"neutral-{mode}-{seed}" for seed in SEEDS for mode in ("full", "count", "off")]
        + [f"throughput-{opt}-{seed}" for seed in SEEDS for opt in ("o0", "o2")]
        + [f"profile-o2-{seed}" for seed in SEEDS])


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit(f"FAIL: {message}")


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def close(a: float, b: float, tolerance: float = 1e-8) -> bool:
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=tolerance)


def verify_receipt_summary_binding(item: dict, receipt: dict, run_id: str) -> None:
    require(item["receipt_sha256"] == receipt["original_receipt_sha256"],
            f"{run_id}: provenance receipt digest differs from receipt summary")
    require(item["stdout_sha256"] == receipt["original_stdout_sha256"] == receipt["stdout_sha256"],
            f"{run_id}: provenance does not bind original captured stdout")
    require(item["stderr_sha256"] == receipt["original_stderr_sha256"] == receipt["stderr_sha256"],
            f"{run_id}: provenance does not bind original captured stderr")


def verify_profile_binary_binding(run_id: str, output: dict, binaries: dict,
                                  runtime_hashes: list[str]) -> None:
    if run_id.startswith("throughput-o0-"):
        arm = "O0"
    elif run_id.startswith(("throughput-o2-", "profile-o2-", "neutral-", "smoke-")):
        arm = "O2"
    else:
        return
    require(output.get("profile_executable_sha256") == binaries[arm]["sha256"],
            f"{run_id}: profile executable differs from frozen build record")
    require(output.get("input_sha256") in runtime_hashes,
            f"{run_id}: input digest absent from original runtime inventory")


def verify_capsule(capsule: Path = CAPSULE) -> dict:
    provenance_path = capsule / "provenance.json"
    require(sha(provenance_path) == PINNED_PROVENANCE_SHA256,
            "provenance manifest digest differs from reviewed capsule root")
    provenance = read_json(provenance_path)
    require(provenance["protocol_sha256"] == "80e85b25ce8acea922804a94e562639152e856e0c4ff2d48616a2772edc9301c", "protocol digest")
    require(len(provenance["runs"]) == 20, "capsule must bind all 20 invocations")
    require([item["run_id"] for item in provenance["runs"]] == RUNS, "invocation order/identity")
    outputs = {}
    receipts = {}
    for item in provenance["runs"]:
        rid = item["run_id"]
        folder = capsule / "runs" / rid
        out_path, receipt_path = folder / item.get("published_stdout_file", "stdout.json.gz"), folder / "receipt-summary.json"
        require(sha(out_path) == item["published_stdout_sha256"], f"{rid}: output checksum")
        require(sha(receipt_path) == item["published_receipt_summary_sha256"], f"{rid}: receipt summary checksum")
        out = json.loads(gzip.open(out_path, "rt", encoding="utf-8").read())
        receipt = read_json(receipt_path)
        require(receipt["run_id"] == rid and receipt["protocol_sha256"] == provenance["protocol_sha256"], f"{rid}: receipt identity")
        verify_receipt_summary_binding(item, receipt, rid)
        require(receipt["status"] == "completed" and receipt["returncode"] == 0, f"{rid}: completion status")
        require(receipt["original_stdout_sha256"] == receipt["stdout_sha256"], f"{rid}: original stdout binding")
        require(receipt["original_stderr_sha256"] == receipt["stderr_sha256"], f"{rid}: original stderr binding")
        outputs[rid], receipts[rid] = out, receipt

    # Bind every published profile binary identity to the immutable build
    # record and the gate receipt's runtime-file inventory. The receipt's
    # executable_sha256 is the bounded Python target, not this C++ binary.
    build = outputs["build-stageb-correction-20261213"].get("build", {})
    binaries = build.get("binaries", {})
    require(set(binaries) == {"O0", "O2"}, "build record lacks both optimization arms")
    for arm in ("O0", "O2"):
        binary = binaries[arm]
        require(binary.get("sha256") and f"-{arm}" in binary.get("argv", []),
                f"build record {arm}: executable hash/command")
    for rid, out in outputs.items():
        verify_profile_binary_binding(rid, out, binaries,
                                      receipts[rid]["runtime_file_sha256"])
    require(build.get("source_commit") == provenance["source_commit"],
            "build source revision differs from capsule source revision")
    source_dir = capsule.parent / "source"
    require(sha(source_dir / "profile.cpp") == build.get("source_sha256"),
            "published profile source differs from build record source digest")
    dependency_sets = build.get("translation_dependencies_by_arm", {})
    require(dependency_sets.get("O0") == dependency_sets.get("O2"),
            "compiler arms do not share identical translation dependencies")
    config_dep = next((row for row in dependency_sets.get("O2", [])
                       if row.get("path", "").endswith("/profile_config.hpp")), None)
    require(config_dep is not None and sha(source_dir / "profile_config.hpp") == config_dep["sha256"],
            "published profile configuration differs from build dependency digest")

    # The six optimized count-only records are two repeated three-seed blocks.
    # Counts and digests are per run; there is no cross-seed deduplication.
    count_runs = [f"neutral-count-{s}" for s in SEEDS] + [f"throughput-o2-{s}" for s in SEEDS]
    total_unique = 0
    per_seed = {}
    for seed in SEEDS:
        detailed = outputs[f"profile-o2-{seed}"]
        matching = []
        for rid in (f"neutral-count-{seed}", f"throughput-o2-{seed}"):
            out = outputs[rid]
            require(out["unique_evaluated_B"] == detailed["unique_evaluated_B"], f"{rid}: unique B count differs from detailed run")
            require(out["committed_identity_digest"] == detailed["committed_identity_digest"], f"{rid}: committed B digest differs")
            require(out["identity_sequence_digest"] == detailed["identity_sequence_digest"], f"{rid}: pre-fit identity sequence differs")
            require(out["candidate_outcome_digest"] == detailed["candidate_outcome_digest"], f"{rid}: candidate outcomes differ")
            matching.append(out["unique_evaluated_B"])
        total_unique += detailed["unique_evaluated_B"]
        per_seed[str(seed)] = {"unique_B": detailed["unique_evaluated_B"], "two_count_only_repetitions": matching}
    require(total_unique == 436, "six count-only runs must reproduce the three detailed run-local totals of 436")

    classes = {name: {"initialization": 0, "evolution": 0, "cpu": 0.0,
                      "ordinary_loss_cpu": 0.0, "baseline_loss_cpu": 0.0,
                      "probe_loss_cpu": 0.0, "jacobian_cpu": 0.0,
                      "fit_arithmetic_cpu": 0.0, "unclassified_preparation_cpu": 0.0}
               for name in CLASSES}
    generation_classes = {name: {"initialization": 0, "generation_1": 0,
                                 "generation_2": 0} for name in CLASSES}
    structural_sets: dict[int, set[str]] = {}
    per_seed_cpu = {}
    sums = {"candidate_cpu": 0.0, "candidate_inclusive_cpu": 0.0,
            "search_interval_cpu": 0.0, "target_cpu": 0.0,
            "worker_tree_cpu_lower_bound": 0.0, "supervisor_cpu": 0.0,
            "charged_cpu": 0.0, "probe_loss_cpu": 0.0,
            "baseline_loss_reported_cpu": 0.0, "jacobian_cpu": 0.0,
            "fit_arithmetic_cpu": 0.0, "variation_selection_cpu": 0.0,
            "publication_cpu": 0.0, "instrumentation_cpu": 0.0,
            "first_seen_identity_instrumentation_cpu": 0.0,
            "post_identity_instrumentation_cpu": 0.0,
            "startup_unattributed_residual_cpu": 0.0}
    for seed in SEEDS:
        out = outputs[f"profile-o2-{seed}"]
        rec = receipts[f"profile-o2-{seed}"]
        require(len(out.get("classes_ordered", [])) == 384
                and len(out.get("admission_B", [])) == 384,
                f"profile {seed}: ordered admission trace length")
        structural_sets[seed] = set(out["admission_B"])
        blocks = (out["classes_ordered"][:128], out["classes_ordered"][128:256],
                  out["classes_ordered"][256:384])
        for cls in CLASSES:
            for label, block in zip(("initialization", "generation_1", "generation_2"), blocks):
                generation_classes[cls][label] += block.count(cls)
        seed_total = sum(out["candidate_cpu"].values())
        seed_internal = out["process_cpu_seconds_pre_serialization"]
        seed_classes = {}
        for cls in CLASSES:
            row = classes[cls]
            row["initialization"] += out["classes"].get(f"initialization/{cls}", 0)
            row["evolution"] += out["classes"].get(f"evolution/{cls}", 0)
            row["cpu"] += out["candidate_cpu"].get(cls, 0.0)
            row["ordinary_loss_cpu"] += out["loss_cpu"].get(f"{cls}/ordinary", 0.0)
            row["baseline_loss_cpu"] += out["loss_cpu"].get(f"{cls}/fit_baseline", 0.0)
            row["probe_loss_cpu"] += out["loss_cpu"].get(f"{cls}/fit_probe", 0.0)
            row["jacobian_cpu"] += out["jacobian_cpu"].get(cls, 0.0)
            row["fit_arithmetic_cpu"] += out["fit_arithmetic_cpu"].get(cls, 0.0)
            row["unclassified_preparation_cpu"] += out["prep_residual_cpu"].get(cls, 0.0)
            observations = sum(out["classes"].get(f"{g}/{cls}", 0)
                               for g in ("initialization", "evolution"))
            cpu = out["candidate_cpu"].get(cls, 0.0)
            seed_classes[cls] = {
                "observations": observations,
                "candidate_exclusive_cpu_seconds": cpu,
                "mean_cpu_seconds_per_observation": cpu / observations if observations else None,
                "candidate_cpu_percent": 100.0 * cpu / seed_total,
                "internal_search_cpu_percent": 100.0 * cpu / seed_internal,
                "target_process_cpu_percent": 100.0 * cpu / rec["target_cpu_seconds"],
            }
        sums["candidate_cpu"] += sum(out["candidate_cpu"].values())
        sums["candidate_inclusive_cpu"] += sum(out["candidate_inclusive_cpu"].values())
        sums["search_interval_cpu"] += out["process_cpu_seconds_pre_serialization"]
        sums["target_cpu"] += rec["target_cpu_seconds"]
        sums["worker_tree_cpu_lower_bound"] += rec["worker_process_tree_cpu_seconds"]
        sums["supervisor_cpu"] += rec["supervisor_cpu_seconds"]
        sums["charged_cpu"] += rec["charged_cpu_seconds"]
        sums["probe_loss_cpu"] += sum(out["loss_cpu"].values())
        sums["baseline_loss_reported_cpu"] += sum(v for k, v in out["loss_cpu"].items() if k.endswith("/fit_baseline"))
        sums["jacobian_cpu"] += sum(out["jacobian_cpu"].values())
        sums["fit_arithmetic_cpu"] += sum(out["fit_arithmetic_cpu"].values())
        sums["variation_selection_cpu"] += out["cpu_breakdown"].get("variation_selection", 0.0)
        sums["publication_cpu"] += out["cpu_breakdown"].get("publication", 0.0)
        sums["instrumentation_cpu"] += out["instrumentation_cpu_seconds"]
        sums["first_seen_identity_instrumentation_cpu"] += out["first_seen_identity_cpu_seconds"]
        sums["post_identity_instrumentation_cpu"] += out["candidate_post_instrumentation_cpu_seconds"]
        sums["startup_unattributed_residual_cpu"] += out["prep_residual_cpu"].get("unclassified", 0.0)
        require(close(sum(out["candidate_cpu"].values()),
                      sum(sum(out[k].values()) for k in ("jacobian_cpu", "fit_arithmetic_cpu")) + sum(out["loss_cpu"].values())),
                f"profile {seed}: candidate-exclusive stage reconciliation")
        accounted = (sum(out["candidate_inclusive_cpu"].values())
                     + sum(out["admission_cpu_by_generation"].values())
                     + out["candidate_post_instrumentation_cpu_seconds"]
                     + out["cpu_breakdown"].get("variation_selection", 0.0)
                     + out["cpu_breakdown"].get("publication", 0.0)
                     + out["cpu_breakdown"].get("initial_publication", 0.0)
                     + out["cpu_breakdown"].get("snapshot_and_observer", 0.0))
        residual = out["process_cpu_seconds_pre_serialization"] - accounted
        require(residual >= -0.0001, f"profile {seed}: exclusive accounting exceeds search interval")
        sums["startup_unattributed_residual_cpu"] += max(0.0, residual)
        per_seed_cpu[str(seed)] = {
            "candidate_cpu_seconds": seed_total,
            "internal_search_cpu_seconds": seed_internal,
            "target_process_cpu_seconds": rec["target_cpu_seconds"],
            "classes": seed_classes,
            "exact_duplicate_zero_overhead_candidate_only_ceiling":
                seed_total / (seed_total - out["candidate_cpu"]["exact_A_duplicate"]),
        }
        require(out["ordinary_loss_calls"] == 0 and out["fit_baseline_calls"] == 384, f"profile {seed}: loss-call stages")
        require(out["classes"].get("admitted") == 384 and out["populations"] == 3, f"profile {seed}: fixed work")
    require(sum(c["initialization"] + c["evolution"] for c in classes.values()) == 1152, "classification observations")
    require([classes[c]["initialization"] for c in CLASSES] == [214, 28, 142], "initialization class counts")
    require([classes[c]["evolution"] for c in CLASSES] == [222, 197, 349], "evolution class counts")
    require([generation_classes[c]["generation_1"] for c in CLASSES] == [129, 87, 168], "generation 1 class counts")
    require([generation_classes[c]["generation_2"] for c in CLASSES] == [93, 110, 181], "generation 2 class counts")
    require([len(structural_sets[s]) for s in SEEDS] == [135, 153, 148], "per-seed B key sets")
    structure_union = set.union(*(structural_sets[s] for s in SEEDS))
    structure_intersection = set.intersection(*(structural_sets[s] for s in SEEDS))
    require((len(structure_union), len(structure_intersection)) == (381, 17), "cross-seed B key union/intersection")
    require(close(sums["candidate_cpu"], 0.195115712), "candidate CPU total")
    require(close(sums["search_interval_cpu"], 0.261448736), "search interval CPU total")
    require(close(sums["target_cpu"], 2.322259), "profile target CPU total")
    require(close(sums["worker_tree_cpu_lower_bound"], 2.933687), "worker process-tree lower bound")

    compiler = {}
    structural_throughput = {}
    for seed in SEEDS:
        o0, o2 = outputs[f"throughput-o0-{seed}"], outputs[f"throughput-o2-{seed}"]
        r0, r2 = receipts[f"throughput-o0-{seed}"], receipts[f"throughput-o2-{seed}"]
        require(o0["candidate_outcome_digest"] == o2["candidate_outcome_digest"], f"seed {seed}: outcome trajectory")
        require(o0["fitness_bits"] == o2["fitness_bits"], f"seed {seed}: fitness bits")
        require(o0["committed_identity_digest"] == o2["committed_identity_digest"], f"seed {seed}: committed structures")
        require(o0["rng"] == o2["rng"], f"seed {seed}: RNG state")
        compiler[str(seed)] = {"target_cpu_speedup": r0["target_cpu_seconds"] / r2["target_cpu_seconds"],
                               "search_interval_cpu_speedup": o0["process_cpu_seconds_pre_serialization"] / o2["process_cpu_seconds_pre_serialization"]}
        structural_throughput[str(seed)] = {}
        for arm, out, receipt in (("O0", o0, r0), ("O2", o2, r2)):
            require(out["unique_evaluated_B"] == out["unique_committed_B"],
                    f"seed {seed} {arm}: evaluated/committed B differ")
            structural_throughput[str(seed)][arm] = {
                "unique_evaluated_B": out["unique_evaluated_B"],
                "unique_committed_B": out["unique_committed_B"],
                "target_process_cpu_seconds": receipt["target_cpu_seconds"],
                "internal_search_cpu_seconds": out["process_cpu_seconds_pre_serialization"],
                "evaluated_B_per_target_cpu_second": out["unique_evaluated_B"] / receipt["target_cpu_seconds"],
                "committed_B_per_target_cpu_second": out["unique_committed_B"] / receipt["target_cpu_seconds"],
                "evaluated_B_per_internal_cpu_second": out["unique_evaluated_B"] / out["process_cpu_seconds_pre_serialization"],
                "committed_B_per_internal_cpu_second": out["unique_committed_B"] / out["process_cpu_seconds_pre_serialization"],
            }

    result = {"status": "public_capsule_pass", "invocations": 20,
              "count_only_run_ids": count_runs, "unique_B_run_local_sum": total_unique,
              "per_seed_structure_counts": per_seed, "candidate_classes": classes,
              "generation_class_counts": generation_classes,
              "cross_seed_structure_keys": {"union_count": len(structure_union),
                                             "three_way_intersection_count": len(structure_intersection)},
              "per_seed_cpu_shares": per_seed_cpu,
              "pooled_exact_duplicate_zero_overhead_candidate_only_ceiling":
                  sums["candidate_cpu"] / (sums["candidate_cpu"] - classes["exact_A_duplicate"]["cpu"]),
              "structural_throughput": structural_throughput,
              "cpu_totals_seconds": sums, "compiler_pairs": compiler,
              "limitations": ["The public capsule binds original raw file hashes but does not publish private-path-bearing raw receipts or canonical ledger payloads.",
                              "Full raw receipts and canonical ledger replay require the retained archive path.",
                              "Baseline loss CPU is not separately timed by the profiler and appears as zero in the emitted loss timer; it must not be interpreted as zero cost."]}
    return result


def verify_raw(study_root: Path, source_dir: Path, repo_root: Path,
               ledger_dir: Path | None, capsule: Path = CAPSULE) -> dict:
    """Replay original gate ledger and adapted checker using read-only calls."""
    program = study_root / "evidence/activated-program-20261213"
    prep = study_root / "execution-preparation-20261213"
    source_dir = source_dir.resolve()
    spec = importlib.util.spec_from_file_location("stageb_reconciler", source_dir / "verify_stage_b.py")
    require(spec is not None and spec.loader is not None, "load pinned checker")
    checker = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = checker
    spec.loader.exec_module(checker)

    def exact_to_structure(key: str) -> str:
        tokens = key.split(";")
        require(tokens and tokens[0].startswith("v") and tokens[-1] == "", "exact identity framing")
        result, ordinal = [tokens[0]], 0
        for token in tokens[1:-1]:
            kind, sep, payload = token.partition(":")
            require(sep and kind.isdigit(), "typed identity token")
            if int(kind) == 1:
                require(payload.startswith("c") and 1 <= len(payload[1:]) <= 16
                        and all(c in "0123456789abcdefABCDEF" for c in payload[1:]), "binary64 constant bits")
                int(payload[1:], 16)
                payload = f"p{ordinal}"
                ordinal += 1
            result.append(f"{kind}:{payload}")
        return ";".join(result) + ";"

    def ensure_common(record: dict, seed: int, mode: str, run_id: str) -> None:
        checker.require(record.get("seed") == seed and record.get("mode") == mode,
                        f"{run_id}: run seed/mode identity")
        checker.fixed_work(record, run_id)
        checker.require(record.get("ordinary_loss_calls", 0) + record.get("fit_baseline_calls", 0)
                        + record.get("fit_probe_calls", 0) == record.get("loss_calls"),
                        f"{run_id}: loss attempts do not sum")
        checker.require(0 <= record.get("loss_rows", -1) <= record.get("loss_calls", 0) * 128,
                        f"{run_id}: charged rows exceed bound")
        checker.require(record.get("lm", {}).get("rows_processed", 0) >= 0 and bool(record.get("rng")),
                        f"{run_id}: missing LM or RNG evidence")
        v = record.get("variation", {})
        for key in ("mutation_proposals", "crossover_proposals", "mutation_changed", "crossover_changed"):
            checker.require(type(v.get(key)) is int and v[key] >= 0, f"{run_id}: invalid variation counter {key}")
        checker.require(v["mutation_changed"] <= v["mutation_proposals"], f"{run_id}: mutation bound")
        require(v.get("crossover_changed", 0) <= 2 * v.get("crossover_proposals", 0), f"{run_id}: two-child crossover bound")
        record["_audit_derived_unchanged_children"] = (v.get("mutation_proposals", 0) - v.get("mutation_changed", 0)
                                                       + 2 * v.get("crossover_proposals", 0) - v.get("crossover_changed", 0))
    checker.exact_to_structure = exact_to_structure
    checker.ensure_common = ensure_common
    checker.BASE = study_root
    checker.ACTIVATED = program
    checker.VIEW = prep / "offline-verification-view"
    checker.SOURCE = source_dir / "verify_stage_b.py"
    checker.PROFILE = source_dir / "profile.cpp"
    checker.OUT = prep / "offline-audit-result.json"

    # Preserve the frozen adapter's corrections for the gate receipt key and
    # sparse zero outcome classes, without touching any input record.
    def verify_receipts(root: Path, protocol: dict) -> dict:
        runs = protocol.get("runs", [])
        checker.require(len(runs) == 20, "frozen protocol must list exactly 20 runs")
        ids = [item["run_id"] for item in runs]
        checker.require(len(ids) == len(set(ids)), "duplicate run IDs")
        statuses = {}
        for item in runs:
            rid = item["run_id"]
            rec = checker.read_json(root / "runs" / rid / "receipt.json", f"missing receipt {rid}")
            checker.require(rec.get("run_id") == rid and rec.get("status") == "completed", f"{rid}: receipt state")
            checker.require(rec.get("returncode") == 0, f"{rid}: gate returncode")
            checker.require(rec.get("protocol_sha256") == "80e85b25ce8acea922804a94e562639152e856e0c4ff2d48616a2772edc9301c", f"{rid}: protocol binding")
            expected = [protocol["command"]["executable"], *protocol["command"]["args"], *item["args"]]
            checker.require(rec.get("command") == expected, f"{rid}: exact frozen command mismatch")
            checker.require(rec.get("source_commit", protocol.get("source_commit")) == protocol.get("source_commit"), f"{rid}: source revision")
            for key, limit_key in (("target_cpu_seconds", "max_cpu_seconds"), ("target_wall_seconds", "max_wall_seconds")):
                if key in rec:
                    checker.require(float(rec[key]) <= float(item[limit_key]) + 0.01, f"{rid}: {key} exceeds reservation")
            statuses[rec["status"]] = statuses.get(rec["status"], 0) + 1
        return {"runs": len(runs), "status_counts": statuses, "gate_returncode_field": "returncode"}
    checker.verify_receipts = verify_receipts
    original_trace = checker.audit_count_trace
    def audit_count_trace(record: dict, seed: int) -> dict:
        projected = json.loads(json.dumps(record))
        projected.setdefault("classes", {}).setdefault("invalid", 0)
        projected.setdefault("classes", {}).setdefault("aborted", 0)
        return original_trace(projected, seed)
    checker.audit_count_trace = audit_count_trace
    # Run the same pre-reviewed offline checks with the previously documented
    # representation adapters. The historical verifier remains byte-identical.
    reconciled = checker.all_audits(checker.VIEW)

    gate_path = repo_root / "scripts/research_execution.py"
    gate_spec = importlib.util.spec_from_file_location("stageb_gate_readonly", gate_path)
    require(gate_spec is not None and gate_spec.loader is not None, "load current read-only gate verifier")
    gate = importlib.util.module_from_spec(gate_spec)
    sys.modules[gate_spec.name] = gate
    gate_spec.loader.exec_module(gate)
    # read_frozen_program() calls successor reconciliation, which opens the
    # canonical lock with O_CREAT. A read-only audit must avoid that helper.
    # These existing private gate readers perform the same digest, protocol,
    # active-chain and receipt checks without creating/opening a lock file.
    protocol, digest = gate._read_frozen_program_unchecked(program)
    config = gate._validate_bounded_program(protocol)
    ledger = ledger_dir.resolve() if ledger_dir else config["ledger_dir"]
    state = json.loads((ledger / "process-budget.json").read_text())
    events = gate._verify_process_ledger(ledger, state, digest, config.get("continuation_plan"))
    completed = [e for e in events if e.get("event") == "completed" and e.get("protocol_sha256") == digest]
    reserved = [e for e in events if e.get("event") == "reserved" and e.get("protocol_sha256") == digest]
    require(digest == "80e85b25ce8acea922804a94e562639152e856e0c4ff2d48616a2772edc9301c", "active protocol digest")
    require(len(completed) == len(reserved) == 20 and state["event_count"] == 46, "canonical event and invocation counts")
    require(state["ledger_head"] == "ae832e675d20f165e50d6358ad330ac1909b098fddf082f657d8ffc682a89f99", "canonical ledger head")
    require(state["pending"] is None, "canonical ledger pending invocation")
    provenance = read_json(capsule / "provenance.json")
    published = {entry["run_id"]: entry for entry in provenance["runs"]}
    build_obj = json.loads(gzip.open(capsule / "runs" / "build-stageb-correction-20261213" /
                                     "stdout.json.gz", "rt", encoding="utf-8").read())["build"]
    for arm in ("O0", "O2"):
        for dependency in build_obj["translation_dependencies_by_arm"][arm]:
            path = dependency["path"].removeprefix("<STAGEB_SOURCE_ROOT>/")
            proc = subprocess.run(["git", "-C", str(repo_root), "show",
                                   f"{provenance['source_commit']}:{path}"],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            require(proc.returncode == 0, f"source commit lacks build input {path}")
            require(hashlib.sha256(proc.stdout).hexdigest() == dependency["sha256"],
                    f"{arm}: source dependency digest mismatch for {Path(path).name}")
    translation_unit = build_obj["translation_unit"].removeprefix("<STAGEB_SOURCE_ROOT>/")
    proc = subprocess.run(["git", "-C", str(repo_root), "show",
                           f"{provenance['source_commit']}:{translation_unit}"],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    require(proc.returncode == 0 and hashlib.sha256(proc.stdout).hexdigest() == build_obj["source_sha256"],
            "historical translation unit differs from recorded source digest")
    for event in completed:
        receipt = Path(event["receipt_path"])
        require(sha(receipt) == event["receipt_sha256"], f"{event['run_id']}: event receipt digest")
        entry = published.get(event["run_id"])
        require(entry is not None and sha(receipt) == entry["receipt_sha256"],
                f"{event['run_id']}: raw receipt is not the published receipt")
        raw_receipt = read_json(receipt)
        raw_run = receipt.parent
        for filename, key in (("stdout.bin", "stdout_sha256"), ("stderr.bin", "stderr_sha256")):
            captured = raw_run / filename
            require(sha(captured) == entry[key], f"{event['run_id']}: raw {filename} differs from published digest")
            summary = read_json(capsule / "runs" / event["run_id"] / "receipt-summary.json")
            original_key = "original_" + key
            require(summary[original_key] == sha(captured),
                    f"{event['run_id']}: receipt summary does not bind raw {filename}")
        summary = read_json(capsule / "runs" / event["run_id"] / "receipt-summary.json")
        require(raw_receipt.get("run_id") == event["run_id"]
                and raw_receipt.get("protocol_sha256") == digest,
                f"{event['run_id']}: raw receipt identity")
        require(summary["original_receipt_sha256"] == sha(receipt),
                f"{event['run_id']}: published summary does not bind raw receipt")
        require(summary["executable_sha256"] == raw_receipt.get("executable_sha256"),
                f"{event['run_id']}: target executable digest differs from raw receipt")
        raw_runtime_hashes = [item["sha256"] for item in raw_receipt.get("runtime_files", [])]
        require(summary["runtime_file_sha256"] == raw_runtime_hashes,
                f"{event['run_id']}: runtime file inventory differs from raw receipt")
        # Published output is parsed JSON recompressed losslessly after only
        # the historical source-root path substitution in the build record.
        raw_obj = json.loads((raw_run / "stdout.bin").read_text(encoding="utf-8"))
        pub_obj = json.loads(gzip.open(capsule / "runs" / event["run_id"] / "stdout.json.gz",
                                       "rt", encoding="utf-8").read())
        if event["run_id"] == "build-stageb-correction-20261213":
            raw_path = raw_obj["build"]["translation_unit"]
            suffix = "/research/symbolic_throughput_stage_b_20261213/profile.cpp"
            require(raw_path.endswith(suffix), "raw build translation unit path shape")
            private_root = raw_path[:-len(suffix)]
            def redact(value):
                if isinstance(value, str):
                    return value.replace(private_root, "<STAGEB_SOURCE_ROOT>")
                if isinstance(value, list):
                    return [redact(item) for item in value]
                if isinstance(value, dict):
                    return {key: redact(item) for key, item in value.items()}
                return value
            raw_obj = redact(raw_obj)
        require(raw_obj == pub_obj,
                f"{event['run_id']}: published JSON is not the path-sanitized captured output")
    return {"embedded_audit_status": reconciled["status"], "embedded_receipts": reconciled["receipts"],
            "canonical_ledger_status": "pass_read_only", "canonical_event_count": state["event_count"],
            "canonical_ledger_head": state["ledger_head"], "active_protocol_sha256": digest,
            "completed_new_invocations": len(completed), "reserved_new_invocations": len(reserved),
            "lifetime_invocations_reserved": state["invocations_reserved"],
            "lifetime_charged_cpu_seconds": state["cpu_seconds_charged"],
            "lifetime_charged_wall_seconds": state["wall_seconds_charged"],
            "pending": state["pending"], "raw_receipts_hash_checked": True}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--study-root", type=Path, help="retained Genetik-data study directory")
    parser.add_argument("--source-dir", type=Path, help="pinned Stage B source directory")
    parser.add_argument("--repo-root", type=Path, default=ROOT.parents[1], help="Genetik checkout containing scripts/research_execution.py")
    parser.add_argument("--ledger-dir", type=Path, help="canonical process ledger (defaults to protocol-bound location)")
    parser.add_argument("--output", type=Path, help="write path-free JSON result")
    parser.add_argument("--capsule", type=Path, default=CAPSULE,
                        help="disposable or published evidence capsule directory")
    args = parser.parse_args()
    result = verify_capsule(args.capsule.resolve())
    if args.study_root:
        require(args.source_dir is not None, "--source-dir is required with --study-root")
        result["raw_archive"] = verify_raw(args.study_root.resolve(), args.source_dir,
                                           args.repo_root.resolve(), args.ledger_dir,
                                           args.capsule.resolve())
        result["status"] = "public_capsule_and_raw_archive_pass"
    encoded = json.dumps(result, sort_keys=True, indent=2) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")


if __name__ == "__main__":
    main()
