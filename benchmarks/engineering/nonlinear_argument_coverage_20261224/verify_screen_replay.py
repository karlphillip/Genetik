#!/usr/bin/env python3
"""Run the frozen offline screen again and compare every non-timing result."""
import pathlib, re, shutil, subprocess, sys, tempfile
ROOT=pathlib.Path(__file__).resolve().parent
RESULTS=ROOT/'results'
TRACES=[RESULTS/'log_radical-2026127101-trace.txt',RESULTS/'log_radical-2026127102-trace.txt',RESULTS/'exp_product3-2026128101-trace.txt',RESULTS/'exp_product3-2026128102-trace.txt']
SIDECARS=('assembly-terms.tsv','assembly-shortlist.tsv','assembly-pairs.tsv')
def stable(raw):
    out=[]
    for line in raw.splitlines():
        if line.startswith('BATCH\t'):
            f=line.split('\t'); out.append('\t'.join(f[:19]+f[28:]))
        elif line.startswith('FINAL\t'):
            out.append(line)
    return out

def main():
    if len(sys.argv)!=2: raise SystemExit('usage: verify_screen_replay.py /path/to/assembly_screen')
    binary=pathlib.Path(sys.argv[1]).resolve()
    expected=(RESULTS/'assembly-raw.tsv').read_text()
    with tempfile.TemporaryDirectory(prefix='genetik-assembly-replay-') as td:
        temp=pathlib.Path(td)
        for p in TRACES: shutil.copy2(p,temp/p.name)
        run=subprocess.run([str(binary),str(temp)],capture_output=True,text=True,check=True)
        m=re.search(r'SCREEN\tcpu_s=([0-9.eE+-]+)\telapsed_s=([0-9.eE+-]+)\tcompleted_batches=(\d+)\tcapped=(\d+)',run.stderr)
        if not m: raise ValueError(f'missing screen accounting: {run.stderr}')
        cpu,elapsed,batches,capped=float(m.group(1)),float(m.group(2)),int(m.group(3)),int(m.group(4))
        if cpu>300 or elapsed>600 or batches!=80 or capped: raise ValueError('replay exceeded cap or omitted batches')
        if stable(run.stdout)!=stable(expected): raise ValueError('non-timing BATCH/FINAL records changed')
        for name in SIDECARS:
            if (temp/name).read_bytes()!=(RESULTS/name).read_bytes(): raise ValueError(f'deterministic sidecar differs: {name}')
        print(f'deterministic replay matched: 80 batches; process CPU {cpu:.3f}s; elapsed {elapsed:.3f}s')
if __name__=='__main__': main()
