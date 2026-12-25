"""Stage the single-pass paired screen from pinned domain-selection sources."""
import argparse
import hashlib
from pathlib import Path

HERE = Path(__file__).parent
PINS = {
    'experiment.hpp': '36fb32dd64e2c1d44f493ff35948562437c19f7f96c961a1270e0a9eba910668',
    'product_terms.cpp': '8acbeefad86216615464491ea9532bbcaa85fe160b3aa43eaeed929f304b4968',
    'random_terms.cpp': '39a8071cf4113ce0dbab2a0e0c433e116c9dc4407cb8e7c8ccd209e268e4f02d',
    'product.cpp': '7bea0b518e2444e4c2623f1e1dc8eb4f611e4a134dacf67c70444311b68eac65',
    'random.cpp': '2934abf885229aa02f0279158afc90d55cfb4c73391c6097796d4d73ce51cb6d',
    'centered.hpp': 'a0ad79d6ff614754b50c3d7d2330d2cef6eb5ef7777c6266c56668c2fc4aca0c',
}


def edit(s,a,b):
    if s.count(a)!=1:
        raise ValueError(a)
    return s.replace(a,b)


def prepare(src,dest):
    units = {name:(src/name).read_bytes() for name in PINS}
    for name,pin in PINS.items():
        if hashlib.sha256(units[name]).hexdigest()!=pin:
            raise ValueError(name)
    dest.mkdir(parents=True,exist_ok=False)
    (dest/'dual.hpp').write_bytes((HERE/'dual.hpp').read_bytes())
    for name in ('experiment.hpp','centered.hpp'):
        (dest/name).write_bytes((src/name).read_bytes())
    for mode in ('product','random'):
        terms=units[mode+'_terms.cpp'].decode()
        terms=edit(terms,'std::ofstream& sourceOut) {',
                   'std::ofstream& sourceOut, std::size_t* originalCount=nullptr) {')
        terms=edit(terms,'    comparison::propose(',
                   '    if (originalCount) *originalCount = out.size();\n    comparison::propose(')
        (dest/(mode+'_terms.cpp')).write_text(terms)
        code='#include "dual.hpp"\n#include <map>\n'+units[mode+'.cpp'].decode()
        code=edit(code,'topDir=root+"/top32"','topDir=root+"/original"')
        code=edit(code,'topOut(topDir,seed);',r'''originalOut(topDir,seed);
    std::ofstream shared(root+"/shared-work.tsv");
    shared<<"seed\tgeneration\tterms\toriginal_terms\tprojections\toriginal_finite\taugmented_finite\tunique_trials\tqr_solves\tqr_work\tfeature_rows\tpublic_rows\thits\tmisses\tranking_bytes\tcpu_s\n";''')
        begin=code.index('        work.open(')
        end=code.index('        slots<<',begin)
        code=code[:begin]+'        if(!slots)throw std::runtime_error("open pair output");\n'+code[end:]
        begin=code.index('        work<<')
        code=code[:begin]+code[code.index('\n',begin):]
        code=edit(code,'std::ofstream slots, work;', 'std::ofstream slots;')
        code=edit(code,'auto expressions=generatedTerms(', 'std::size_t originalCount=0; auto expressions=generatedTerms(')
        code=edit(code,'invalid,sourceOut);','''invalid,sourceOut,&originalCount);
        std::unordered_set<std::string> originalKeys;
        for(std::size_t j=0;j<originalCount;++j) originalKeys.insert(exact(expressions.at(j)));''')
        code=edit(code,'        CachedProjection projection(terms,train);','''        std::vector<bool> isOriginal;
        for(const auto& term:terms) isOriginal.push_back(originalKeys.contains(term.key));
        CachedProjection projection(terms,train);''')
        start=code.index('        const auto sharedCpu=')
        end=code.index('    }\n    return 0;',start)
        (dest/(mode+'.cpp')).write_text(code[:start]+(HERE/'emit.inc').read_text()+code[end:])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('src',type=Path)
    cli.add_argument('dest',type=Path)
    prepare(**vars(cli.parse_args()))
