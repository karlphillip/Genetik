#!/usr/bin/env python3
import csv
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=ROOT/'inputs'/'qualification-training.csv';x=np.linspace(-1,1,64);y=0.25+0.6*x
 with p.open('w',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(['x0','y']);w.writerows((format(float(a),'.17g'),format(float(b),'.17g')) for a,b in zip(x,y))
 print(p)
if __name__=='__main__':main()
