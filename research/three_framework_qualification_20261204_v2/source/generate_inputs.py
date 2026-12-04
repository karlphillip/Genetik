#!/usr/bin/env python3
"""Deterministic, disposable synthetic data for qualification only."""
import csv,hashlib,json,math
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
def write(path,rows,cols):
    with path.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow([f'x{i}' for i in range(cols)]+['y']);w.writerows(rows)
def main():
    ROOT.joinpath('inputs').mkdir(exist_ok=True)
    # Train/held-out points are disjoint alternating nodes on [-1,1].
    train_x=np.linspace(-1,1,33)[::2]
    held_x=np.linspace(-1,1,33)[1::2]
    # The framework qualification task is a compact sinusoid, not a benchmark target.
    f=lambda x: .25+.45*np.sin(1.1*x)
    write(ROOT/'inputs/sinusoid-training.csv',[(float(x),float(f(x))) for x in train_x],1)
    write(ROOT/'inputs/sinusoid-heldout.csv',[(float(x),float(f(x))) for x in held_x],1)
    # Specialist control exercises the public rational export with x-dependent denominator.
    g=lambda x:(.3+.2*x)/(1+.25*x)
    write(ROOT/'inputs/rational-training.csv',[(float(x),float(g(x))) for x in train_x],1)
    write(ROOT/'inputs/rational-heldout.csv',[(float(x),float(g(x))) for x in held_x],1)
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'inputs').glob('*.csv'))}
    (ROOT/'inputs/manifest.json').write_text(json.dumps({'purpose':'synthetic adapter and stage qualification only','training_rows':len(train_x),'heldout_rows':len(held_x),'generator':'numpy.linspace; alternating indices; binary64 labels','sha256':hashes},indent=2,sort_keys=True)+'\n')
    print(json.dumps({'status':'generated','hashes':hashes},sort_keys=True))
if __name__=='__main__':main()
