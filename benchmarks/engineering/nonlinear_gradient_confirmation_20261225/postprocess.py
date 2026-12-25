"""Freeze training-selected candidates into independent score/domain/witness inputs."""
import argparse
import ast
import csv
import io
import json
from pathlib import Path

ARMS = ('base', 'gradient', 'both')


def tsv(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


def replace_calls(node, replacements):
    class Rewrite(ast.NodeTransformer):
        def visit_Call(self, n):
            n = self.generic_visit(n)
            if isinstance(n.func, ast.Name) and n.func.id in replacements:
                return replacements[n.func.id](n.args[0])
            return n
    return ast.unparse(ast.fix_missing_locations(Rewrite().visit(ast.parse(node, mode='eval'))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('schedule', type=Path)
    parser.add_argument('--reuse-if-identical', action='store_true')
    args = parser.parse_args()
    root = args.out.resolve()
    schedule = tsv(args.schedule)
    rows = []
    for item in schedule:
        seed, family = int(item['seed']), 'log_radical' if item['pair_family'] == '0' else 'exp_product3'
        trace_lines = (root/str(seed)/'trace.tsv').read_text().splitlines()
        run = [line.split('\t') for line in trace_lines if line.startswith('RUN\t')]
        if len(run) != 1 or int(run[0][4]) != seed:
            raise ValueError(f'{seed}: trace/run association')
        target = run[0][5]
        ordinary = [line.split('\t', 14) for line in trace_lines if line.startswith('STAGE\t')
                    and line.split('\t', 3)[2] == 'final_returned']
        if len(ordinary) != 1:
            raise ValueError(f'{seed}: ordinary evolutionary winner missing/duplicate')
        candidates = []
        for arm in ARMS:
            path = root/str(seed)/arm/'stdout.tsv'
            lines = path.read_text().splitlines()
            headers = [i for i, line in enumerate(lines) if line.startswith('seed\tmode\tarm\t')]
            if len(headers) != 1:
                raise ValueError(f'{seed}/{arm}: stdout header')
            parsed = list(csv.DictReader(lines[headers[0]:], delimiter='\t'))
            found = [r for r in parsed if r.get('arm') == 'SdivScale']
            if len(found) > 1 or (found and int(found[0]['seed']) != seed):
                raise ValueError(f'{seed}/{arm}: selected candidate identity')
            if found:
                r = found[0]
                candidates.append(dict(candidate_id=f'{seed}/{arm}', seed=seed, family=family,
                    kind='full_pool_refit', arm=arm, generation=int(r['generation']), rank=int(r['rank']),
                    expression=r['expression'], stored_training=float(r['training_mse']),
                    stored_interpolation=float(r['interpolation_mse']),
                    stored_wide=float(r['extrapolation_mse'])))
        candidates.append(dict(candidate_id=f'{seed}/ordinary', seed=seed, family=family,
            kind='ordinary_evolution', arm='ordinary', generation=int(ordinary[0][4]), rank=0,
            expression=ordinary[0][14], stored_training=float(ordinary[0][6]),
            stored_interpolation=float(ordinary[0][7]), stored_wide=float(ordinary[0][8])))
        # Offline, deliberately wrong structural controls. They never enter fitting or selection.
        if family == 'log_radical':
            control = replace_calls(target, {'log': lambda x: x, 'sqrt': lambda x: x})
            control_id = f'{seed}/wrong_affine_log_radical'
        else:
            control = replace_calls(target, {'exp': lambda x: ast.BinOp(left=ast.Constant(1),
                op=ast.Add(), right=x)})
            control_id = f'{seed}/wrong_linearized_exp'
        candidates.append(dict(candidate_id=control_id, seed=seed, family=family, kind='wrong_law_control',
            arm='control', generation=-1, rank=-1, expression=control,
            stored_training=None, stored_interpolation=None, stored_wide=None))
        for candidate in candidates:
            candidate['target'] = target
            rows.append(candidate)

    fields = ('candidate_id','seed','family','kind','arm','generation','rank','expression','target',
              'stored_training','stored_interpolation','stored_wide')
    buffer=io.StringIO(newline='')
    writer=csv.DictWriter(buffer,fieldnames=fields,delimiter='\t',lineterminator='\n')
    writer.writeheader(); writer.writerows(rows)
    manifest_text=buffer.getvalue()
    score_lines=[]; domain_lines=[]; witness_lines=[]
    for r in rows:
        score_lines.append(f"{r['seed']}\t{r['expression']}\n")
        domain_lines.append(f"{r['seed']}\t{r['target']}\t{r['expression']}\n")
        box = [[.02,2.5],[-.8,.8]] if r['family']=='log_radical' else [[-1.44,1.44]]*3
        witness_lines.append(json.dumps(dict(id=r['candidate_id'],target=r['target'],expression=r['expression'],box=box),
                                       allow_nan=False)+'\n')
    for name, text in (('candidate-manifest.tsv',manifest_text),('native-score-input.tsv',''.join(score_lines)),
                       ('domain-input.tsv',''.join(domain_lines)),('witness-inputs.jsonl',''.join(witness_lines))):
        dest=root/name
        if dest.exists():
            if not args.reuse_if_identical or dest.read_text()!=text:
                raise ValueError(f'refusing to overwrite or reuse changed postprocess input: {dest}')
        else:
            dest.write_text(text)
    print(json.dumps(dict(candidates=len(rows), scheduled_ids=len(schedule), families={
        k: sum(x['pair_family']==k for x in schedule) for k in ('0','1')}), sort_keys=True))


if __name__ == '__main__':
    main()
