#!/usr/bin/env python3
import csv, hashlib, json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
SEED=2026120101
NTRAIN=96
NTEST=384

def target(task,x):
    rational=(1.0+0.7*x)/(2.0-0.3*x+0.4*x*x)
    if task=='rational': return rational
    if task=='mixed': return rational+0.35*np.sin(1.4*x-0.2)
    raise ValueError(task)

def write(path,x,y):
    with path.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n'); w.writerow(['x0','y']); w.writerows(zip(x.tolist(),y.tolist()))

def main():
    out=ROOT/'inputs'; out.mkdir(parents=True,exist_ok=True)
    rng=np.random.Generator(np.random.PCG64(SEED))
    files=[]
    for task in ('rational','mixed'):
        train=rng.uniform(-1,1,NTRAIN)
        test=rng.uniform(-1,1,NTEST)
        assert not set(train).intersection(test)
        for split,x in [('training',train),('heldout',test)]:
            p=out/f'{task}-{split}.csv'; write(p,x,target(task,x))
            files.append({'task':task,'split':split,'rows':len(x),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    manifest={'generator':'source/generate_data.py','numpy':np.__version__,'pcg64_seed':SEED,'training_rows':NTRAIN,'heldout_rows':NTEST,'domain':[-1,1], 'noiseless':True,'disjoint_by_exact_binary64_input':True,'files':files}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
if __name__=='__main__': main()
