#!/usr/bin/env python3
"""Read-only evidence verifier; --write-manifest is explicit maintenance."""
import argparse, csv, hashlib, json, math, sys
from pathlib import Path
sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(HERE))
import assess_select_v2 as assessor

MANIFEST = STUDY / "results/evidence-manifest.json"

def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()

def files_to_manifest():
    return sorted(p for p in STUDY.rglob("*") if p.is_file() and p != MANIFEST and "__pycache__" not in p.parts and p.suffix != ".pyc")

def write_manifest():
    records={p.relative_to(STUDY).as_posix():sha(p) for p in files_to_manifest()}
    MANIFEST.write_text(json.dumps({"algorithm":"sha256","files":records},sort_keys=True,indent=2)+"\n")
    return records

def verify_manifest():
    m=json.loads(MANIFEST.read_text())
    expected=m["files"]
    actual={p.relative_to(STUDY).as_posix():sha(p) for p in files_to_manifest()}
    if expected != actual:
        missing=sorted(set(expected)-set(actual)); extra=sorted(set(actual)-set(expected))
        changed=sorted(k for k in set(expected)&set(actual) if expected[k]!=actual[k])
        raise ValueError(f"manifest mismatch: missing={missing[:5]}, extra={extra[:5]}, changed={changed[:5]}")
    return len(expected)

def close(a,b,abs_tol=1e-14,rel_tol=1e-10):
    return math.isclose(float(a),float(b),abs_tol=abs_tol,rel_tol=rel_tol)

def verify_scores():
    results=STUDY/"results"
    protocol=json.loads((STUDY/"plan/study-plan.json").read_text())
    frozen=json.loads((results/"frozen-selectors.json").read_text())
    assessment=json.loads((results/"assessment.json").read_text())
    aggregate=json.loads((results/"aggregate.json").read_text())
    plan=protocol["balanced_run_order"]
    byid={r["run_id"]:r for r in frozen["runs"]}
    rows={(r["run_id"],r["selector"]):r for r in assessment["rows"]}
    if len(plan)!=8 or len(byid)!=8 or len(rows)!=24: raise ValueError("expected 8 runs and 24 selector assessments")
    selectors=("ordinary_lowest_training_loss","simplest_train_0_01","simplest_train_1e_6")
    for item in plan:
        rid=item["run_id"]
        output=json.loads((results/f"frozen-v1/runs/{rid}/stdout.bin").read_text())
        train=STUDY/f"inputs/task-{item['task']}-training.csv"
        held=STUDY/f"inputs/task-{item['task']}-heldout.csv"
        selected=assessor.select(output,str(train),item["task"])
        for name in selectors:
            recorded=byid[rid].get(name)
            actual=selected.get(name)
            if (recorded is None)!=(actual is None): raise ValueError(f"{rid} {name}: availability differs from captured selector")
            if actual is None: continue
            if recorded["equation"]!=actual["equation"] or recorded["nodes"]!=actual["nodes"]:
                raise ValueError(f"{rid} {name}: frozen equation or node count differs")
            score=assessor.score(recorded["equation"],str(train),str(held))
            row=rows.get((rid,name))
            if row is None: raise ValueError(f"missing score row {rid} {name}")
            for key in ("heldout_rmse","normalized_rmse"):
                if not close(row[key],score[key]): raise ValueError(f"{rid} {name}: {key} mismatch")
            if row["recovered"] != score["recovered"]: raise ValueError(f"{rid} {name}: recovery mismatch")
            if row["domain"] != score["domain"]: raise ValueError(f"{rid} {name}: domain result mismatch")
    recomputed=[]
    for item in plan:
        rid=item["run_id"]; low=rows[rid,"ordinary_lowest_training_loss"]; strict=rows[rid,"simplest_train_1e_6"]
        if not strict["model_available"]:
            smaller=recovered=None
            outcome="incomplete_missing_model"
        else:
            smaller=strict["nodes"]<low["nodes"]
            recovered=bool(strict["recovered"])
            outcome="strict_smaller_and_recovered" if smaller and recovered else "strict_recovered_not_smaller" if recovered else "strict_smaller_only" if smaller else "neither"
        recomputed.append({"task":item["task"],"seed":item["seed"],"lowest_nodes":low["nodes"],"lowest_error":low["normalized_rmse"],"strict_nodes":strict.get("nodes"),"strict_error":strict.get("normalized_rmse"),"strict_fewer_nodes":smaller,"strict_recovered":recovered,"outcome":outcome})
    actual_pairs={(p["task"],p["seed"]):p for p in recomputed}
    archived_pairs={(p["task"],p["seed"]):p for p in aggregate["pairs"]}
    if actual_pairs != archived_pairs: raise ValueError("paired outcomes differ from frozen selector scores")
    # Rendered scorecard rows must remain aligned to the machine assessment.
    with (results/"scorecard.csv").open(newline="") as f:
        rendered=list(csv.DictReader(f))
    if len(rendered)!=24: raise ValueError("rendered scorecard must contain 24 selector rows")
    for r in rendered:
        source=rows[(r["run_id"],r["selector"])]
        wrong_nodes = (int(r["nodes"]) != source["nodes"]) if source["model_available"] else (r["nodes"] != "")
        if wrong_nodes:
            raise ValueError(f"scorecard node count mismatch: {r['run_id']} {r['selector']}")
    return {"runs":len(plan),"selector_rows":len(rows),"paired_rows":len(recomputed),"strict_smaller_and_recovered":sum(p["outcome"]=="strict_smaller_and_recovered" for p in recomputed)}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--write-manifest",action="store_true",help="maintenance only: regenerate the additive evidence manifest")
    args=ap.parse_args()
    if args.write_manifest:
        print(json.dumps({"manifest_written":str(MANIFEST.relative_to(STUDY)),"files":len(write_manifest())},sort_keys=True));return
    count=verify_manifest()
    scores=verify_scores()
    print(json.dumps({"status":"verified","manifest_files":count,**scores},sort_keys=True))

if __name__=="__main__": main()
