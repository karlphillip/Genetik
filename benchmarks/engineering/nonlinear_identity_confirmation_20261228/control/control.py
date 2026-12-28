"""Generate and audit the independent near-grid control on new IDs only."""
import ast
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analyze import analyze
from canonical import form
from runner import PANEL, SMOKE, child_cpu, encode, freeze, require, save

CASES = tuple(98000000+40*f+32+r for f in range(6) for r in range(8))


def prepare(out):
    require(len(set(CASES)) == 48 and set(CASES).isdisjoint(set(PANEL) | set(SMOKE)), 'overlap')
    source = (ROOT/'fixtures.cpp').read_text()
    changes = [
        ('first = 96000000, smoke = 97000000', 'first = 98000000, smoke = 99000000'),
        ('if(index>=240)', 'if(id>=smoke || index>=240 || index%40<32)'),
        ('case 0: return static_cast<double>(dyadic(g))/16.;',
         'case 0: case 4: return static_cast<double>(dyadic(g))/16.;'),
    ]
    for before, after in changes:
        require(source.count(before) == 1, 'unexpected generator')
        source = source.replace(before, after)
    save(out, source.encode())


def unperturbed(target, count):
    tree = ast.parse(target, mode='eval')
    slots = [node for node in ast.walk(tree) if isinstance(node, ast.Constant)
             and 0 < node.value < 1]
    require(len(slots) == count, 'unexpected coefficient count')
    off = 0
    for node in slots:
        unit = round(node.value*16)
        require(5 <= unit <= 14, 'wrong coefficient range')
        grid = unit/16
        if node.value != grid:
            require(node.value in (grid-1e-10, grid+1e-10), 'wrong perturbation')
            off += 1
        node.value = grid
    require(off == 1, 'wrong number of perturbations')
    return form(ast.unparse(tree))


def diagnostics(rows, summary):
    require([row['id'] for row in rows] == list(CASES), 'supplement IDs')
    wrong = {a: [] for a in 'AZRD'}
    for row in rows:
        key = unperturbed(row['target'], 3 if row['family'] == 'log_radical' else 4)
        for arm, choice in row['arms'].items():
            if choice['expression'] and form(choice['expression']) == key:
                wrong[arm].append(row['id'])
    return dict(panel='supplement_only', checked_targets=len(rows), grid_identity_ids=wrong,
                changes=summary['changes_vs_A'], totals=summary['results']['overall'])


def main():
    start = time.monotonic()
    stage = sys.argv[1]
    if stage == 'prepare':
        prepare(Path(sys.argv[2]))
        return
    binary, root = map(Path, sys.argv[2:])
    if stage == 'train':
        freeze(binary, root, CASES)
    else:
        require(stage in ('score', 'verify'), 'stage')
        summary = analyze(binary, root, CASES, check=stage == 'verify')
        rows = [json.loads(line) for line in (root/'per_id.jsonl').read_bytes().splitlines()]
        data = encode(diagnostics(rows, summary))
        if stage == 'verify':
            require((root/'control.json').read_bytes() == data, 'supplement mismatch')
        else:
            save(root/'control.json', data)
    record = dict(stage=stage, process_cpu=time.process_time(),
                  children_cpu=child_cpu(), elapsed=time.monotonic()-start)
    if stage != 'verify':
        save(root/(stage+'.json'), encode(record))
    print(json.dumps(record))


if __name__ == '__main__':
    main()
