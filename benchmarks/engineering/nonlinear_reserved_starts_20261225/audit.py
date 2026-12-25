"""Post hoc analysis only. Reads committed measurements without refitting."""
import argparse
import csv
import hashlib
import io
import json
import math
import tarfile
from pathlib import Path
from decision import reserve_needed, select


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def pinned(path, digest):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, path)
    return path


def jsonlines(data):
    return [json.loads(line) for line in data.splitlines()]


def tab(data):
    return list(csv.DictReader(io.StringIO(data), delimiter='\t'))


def dump(path, rows):
    with path.open('x') as out:
        w = csv.DictWriter(out, list(rows[0]), delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def key(r):
    return r['generation'], r['rank']


def hit(r, threshold=1e-24):
    return r['boundary_valid'] == 'True' and max(float(r['mse_'+k]) for k in
            ('train', 'interpolation', 'wide')) <= threshold


def compare(x, y):
    wins = sum(hit(a) and not hit(b) for a,b in zip(x,y,strict=True))
    losses = sum(not hit(a) and hit(b) for a,b in zip(x,y,strict=True))
    n = wins + losses
    p = min(1., 2*sum(math.comb(n,i) for i in range(min(wins,losses)+1))/2**n)
    return dict(wins=wins,losses=losses,ties=len(x)-n,descriptive_p=p)


def audit(results, gradient_archive, out):
    per_run = pinned(results/'analysis/per-run.tsv',
        '1d82fd92587c3fccf13267757a7fac8c210b14ec3faaedf1b92292a14a923593')
    archive = pinned(results/'raw/five-arm-replay.tar.gz',
        '63764f357743f5c2a6d23b7087fea3dce0993d7c80613fd5e7418662501821fa')
    old = pinned(gradient_archive,'9e6d2c0952c618757c16fc790f7ffe05ec741914381fa13f8b32734b34c82933')
    with tarfile.open(old) as z:
        procs = jsonlines(z.extractfile('fresh-screen-20261225/process.jsonl').read())
    trace = {r['output'].split('/')[0]:r['cpu_s'] for r in procs if r['output'].endswith('/trace.tsv')}
    files = {}
    with tarfile.open(archive,mode='r|gz') as z:
        for m in z:
            if m.isfile() and (m.name.endswith(('process-accounting.jsonl','fit-history.tsv','stdout.tsv'))
                              or '/full/pair-slots-' in m.name):
                files[m.name.removeprefix('publish-raw/')] = z.extractfile(m).read().decode()
    events = jsonlines(files['process-accounting.jsonl'])
    cpu = {r['label']:r['process_tree_cpu_s'] for r in events if r['returncode']==0}
    require(len(cpu)==len(events)==576,'accounting')
    table = tab(per_run.read_text())
    data = {(r['arm'],r['seed']):r for r in table}
    seeds = sorted(trace)
    require(len(seeds)==72 and len(data)==len(table)==360, 'coverage')
    for r in table:
        require(r['status']=='ok' and r['witness']=='disproved',r['seed'])
        for t in ('1e-12','1e-24'):
            require(str(hit(r,float(t)))==r['hit_'+t],r['seed'])
    results_by_arm = {a:[data[a,i] for i in seeds] for a in 'ADPR'}
    losses, rows = [], []
    for arm in 'PR':
        picked = []
        for i in seeds:
            d, extra = data['D',i],data[arm,i]
            training = {}
            history = {}
            for x in ('A','D',arm):
                path = f'fits/{x}/{i}/'
                native, = [r for r in tab(files[path+'stdout.tsv']) if r['arm']=='SdivScale']
                winner = data[x,i]
                training[x] = float(native['training_mse'])
                require(key(native)==key(winner) and native['expression']==winner['expression']
                        and training[x]==float(winner['mse_train']), (x,i))
                history[x] = tab(files[path+'fit-history.tsv'])
                require(len(history[x])==2 and sum(int(h['loss_attempts']) for h in history[x])
                        == int(winner['loss_attempts']), (x,i,'fits'))
            if arm=='P' and hit(data['A',i],1e-12) and not hit(extra,1e-12):
                def slots(x):
                    return tab(files[f'{x}/{i}/full/pair-slots-{i}.tsv'])
                a = data['A',i]
                number, = [n for n,h in enumerate(history['A'],1)
                           if key(h)==key(a) and h['expression']==a['expression']]
                original, = [r for r in slots('A') if key(r)==key(a)]
                require(original['status']=='ok' and d['expression']==a['expression'], i)
                alt = slots('P')
                copies = [r for r in alt if r['status']=='ok' and r['expression']==original['expression']]
                selected = sum(key(r) in set(map(key,history['P'])) for r in copies)
                same_pair = sum(sorted([r['left'],r['right']])==sorted([original['left'],original['right']])
                                for r in alt)
                losses.append(dict(seed=i,winning_A_fit=number,generation=a['generation'],rank=a['rank'],
                    identical_pair_occurrences_in_P=same_pair,identical_start_occurrences_in_P=len(copies),
                    identical_starts_fitted_by_P=selected,winning_A_input=original['expression']))
            used = reserve_needed(training['D'])
            chosen = select(training['D'], training[arm] if used else None)
            final = extra if chosen=='reserve' else d
            picked.append(final)
            cost = trace[i]+cpu['screen-A-'+i]+cpu['fit-D-'+i]
            add = cpu['screen-'+arm+'-'+i]+cpu['fit-'+arm+'-'+i] if used else 0
            rows.append(dict(seed=i, family=d['family'],reserve=arm,triggered=int(used),
                D_train=training['D'],reserve_train=training[arm] if used else '',
                selected=final['arm'], qualified_24=int(hit(final)),qualified_12=int(hit(final,1e-12)),
                winner_start=next((n for n,r in enumerate(history[final['arm']],1)
                                   if key(r)==key(final) and r['expression']==final['expression']),0),
                extra_attempts=int(extra['loss_attempts']) if used else 0,
                D_cpu=cost,separate_screens_cpu=cost+add))
        results_by_arm['D+'+arm]=picked
    stats = {}
    for a,items in results_by_arm.items():
        stats[a] = dict(hits_24=sum(map(hit,items)),hits_12=sum(hit(r,1e-12) for r in items),
                        invalid=sum(r['boundary_valid']!='True' for r in items),
                        disproved=sum(r['witness']=='disproved' for r in items))
    for arm in 'PR':
        rr = [r for r in rows if r['reserve']==arm]
        stats['D+'+arm].update(triggered=sum(r['triggered'] for r in rr),
            changed=sum(r['selected']==arm for r in rr),extra_attempts=sum(r['extra_attempts'] for r in rr),
            separate_screens_cpu=sum(r['separate_screens_cpu'] for r in rr),
            over_six=[r['seed'] for r in rr if r['separate_screens_cpu']>6])
    for a,b in [('P','A'),('D+P','A'),('D+P','D'),('D+P','D+R')]:
        stats[a+' vs '+b]=compare(results_by_arm[a], results_by_arm[b])
    out.mkdir(parents=True,exist_ok=False)
    dump(out/'decisions.tsv',rows)
    dump(out/'losses.tsv',losses)
    (out/'summary.json').write_text(json.dumps(stats,indent=2,sort_keys=True,allow_nan=False)+'\n')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('results','gradient_archive','out'):
        cli.add_argument(name,type=Path)
    audit(**vars(cli.parse_args()))
