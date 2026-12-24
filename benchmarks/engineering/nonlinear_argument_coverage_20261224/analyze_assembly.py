#!/usr/bin/env python3
"""Offline summaries and target-shape audit for retained assembly results."""
import collections, csv, json, pathlib, sys
import audit
ROOT=pathlib.Path(__file__).resolve().parent
R=ROOT/'results'
TRACES={('log_radical',2026127101):R/'log_radical-2026127101-trace.txt',('log_radical',2026127102):R/'log_radical-2026127102-trace.txt',('exp_product3',2026128101):R/'exp_product3-2026128101-trace.txt',('exp_product3',2026128102):R/'exp_product3-2026128102-trace.txt'}
def read_tsv(name):
    with (R/name).open(newline='') as f: return list(csv.DictReader(f,delimiter='\t'))
def parse_trace(path):
    lines=path.read_text().splitlines(); run=[x.split('\t') for x in lines if x.startswith('RUN\t')]
    if len(run)!=1: raise ValueError(f'RUN rows {path}')
    props=collections.defaultdict(list)
    for x in lines:
        if x.startswith('PROPOSAL\t'):
            f=x.split('\t'); props[int(f[1])].append(f[9])
    if len(props)!=20 or any(len(v)!=46 for v in props.values()): raise ValueError('proposal batch coverage')
    return run[0],props

def unary_calls(expr):
    t=audit.tree(expr)
    return [x for x,_ in audit.walk(t) if x[0] in audit.UNARY]
def call_keys(expr): return {audit.form(x,'ac') for x in unary_calls(expr)}
def requirements(target):
    calls=unary_calls(target)
    if len(calls)!=2: raise ValueError(f'expected two target calls: {target}: {calls}')
    return [audit.form(x,'ac') for x in calls]
def both(exprs, req):
    found=set()
    for expr in exprs: found.update(call_keys(expr))
    return all(r in found for r in req)
def pct(n,d): return f'{n}/{d}'

