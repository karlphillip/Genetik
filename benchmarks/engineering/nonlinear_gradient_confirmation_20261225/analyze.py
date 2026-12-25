"""Post-selection analysis of frozen fresh outcomes; never performs selection."""
import argparse
import ast
import csv
import importlib.util
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ARMS = ('base', 'gradient', 'both')
THRESHOLDS = (12, 18, 24, 28)


def rows(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


def sign_p(wins, losses):
    n = wins + losses
    if not n:
        return 1.0
    k = min(wins, losses)
    return min(1.0, 2 * math.fsum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))


def paired_bootstrap(values, seed=20261225, iterations=20000):
    if not values:
        return [None, None]
    rng = random.Random(seed)
    n = len(values)
    samples = []
    for _ in range(iterations):
        samples.append(math.fsum(values[rng.randrange(n)] for _ in range(n)) / n)
    samples.sort()
    return [samples[int(.025 * (iterations - 1))], samples[int(.975 * (iterations - 1))]]


def load_shape_module(path):
    spec = importlib.util.spec_from_file_location('pinned_coefficient_shape', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    p.add_argument('--diagnose', type=Path, required=True)
    args = p.parse_args()
    root = args.out.resolve()
    manifest = rows(root/'candidate-manifest.tsv')
    raw_scores = [line.rstrip('\n').split('\t') for line in (root/'native-scores.tsv').read_text().splitlines()]
    domains = list(csv.DictReader((root/'domain-check.tsv').read_text().splitlines(), delimiter='\t'))
    witnesses = [json.loads(line) for line in (root/'witnesses.jsonl').read_text().splitlines() if line.strip()]
    if not (len(manifest) == len(raw_scores) == len(domains) == len(witnesses)):
        raise ValueError('post-score row count mismatch')
    domain_by_id, witness_by_id, score_by_id = {}, {}, {}
    for i, record in enumerate(manifest):
        cid = record['candidate_id']; score = raw_scores[i]
        if len(score) != 6 or int(score[0]) != int(record['seed']):
            raise ValueError(f'{cid}: native score association')
        if int(domains[i]['seed']) != int(record['seed']) or domains[i]['valid'] not in ('0','1'):
            raise ValueError(f'{cid}: domain association')
        if witnesses[i].get('id') != cid:
            raise ValueError(f'{cid}: witness association')
        vals = [float(v) for v in score[1:5]]
        if any(math.isnan(x) for x in vals) or int(score[5]) != 256:
            raise ValueError(f'{cid}: malformed score or outside row count')
        score_by_id[cid] = dict(train=vals[0], interpolation=vals[1], wide=vals[2], outside=vals[3],
                                outside_rows=int(score[5]))
        domain_by_id[cid] = dict(valid=domains[i]['valid']=='1', points=int(domains[i]['checked']))
        witness_by_id[cid] = witnesses[i]
        if record['kind'] == 'full_pool_refit':
            for name, key in [('train','stored_training'), ('interpolation','stored_interpolation'),
                              ('wide','stored_wide')]:
                a, b = vals[['train','interpolation','wide'].index(name)], float(record[key])
                if not (a == b or (math.isinf(a) and math.isinf(b))):
                    raise ValueError(f'{cid}: stored/native {name} score mismatch {a} != {b}')

    schedule = rows(root/'schedule.tsv')
    expected_ids = {int(r['seed']): 'log_radical' if r['pair_family']=='0' else 'exp_product3' for r in schedule}
    if len(schedule) != 72 or len(expected_ids) != 72:
        raise ValueError('schedule coverage')
    candidates = {r['candidate_id']: r for r in manifest}
    hits = {}
    for seed, family in expected_ids.items():
        for arm in ARMS:
            cid = f'{seed}/{arm}'
            if cid not in candidates:
                continue
            s, d = score_by_id[cid], domain_by_id[cid]
            hits[seed,arm] = {k: all(math.isfinite(s[key]) and s[key] <= 10.0**(-k)
                                      for key in ('train','interpolation','wide')) for k in THRESHOLDS}
            hits[seed,arm]['qualified_24'] = hits[seed,arm][24] and d['valid']

    family_reports, paired_all = {}, []
    for family in ('log_radical','exp_product3'):
        ids = [seed for seed, f in expected_ids.items() if f == family]
        fr = dict(datasets=len(ids), arms={})
        for arm in ARMS:
            available = [seed for seed in ids if (seed,arm) in hits]
            fr['arms'][arm] = dict(
                winners=len(available),
                raw_hits={f'1e-{k}':sum(hits[s,arm][k] for s in available) for k in THRESHOLDS},
                qualified_1e24=sum(hits[s,arm]['qualified_24'] for s in available),
                median_mse={split:median(score_by_id[f'{s}/{arm}'][split] for s in available)
                            if available else None for split in ('train','interpolation','wide','outside')},
                domain_invalid=[s for s in available if not domain_by_id[f'{s}/{arm}']['valid']],
                score_invalid={split:[s for s in available if not math.isfinite(score_by_id[f'{s}/{arm}'][split])]
                               for split in ('train','interpolation','wide','outside')})
        pairs = [(s, hits[s,'base']['qualified_24'], hits[s,'gradient']['qualified_24'])
                 for s in ids if (s,'base') in hits and (s,'gradient') in hits]
        wins = sum(not b and g for _,b,g in pairs); losses = sum(b and not g for _,b,g in pairs)
        diff = [int(g)-int(b) for _,b,g in pairs]
        fr['primary'] = dict(paired=len(pairs), wins=wins, losses=losses, ties=len(pairs)-wins-losses,
                             net=wins-losses, exact_two_sided_sign_p=sign_p(wins,losses),
                             paired_percentile_bootstrap_95=paired_bootstrap(diff, seed=20261225 + len(family)))
        family_reports[family] = fr
        paired_all.extend((s,b,g) for s,b,g in pairs)

    wins = sum(not b and g for _,b,g in paired_all); losses = sum(b and not g for _,b,g in paired_all)
    grad_cpu = base_cpu = 0.0
    standalone_over = []
    child_sums = Counter()
    for seed, family in expected_ids.items():
        for arm in ARMS:
            path = root/str(seed)/arm/'cpu.json'
            if not path.exists():
                continue
            row = json.loads(path.read_text())
            standalone = float(row['conservative_total'])
            if standalone > 6.0:
                standalone_over.append(dict(seed=seed,arm=arm,seconds=standalone))
            child_sums[arm] += float(row['child'])
    grad_cpu, base_cpu = child_sums['gradient'], child_sums['base']
    no_12_loss = all(not (hits[s,'base'][12] and not hits[s,'gradient'][12])
                     for s in expected_ids if (s,'base') in hits and (s,'gradient') in hits)
    primary = dict(operational_ids=len({int(Path(x['output']).parts[0]) for x in
                                       map(json.loads,(root/'process.jsonl').read_text().splitlines())
                                       if x['returncode']==0}),
                   scheduled_ids=len(expected_ids), paired=len(paired_all), wins=wins, losses=losses,
                   ties=len(paired_all)-wins-losses, net=wins-losses,
                   exact_two_sided_sign_p=sign_p(wins,losses),
                   paired_percentile_bootstrap_95=paired_bootstrap([int(g)-int(b) for _,b,g in paired_all]),
                   net_positive_each_family=all(r['primary']['net']>0 for r in family_reports.values()),
                   no_base_1e12_hit_lost=no_12_loss,
                   standalone_cost_over_6_seconds=standalone_over,
                   gradient_refit_child_cpu_s=grad_cpu, base_refit_child_cpu_s=base_cpu,
                   gradient_to_base_child_cpu_ratio=(grad_cpu/base_cpu if base_cpu else None))
    primary['criteria'] = dict(coverage=primary['operational_ids']==72,
        net_at_least_12=primary['net']>=12, exact_p_below_005=primary['exact_two_sided_sign_p']<.05,
        positive_net_each_family=primary['net_positive_each_family'], no_1e12_loss=no_12_loss,
        no_standalone_overrun=not standalone_over, gradient_cpu_ratio_at_most_125=bool(base_cpu and grad_cpu<=1.25*base_cpu))

    newly_invalid = []
    for seed in expected_ids:
        if f'{seed}/base' not in candidates or f'{seed}/gradient' not in candidates:
            continue
        def invalid(cid):
            return (not domain_by_id[cid]['valid'] or any(not math.isfinite(score_by_id[cid][k])
                    for k in ('train','interpolation','wide','outside')))
        if invalid(f'{seed}/gradient') and not invalid(f'{seed}/base'):
            newly_invalid.append(seed)
    primary['new_invalid_sampled_or_boundary_predictions'] = newly_invalid
    primary['no_new_invalid_predictions'] = not newly_invalid
    primary['criteria']['no_new_invalid_predictions'] = not newly_invalid

    witnesses_by_kind = defaultdict(Counter)
    for record in manifest:
        w = witness_by_id[record['candidate_id']]
        witnesses_by_kind[record['kind']][w['status']] += 1
    module = load_shape_module(args.diagnose)
    coefficient = []
    target_shapes = {}
    for seed, family in expected_ids.items():
        kind = family
        target = next(r['target'] for r in manifest if int(r['seed'])==seed)
        try:
            target_shapes[seed] = module.shape(target, kind)
        except Exception as e:
            raise ValueError(f'{seed}: target shape failed: {e}')
        for arm in ARMS:
            cid=f'{seed}/{arm}'
            if cid not in candidates: continue
            try:
                shape=module.shape(candidates[cid]['expression'],kind)
                diff={k:float(shape[k]-target_shapes[seed][k]) for k in target_shapes[seed]}
                coefficient.append(dict(seed=seed,family=family,arm=arm,disposition='shape_supported',
                                        shape=shape,target_shape=target_shapes[seed],absolute_differences={k:abs(v) for k,v in diff.items()}))
            except Exception as e:
                coefficient.append(dict(seed=seed,family=family,arm=arm,disposition='shape_not_supported',reason=str(e)))

    per_run=[]
    process={}
    for line in (root/'process.jsonl').read_text().splitlines():
        r=json.loads(line); process[r['output']]=r
    for seed,family in expected_ids.items():
        row=dict(seed=seed,family=family)
        for arm in ARMS:
            cid=f'{seed}/{arm}'
            if cid in candidates:
                s=score_by_id[cid]; row[arm]=dict(candidate_id=cid,expression=candidates[cid]['expression'],
                    generation=candidates[cid]['generation'],rank=candidates[cid]['rank'],scores=s,
                    domain=domain_by_id[cid],witness=witness_by_id[cid],
                    hits={f'1e-{k}':hits[seed,arm][k] for k in THRESHOLDS},qualified_1e24=hits[seed,arm]['qualified_24'])
            else: row[arm]=dict(status='missing_candidate')
            cpu=root/str(seed)/arm/'cpu.json'
            if cpu.exists(): row[arm]['cost']=json.loads(cpu.read_text())
        per_run.append(row)

    process_totals=dict(cpu_s=math.fsum(float(r['cpu_s']) for r in process.values()),
                        elapsed_s=math.fsum(float(r['elapsed_s']) for r in process.values()),
                        calls=len(process), by_stage={})
    for output, record in process.items():
        parts=Path(output).parts
        stage=('trace' if len(parts)>1 and parts[1]=='trace.tsv' else
               'dual_screen' if len(parts)>1 and parts[1]=='pair.stdout' else
               'refit' if len(parts)>2 else 'other')
        process_totals['by_stage'].setdefault(stage,dict(cpu_s=0.0,elapsed_s=0.0,calls=0))
        process_totals['by_stage'][stage]['cpu_s']+=float(record['cpu_s'])
        process_totals['by_stage'][stage]['elapsed_s']+=float(record['elapsed_s'])
        process_totals['by_stage'][stage]['calls']+=1
    per_id_stage=defaultdict(Counter)
    for output, record in process.items():
        parts=Path(output).parts
        if not parts or not parts[0].isdigit(): continue
        stage=('trace' if len(parts)>1 and parts[1]=='trace.tsv' else
               'dual_screen' if len(parts)>1 and parts[1]=='pair.stdout' else
               'refit' if len(parts)>2 else 'other')
        per_id_stage[int(parts[0])][stage]+=1
    complete_invocation_grid=(process_totals['calls']==360 and all(
        per_id_stage[s]==Counter({'trace':1,'dual_screen':1,'refit':3}) for s in expected_ids))
    primary['complete_invocation_grid'] = complete_invocation_grid
    primary['criteria']['coverage'] = complete_invocation_grid and primary['operational_ids']==72

    fit_work={}
    winner_work={}
    stop_counts={}
    for arm in ARMS:
        all_fits=[]; selected_fits=[]; stops=Counter()
        for seed in expected_ids:
            hist=root/str(seed)/arm/'fit-history.tsv'
            out=root/str(seed)/arm/'stdout.tsv'
            if not hist.exists(): continue
            fits=rows(hist); all_fits.extend(fits)
            emitted=rows(out)
            winner=[r for r in emitted if r.get('arm')=='SdivScale']
            if winner:
                match=[r for r in fits if (int(r['generation']),int(r['rank']))==
                       (int(winner[0]['generation']),int(winner[0]['rank']))]
                if len(match)!=1: raise ValueError(f'{seed}/{arm}: winner-fit association')
                selected_fits.extend(match)
            stops.update(r['stop'] for r in fits)
        fit_work[arm]=dict(starts=len(all_fits),loss_attempts=sum(int(r['loss_attempts']) for r in all_fits),
                           jacobians=sum(int(r['jacobians']) for r in all_fits),
                           linear_solves=sum(int(r['linear_solves']) for r in all_fits),
                           stop_reasons=dict(stops))
        winner_work[arm]=dict(starts=len(selected_fits),
                           loss_attempts=sum(int(r['loss_attempts']) for r in selected_fits),
                           jacobians=sum(int(r['jacobians']) for r in selected_fits),
                           linear_solves=sum(int(r['linear_solves']) for r in selected_fits),
                           stop_reasons=dict(Counter(r['stop'] for r in selected_fits)))
    summary=dict(primary=primary, process_tree_costs=process_totals, fit_work_all_starts=fit_work,
                 fit_work_selected_winners=winner_work, families=family_reports,
                 witness_dispositions={k:dict(v) for k,v in witnesses_by_kind.items()},
                 coefficient_shape_comparison=coefficient,
                 winner_switches={arm:sum(candidates.get(f'{s}/{arm}',{}).get('generation') !=
                    candidates.get(f'{s}/base',{}).get('generation') or
                    candidates.get(f'{s}/{arm}',{}).get('rank') != candidates.get(f'{s}/base',{}).get('rank')
                    for s in expected_ids if f'{s}/{arm}' in candidates and f'{s}/base' in candidates)
                    for arm in ('gradient','both')},
                 exploratory_both=dict(child_cpu_s=child_sums['both'],
                    ratio_to_base=(child_sums['both']/base_cpu if base_cpu else None)),
                 witness_note='A disjoint interval counterexample disproves real-function identity; unresolved is not proof; sampled binary64/domain checks are separate.')
    (root/'analysis-summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True,allow_nan=False)+'\n')
    (root/'per-run-analysis.jsonl').write_text(''.join(json.dumps(r,sort_keys=True,allow_nan=False)+'\n' for r in per_run))
    print(json.dumps(primary,indent=2,sort_keys=True,allow_nan=False))


if __name__ == '__main__':
    main()
