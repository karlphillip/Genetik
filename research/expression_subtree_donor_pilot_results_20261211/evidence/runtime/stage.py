#!/usr/bin/env python3
"""Bounded dispatcher. Search branch imports no assessment code or held-out manifest."""
import sys
SEARCH_IDS={'synthetic-qualification'}
for task in ('feynman_I_13_12','feynman_I_12_11'):
 for seed in (202612061,202612062,202612063):
  SEARCH_IDS.add(f'{task}-{seed}-baseline');SEARCH_IDS.add(f'{task}-{seed}-subtree-donor')
if len(sys.argv)!=2:raise SystemExit('usage: stage.py FROZEN_RUN_ID')
run_id=sys.argv[1]
if run_id in SEARCH_IDS:
 from search_stage import run_capture
 run_capture(run_id)
else:
 from assessment_stage import verify_exports,score_selected,symbolic_assess,aggregate
 stages={'campaign-verifier':verify_exports,'campaign-numeric-scorer':score_selected,'campaign-symbolic-assessor':symbolic_assess,'campaign-aggregator':aggregate}
 if run_id not in stages:raise SystemExit('run is not allowlisted')
 stages[run_id]()
