#!/usr/bin/env python3
"""Explicit maintenance command for the two evidence checksum manifests."""
import hashlib,pathlib
root=pathlib.Path(__file__).resolve().parents[1]
def files(paths):
 out=[]
 for spec in paths:
  p=root/spec
  if p.is_dir(): out.extend(q for q in p.rglob('*') if q.is_file())
  elif p.is_file(): out.append(p)
 return sorted(set(out))
def write(path,selected):
 lines=[f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root)}" for p in files(selected)]
 path.parent.mkdir(parents=True,exist_ok=True); path.write_text('\n'.join(lines)+'\n')
write(root/'checksums/frozen.sha256',[
 'inputs/target-v1','plan/target-v1','rehearsal',
 'source/generate_inputs.py','source/assess_models.py','source/bounded_dispatch.py',
 'source/freeze_direct.py','source/search_adapter.cpp'])
write(root/'checksums/derived.sha256',[
 'REPORT.md','SCORECARD.md','evidence/v1','evidence/v2',
 'source/assess_domain_v2.py','source/render_scorecard.py','source/verify_evidence.py',
 'source/write_manifests.py'])
print('wrote checksums/frozen.sha256 and checksums/derived.sha256')
