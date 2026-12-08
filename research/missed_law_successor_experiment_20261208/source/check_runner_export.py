#!/usr/bin/env python3
"""Check campaign export schema and completion from its bounded receipt."""
import argparse
import json
from pathlib import Path


def check(candidate_path, receipt_path, *, expected_run_id):
    candidates = json.loads(Path(candidate_path).read_bytes())
    receipt = json.loads(Path(receipt_path).read_bytes())
    if not isinstance(candidates, list) or len(candidates) != 1:
        raise ValueError("expected exactly one campaign candidate row")
    candidate = candidates[0]
    required = {"run_id", "seed", "equation", "training_mse", "search_stop", "adapter_wall_seconds"}
    if not required.issubset(candidate):
        raise ValueError(f"candidate export is missing fields: {sorted(required - set(candidate))}")
    if candidate["run_id"] != expected_run_id:
        raise ValueError("candidate run id does not match the bounded invocation")
    if receipt.get("status") != "completed" or receipt.get("returncode") != 0:
        raise ValueError("bounded runner receipt does not establish completion")
    return {"status": "completed", "run_id": candidate["run_id"],
            "receipt_status": receipt["status"], "returncode": receipt["returncode"],
            "search_stop": candidate["search_stop"],
            "adapter_wall_seconds": candidate["adapter_wall_seconds"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.candidate, args.receipt, expected_run_id=args.run_id), sort_keys=True))


if __name__ == "__main__":
    main()
