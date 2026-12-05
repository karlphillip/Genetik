#!/usr/bin/env python3
"""Offline, additive freeze and score stages for captured bounded outputs."""
import csv,hashlib,json,math,sys
from pathlib import Path
from assess_select import select,score

ROOT=Path(__file__).resolve().parents[1]
PKG=ROOT/"frozen"
ORDER=json.loads((ROOT/"plan/study-plan.json").read_text())["balanced_run_order"]

def load_output(rid):
    p=PKG/"runs"/rid
    receipt=json.loads((p/"receipt.json").read_text()) if (p/"receipt.json").is_file() else {}
    rawbytes=(p/"stdout.bin").read_bytes() if (p/"stdout.bin").is_file() else b""
    try: raw=json.loads(rawbytes)
    except Exception: raw=None
    return raw,receipt,hashlib.sha256(rawbytes).hexdigest()

def freeze():
    rows=[]; search_records=[]
    for item in ORDER:
        rid=item["run_id"];raw,receipt,outsha=load_output(rid)
        row={"run_id":rid,"task":item["task"],"seed":item["seed"],"process_status":receipt.get("status","missing_receipt"),
             "receipt_sha256":hashlib.sha256((PKG/"runs"/rid/"receipt.json").read_bytes()).hexdigest() if (PKG/"runs"/rid/"receipt.json").is_file() else None,
             "search_stdout_sha256":outsha,"candidate_evaluations":raw.get("candidate_evaluations") if raw else None,
             "search_stop":raw.get("stop") if raw else None,"selector_candidate_count":0,"equation_available":False}
        record={"run_id":rid,"selector_candidates":raw.get("selector_candidates",[]) if raw else []}
        search_records.append(record)
        if raw and raw.get("adapter_exit_code")==0 and raw.get("lowest_training_loss"):
            train=ROOT/"inputs"/f"task-{item['task']}-training.csv"
            chosen=select(raw,train,item["task"])
            row.update({"equation_available":True,"selector_candidate_count":chosen["selector_candidate_count"],
                        "ordinary_lowest_training_loss":chosen["ordinary_lowest_training_loss"],
                        "simplest_valid_training_qualifier":chosen["simplest_valid_training_qualifier"],
                        "simplest_empty_reason":chosen["simplest_empty_reason"],
                        "candidate_set_scope":chosen["candidate_set_scope"],
                        "evaluated_structure_evidence":chosen["evaluated_structure_evidence"]})
        else:
            row.update({"ordinary_lowest_training_loss":None,"simplest_valid_training_qualifier":None,
                        "simplest_empty_reason":"search output/model unavailable; no substitute selected"})
        rows.append(row)
    doc={"status":"frozen","selection_phase":"training-only; no held-out CSV opened","runs":rows,"search_records":search_records,
         "selectors":["ordinary_lowest_training_loss","simplest_valid_training_qualifier"],
         "frozen_at":"after all eight target receipts; before held-out assessment"}
    p=ROOT/"results/frozen-selectors.json";p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(doc,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"status":"frozen","runs":len(rows),"models":sum(r["equation_available"] for r in rows),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}))

def assess():
    p=ROOT/"results/frozen-selectors.json";frozen=json.loads(p.read_text())
    if frozen.get("status")!="frozen":raise RuntimeError("selectors have not been frozen")
    outputs=[]
    for row in frozen["runs"]:
        for selector in ("ordinary_lowest_training_loss","simplest_valid_training_qualifier"):
            candidate=row.get(selector)
            record={"run_id":row["run_id"],"task":row["task"],"seed":row["seed"],"selector":selector,
                    "process_status":row["process_status"],"model_available":candidate is not None,
                    "equation":candidate.get("equation") if candidate else None,
                    "nodes":candidate.get("nodes") if candidate else None,
                    "training_mse":candidate.get("training_mse") if candidate else None,
                    "training_normalized_rmse":candidate.get("training_normalized_rmse") if candidate else None}
            if candidate:
                result=score(candidate["equation"],ROOT/"inputs"/f"task-{row['task']}-training.csv",ROOT/"inputs"/f"task-{row['task']}-heldout.csv")
                record.update(result)
            else:record.update({"heldout_rmse":None,"normalized_rmse":None,"recovered":False,"domain":{"status":"not_assessed"}})
            outputs.append(record)
    scores={}
    for task in ("A","B"):
        for seed in json.loads((ROOT/"plan/study-plan.json").read_text())["seeds"][task]:
            low=next((x for x in outputs if x["task"]==task and x["seed"]==seed and x["selector"]=="ordinary_lowest_training_loss"),None)
            simple=next((x for x in outputs if x["task"]==task and x["seed"]==seed and x["selector"]=="simplest_valid_training_qualifier"),None)
            if not low or not simple or low["normalized_rmse"] is None or simple["normalized_rmse"] is None:label="incomplete"
            else:
                delta=simple["normalized_rmse"]-low["normalized_rmse"]
                label="tie" if abs(delta)<=1e-12 else ("simplest_lower_error" if delta<0 else "simplest_higher_error")
            scores.setdefault(task,[]).append({"seed":seed,"outcome":label,
                "lowest_normalized_rmse":low["normalized_rmse"] if low else None,
                "simplest_normalized_rmse":simple["normalized_rmse"] if simple else None,
                "delta_simplest_minus_lowest":(simple["normalized_rmse"]-low["normalized_rmse"]) if low and simple and low["normalized_rmse"] is not None and simple["normalized_rmse"] is not None else None})
    doc={"status":"assessed","frozen_selectors_sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"rows":outputs,"pairs":scores}
    out=ROOT/"results/assessment.json";out.write_text(json.dumps(doc,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"status":"assessed","model_rows":len(outputs),"available_models":sum(bool(r["model_available"]) for r in outputs),"sha256":hashlib.sha256(out.read_bytes()).hexdigest()}))

if __name__=="__main__":
    if len(sys.argv)!=2 or sys.argv[1] not in ("freeze","assess"):raise SystemExit("usage: freeze_and_score.py freeze|assess")
    freeze() if sys.argv[1]=="freeze" else assess()
