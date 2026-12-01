#!/usr/bin/env python3
import hashlib,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
checks=[]
for p in sorted((ROOT/"outputs"/"frozen-winners").glob("*.json")):
 if p.name=="manifest.json":continue
 json.loads(p.read_text());checks.append({"path":p.name,"sha256":sha(p)})
for p in (ROOT/"results"/"assessment.json",ROOT/"results"/"verification.json",ROOT/"results"/"scorecard.md"):
 if not p.is_file():raise RuntimeError(f"missing final evidence {p.name}")
checks.extend({"path":p.name,"sha256":sha(p)} for p in (ROOT/"results"/"assessment.json",ROOT/"results"/"verification.json",ROOT/"results"/"scorecard.md"))
result={"final_package":"verified","frozen_winner_count":len(checks)-3,"checksums":checks}
out=ROOT/"results"/"final-verification.json";out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps({"status":"verified","checksum_count":len(checks),"sha256":sha(out)},sort_keys=True))
