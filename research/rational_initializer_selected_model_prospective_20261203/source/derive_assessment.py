#!/usr/bin/env python3
"""Derive a scorecard from frozen winners and bounded held-out score outputs."""
import ast,csv,hashlib,json,math,sys
from pathlib import Path
import sympy as sp
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from assessor import assess, expression_tree, divisor_domain


def sympy_tree(source):
    x=sp.Symbol('x0',real=True)
    node=ast.parse(source,mode='eval').body
    def cv(n):
        if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)):
            return sp.Rational(ast.get_source_segment(source,n))
        if isinstance(n,ast.Name) and n.id=='x0': return x
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            v=cv(n.operand); return -v if isinstance(n.op,ast.USub) else v
        if isinstance(n,ast.BinOp):
            a,b=cv(n.left),cv(n.right)
            if isinstance(n.op,ast.Add): return a+b
            if isinstance(n.op,ast.Sub): return a-b
            if isinstance(n.op,ast.Mult): return a*b
            if isinstance(n.op,ast.Div): return a/b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='powi' and len(n.args)==2:
            return cv(n.args[0])**cv(n.args[1])
        raise ValueError(f'not a rational fitter expression: {ast.dump(n)}')
    return x,cv(node)

def classifier(eq):
    if not eq: return {'status':'missing_model','denominator_depends_on_x_after_cancellation':None,'original_divisors':None}
    try:
        x,e=sympy_tree(eq)
        reduced=sp.cancel(e)
        den=sp.factor(sp.denom(reduced))
        constant=sp.simplify(den.subs(x,0))
        if constant != 0:
            den=sp.expand(den/constant)
        dependent=bool(den.has(x))
        domain=divisor_domain(expression_tree(eq))
        return {'status':'classified','reduced_denominator':str(den),
                'denominator_depends_on_x_after_cancellation':dependent,
                'original_divisors':domain}
    except Exception as exc:
        return {'status':'uncertain','denominator_depends_on_x_after_cancellation':None,
                'original_divisors':{'status':'uncertain','reason':str(exc)}}

def read_json(path): return json.loads(Path(path).read_text())
def close(a,b,tol=1e-12): return a is not None and b is not None and abs(a-b)<=tol

