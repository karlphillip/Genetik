#!/usr/bin/env python3
"""Summarize completed fresh records without rescoring or selecting candidates."""
import csv, math, statistics
from pathlib import Path

D = Path(__file__).resolve().parent / "fresh-confirmation"
read = lambda p: list(csv.DictReader(open(p, newline=""), delimiter="\t"))
datasets = read(D / "datasets.tsv")
arms = read(D / "arms.tsv")
complete = {}
for d in datasets:
    seed = d["seed"]
    for pool in ("full", "top32"):
        p = D / "work" / seed / f"refit-{pool}" / "cpu-primary" / "stdout.tsv"
        if not p.exists(): continue
        for r in read(p):
            if r["arm"] == "SdivScale": complete.setdefault(seed, {})[pool] = r

def hit(r): return float(r["training_mse"]) <= 1e-12 and float(r["interpolation_mse"]) <= 1e-12
out = []
for seed, pools in sorted(complete.items(), key=lambda x: int(x[0])):
    if set(pools) != {"full", "top32"}: continue
    family = next(x["family"] for x in datasets if x["seed"] == seed)
    a,b = pools["full"],pools["top32"]
    out.append({"family":family,"seed":seed,"full_hit":int(hit(a)),"top32_hit":int(hit(b)),
      "full_training_mse":a["training_mse"],"full_interpolation_mse":a["interpolation_mse"],
      "full_wider_mse":a["extrapolation_mse"],"top32_training_mse":b["training_mse"],
      "top32_interpolation_mse":b["interpolation_mse"],"top32_wider_mse":b["extrapolation_mse"],
      "full_nodes":a["nodes"],"top32_nodes":b["nodes"],"full_loss_attempts":a["loss_attempts"],
      "top32_loss_attempts":b["loss_attempts"],"full_refit_cpu_s":a["cpu_s"],"top32_refit_cpu_s":b["cpu_s"]})
if out:
    with (D/"completed-primary.tsv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]),delimiter="\t",lineterminator="\n");w.writeheader();w.writerows(out)
lines=[f"completed paired primary datasets: {len(out)} / 80"]
for family in ("log_radical","exp_product3"):
    rr=[r for r in out if r["family"]==family]
    wins=sum(r["full_hit"]>r["top32_hit"] for r in rr);losses=sum(r["full_hit"]<r["top32_hit"] for r in rr)
    n=wins+losses
    p=min(1.0,2.0*sum(math.comb(n,k) for k in range(min(wins,losses)+1))/(2.0**n)) if n else 1.0
    inf_full=sum(not math.isfinite(float(r["full_interpolation_mse"])) for r in rr)
    inf_top=sum(not math.isfinite(float(r["top32_interpolation_mse"])) for r in rr)
    wide_full=sum(not math.isfinite(float(r["full_wider_mse"])) for r in rr)
    wide_top=sum(not math.isfinite(float(r["top32_wider_mse"])) for r in rr)
    aa=[x for x in arms if x["family"]==family]
    cpu={pool:statistics.median(float(x["total_cpu_s"]) for x in aa if x["pool"]==pool) for pool in ("full","top32")}
    nodes={pool:statistics.median(int(r[f"{pool}_nodes"]) for r in rr) for pool in ("full","top32")}
    lines.append(f"{family}: n={len(rr)}, full={sum(r['full_hit'] for r in rr)}, top32={sum(r['top32_hit'] for r in rr)}, paired wins/losses/ties={wins}/{losses}/{len(rr)-wins-losses}, descriptive exact p={p:.9g}, invalid interpolation={inf_full}/{inf_top}, invalid wider={wide_full}/{wide_top}, median wider MSE={statistics.median(float(r['full_wider_mse']) for r in rr):.9g}/{statistics.median(float(r['top32_wider_mse']) for r in rr):.9g}, median arm CPU={cpu['full']:.6g}/{cpu['top32']:.6g}s, median nodes={nodes['full']}/{nodes['top32']}")
wins=sum(r["full_hit"]>r["top32_hit"] for r in out);losses=sum(r["full_hit"]<r["top32_hit"] for r in out)
n=wins+losses
p=min(1.0,2.0*sum(math.comb(n,k) for k in range(min(wins,losses)+1))/(2.0**n)) if n else 1.0
lines.append(f"overall observed: full={sum(r['full_hit'] for r in out)}, top32={sum(r['top32_hit'] for r in out)}, wins/losses/ties={wins}/{losses}/{len(out)-wins-losses}, descriptive exact p={p:.9g}")
pr=read(D/"process-accounting.tsv")
lines.append(f"fresh supervised child CPU={sum(float(r['cpu_s']) for r in pr):.9f}s; summed child elapsed={sum(float(r['wall_s']) for r in pr):.9f}s; maximum observed child RSS={max(int(r['peak_rss_kb']) for r in pr)} KiB")
work=[]
for p in (D/"work").glob("*/pairs/full/pair-work-*.tsv"):
    work.extend(read(p))
lines.append(f"completed full-pool pair generations={len(work)}; maximum pair-vector estimate={max((int(x['pair_vector_peak_bytes']) for x in work),default=0)} bytes; maximum eligible terms={max((int(x['valid_features']) for x in work),default=0)}")
lines.append(f"arm CPU ceiling violations={sum(r['within_ceiling']=='0' for r in arms)} of {len(arms)} completed arms")
(D/"partial-summary.txt").write_text("\n".join(lines)+"\n")
print("\n".join(lines))
