#include <cstring>
namespace oldgen {
#define main oldgen_probe_main
#include "source/polynomial_refit_audit_20261223/compact_api_probe_reference.cpp"
#undef main
}
namespace newgen {
#define main newgen_probe_main
#include "compact_api_probe_confirmation.cpp"
#undef main
}
int main() {
    std::size_t n=0;
    for(std::size_t wi=0; wi<14; ++wi) {
        const auto& spec=oldgen::specs[wi];
        for(std::uint64_t rep=0; rep<5; ++rep) {
            const auto ds=2042129007ULL + wi*1000 + rep*1234567ULL;
            for(int mode=0; mode<4; ++mode) {
                const auto count=mode==0?spec.rows:std::size_t{512};
                const auto a=oldgen::rowsFor(wi,count,ds+(mode==1?100000:mode==2?200000:mode==3?300000:0),ds,mode);
                const auto b=newgen::rowsFor(wi,count,ds+(mode==1?100000:mode==2?200000:mode==3?300000:0),ds,mode);
                if(a.size()!=b.size()) return 2;
                for(std::size_t r=0;r<a.size();++r) {
                    if(a[r].target!=b[r].target || a[r].inputs!=b[r].inputs) return 3;
                    ++n;
                }
            }
        }
    }
    std::cout << "row-equivalence records=" << n << " bitwise value equality across 14 workloads, 70 dataset seeds, train/interpolation/wider/noisy mode\n";
}
