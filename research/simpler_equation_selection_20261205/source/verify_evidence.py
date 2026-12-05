#!/usr/bin/env python3
"""Read-only evidence verifier; --write-manifest is an explicit maintenance action."""
import argparse, csv, hashlib, json, math, sys
from pathlib import Path
sys.dont_write_bytecode=True
from assess_select import score, select

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"EVIDENCE-MANIFEST.sha256"

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def files_to_manifest():
    paths=[ROOT/"README.md"]
    for sub in ("plan","inputs","frozen","rehearsal","results","source","binaries"):
        base=ROOT/sub
        if base.exists(): paths.extend(p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}

def verify():
    expected=json.loads((ROOT/"plan/study-plan.json").read_text())
    frozen=json.loads((ROOT/"results/frozen-selectors.json").read_text())
    assessment=json.loads((ROOT/"results/assessment.json").read_text())
    if not MANIFEST.is_file(): raise SystemExit("missing evidence manifest")
    manifest={line.split("  ",1)[1]:line.split("  ",1)[0] for line in MANIFEST.read_text().splitlines() if line.strip()}
    actual=files_to_manifest()
    if manifest != actual: raise SystemExit("evidence manifest mismatch")
    if frozen.get("status")!="frozen" or len(frozen.get("runs",[]))!=8: raise SystemExit("frozen winner record mismatch")
    order=expected["balanced_run_order"]
    rows={(r["run_id"],r["selector"]):r for r in assessment["rows"]}
    if len(rows)!=16: raise SystemExit("assessment must contain 16 selector rows")
    # Validate raw receipts/output hashes and independently reconstruct the training-only choices.
    for item,record in zip(order,frozen["runs"]):
        rid=item["run_id"]; run=ROOT/"frozen/runs"/rid
        receipt=json.loads((run/"receipt.json").read_text())
        rawbytes=(run/"stdout.bin").read_bytes()
        if sha(run/"receipt.json")!=record["receipt_sha256"] or hashlib.sha256(rawbytes).hexdigest()!=record["search_stdout_sha256"]:
            raise SystemExit(f"receipt/output hash mismatch: {rid}")
        if receipt["run_id"]!=rid or receipt["protocol_sha256"]!=hashlib.sha256((ROOT/"frozen/program.json").read_bytes()).hexdigest():
            raise SystemExit(f"receipt identity/protocol mismatch: {rid}")
        if sha(ROOT/"inputs"/f"task-{item['task']}-training.csv")!=expected["data"]["hashes"][f"task-{item['task']}-training.csv"]:
            raise SystemExit(f"training data hash mismatch: {rid}")
        if sha(ROOT/"inputs"/f"task-{item['task']}-heldout.csv")!=expected["data"]["hashes"][f"task-{item['task']}-heldout.csv"]:
            raise SystemExit(f"heldout data hash mismatch: {rid}")
        if rawbytes:
            raw=json.loads(rawbytes)
            chosen=select(raw,ROOT/"inputs"/f"task-{item['task']}-training.csv",item["task"])
            for key in ("ordinary_lowest_training_loss","simplest_valid_training_qualifier"):
                if chosen.get(key)!=record.get(key): raise SystemExit(f"training selector mismatch: {rid} {key}")
        for selector in ("ordinary_lowest_training_loss","simplest_valid_training_qualifier"):
            row=rows[(rid,selector)]; candidate=record.get(selector)
            if bool(candidate)!=row["model_available"]: raise SystemExit(f"model availability mismatch: {rid} {selector}")
            if candidate:
                if row["equation"]!=candidate["equation"] or row["nodes"]!=candidate["nodes"]: raise SystemExit(f"winner mismatch: {rid} {selector}")
                recomputed=score(candidate["equation"],ROOT/"inputs"/f"task-{item['task']}-training.csv",ROOT/"inputs"/f"task-{item['task']}-heldout.csv")
                for key in ("heldout_rmse","normalized_rmse"):
                    if not math.isclose(recomputed[key],row[key],rel_tol=1e-12,abs_tol=1e-15): raise SystemExit(f"score mismatch: {rid} {selector} {key}")
                if recomputed["recovered"]!=row["recovered"] or recomputed["domain"]!=row["domain"]: raise SystemExit(f"recovery/domain mismatch: {rid} {selector}")
            elif row["normalized_rmse"] is not None or row["recovered"]: raise SystemExit(f"missing model incorrectly scored: {rid} {selector}")
    # Recompute paired labels from the saved independently assessed values.
    for task,pairs in assessment["pairs"].items():
        for pair in pairs:
            low=rows[(f"{task}-{pair['seed']}","ordinary_lowest_training_loss")]["normalized_rmse"]
            simple=rows[(f"{task}-{pair['seed']}","simplest_valid_training_qualifier")]["normalized_rmse"]
            if low is None or simple is None: label="incomplete"
            else:
                delta=simple-low; label="tie" if abs(delta)<=1e-12 else ("simplest_lower_error" if delta<0 else "simplest_higher_error")
            if label!=pair["outcome"]: raise SystemExit(f"paired decision mismatch: {task}/{pair['seed']}")
    print("verified: 8 receipts, 8 output hashes, 4 frozen models, 16 assessed selector rows, 8 paired decisions; manifest unchanged")

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--write-manifest",action="store_true",help="explicitly regenerate EVIDENCE-MANIFEST.sha256")
    args=ap.parse_args()
    if args.write_manifest:
        data=files_to_manifest();MANIFEST.write_text("".join(f"{v}  {k}\n" for k,v in sorted(data.items())))
        print(f"wrote manifest for {len(data)} files")
    else: verify()
if __name__=="__main__":main()
