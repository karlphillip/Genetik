#include <iomanip>
#include <bit>
#include <cstdint>
#include <string>
#if defined(USE_NEW)
#define main saved_probe_main
#include "compact_api_probe_confirmation.cpp"
#undef main
#else
#define main saved_probe_main
#include "source/polynomial_refit_audit_20261223/compact_api_probe_reference.cpp"
#undef main
#endif
int main(int argc,char**argv){
 if(argc!=3)return 2; const auto wi=static_cast<std::size_t>(std::stoull(argv[1])); const auto ds=std::stoull(argv[2]);
 std::uint64_t h=1469598103934665603ULL;
 auto put=[&](std::uint64_t v){for(unsigned i=0;i<8;++i){h^=static_cast<unsigned char>(v>>(8*i));h*=1099511628211ULL;}};
 for(int mode=0;mode<3;++mode){const auto count=mode==0?specs[wi].rows:std::size_t{512};const auto sample=ds+(mode==1?100000:mode==2?200000:0);const auto rows=rowsFor(wi,count,sample,ds,mode);put(wi);put(ds);put(mode);put(rows.size());for(const auto&r:rows){put(std::bit_cast<std::uint64_t>(r.target));for(double x:r.inputs)put(std::bit_cast<std::uint64_t>(x));}}
 std::cout<<std::hex<<std::setw(16)<<std::setfill('0')<<h<<"\n";
}
