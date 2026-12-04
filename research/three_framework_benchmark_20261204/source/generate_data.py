#!/usr/bin/env python3
"""Generate sealed, fresh benchmark tasks; equations stay in this generator and assessor."""
import csv, hashlib, json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
SEED=202612040419
NTRAIN=128
NHELDOUT=512
TASKS=('polynomial','rational','sinusoidal','mixed','interaction')
def target(task,x):
    if task=='polynomial': return 0.25+0.9*x[:,0]-0.45*x[:,0]**2+0.12*x[:,0]**4
    if task=='rational': return (0.55-0.22*x[:,0]+0.18*x[:,0]**2)/(1.0+0.12*x[:,0]+0.08*x[:,0]**2)
    if task=='sinusoidal': return -0.2+0.9*np.sin(2.1*x[:,0]+0.35)
    if task=='mixed': return (0.42+0.25*x[:,0])/(1.0+0.18*x[:,0]+0.07*x[:,0]**2)+0.3*np.sin(1.4*x[:,0]-0.2)
    if task=='interaction': return 0.15+0.8*x[:,0]*x[:,1]-0.25*x[:,0]+0.35*x[:,1]**2
    raise ValueError(task)
def write(path,x,y):
    with path.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow([*(f'x{i}' for i in range(x.shape[1])),'y'])
        for row,value in zip(x,y):w.writerow([*(format(float(v),'.17g') for v in row),format(float(value),'.17g')])
def main():
    out=ROOT/'inputs';out.mkdir(parents=True,exist_ok=True)
    rng=np.random.Generator(np.random.PCG64(SEED)); files=[]
    for task in TASKS:
        dims=2 if task=='interaction' else 1
        train=rng.uniform(-1,1,(NTRAIN,dims));heldout=rng.uniform(-1,1,(NHELDOUT,dims))
        assert not set(map(tuple,train)).intersection(set(map(tuple,heldout)))
        for split,x in [('training',train),('heldout',heldout)]:
            p=out/f'{task}-{split}.csv';write(p,x,target(task,x))
            files.append({'task':task,'split':split,'rows':len(x),'dimensions':dims,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    (out/'manifest.json').write_text(json.dumps({'generator':'source/generate_data.py','numpy':np.__version__,'pcg64_seed':SEED,'training_rows':NTRAIN,'heldout_rows':NHELDOUT,'domain':[-1,1],'noiseless':True,'exact_binary64_inputs_disjoint':True,'files':files},indent=2)+'\n')
if __name__=='__main__':main()
