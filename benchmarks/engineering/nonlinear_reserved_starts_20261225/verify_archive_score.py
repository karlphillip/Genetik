"""Exercise native scoring and boundary CLI against one retained candidate."""
import argparse
import csv
import json
import subprocess
from pathlib import Path


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def verify(guard, domain, scoring, out):
    out.mkdir(parents=True, exist_ok=False)
    manifest = rows(scoring / "candidate-manifest.tsv")
    candidate, = [r for r in manifest if r["candidate_id"] == "31418012/D"]
    expected = json.loads((scoring / "scored-candidates.json").read_text())[candidate["candidate_id"]]
    inp = out / "score-input.tsv"
    inp.parent.mkdir(parents=True, exist_ok=True)
    inp.write_text(f'{candidate["seed"]}\t{candidate["expression"]}\n')
    result = subprocess.run([str(guard), "--score"], input=inp.read_bytes(),
                            capture_output=True, check=True)
    values = result.stdout.decode().strip().split("\t")
    if len(values) != 6 or int(values[0]) != int(candidate["seed"]):
        raise ValueError("native score output identity")
    measured = [float(x) for x in values[1:5]]
    wanted = [expected[k] for k in ("mse_train", "mse_interpolation", "mse_wide", "mse_outside")]
    if measured != wanted:
        raise ValueError(f"native score mismatch {measured} != {wanted}")
    boundary_input = f'{candidate["seed"]}\t{candidate["target"]}\t{candidate["expression"]}\n'.encode()
    boundary = subprocess.run([str(domain)], input=boundary_input, capture_output=True, check=True)
    rows_out = boundary.stdout.decode().splitlines()
    if len(rows_out) != 2 or rows_out[0] != "seed\tvalid\tchecked":
        raise ValueError("boundary output shape")
    fields = rows_out[1].split("\t")
    domain_rows = rows(scoring / "domain-check.tsv")
    index = manifest.index(candidate)
    if len(domain_rows) != len(manifest):
        raise ValueError("retained boundary rows do not bind manifest order")
    archived = domain_rows[index]
    if fields != [candidate["seed"], archived["valid"], archived["checked"]]:
        raise ValueError(f"boundary mismatch {fields}")
    (out / "native-score.tsv").write_bytes(result.stdout)
    (out / "boundary-check.tsv").write_bytes(boundary.stdout)
    summary = {"candidate_id": candidate["candidate_id"], "score_exact": True,
               "boundary_exact": True, "score_values": measured,
               "boundary_valid": fields[1], "boundary_checked": int(fields[2])}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("guard", type=Path); p.add_argument("domain", type=Path)
    p.add_argument("scoring", type=Path); p.add_argument("out", type=Path)
    a = p.parse_args()
    print(json.dumps(verify(a.guard.resolve(), a.domain.resolve(), a.scoring.resolve(), a.out.resolve()), sort_keys=True))