def main():
    terms=read_tsv('assembly-terms.tsv'); sources=read_tsv('assembly-term-sources.tsv'); short=read_tsv('assembly-shortlist.tsv'); pairs=read_tsv('assembly-pairs.tsv'); raw=list(csv.reader((R/'assembly-raw.tsv').open(),delimiter='\t'))
    batches={(x[1],int(x[2]),int(x[3])):x for x in raw[1:] if x[0]=='BATCH'}
    if len(batches)!=80: raise ValueError('must have all 80 batches')
    stage=collections.defaultdict(collections.Counter)
    provenance=collections.defaultdict(collections.Counter)
    details=[]
    for key,stat in sorted(batches.items()):
        fam,seed,gen=key; run,propmap=parse_trace(TRACES[(fam,seed)]); req=requirements(run[5]); propexpr=propmap[gen]
        termrows=[x for x in terms if (x['family'],int(x['seed']),int(x['generation']))==key]
        shortrows=[x for x in short if (x['family'],int(x['seed']),int(x['generation']))==key and x['shortlisted']=='1']
        pairrows=[x for x in pairs if (x['family'],int(x['seed']),int(x['generation']))==key]
        for name, exprs in [('offspring',propexpr),('generated', [x['term_expression'] for x in termrows]),
                            ('training_valid',[x['term_expression'] for x in termrows if x['status']!='domain_invalid']),
                            ('single_fit_legal',[x['term_expression'] for x in termrows if x['status']=='single_fit_valid']),
                            ('shortlist',[x['term_expression'] for x in shortrows])]:
            if both(exprs,req): stage[(fam,name)]['both_batches']+=1
            for i,r in enumerate(req):
                if any(r in call_keys(e) for e in exprs): stage[(fam,name)][f'component{i}_batches']+=1
        src=[x for x in sources if (x['family'],int(x['seed']),int(x['generation']))==key]
        term_hits={int(x['term_index']):{i for i,r in enumerate(req) if r in call_keys(x['term_expression'])} for x in termrows}
        pids=collections.defaultdict(set)
        for x in src:
            pid=int(x['proposal_id']); tid=int(x['term_index'])
            pids[pid].update(term_hits.get(tid,set()))
        same_source=any(all(i in hit for i in range(len(req))) for hit in pids.values())
        if same_source: provenance[(fam,'same_source_offspring_both')]['batches']+=1
        else: provenance[(fam,'only_separate_source_offspring')]['batches']+=1
        for i in range(len(req)):
            provenance[(fam,f'component{i}_source_proposals')]['sum']+=len({pid for pid,hit in pids.items() if i in hit})
        for arm in ('guided','random'):
            a=[x for x in pairrows if x['arm']==arm]
            target_pairs=[x for x in a if both([x['anchor'],x['partner']],req)]
            if target_pairs: stage[(fam,arm+'_selected_pair')]['both_batches']+=1
            valid=[x for x in target_pairs if x['status']=='valid']
            if valid: stage[(fam,arm+'_valid_pair')]['both_batches']+=1
            if any(x['anchor'] != x['partner'] for x in target_pairs):
                # Determine if paired features had independent source offspring.
                text_to_id={t['term_expression']:int(t['term_index']) for t in termrows}
                term_sources=collections.defaultdict(set)
                for x in src: term_sources[int(x['term_index'])].add(int(x['proposal_id']))
                independent=False
                for pair in target_pairs:
                    ai=text_to_id.get(pair['anchor']); bi=text_to_id.get(pair['partner'])
                    if ai is not None and bi is not None and not (term_sources[ai] & term_sources[bi]): independent=True
                if independent: provenance[(fam,arm+'_pair_independent_source_batches')]['batches']+=1
        details.append({'family':fam,'seed':seed,'generation':gen,'requirements':req,
                        'offspring_both':both(propexpr,req),
                        'generated_both':both([x['term_expression'] for x in termrows],req),
                        'train_valid_both':both([x['term_expression'] for x in termrows if x['status']!='domain_invalid'],req),
                        'single_legal_both':both([x['term_expression'] for x in termrows if x['status']=='single_fit_valid'],req),
                        'shortlist_both':both([x['term_expression'] for x in shortrows],req),
                        'same_source_offspring_both':same_source,
                        'guided_pair_both':any(both([x['anchor'],x['partner']],req) for x in pairrows if x['arm']=='guided'),
                        'random_pair_both':any(both([x['anchor'],x['partner']],req) for x in pairrows if x['arm']=='random')})
    out=['stage\tfamily\tcomponent0_batches\tcomponent1_batches\tboth_batches\tdenominator']
    for fam in ('log_radical','exp_product3'):
        for name in ('offspring','generated','training_valid','single_fit_legal','shortlist','guided_selected_pair','guided_valid_pair','random_selected_pair','random_valid_pair'):
            c=stage[(fam,name)];out.append(f"{name}\t{fam}\t{c.get('component0_batches',0)}\t{c.get('component1_batches',0)}\t{c.get('both_batches',0)}\t40")
    (R/'component-attrition.tsv').write_text('\n'.join(out)+'\n')
    (R/'component-attrition-detail.json').write_text(json.dumps(details,indent=2)+'\n')
    print('\n'.join(out))
    prov=['measure\tfamily\tvalue']
    for (fam,name),c in sorted(provenance.items()): prov.append(f'{name}\t{fam}\t{c.get("batches",c.get("sum",0))}')
    (R/'component-provenance.tsv').write_text('\n'.join(prov)+'\n')
    print('PROVENANCE')
    print('\n'.join(prov))
    final=[x for x in raw[1:] if x[0]=='FINAL']
    if len(final)!=12: raise ValueError(f'expected 12 FINAL rows, found {len(final)}')
    print('final rows:',len(final))
    # Compact score summaries. These are descriptive: two datasets per family.
    for fam in ('log_radical','exp_product3'):
        for arm in ('B','guided','random'):
            xs=[x for x in final if x[1]==fam and x[3]==arm]
            vals=[(float(x[5]),float(x[6]),float(x[7])) for x in xs]
            print('SUMMARY',fam,arm,'n',len(xs),'train/interp/extrap',vals)
    print('screen', (R/'assembly-time.txt').read_text().strip())
if __name__=='__main__': main()
