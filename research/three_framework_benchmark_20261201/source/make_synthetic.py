import csv
from pathlib import Path
import numpy as np
out=Path(__file__).resolve().parents[1]/'inputs'/'synthetic.csv'; xs=np.linspace(-1,1,48);ys=0.25+0.6*xs
with out.open('w',newline='') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['x0','y']);w.writerows(zip(xs,ys))
