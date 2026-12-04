#!/usr/bin/env python3
"""Explicit maintenance command for EVIDENCE-SHA256SUMS."""
import hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 if sys.argv[1:]!=['--write']:
  raise SystemExit('manifest generation is a maintenance operation: pass --write')
 out=ROOT/'EVIDENCE-SHA256SUMS'
 paths=sorted(p for p in ROOT.rglob('*') if p.is_file() and p!=out and '__pycache__' not in p.parts)
 lines=[f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}" for p in paths]
 out.write_text('\n'.join(lines)+'\n')
 print(f'wrote {len(lines)} entries to {out}')
if __name__=='__main__':main()
