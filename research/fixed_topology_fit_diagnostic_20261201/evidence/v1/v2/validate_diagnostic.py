#!/usr/bin/env python3
"""Offline consistency checks for the frozen fixed-topology diagnostic."""
import csv, hashlib, json
from pathlib import Path
R=Path(__file__).resolve().parent
P=R/'frozen-program'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(R/'inputs/task_A-training.csv')=='77ac17cad969dae017802e905e6a8fc50ad8f537797f0aff0b6eea7dd765c158'
assert sha(R/'inputs/task_A-assessment.csv')=='1b1206d0431c0a3a683cf7048abdf59723a27afbfedf6751f2ceae37f8d173d0'
plan=json.loads((R/'frozen-plan.json').read_text())
assert plan['study_plan']['target_calls']==2
assert plan['study_plan']['witness_coefficients_passed_to_runner'] is False
outputs=[]
for rid in ('target-ordinary-lm','target-always-rank-aware-lm'):
    receipt=json.loads((P/'runs'/rid/'receipt.json').read_text())
    out=json.loads((P/'runs'/rid/'stdout.bin').read_text())
    assert receipt['status']=='completed' and receipt['returncode']==0
    assert out['fallback_enabled'] is False and len(out['starting_literals'])==7
    assert out['input_equation']==out['equation'] if rid.endswith('ordinary-lm') else True
    outputs.append(out)
assert outputs[0]['native_lm_stop']=='singular_system' and outputs[0]['public_fit_stop']=='minimum_step'
assert outputs[0]['loss_attempts']==1 and outputs[0]['final_training_mse']==outputs[0]['starting_training_mse']
assert outputs[1]['total_shared_work_units']==170 and outputs[1]['rank_selection_evaluations']==105
assert outputs[1]['selected_literal_indices']==[1,5,12,17]
assert outputs[1]['literal_indices'][-1]==17
assert outputs[1]['returned_literal_values'][-1] > 0
result=json.loads((R/'outputs/offline-assessment.json').read_text())
assert result['results'][0]['selected_coordinates_can_represent_target_with_other_literals_fixed']['representable_with_selected_coordinates']
assert result['results'][1]['selected_coordinates_can_represent_target_with_other_literals_fixed']['representable_with_selected_coordinates']
assert result['results'][1]['rank_aware_kept_g_adjustable'] and not result['results'][1]['g_sign_changed']
assert all(not x['recovered_at_1e-6'] and not x['exact_equivalence'] and x['whole_domain_valid'] for x in result['results'])
score=json.loads((P/'runs/scoring/stdout.bin').read_text())
assert [x['normalized_rmse'] for x in score['outcomes']]==[x['heldout_normalized_rmse'] for x in result['results']]
assert sha((R/'source/offline_assess.py'))==result['assessor_source_sha256']
verification=json.loads((P/'runs/verification/stdout.bin').read_text())
assert verification['status']=='verified' and len(verification['target_run_ids'])==2
print('fixed-topology evidence valid: 2 frozen target fits, 2 selected-coordinate witnesses, 2 held-out misses')
