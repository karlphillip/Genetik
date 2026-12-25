#!/usr/bin/env python3
"""Freeze outputs from the completed replay, then independently score them."""
import argparse
import ast
import csv
import json
import os
import resource
import subprocess
import time
from pathlib import Path

ARMS = ("A", "D", "T", "P", "R")


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def run(argv, stdin_path, stdout_path, stderr_path):
    c0 = time.process_time() + child_cpu()
    t0 = time.monotonic()
    with stdin_path.open("rb") as inp, stdout_path.open("xb") as out, stderr_path.open("xb") as err:
        p = subprocess.Popen([str(x) for x in argv], stdin=inp, stdout=out, stderr=err)
        _, status, _ = os.wait4(p.pid, 0)
        p.returncode = os.waitstatus_to_exitcode(status)
        if p.returncode:
            raise RuntimeError(f"scoring child failed: {argv}, status={p.returncode}")
    return {"argv": [str(x) for x in argv], "cpu_s": time.process_time()+child_cpu()-c0,
            "elapsed_s": time.monotonic()-t0, "returncode": 0}


def child_cpu():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime


def finite(x):
    value = float(x)
    return value if value < float("inf") and value > -float("inf") else None


def literal_unshifted(target):
    class U(ast.NodeTransformer):
        def visit_Call(self, n):
            n = self.generic_visit(n)
            if isinstance(n.func, ast.Name) and n.func.id == "log":
                return ast.BinOp(left=n.args[0], op=ast.Sub(), right=ast.Constant(1.1))
            if isinstance(n.func, ast.Name) and n.func.id == "sqrt":
                return ast.BinOp(left=n.args[0], op=ast.Sub(), right=ast.Constant(1.2))
            return n
    return ast.unparse(ast.fix_missing_locations(U().visit(ast.parse(target, mode="eval"))))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--result", type=Path, required=True)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--gradient", type=Path, required=True)
    p.add_argument("--domain", type=Path, required=True)
    p.add_argument("--witness", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=False)
    targets = {}
    for r in read(a.archive/"candidate-manifest.tsv"):
        targets.setdefault(r["seed"], r["target"])
    candidates = []
    for seed, target in targets.items():
        for arm in ARMS:
            path = a.result/"fits"/arm/seed/"stdout.tsv"
            found = [r for r in read(path) if r.get("arm") == "SdivScale"]
            if len(found) > 1:
                raise ValueError(f"duplicate SdivScale result {arm}/{seed}")
            if not found:
                candidates.append(dict(candidate_id=f"{seed}/{arm}",seed=seed,arm=arm,
                    family="log_radical" if seed.startswith("31417") else "exp_product3",
                    status="missing",target=target,expression=""))
                continue
            r = found[0]
            candidates.append(dict(candidate_id=f"{seed}/{arm}",seed=seed,arm=arm,
                family="log_radical" if seed.startswith("31417") else "exp_product3", status="ok",
                generation=r["generation"],rank=r["rank"],fits=r["fits"],loss_attempts=r["loss_attempts"],
                nodes=r["nodes"],depth=r["depth"],
                expression=r["expression"],stored_train=r["training_mse"],stored_interp=r["interpolation_mse"],
                stored_wide=r["extrapolation_mse"],target=target))
    # Include the archived ordinary and original incorrect control as downstream controls only.
    old_manifest = read(a.archive/"candidate-manifest.tsv")
    for r in old_manifest:
        if r["kind"] in ("ordinary_evolution", "wrong_law_control"):
            candidates.append(dict(candidate_id=r["candidate_id"],seed=r["seed"],arm=r["arm"],
                family=r["family"],status="ok",generation=r["generation"],rank=r["rank"],
                expression=r["expression"],target=r["target"]))
        if r["kind"] == "wrong_law_control" and r["family"] == "log_radical":
            candidates.append(dict(candidate_id=r["seed"]+"/wrong_unshifted_affine",seed=r["seed"],
                arm="control",family=r["family"],status="ok",generation=-1,rank=-1,
                expression=literal_unshifted(r["target"]),target=r["target"]))

    manifest = out/"candidate-manifest.tsv"
    fields = ("candidate_id","seed","arm","family","status","generation","rank","fits",
              "loss_attempts","nodes","depth","expression","target","stored_train","stored_interp","stored_wide")
    with manifest.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter="\t",lineterminator="\n",extrasaction="ignore")
        w.writeheader(); w.writerows(candidates)
    active=[r for r in candidates if r["status"]=="ok"]
    native_in=out/"native-score-input.tsv"
    native_in.write_text("".join(f"{r['seed']}\t{r['expression']}\n" for r in active))
    domain_in=out/"domain-input.tsv"
    domain_in.write_text("".join(f"{r['seed']}\t{r['target']}\t{r['expression']}\n" for r in active))
    witness_in=out/"witness-inputs.jsonl"
    with witness_in.open("w") as f:
        for r in active:
            box=[[.02,2.5],[-.8,.8]] if r["family"]=="log_radical" else [[-1.44,1.44]]*3
            f.write(json.dumps({"id":r["candidate_id"],"target":r["target"],
                                "expression":r["expression"],"box":box},allow_nan=False)+"\n")
    accounting=[]
    accounting.append(run([a.gradient,"--score"],native_in,out/"native-scores.tsv",out/"native-scores.stderr"))
    accounting.append(run([a.domain],domain_in,out/"domain-check.tsv",out/"domain-check.stderr"))
    accounting.append(run(["python3","-B",a.witness,witness_in],witness_in,
                          out/"witnesses.jsonl",out/"witnesses.stderr"))
    (out/"scoring-process-accounting.json").write_text(json.dumps(accounting,indent=2,allow_nan=False)+"\n")
    # Pair native and boundary outputs to the frozen manifest in input order.
    scores=[x.rstrip("\n").split("\t") for x in (out/"native-scores.tsv").read_text().splitlines()]
    domains=[x.rstrip("\n").split("\t") for x in (out/"domain-check.tsv").read_text().splitlines()]
    witnesses=[json.loads(x) for x in (out/"witnesses.jsonl").read_text().splitlines()]
    if len(scores)!=len(active) or len(domains)!=len(active)+1 or len(witnesses)!=len(active):
        raise ValueError("score stage result count mismatch")
    score_map={r["candidate_id"]: {"mse_train":finite(s[1]),"mse_interpolation":finite(s[2]),
        "mse_wide":finite(s[3]),"mse_outside":finite(s[4]),"outside_n":int(s[5]),
        "boundary_valid":d[1]=="1","boundary_points":int(d[2]),"witness":w["status"]}
        for r,s,d,w in zip(active,scores,domains[1:],witnesses)}
    (out/"scored-candidates.json").write_text(json.dumps(score_map,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({"scheduled":len(targets),"arm_candidates":len([r for r in candidates if r["arm"] in ARMS]),
                      "missing":sum(r["status"]!="ok" for r in candidates if r["arm"] in ARMS),
                      "scored":len(active),"process_cpu_s":sum(x["cpu_s"] for x in accounting),
                      "elapsed_s":sum(x["elapsed_s"] for x in accounting)},sort_keys=True))


if __name__ == "__main__":
    main()
