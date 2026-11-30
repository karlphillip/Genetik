#!/usr/bin/env python3
"""Offline consistency checks for the frozen rational-discovery evidence."""
import argparse, base64, csv, hashlib, json, pathlib, re, sys, zlib

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("evidence",type=pathlib.Path); root=ap.parse_args().evidence
    sys.path.insert(0,str(root)); import assess_targets as assessor
    assert (root/"winner-freeze.sha256").read_text().split()[0]==sha(root/"winner-freeze.json")
    assert (root/"frozen/PROGRAM.sha256").read_text().split()[0]==sha(root/"frozen/program.json")
    assert json.loads((root/"frozen/program.json").read_text())["source_commit"]=="50024c2c298204a751395233fb50cd406bc7a8b9"
    rows=[]
    for path in sorted((root/"runs").glob("campaign-task_*-ordinary_lm/outputs/candidate_outputs.json")):
        c=json.loads(path.read_text())[0]
        assert c["process_status"]=="exit_2" and c["equation"] is None and c["trace_complete"] is True
        trace=zlib.decompress(base64.b64decode(c["trace_compressed_b64"])).decode()
        m=re.search(r"TRACE_PREP generation=.*? before=(.*?) after=(.*?) loss=adapter_error=",trace)
        assert m,c["run_id"]
        _,_,_,divisors=assessor.parse_expr(m.group(1))
        assert any(assessor.restrictions_status([d])=="division_restriction_violated" for d in divisors)
        rows.append(c["run_id"])
    assert len(rows)==8 and len({r.split("-")[1] for r in rows})==4
    assert {r.split("-")[0] for r in rows}=={"task_A","task_B"}
    assert assessor.restrictions_status([assessor.parse_expr("x0+x0")[0]])=="division_restriction_violated"
    for task in ("task_A","task_B"):
        with (root/"inputs"/f"{task}-training.csv").open(newline="") as f:
            assert all(float(r["x"])!=0 for r in csv.DictReader(f))
    assert "result.loss.score()" in (root/"trace-instrumentation.patch").read_text()
    assert "fitness has no valid score" in (root/"fitness-invalid-score.txt").read_text()
    report=(root/"REPORT.md").read_text()
    assert "logger" in report and "incomplete runs" in report
    assert "held-out RMSE divided by `max(1, training-target RMS)`" in report
    assert "cannot establish the first algorithmic obstacle" in report
    print(json.dumps({"status":"passed","target_runs":8,"all_traces_complete":True,"terminal_invalid_divisors":8,"x_plus_x_domain_violation":True},sort_keys=True))
if __name__=="__main__":main()