def main():
    plan=read_json(ROOT/'plan/frozen-study-plan.json')
    frozen=read_json(ROOT/'results/frozen-winners/freeze-manifest.json')
    byid={r['run_id']:r for r in frozen['runs']}
    scores={}
    for task in ('A','B'):
        out=read_json(ROOT/f'frozen/runs/score-task-{task}/stdout.bin')
        for row in out['rows']: scores[row['run_id']]=row
    rows=[]
    for entry in plan['run_order']:
        rid=entry['run_id']; frozen_row=byid[rid]; score=scores.get(rid)
        if not score: raise SystemExit(f'missing score row: {rid}')
        task=entry['task']
        train=ROOT/f'inputs/task-{task}-training.csv'
        held=(ROOT/f'inputs/task-{task}-heldout.csv').read_bytes()
        fit=frozen_row['fitter_selected_equation']
        fit_class=classifier(fit)
        offered=frozen_row['initializer_equation']
        final=frozen_row['equation']
        raw_output=json.loads((ROOT/'frozen/runs'/rid/'stdout.bin').read_text())
        offered_score=assess(offered,train,held) if offered else None
        final_score=assess(final,train,held,raw_output.get('public_model_predictions')) if final else None
        recorded_init=score.get('initializer_heldout_assessment')
        recorded_final={'normalized_rmse':score.get('normalized_rmse'),
                        'heldout_rmse':score.get('heldout_rmse'),
                        'training_target_rms':score.get('training_target_rms')}
        if offered_score and recorded_init and not close(offered_score['normalized_rmse'],recorded_init.get('normalized_rmse')):
            raise SystemExit(f'offered score disagrees with frozen scorer for {rid}')
        if final_score and not close(final_score['normalized_rmse'],recorded_final['normalized_rmse']):
            raise SystemExit(f'winner score disagrees with frozen scorer for {rid}')
        delta=(final_score['normalized_rmse']-offered_score['normalized_rmse']) if final_score and offered_score else None
        rows.append({
          'run_id':rid,'task':task,'seed':entry['seed'],'arm':entry['arm'],
          'process_status':frozen_row['process_status'],'timed_out':frozen_row['timed_out'],
          'adapter_exit_code':frozen_row['adapter_exit_code'],'fitter_selected_equation':fit,
          'fitted_denominator_after_cancellation':fit_class.get('reduced_denominator'),
          'fitted_denominator_depends_on_x':fit_class.get('denominator_depends_on_x_after_cancellation'),
          'fitted_original_divisor_status':(fit_class.get('original_divisors') or {}).get('status'),
          'initializer_status':raw_output.get('initializer_status'),
          'initializer_detail':raw_output.get('initializer_detail'),
          'initializer_offered':frozen_row['initializer_offered'],
          'initializer_admitted':frozen_row['admitted'],
          'offered_equation':offered,
          'offered_heldout_rmse':offered_score['heldout_rmse'] if offered_score else None,
          'offered_normalized_rmse':offered_score['normalized_rmse'] if offered_score else None,
          'training_target_rms':offered_score['training_target_rms'] if offered_score else (final_score['training_target_rms'] if final_score else None),
          'offered_recovered':offered_score['recovered'] if offered_score else False,
          'offered_original_divisor_status':offered_score['domain']['status'] if offered_score else 'not_assessed',
          'winner_equation':final,
          'winner_heldout_rmse':final_score['heldout_rmse'] if final_score else None,
          'winner_normalized_rmse':final_score['normalized_rmse'] if final_score else None,
          'winner_recovered':final_score['recovered'] if final_score else False,
          'winner_original_divisor_status':final_score['domain']['status'] if final_score else 'not_assessed',
          'winner_score_change_vs_offered':delta,
          'winner_score_worse_than_offered':(delta>0) if delta is not None else None,
          'initializer_work_units':frozen_row['initializer_work_units'],
          'fitting_loss_attempts':frozen_row['fitting_loss_attempts'],
          'lm_objective_evaluations':frozen_row['lm_objective_evaluations'],
          'lm_jacobian_evaluations':frozen_row['lm_jacobian_evaluations'],
          'lm_math_operations':frozen_row['lm_math_operations'],
          'candidate_evaluations':frozen_row['candidate_evaluations'],
          'search_loss_attempts':frozen_row['loss_attempts'],
          'search_row_attempts':raw_output.get('row_attempts'),
          'initializer_cpu_seconds':frozen_row['initializer_cpu_seconds'],
          'search_cpu_seconds':frozen_row['search_cpu_seconds'],
          'total_cpu_seconds':frozen_row['total_cpu_seconds'],
          'bounded_charged_cpu_seconds':json.loads((ROOT/'frozen/runs'/rid/'receipt.json').read_text()).get('charged_cpu_seconds'),
          'bounded_wall_seconds':json.loads((ROOT/'frozen/runs'/rid/'receipt.json').read_text()).get('charged_wall_seconds'),
        })
    pair_rows=[]
    for task in ('A','B'):
        frozen_seeds=list(dict.fromkeys(e['seed'] for e in plan['run_order'] if e['task']==task))
        for seed in frozen_seeds:
            match={(r['arm']):r for r in rows if r['task']==task and r['seed']==seed}
            mean,selected=match.get('mean'),match.get('selected')
            if not mean or not selected or mean['winner_normalized_rmse'] is None or selected['winner_normalized_rmse'] is None:
                outcome='incomplete'; delta=None
            else:
                delta=selected['winner_normalized_rmse']-mean['winner_normalized_rmse']
                outcome='tie' if abs(delta)<=1e-12 else ('selected_better' if delta<0 else 'selected_worse')
            pair_rows.append({'task':task,'seed':seed,
                'mean_normalized_rmse':mean['winner_normalized_rmse'] if mean else None,
                'selected_normalized_rmse':selected['winner_normalized_rmse'] if selected else None,
                'selected_minus_mean':delta,'outcome':outcome,
                'mean_recovered':mean['winner_recovered'] if mean else False,
                'selected_recovered':selected['winner_recovered'] if selected else False})
    result={'study_plan_sha256':hashlib.sha256((ROOT/'plan/frozen-study-plan.json').read_bytes()).hexdigest(),
            'winner_freeze_manifest_sha256':hashlib.sha256((ROOT/'results/frozen-winners/freeze-manifest.json').read_bytes()).hexdigest(),
            'metric':'held-out RMSE / max(1, training-target RMS)',
            'recovery_threshold':1e-6,'paired_absolute_tie_tolerance':1e-12,
            'rows':rows,'pairs':pair_rows}
    (ROOT/'results/assessment.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    with (ROOT/'results/scorecard.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    with (ROOT/'results/paired-outcomes.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(pair_rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(pair_rows)
    summary={}
    for task in ('A','B'):
        p=[r for r in pair_rows if r['task']==task]
        summary[task]={k:sum(r['outcome']==v for r in p) for k,v in
                       [('better','selected_better'),('tie','tie'),('worse','selected_worse'),('incomplete','incomplete')]}
        summary[task]['mean_recoveries']=sum(r['mean_recovered'] for r in p)
        summary[task]['selected_recoveries']=sum(r['selected_recovered'] for r in p)
    print(json.dumps({'status':'derived','rows':len(rows),'pairs':summary,
        'mean_recoveries':sum(r['winner_recovered'] for r in rows if r['arm']=='mean'),
        'selected_recoveries':sum(r['winner_recovered'] for r in rows if r['arm']=='selected'),
        'all_fitted_denominators_depend_on_x':all(r['fitted_denominator_depends_on_x'] is True for r in rows),
        'all_fitted_original_divisors_valid':all(r['fitted_original_divisor_status']=='valid_proven' for r in rows)},sort_keys=True))

if __name__=='__main__': main()
