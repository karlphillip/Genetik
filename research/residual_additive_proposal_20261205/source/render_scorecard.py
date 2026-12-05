#!/usr/bin/env python3
"""Render frozen residual-additive results; no target evaluation or fitting."""
import json,pathlib,sys
root=pathlib.Path(__file__).resolve().parents[1]
scores=json.loads((root/'evidence/v1/heldout-scores.json').read_text())['scores']
ass=json.loads((root/'evidence/v2/domain-and-structure.json').read_text())['scores']
amap={(r['task'],r['method'],r['seed']):r for r in ass}
by={(r['task'],r['method'],r['seed']):r for r in scores}
runroot=root/'plan/target-v1/frozen-program/runs'
lines=['# Residual-guided additive proposal: prospective scorecard','',
       f"Base SHA: `{json.loads((root/'plan/target-v1/pre-target-admission.json').read_text())['base_sha']}`. Frozen program SHA-256: `{(root/'plan/target-v1/frozen-program/PROGRAM.sha256').read_text().strip()}`.",'',
       'Task A: `0.6 + 1.1*x0/(1 + 0.2*x0) + 0.35*sin(2*x0 + 0.25)` on `[-0.96, 0.96]`, 41 training and 32 disjoint held-out rows. Task B: `0.45*x0*x1 + 0.6*sin(x0) + 0.25*x1^2` on the declared `[-1,1]^2` domain, with 49 training and 64 disjoint held-out rows. Both targets are noiseless. Seeds are `73020261`, `73020273`, `73020287`, `73020299` for both tasks.','',
       'The frozen evaluation metric is held-out RMSE divided by `max(1, training-target RMS)`; numerical recovery requires `<= 1e-6`. Paired error ties use an absolute difference of `1e-12`. All equations below are the training-selected frozen winners. No held-out refitting occurred.','',
       '## Paired outcomes','',
       '| Task | Seed | Ordinary normalized RMSE | Residual normalized RMSE | Residual minus ordinary | Pair result |',
       '|---|---:|---:|---:|---:|---|']
pairs=[]
for task in ('A','B'):
 for seed in sorted({s for t,m,s in by if t==task}):
  o=by[(task,'ordinary',seed)]; r=by[(task,'residual',seed)]; delta=r['normalized_rmse']-o['normalized_rmse']
  outcome='tie' if abs(delta)<=1e-12 else ('residual lower' if delta<0 else 'ordinary lower')
  pairs.append((task,seed,outcome))
  lines.append(f"| {task} | {seed} | {o['normalized_rmse']:.12g} | {r['normalized_rmse']:.12g} | {delta:+.12g} | {outcome} |")
for task in ('A','B'):
 ps=[x for x in pairs if x[0]==task]
 lines += ['',f"Task {task}: {sum(x[2]=='residual lower' for x in ps)} residual wins, {sum(x[2]=='ordinary lower' for x in ps)} ordinary wins, {sum(x[2]=='tie' for x in ps)} ties, 0 incomplete pairs. Both arms had 0/4 numerical recoveries."]
lines += ['', '## Per-run winners and work','',
          'Each equation is the returned winner. `Guided lineage` is recorded by the search invocation; ordinary-arm entries are not applicable. Proposal counters are attempts / validated complete trees fitted / useful training improvements / grammar-or-limit rejects / invalid fits. `Search + fit loss attempts` is the shared TrainingObjective charge; candidate evaluations are reported separately. CPU is process-tree CPU; bounded charged wall includes supervisor overhead.','',
          '| Task | Seed | Arm | Process / search stop | Winner equation | Nodes | Held-out normalized RMSE | Exact equation identity | Frozen structural label | Whole-domain divisor assessment | Guided lineage | Candidates | Shared loss attempts | Residual attempts / fitted / useful / rejects / invalid | Proposal node visits | Fit loss / row attempts | LM objectives / Jacobians | CPU s | Child elapsed s | Charged wall s |',
          '|---|---:|---|---|---|---:|---:|---|---|---|---|---:|---:|---|---:|---|---|---:|---:|---:|']
