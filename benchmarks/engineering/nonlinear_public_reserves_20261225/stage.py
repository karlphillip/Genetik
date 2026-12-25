"""Reuse the frozen feature, projection and fitting kernels. Omit all archived mains."""
from pathlib import Path
import argparse
import hashlib

HASHES = {
    "shared/product.cpp": "c85a637dcf82f34e19b13946a1438dfaf58c9865cb16707045b59d10db096a15",
    "shared/product_terms.cpp": "50f38263fce7859d99fc2004bdf7a0b81924e1e3fd4cf5071841c779f836f25e",
    "shared/centered.hpp": "a0ad79d6ff614754b50c3d7d2330d2cef6eb5ef7777c6266c56668c2fc4aca0c",
    "shared/experiment.hpp": "36fb32dd64e2c1d44f493ff35948562437c19f7f96c961a1270e0a9eba910668",
    "shared/dual.hpp": "5df4fb7a630c2551cb5a3de5378de89ba2971b26d3e5ce133381de2dc75f8e0a",
    "fresh/assembly_refine.cpp": "b57735c36e638a7b939d462e8136a3528f187cb8fd130f59712c86cb02258687",
    "fresh/guard.cpp": "c6e9b450320dbb6b363fca5aab45477668fddf499e3d2124fe0d246ac7e715f5",
}


def stage(build, out):
    src = {}
    for path, digest in HASHES.items():
        data = (build/path).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(path)
        src[Path(path).name] = data.decode()

    def part(file, first, last):
        return ''.join(src[file].splitlines(keepends=True)[first-1:last])

    out.mkdir(parents=True, exist_ok=False)
    for name in ('experiment.hpp', 'dual.hpp'):
        (out/name).write_text(src[name])
    # Line ranges below apply only to the exact SHA-256 inputs above.
    a, g = 'assembly_refine.cpp', 'guard.cpp'
    fit = '#include "experiment.hpp"\n'+part(a,1,24)+part(a,25,27)+part(a,49,53)+part(a,176,190)
    fit += part(g,12,34).replace('namespace {','') + part(g,57,91)
    fit += part(g,104,197)
    term, screen = 'product_terms.cpp', 'product.cpp'
    features = part(term,1,25)+'#include <unordered_map>\n#include "dual.hpp"\nnamespace {\n'
    features += part(term,36,36)+part(term,38,38)+part(term,42,45)
    features += """
std::vector<Expression> generate(const std::vector<Expression>& members,
        std::size_t dimensions, ExpressionLimits limits, char policy, std::uint64_t seed,
        std::size_t& originalCount) {
"""
    features += '    std::size_t invalid=0;\n'+part(term,50,60)
    features += """
    auto add=[&](Expression e,int,std::size_t,const std::string&,const std::string&,
                 std::optional<double>){
        if (seen.emplace(exact(e),out.size()).second) out.push_back(std::move(e));
    };
    int proposal=0;
    for (const auto& parent : members) {
"""
    features += '        const auto nodes=parent.nodes();' + src[term].split(
        '        const auto nodes=parent.nodes();',1)[1].split('    if (originalCount)',1)[0]
    features += """
    originalCount=out.size();
    if (policy!='D') comparison::propose(dimensions,seed,policy=='R',limits,
        [&](Expression e,auto,auto,auto,auto){
            if (seen.emplace(exact(e),out.size()).second) out.push_back(std::move(e));
        });
    return out;
}
"""
    features += part(term,106,107)+part(term,109,110)+part(term,113,113)
    features += src['centered.hpp']+part(screen,11,42)+'}\n'
    body = src[screen].split('        std::unordered_set<std::string> originalKeys;',1)[1]
    body = '        std::unordered_set<std::string> originalKeys;'+body.split('        WorkStats work;',1)[0]
    body = ''.join(line for line in body.splitlines(keepends=True) if 'termOut<<' not in line)
    for name, text in [('kernels.hpp',fit+features),('rank.inc',body)]:
        if 'int main(' in text or 'lawFor(' in text or 'target(' in text:
            raise ValueError(name)
        (out/name).write_text(text)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('build',type=Path)
    cli.add_argument('out',type=Path)
    stage(**vars(cli.parse_args()))
