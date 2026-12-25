"""Generate scratch-only variants from the previous confirmation's staged src directory."""
import hashlib
from pathlib import Path
import argparse

PINS = {
    'assembly_source.cpp': '590155f43afb949f5bad8b8b6141f378f2099de983c72971289872e07a7fbd66',
    'assembly_refine.cpp': '39d472e00d094b4ccffaebdc94f0864d4f5d3e010e10d00bd491207782469d5a',
    'gradient.cpp': '8b65067ec1cc67bc6478eee0d9d507e898aa32d0f4825f4792aaee03fdd824b7',
    'fresh_pair_screen.cpp': '2424889ce382d0be74e92d75f036fdb536ba51b8675a2e47137f631f1cec7d21',
    'centered.hpp': 'a0ad79d6ff614754b50c3d7d2330d2cef6eb5ef7777c6266c56668c2fc4aca0c',
}


def edit(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f'anchor mismatch: {old}')
    return s.replace(old, new)


def stage(src, out):
    original = {}
    for name, pin in PINS.items():
        data = (src/name).read_bytes()
        if hashlib.sha256(data).hexdigest() != pin:
            raise ValueError(name)
        original[name] = data.decode('utf-8')
    out.mkdir(parents=True, exist_ok=False)
    (out/'experiment.hpp').write_bytes(Path(__file__).with_name('experiment.hpp').read_bytes())
    for name in ('assembly_refine.cpp','centered.hpp'):
        (out/name).write_text(original[name])
    prefix = '#include "experiment.hpp"\n'
    # Guard the initial winner, both fit inputs and every prospective replacement.
    probe = original['gradient.cpp']
    probe = edit(probe, '    const auto& first = pool.front();',
                 '    const auto guard = comparison::probes(problem->trainingRows());\n'
                 '    const auto& first = pool.front();')
    probe = edit(probe, '        if (better(current, out.best)) {',
                 '        if (!comparison::valid(checked, guard)) {\n'
                 '            std::cerr << "invalid_fit " << e.generation << " " << e.rank << "\\n";\n'
                 '            continue;\n        }\n        if (better(current, out.best)) {')
    anchor = '        std::sort(all.begin(),all.end(),earlier);'
    probe = edit(probe, anchor, '''        const auto points = comparison::probes(train);
        std::erase_if(all, [&](const auto& e) {
            if (comparison::valid(e.initial.expression, points)) return false;
            std::cerr << "invalid_start " << e.generation << " " << e.rank << "\\n";
            return true;
        });
''' + anchor)
    (out/'guard.cpp').write_text(prefix + probe)
    tree = edit(probe, 'using Signature = std::array<ExpressionKind, 2>;',
                'using Signature = std::array<comparison::Shape, 2>;')
    tree = edit(tree, 'Signature s{left.nodes().back().kind(), right.nodes().back().kind()};',
                'Signature s{comparison::shape(left), comparison::shape(right)};')
    tree = edit(tree, 'for (auto k : s) require(expressionArity(k) == 1,',
                'for (const auto& k : s) require(expressionArity(k.back().first) == 1,')
    (out/'tree.cpp').write_text(prefix + tree)
    hook = '    return out;\n}\nstruct Term {'
    for mode in ('product', 'random'):
        add = '''    comparison::propose(dimensions, batch.seed, RANDOM, limits,
        [&](Expression e, auto i, auto j, auto kind, auto op) {
            const auto label = kind == ExpressionKind::Multiply ? "mul" :
                               kind == ExpressionKind::Add ? "add" : "sub";
            const auto desc = std::string("supplement_") + label + "_" +
                              std::to_string(i) + "_" + std::to_string(j);
            add(std::move(e), -1, 0, desc, unaryName(op), {});
        });
'''.replace('RANDOM', str(mode == 'random').lower())
        gen = edit(original['assembly_source.cpp'], hook, add+hook)
        (out/(mode+'_terms.cpp')).write_text(prefix + gen)
        screen = edit(original['fresh_pair_screen.cpp'], '#include "assembly_source.cpp"',
                      '#include "'+mode+'_terms.cpp"')
        # Original source rows contain two fields omitted from their header.
        screen = edit(screen, 'sourceOut<<"generation', 'sourceOut<<"family\\tseed\\tgeneration')
        (out/(mode+'.cpp')).write_text(screen)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('src',type=Path)
    cli.add_argument('out',type=Path)
    args = cli.parse_args()
    stage(args.src,args.out)