for task in ('A','B'):
 for seed in sorted({s for t,m,s in by if t==task}):
  for arm in ('ordinary','residual'):
   r=by[(task,arm,seed)]; a=amap[(task,arm,seed)]; p=r['proposal']
   receipt=json.loads((runroot/r['run_id']/'receipt.json').read_text())
   equation=r['equation'].replace('|','\\|')
   prop='—' if arm=='ordinary' else f"{p['residual_attempts']} / {p['residual_fitted']} / {p['residual_useful']} / {p['residual_rejections']} / {p['residual_invalid_fits']}"
   status=f"{r['child_process_status']} / {r['search_stop']}"
   fitwork=f"{r['fitting_loss_attempts']} / {r['fitting_row_attempts']}"
   lm=f"{p['residual_lm_objectives']} / {p['residual_lm_jacobians']}"
   lines.append(f"| {task} | {seed} | {arm} | {status} | `{equation}` | {r['nodes']} | {r['normalized_rmse']:.12g} | {a['exact_equivalence']} | {a['structural_classification']} | {a['domain_review_v2']} | {r['lineage']} | {r['candidate_evaluations']} | {r['training_loss_attempts']} | {prop} | {p['residual_proposal_node_visits']} | {fitwork} | {lm} | {r['process_tree_cpu_seconds']:.3f} | {receipt['target_wall_seconds']:.3f} | {r['charged_wall_seconds']:.3f} |")
lines += ['', '## Interpretation','',
          'The frozen structural assessor labels task A as recovered only when it can establish an affine sine component and a nonconstant rational component; task B requires the `x0*x1`, `x1^2`, and `sin(x0)` components. Algebraic exact-equivalence checks use symbolic simplification of the complete returned expression, allowing algebraic rearrangement; unsupported or timed-out proofs remain uncertain. On task A, the structural labels were ordinary 0 recovered / 3 uncertain / 1 not recovered and residual 0 / 0 / 4. On task B, ordinary was 0 / 1 / 3 and residual was 1 / 1 / 2. The task B residual winner at seed 73020299 carries all three component signatures and received the historical structural label `recovered`, but the frozen component recognizer does not exclude additional terms. Its exact full-expression comparison is false, so this is a partial component signature, not a proven recovery of the complete generating equation. Across both tasks, exact comparison established 0 identities, 10 non-identities, and left 6 uncertain.','',
          'The additive exact-rational interval review v2 preserves the original assessment and refines source-divisor validity: task A has no source divisors in any winner; task B has 4 winners with certified nonzero divisors, 2 with an observed zero, and 2 uncertain. A finite held-out fit does not override an original-divisor hole.','',
          'Residual guidance generated and fitted 6,535 complete trees on task A and 5,369 on task B; 5,152 and 4,053 respectively improved the training loss. It consumed 60,139 and 45,590 fit-loss attempts inside the shared training-loss allowance. The ordinary winners used 2,349,600 candidate evaluations over the full campaign; residual-guided winners used 1,257,152, with 105,729 residual-fit loss attempts additionally charged. The same 20-second internal stop and bounded outer allowance applied to both arms.','',
          'The primary structural outcome does not establish a full generating-form recovery advantage. The component recognizer yields one partial task B match on the residual arm; it is not evidence that the whole expression was recovered. Numerical held-out recovery was 0/8 in both arms. Paired predictive error was 4 residual-lower and 4 ordinary-lower, with no ties. Residual guidance produced useful training intermediates and two lower-error winners per task, but the paired results are balanced and the proposal work substantially reduces candidate throughput. Recommendation: keep the feature opt-in and do not promote it on this screen; further confirmation should use a family where the structure test can distinguish an additive residual proposal’s contribution from a partial signature.','']
out=root/'SCORECARD.md'; out.write_text('\n'.join(lines))
print(out)
