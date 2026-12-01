#!/usr/bin/env python3
"""Verify the additive retrospective package without rewriting frozen evidence."""
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
manifest_path = ROOT / "outputs/frozen-winners/manifest.json"
verification_path = ROOT / "results/verification-retrospective.json"
assessment_path = ROOT / "results/assessment-retrospective.json"
record_path = ROOT / "results/retrospective-assessment-record.json"
for p in (manifest_path, verification_path, assessment_path, record_path):
    if not p.is_file(): raise SystemExit(f"missing evidence: {p.relative_to(ROOT)}")
manifest = json.loads(manifest_path.read_text())
verification = json.loads(verification_path.read_text())
assessment = json.loads(assessment_path.read_text())
if len(manifest["winners"]) != 18: raise SystemExit("expected 18 frozen winners")
if verification["frozen_count"] != 18 or sum(x["training_status"] == "verified" for x in verification["verification"]) != 18:
    raise SystemExit("retrospective verification does not cover all frozen models")
if len(assessment["scores"]) != 16 or len(assessment["rational_control"]) != 2:
    raise SystemExit("retrospective assessment coverage mismatch")
for rec in manifest["winners"]:
    p = ROOT / "outputs/frozen-winners" / rec["path"]
    if sha(p) != rec["sha256"]: raise SystemExit(f"frozen checksum mismatch: {p.name}")
# Inventory every evidence file, including raw run records and all package receipts.
out = ROOT / "results/final-verification-retrospective.json"
files = sorted(p for p in ROOT.rglob("*") if p.is_file() and p != out)
checksums = [{"path": str(p.relative_to(ROOT)), "sha256": sha(p)} for p in files]
out.write_text(json.dumps({"status":"verified", "evidence_file_count":len(files), "frozen_winner_count":18, "search_assessments":16, "rational_control_assessments":2, "retrospective_training_models_verified":18, "checksums":checksums}, sort_keys=True, indent=2)+"\n")
print(json.dumps({"status":"verified", "evidence_file_count":len(files), "sha256":sha(out)}, sort_keys=True))
