"""Generate replay tools from the pinned Jetson sources in a scratch directory."""
from pathlib import Path
import sys

src, build = map(Path, sys.argv[1:])


def change(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f'expected exactly one match: {before}')
    return source.replace(before, after)


s = (src / 'pair_screen.cpp').read_text()
s = change(s, 'if (argc != 5)', 'if (argc != 6)')
s = change(s, 'if (terms.size() > 32) terms.erase(terms.begin() + 32, terms.end());', '''
        const auto cap = std::stoul(argv[5]);
        if (cap && terms.size() > cap) terms.erase(terms.begin() + cap, terms.end());''')
s = change(s, 'std::stable_sort(pairs.begin(),pairs.end(),',
           'std::partial_sort(pairs.begin(),pairs.begin()+std::min<std::size_t>(8,pairs.size()),pairs.end(),')
# The comparator is total on distinct (a,b) index pairs. Only the first eight are consumed.
s = change(s, 'auto choice=trackedBuildPair', '''std::cout << seed << '\\t' << batch.generation << '\\t' << slot+1
                << '\\t' << p.a+1 << '\\t' << p.b+1 << '\\n';
            auto choice=trackedBuildPair''')
# Suppress unused term/proposal provenance output in these scratch runs.
for kind in ['term-sources-', 'terms-']:
    s = change(s, 'outputDir + "/' + kind + '" + std::to_string(seed) + ".tsv"', '"/dev/null"')
(build / 'pairs.cpp').write_text(s)

s = (src / 'probe_fresh.cpp').read_text()
a = s.index('const std::vector<Policy> policies{')
b = s.index('};', a)
policies = ['S1', 'S2scale', 'Sdiv', 'LMdivScale', 'SdivScale', 'SrandDivScale']
lines = s[a:b].replace('}, {', '},\n    {').splitlines()
keep = [next(x for x in lines if x.lstrip().startswith('{"' + name + '"')) for name in policies]
s = s[:a] + lines[0] + '\n' + '\n'.join(keep) + '\n' + s[b:]
s = change(s, '        out.push_back({seed,"cpu",policy.name,run(policy,pool,prob,0.0918385,controlSeed)});', '')
s = change(s, '        out.push_back({seed,"cpu","A",run(noFit,winners,prob,0.0918385,controlSeed)});', '')
s = change(s, '    const auto& first = pool.front();',
           '    if (pool.empty()) throw std::invalid_argument("empty");\n    const auto& first = pool.front();')
(build / 'refit.cpp').write_text(s)

# Compare the accelerated ranking as its own arm. Floating-point ties can move.
s = (build / 'pairs.cpp').read_text()
s = change(s, '#undef main', '#undef main\n#include "centered.hpp"')
s = change(s, 'std::vector<ProjectedPair> pairs;', 'CachedProjection cache(terms, train); std::vector<ProjectedPair> pairs;')
s = change(s, 'projectedMse(terms[i],terms[j],train)', 'cache.mse(i,j)')
(build / 'cached.cpp').write_text(s)
