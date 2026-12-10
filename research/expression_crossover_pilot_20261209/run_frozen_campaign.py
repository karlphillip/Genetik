#!/usr/bin/env python3
"""Run each still-unstarted frozen target slot once through run-program."""
import json
import subprocess
import sys
from pathlib import Path

GATE = Path("/home/karlphillip/workspaces/primeResearcher/Genetik/out/worktrees/expression-crossover-pilot-20261209/scripts/research_execution.py")
PROGRAM = Path("/home/karlphillip/Genetik-data/research-runs/expression-crossover-pilot-20261209/program-r02")
LOG = Path("/home/karlphillip/Genetik-data/research-runs/expression-crossover-pilot-20261209/controller-r02/search-launches.jsonl")


def load_events():
    events_path = Path("/home/karlphillip/.local/state/genetik/research-process-ledgers/expression-crossover-pilot-20261209-v2/process-events.jsonl")
    return [json.loads(line) for line in events_path.read_text().splitlines() if line.strip()]


def main():
    program = json.loads((PROGRAM / "program.json").read_text())
    target_ids = [r["run_id"] for r in program["runs"] if r["phase_id"] == "campaign"]
    if len(target_ids) != 72:
        raise SystemExit(f"refusing: frozen campaign has {len(target_ids)} slots, expected exactly 72")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as log:
        events = load_events()
        for index, run_id in enumerate(target_ids, 1):
            state = json.loads(Path("/home/karlphillip/.local/state/genetik/research-process-ledgers/expression-crossover-pilot-20261209-v2/process-budget.json").read_text())
            if state.get("pending") is not None:
                raise SystemExit(f"stop: unresolved reservation before {run_id}")
            completed = {e["run_id"]: e for e in load_events() if e.get("event") == "completed" and e.get("protocol_sha256") == state.get("frozen_protocol_sha256")}
            if run_id in completed:
                record = {"index": index, "run_id": run_id, "action": "already_terminal_preserved", "status": completed[run_id].get("status")}
                log.write(json.dumps(record, sort_keys=True) + "\n"); log.flush()
                print(json.dumps(record, sort_keys=True), flush=True)
                continue
            reservations = [e for e in load_events() if e.get("event") == "reserved" and e.get("run_id") == run_id]
            if reservations:
                raise SystemExit(f"stop: {run_id} has a reservation without a terminal receipt; refusing retry")
            result = subprocess.run([sys.executable, "-B", str(GATE), "run-program", "--protocol-dir", str(PROGRAM), "--run-id", run_id], text=True, capture_output=True)
            post = json.loads(Path("/home/karlphillip/.local/state/genetik/research-process-ledgers/expression-crossover-pilot-20261209-v2/process-budget.json").read_text())
            current_events = load_events()
            terminal = next((e for e in reversed(current_events) if e.get("event") == "completed" and e.get("run_id") == run_id), None)
            record = {"index": index, "run_id": run_id, "action": "attempted_once", "returncode": result.returncode,
                      "stdout": result.stdout.strip(), "stderr": result.stderr.strip(),
                      "terminal_status": terminal.get("status") if terminal else None,
                      "pending": post.get("pending"), "ledger_head": post.get("ledger_head")}
            log.write(json.dumps(record, sort_keys=True) + "\n"); log.flush()
            print(json.dumps({k: v for k, v in record.items() if k not in {"stdout", "stderr"}}, sort_keys=True), flush=True)
            if post.get("pending") is not None or terminal is None:
                raise SystemExit(f"stop: {run_id} lacks a closed terminal outcome")
    print("campaign search slots processed in frozen order", flush=True)


if __name__ == "__main__":
    main()
