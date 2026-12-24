#!/usr/bin/env python3
"""Bounded 40-trajectory fresh screen supervisor; all child CPU is charged."""
import os, resource, signal, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
D=Path(__file__).resolve().parent
TR=D/'traces'
OUT=D/'screen-output'
OUT.mkdir(exist_ok=True)
TR.mkdir(exist_ok=True)
PAIR=D/'all-pair-slots.tsv'
CPU_CAP=600.0
ELAPSED_CAP=1200.0
# Conservative debit for archive replay, contract probes and pre-screen pilots run
# before this persistent supervisor was installed. Per-process logs below contain
# exact measured child accounting for this supervised phase.
PRIOR_DEBIT=100.0
start=time.monotonic()
base=resource.getrusage(resource.RUSAGE_CHILDREN)
def child_cpu():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return (r.ru_utime+r.ru_stime)-(base.ru_utime+base.ru_stime)
ledger=[]
def run(label,args,logpath,timeout=90,cwd=None):
    if PRIOR_DEBIT+child_cpu() >= CPU_CAP or time.monotonic()-start >= ELAPSED_CAP:
        raise RuntimeError('aggregate authorized budget exhausted before '+label)
    before=child_cpu(); t0=time.monotonic()
    logpath=Path(logpath); logpath.parent.mkdir(parents=True,exist_ok=True)
    def limits():
        import resource
        resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    try:
        with open(logpath,'wb') as log:
            p=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,preexec_fn=limits,cwd=cwd)
            rc=p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(os.getpgid(p.pid),signal.SIGKILL); p.wait(); rc=124
    used=child_cpu()-before; elapsed=time.monotonic()-t0
    ledger.append((label,rc,used,elapsed,str(logpath)))
    with open(OUT/'supervisor.tsv','w') as f:
        f.write('label\texit\tprocess_cpu_s\telapsed_s\tlog\n')
        for row in ledger:f.write('\t'.join(map(str,row))+'\n')
    if rc!=0: raise RuntimeError(f'{label} exited {rc}; see {logpath}')
    if PRIOR_DEBIT+child_cpu() >= CPU_CAP: raise RuntimeError('aggregate CPU cap reached after '+label)
    if time.monotonic()-start >= ELAPSED_CAP: raise RuntimeError('elapsed cap reached after '+label)

# Interleave families and use the exact frozen dataset/search seeds.
seeds=[]
for i in range(20):
    seeds.append((0,5,2026127201+i))
    seeds.append((1,6,2026128201+i))
trace_bin=str(ROOT/'build/trace_driver')
pair_bin=str(ROOT/'build/pair_screen')
for family,workload,seed in seeds:
    trace=TR/f'{seed}.trace.tsv'
    if not trace.exists():
        run(f'trace-{seed}',[trace_bin,str(workload),'B','10',str(seed),'trace'],OUT/f'trace-{seed}.log')
        # Trace stdout is the immutable proposal record consumed by pair screening.
        log=OUT/f'trace-{seed}.log'
        trace.write_bytes(log.read_bytes())
    else:
        runs=[x for x in trace.read_text().splitlines() if x.startswith('RUN\t')]
        if len(runs)!=1 or int(runs[0].split('\t')[4])!=seed: raise RuntimeError(f'trace identity mismatch: {trace}')
    od=OUT/str(seed); od.mkdir(exist_ok=True)
    run(f'pair-screen-{seed}',[pair_bin,str(family),str(seed),str(trace),str(od)],OUT/f'pair-{seed}.log')

with open(PAIR,'w') as out:
    out.write('seed\tgeneration\trank\tleft\tright\tstatus\ttraining_mse\texpression\n')
    for _,_,seed in seeds:
        p=OUT/str(seed)/f'pair-slots-{seed}.tsv'
        lines=p.read_text().splitlines()
        if not lines or not lines[0].startswith('seed\t'): raise RuntimeError(f'bad pair file {p}')
        for line in lines[1:]: out.write(line+'\n')

# Refit all policies in deterministic ten-dataset batches, keeping each child
# below the 30 CPU-second process limit while preserving all 40 denominators.
REFIT=OUT/'refit-chunks'; REFIT.mkdir(exist_ok=True)
chunks=[]
for chunk in range(4):
    chunk_seeds=[x[2] for x in seeds[chunk*10:(chunk+1)*10]]
    sf=REFIT/f'seeds-{chunk+1}.txt'; sf.write_text(''.join(f'{x}\n' for x in chunk_seeds))
    wd=REFIT/f'work-{chunk+1}'; wd.mkdir(exist_ok=True)
    tsv=REFIT/f'chunk-{chunk+1}.combined';
    run(f'refits-{chunk+1}',[str(ROOT/'build/probe_fresh'),str(PAIR),str(sf)],tsv,timeout=45,cwd=wd)
    lines=tsv.read_text().splitlines()
    table=[x for x in lines if x.startswith('seed\t') or (x and x[0].isdigit())]
    diag=[x for x in lines if x.startswith('refit_cpu_s=')]
    if len(table)<2 or len(diag)>1: raise RuntimeError(f'malformed refit chunk {chunk+1}')
    (REFIT/f'chunk-{chunk+1}.tsv').write_text('\n'.join(table)+'\n')
    (wd/'summary.txt').write_text('\n'.join(diag)+'\n')
    chunks.append(table)
if any(x[0]!=chunks[0][0] for x in chunks): raise RuntimeError('refit headers differ')
allref=REFIT/'all-refits.tsv'
with allref.open('w') as f:
    f.write(chunks[0][0]+'\n')
    for x in chunks:
        for row in x[1:]: f.write(row+'\n')
# Training-selected outputs are now frozen. Assessment scoring and witnesses are
# post-selection diagnostics and cannot affect any arm.
run('post-selection-assessment',['python3',str(D/'score_witness.py')],OUT/'assessment.log',timeout=45,cwd=ROOT)
print(f'COMPLETE\tcharged_child_cpu={child_cpu():.9f}\tprior_conservative_debit={PRIOR_DEBIT:.3f}\tcombined_upper_bound={PRIOR_DEBIT+child_cpu():.9f}\telapsed={time.monotonic()-start:.9f}')
