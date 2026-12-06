#!/usr/bin/env python3
"""Render the frozen study report and paired seed scorecard from saved records."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / 'research/pmlb_external_discovery_20261206'


def load_jsonl(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s]


def fmt(v, digits=6):
    if v is None:
        return '—'
    if isinstance(v, float):
        return f'{v:.{digits}g}'
    return str(v)


def main():
    protocol = json.loads((STUDY / 'protocol.json').read_text())
    manifest = json.loads((STUDY / 'inputs/split-manifest.json').read_text())
    raw = load_jsonl(STUDY / 'outputs/run-records.jsonl')
    verifies = load_jsonl(STUDY / 'outputs/training-verification.jsonl')
    scores = load_jsonl(STUDY / 'outputs/heldout-scores.jsonl')
    winners = load_jsonl(STUDY / 'outputs/winner-scorecard.jsonl')
    q = json.loads((STUDY / 'outputs/qualification/qualification.json').read_text())
    qual_sup = [json.loads(p.read_text()) for p in
                (STUDY / 'outputs/qualification').glob('**/supervisor.json')]
    qual_wall = sum(x.get('wall_seconds', 0) for x in qual_sup)
    qual_cpu = sum(x.get('cpu_seconds', 0) for x in qual_sup)
    scoretime = json.loads((STUDY / 'outputs/scoring-runtime.json').read_text())
    winner_by = {(w['task'], w['framework']): w for w in winners}
    score_by = {(s['task'], s['framework'], s['seed']): s for s in scores}
    record_by = {r['run_id']: r for r in raw}
    verify_by = {r['run_id']: r for r in verifies}
    status_counts = {}
    for r in raw:
        key = f"{r['framework']} / {r['status']}"
        status_counts[key] = status_counts.get(key, 0) + 1
    all_wall = sum(r['wall_seconds'] or 0 for r in raw)
    all_cpu = sum(r['cpu_seconds'] or 0 for r in raw)
    framework_cost = {}
    for f in ('Genetik', 'PySR', 'PyOperon'):
        group = [r for r in raw if r['framework'] == f]
        framework_cost[f] = (sum(r['wall_seconds'] or 0 for r in group),
                             sum(r['cpu_seconds'] or 0 for r in group))
    valid_n = sum(v['export_valid'] for v in verifies)
    missing_n = sum(not r['equation_captured'] for r in raw)
    pyoperon_parity = [v for v in verifies if v['framework'] == 'PyOperon']
    parity_matches = sum(v['native_prediction_status'] == 'match' for v in pyoperon_parity)

    out = []
    def line(s=''):
        out.append(s)
    line('# Prospective PMLB equation-discovery comparison')
    line()
    line('This is a three-task screen comparing ordinary Genetik, PySR, and PyOperon. The inputs, settings, seeds, and order were frozen before any target search in pre-target freeze commit `de0c01f8ad9334627dd92373936193cc70448576`. Target searches ended before selection commit `76f21ae8ad5a40eadaaa36f99d10aecb618dfa59`; the nine model selections were frozen there before held-out scoring.')
    line()
    line('## Result summary')
    line()
    line('| Task | Genetik recovery | PySR recovery | PyOperon recovery |')
    line('|---|---:|---:|---:|')
    for task in ('feynman_I_12_1', 'feynman_I_13_12', 'feynman_I_12_11'):
        line('| ' + task + ' | ' + ' | '.join(
            f"{int(winner_by[(task,f)]['numerical_recovery'])}/1" for f in
            ('Genetik', 'PySR', 'PyOperon')) + ' |')
    line()
    line(f"At the task/framework level, Genetik recovered **1/3**, PySR **3/3**, and PyOperon **0/3**. Each PySR recovery came from a timed-out run's saved Hall-of-Fame export, not a completed outer slot. PySR's selected I.12.11 equation is symbolically equivalent after exact cancellation; its I.13.12 equation passes the numerical threshold but is not exactly equivalent because the saved expression retains a tiny nonzero term. Genetik exactly recovered the three-node I.12.1 product.")
    line()
    line('## Frozen inputs and protocol')
    line()
    line(f"- PMLB repository snapshot: [`{manifest['pmlb_commit']}`](https://github.com/EpistasisLab/pmlb/tree/{manifest['pmlb_commit']}); each dataset payload is pinned by its SHA-256/LFS OID below. The source files are the upstream tab-separated, gzipped payloads.")
    line('- Anonymous input columns are source-order `x0..xN-1`; search and fitting receive only the 512-row training CSV. A SHA-256 rank over source row indices fixes 512 training and 2,048 disjoint held-out rows per task, shared by every framework and seed. The held-out files were not read until the selected-winner freeze existed.')
    line('- Three paired seeds: `202612061`, `202612062`, `202612063`; task order and rotating within-seed framework order are in [protocol.json](protocol.json). The common grammar is `{+, −, ×, ÷, sin}`. One configuration per framework, one CPU, and a 120-second startup-inclusive outer timeout were frozen. Full package, runtime, and configuration details are in [protocol.json](protocol.json) and [environment-lock.json](environment-lock.json).')
    line('- Search sees no reference law or semantic variable name. After selection freeze, scoring maps source headers to anonymous columns. PMLB profile pages identify the column order and observed variable ranges: [I.12.1](https://epistasislab.github.io/pmlb/profile/feynman_I_12_1.html), [I.13.12](https://epistasislab.github.io/pmlb/profile/feynman_I_13_12.html), and [I.12.11](https://epistasislab.github.io/pmlb/profile/feynman_I_12_11.html). Reference laws follow the Feynman equation table in [the ICLR 2023 AI-Feynman comparison](https://openreview.net/pdf?id=OPGy07PojsZ) and [the ICLR 2024 supplementary equation table](https://openreview.net/attachment?id=1iKydVG6pL&name=supplementary_material).')
    line()
    line('| Dataset | Input columns in source order | PMLB payload SHA-256 / LFS OID | Training CSV SHA-256 | Held-out CSV SHA-256 |')
    line('|---|---|---|---|---|')
    semantic = {'feynman_I_12_1': 'mu, Nn', 'feynman_I_13_12': 'm1, m2, r1, r2, G',
                'feynman_I_12_11': 'q, Ef, B, v, theta'}
    for item in manifest['tasks']:
        t = item['dataset']
        line(f"| {t} | {semantic[t]} | `{item['upstream_sha256']}` | `{item['split_csv_sha256'][f'inputs/splits/{t}-training.csv']}` | `{item['split_csv_sha256'][f'inputs/splits/{t}-heldout.csv']}` |")
    line()
    line('The post-freeze reference mappings were `x0*x1`; `x4*x0*x1*(1/x3 - 1/x2)`; and `x0*(x1 + x2*x3*sin(x4))`, respectively. Every feature in the pinned source files lies within `[1,5]`; the source-domain check conservatively evaluates each candidate over `[1,5]^N`. `valid` means interval arithmetic excludes zero from every divisor; `uncertain` means a divisor interval crosses zero, so domain safety was not established.')
    line()
    line('## Qualification and measured costs')
    line()
    line(f"The final adapter qualification used five anonymous inputs and 96 synthetic rows. All three adapters produced exports that were parsed and independently scored. Three 0.25-second deadline probes recorded explicit timeout status. The final v4 success runs cost **150.70 s wall / 98.39 s CPU**; deadline probes cost **0.83 s wall / 0.71 s CPU**. Earlier qualification attempts, including one cold PySR timeout and a PyOperon interpreter mismatch, are preserved; all 15 recorded qualification attempts together cost **{qual_wall:.2f} s wall / {qual_cpu:.2f} s CPU**. These are separate from target-search cost.")
    line()
    line(f"The held-out scoring and symbolic/domain assessment pass cost **{scoretime['elapsed_seconds']:.2f} s wall / {scoretime['child_user_cpu_seconds']+scoretime['child_system_cpu_seconds']:.2f} s CPU**. The scorer verified the selection-freeze checksums before opening held-out CSVs and evaluated all 27 exported equations plus the nine selected winners.")
    line()
    line('## Execution deviation')
    line()
    psr = [r['wall_seconds'] for r in raw if r['framework'] == 'PySR']
    line(f"The supervisor's watchdog checked every 50 ms, sent a timeout signal at the 120-second deadline, then allowed up to five seconds before killing a worker. `wall_seconds` includes polling and cleanup. Thus all nine PySR slots are marked `timeout`, and their measured wall durations were {min(psr):.2f}–{max(psr):.2f} seconds (maximum {max(psr)-120:.2f} seconds beyond the configured deadline). This is a per-slot elapsed-time deviation from the requested 120-second outer limit. No slot was retried. The 27 measured target-slot wall durations sum to **{all_wall:.2f} s ({all_wall/60:.2f} min)**, below the 54-minute aggregate allowance; measured process CPU sums to **{all_cpu:.2f} s**. The wall overrun is watchdog polling/termination time after the deadline signal, but remains included in elapsed wall measurements.")
    line()
    line('| Framework | Slots | Status | Total wall seconds | Total CPU seconds | Added-work counter |')
    line('|---|---:|---|---:|---:|---|')
    for f in ('Genetik', 'PySR', 'PyOperon'):
        w, c = framework_cost[f]
        grp = [r for r in raw if r['framework'] == f]
        counter = ('candidate evaluations and fitting loss attempts' if f == 'Genetik' else
                   'not exposed by adapter' if f == 'PySR' else 'candidate fitness evaluations')
        line(f"| {f} | 9 | {sum(r['status']=='completed' for r in grp)} completed; {sum(r['status']=='timeout' for r in grp)} timed out | {w:.2f} | {c:.2f} | {counter} |")
    line()
    line('## Three outcomes')
    line()
    line('**Numerical recovery** is held-out RMSE divided by `max(1, RMS(training targets))` at or below `1e-6`. **Continuous error** is reported as held-out RMSE and normalized RMSE whether or not that threshold passes. **Symbolic equivalence** is assessed separately by exact simplification; when no exact proof was found, a high-precision rational-point witness can disprove equivalence. `undecidable` is used if neither route settled it. Reference equations were introduced only after the selection freeze.')
    line()
    line('### Paired held-out normalized error changes')
    line()
    line('Changes are PySR or PyOperon normalized RMSE minus Genetik normalized RMSE for the same task and seed; negative favors the named framework.')
    line()
    line('| Task | Seed | Genetik nRMSE | PySR nRMSE | Δ PySR−Genetik | PyOperon nRMSE | Δ PyOperon−Genetik |')
    line('|---|---:|---:|---:|---:|---:|---:|')
    for task in ('feynman_I_12_1', 'feynman_I_13_12', 'feynman_I_12_11'):
        for seed in protocol['seeds']:
            g = score_by[(task, 'Genetik', seed)]['heldout_normalized_rmse']
            p = score_by[(task, 'PySR', seed)]['heldout_normalized_rmse']
            o = score_by[(task, 'PyOperon', seed)]['heldout_normalized_rmse']
            line(f'| {task} | {seed} | {fmt(g,7)} | {fmt(p,7)} | {fmt(p-g,7)} | {fmt(o,7)} | {fmt(o-g,7)} |')
    line()
    line('### All 27 scheduled seed outcomes')
    line()
    line('Each row retains process status independently from export validity. `syntax+finite` means the saved expression parsed under the frozen grammar and returned finite training predictions. Native-vector parity is shown separately where an adapter exposed predictions. Work units are framework-specific and are not directly comparable.')
    line()
    line('| Task | Seed | Framework | Status | Export | Nodes | Train MSE | Held-out RMSE | Held-out nRMSE | Recovery | Symbolic | Divisors | Native parity | CPU s | Wall s | Added work |')
    line('|---|---:|---|---|---|---:|---:|---:|---:|---|---|---|---|---:|---:|---|')
    for r in raw:
        v = verify_by[r['run_id']]
        s = score_by[(r['task'], r['framework'], r['seed'])]
        a = r.get('adapter', {})
        if r['framework'] == 'Genetik':
            work = f"{fmt(a.get('candidate_evaluations'))} candidates / {fmt(a.get('fitting_loss_attempts'))} fit-loss calls"
        elif r['framework'] == 'PyOperon':
            work = f"{fmt(a.get('native_evaluation_counter'))} fitness evaluations"
        else:
            work = 'not exposed'
        parity = v.get('native_prediction_status', 'unavailable')
        if v.get('native_prediction_mismatch_count'):
            parity += f" ({v['native_prediction_mismatch_count']} rows differ)"
        line(f"| {r['task']} | {r['seed']} | {r['framework']} | {r['status']} | {'yes' if v['export_valid'] else 'no'} | {fmt(v.get('nodes'))} | {fmt(v.get('training_mse_independent'),5)} | {fmt(s.get('heldout_rmse'),5)} | {fmt(s.get('heldout_normalized_rmse'),5)} | {'yes' if s.get('numerical_recovery') else 'no'} | {s.get('symbolic_equivalence')} | {s.get('source_divisor_validity')} | {parity} | {fmt(r.get('cpu_seconds'),5)} | {fmt(r.get('wall_seconds'),6)} | {work} |")
    line()
    line(f"Training verification found **{valid_n}/27 parseable finite exports** and **{missing_n} missing exports**. Nine PySR runs timed out but had a saved Hall-of-Fame expression; those candidates were retained and independently scored. No search call failed to launch. PySR exposes no evaluation counter in this adapter. Genetik stopped cooperatively with its `cancelled` reason at 110 seconds. PyOperon returned normally under the frozen 110-second native max-time setting and reported generations and fitness-evaluation counts, but the adapter does not expose a named native stop reason.")
    line(f"PyOperon exported equations for all nine slots; its public prediction vector matched the printed expression under the frozen `2e-7` tolerance for {parity_matches}/9. The remaining mismatches are preserved in `training-verification.jsonl` and `heldout-scores.jsonl`; exports remain syntax/finite valid, but the parity mismatch is a material adapter/numeric-precision limitation when interpreting those equation strings.")
    line()
    line('## Selected equations and task scorecards')
    line()
    line('Selection was one model per task/framework: among the three seed exports, minimum independently recomputed training MSE, then fewer common expression nodes, lexical equation, and lower seed. The selected equation was fixed before held-out reads. The common size is one node per variable or numeric literal (signed literal counts as one) plus one per operator; it need not equal a framework-native complexity value.')
    line()
    for task in ('feynman_I_12_1', 'feynman_I_13_12', 'feynman_I_12_11'):
        line(f'### {task}')
        line()
        line('| Framework | Selected seed | Common nodes | Parse+finite export | Native vector parity | Run | RMSE | nRMSE | Recovery | Symbolic equivalence | Source divisors | CPU s | Wall s | Added work |')
        line('|---|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|---|')
        for f in ('Genetik', 'PySR', 'PyOperon'):
            w = winner_by[(task, f)]
            s = score_by.get((task, f, w['winner_seed'])) if w['winner_seed'] else None
            if not s:
                continue
            r = record_by[s['run_id']]
            a = r.get('adapter', {})
            work = (f"{fmt(a.get('candidate_evaluations'))} candidates; {fmt(a.get('fitting_loss_attempts'))} fit-loss"
                    if f == 'Genetik' else f"{fmt(a.get('native_evaluation_counter'))} fitness evaluations"
                    if f == 'PyOperon' else 'not exposed')
            parity = s.get('native_prediction_status', 'unavailable')
            if s.get('native_prediction_mismatch_count'):
                parity += f" ({s['native_prediction_mismatch_count']} rows differ)"
            line(f"| {f} | {w['winner_seed']} | {w['nodes']} | yes | {parity} | {r['status']} | {fmt(s['heldout_rmse'],7)} | {fmt(s['heldout_normalized_rmse'],7)} | {'yes' if s['numerical_recovery'] else 'no'} | {s['symbolic_equivalence']} | {s['source_divisor_validity']} | {fmt(r['cpu_seconds'],5)} | {fmt(r['wall_seconds'],6)} | {work} |")
        line()
        for f in ('Genetik', 'PySR', 'PyOperon'):
            w = winner_by[(task, f)]
            if w['winner_seed'] is not None:
                line(f"**{f} selected equation (seed {w['winner_seed']}):**")
                line()
                line('```text')
                line(w['equation'])
                line('```')
                line()
    line('## Interpretation and recommendation')
    line()
    line('The clearest repeated difference is the combination of inverse-distance rational structure in I.13.12 and multiplicative trigonometric structure in I.12.11. Across all three paired seeds, PySR exports score at near machine precision on both, while Genetik does not recover either within the `1e-6` threshold. PyOperon approaches both laws more closely than Genetik in some seeds, but none of its selected task winners passes the recovery threshold. On the simpler I.12.1 product, Genetik returns the exact three-node law in every seed; PySR also predicts it to machine precision with a longer expression, and PyOperon does not recover it.')
    line()
    line('**Recommendation: run a larger, newly frozen benchmark before drawing a general framework conclusion.** This screen gives a repeated PySR advantage on two structures and all three tasks numerically, but every PySR target slot hit the time limit, its equations are larger, and the wall supervisor exceeded the nominal timeout during cleanup. PyOperon’s public-vector parity mismatch also deserves adapter precision review. The evidence supports a follow-up benchmark with a strict kill-at-deadline supervisor and explicit prediction-parity qualification; it does not support changing Genetik production defaults.')
    line()
    line('All production defaults are unchanged. The source study, raw PMLB payloads, split files, frozen plan, qualification attempts, all 27 run artifacts, verification records, selections, and held-out scores are preserved under this directory. The report checksum and complete artifact checksums are recorded by `checksums.sha256` after verification.')
    (STUDY / 'REPORT.md').write_text('\n'.join(out) + '\n', encoding='utf-8')

    # A compact machine-readable paired scorecard mirrors the report's paired table.
    paired = STUDY / 'outputs/paired-error-changes.csv'
    with paired.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['task', 'seed', 'Genetik_heldout_nRMSE', 'PySR_heldout_nRMSE',
                         'PySR_minus_Genetik', 'PyOperon_heldout_nRMSE',
                         'PyOperon_minus_Genetik'])
        for task in ('feynman_I_12_1', 'feynman_I_13_12', 'feynman_I_12_11'):
            for seed in protocol['seeds']:
                g = score_by[(task, 'Genetik', seed)]['heldout_normalized_rmse']
                p = score_by[(task, 'PySR', seed)]['heldout_normalized_rmse']
                o = score_by[(task, 'PyOperon', seed)]['heldout_normalized_rmse']
                writer.writerow([task, seed, repr(g), repr(p), repr(p-g), repr(o), repr(o-g)])


if __name__ == '__main__':
    main()
