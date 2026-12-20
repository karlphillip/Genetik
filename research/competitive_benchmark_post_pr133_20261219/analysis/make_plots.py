#!/usr/bin/env python3
"""Render sanitized workload-level comparison plots from build_evidence.py output."""
import argparse
import csv
from pathlib import Path
import matplotlib.pyplot as plt

p=argparse.ArgumentParser(); p.add_argument('--results',type=Path,required=True); a=p.parse_args()
rows=list(csv.DictReader((a.results/'scorecard.csv').open()))
colors={'A':'#4c78a8','B':'#f58518','C':'#54a24b','PySR':'#e45756','PyOperon':'#b279a2'}
fig,ax=plt.subplots(figsize=(8,5))
for r in rows:
    x=float(r['total_process_tree_cpu_seconds']); y=int(r['primary_recoveries']); label=r['configuration']
    ax.scatter(x,y,color=colors[label],label=label,alpha=.72,s=42)
ax.set_xscale('log'); ax.set_xlabel('Total authenticated process-tree CPU across scheduled runs (s)')
ax.set_ylabel('Numerical recoveries (workload/configuration)'); ax.set_title('Recovery versus measured process CPU')
handles,labels=ax.get_legend_handles_labels(); by=dict(zip(labels,handles)); ax.legend(by.values(),by.keys(),ncol=3,frameon=False)
fig.tight_layout(); fig.savefig(a.results/'recovery-vs-cpu.png',dpi=180); plt.close(fig)

runs=list(csv.DictReader((a.results/'per-run-results.csv').open()))
fig,ax=plt.subplots(figsize=(8,5))
for label,color in colors.items():
    data=[r for r in runs if r['configuration']==label and r['heldout_status']=='scored']
    x=[int(r['nodes']) for r in data if r['nodes'] and r['normalized_rmse']]
    y=[float(r['normalized_rmse']) for r in data if r['nodes'] and r['normalized_rmse']]
    ax.scatter(x,y,color=color,label=label,alpha=.62,s=24)
ax.set_yscale('log'); ax.set_xlabel('Expression node count'); ax.set_ylabel('Independent held-out normalized RMSE')
ax.set_title('Held-out accuracy versus expression size'); ax.legend(ncol=3,frameon=False)
fig.tight_layout(); fig.savefig(a.results/'accuracy-vs-complexity.png',dpi=180); plt.close(fig)
