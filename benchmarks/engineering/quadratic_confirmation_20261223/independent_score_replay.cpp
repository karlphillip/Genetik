#include <fstream>
#include <sstream>
#include <iomanip>
#include <limits>
#include <cmath>
#include <string>
#include <vector>
#define main saved_confirmation_probe_main
#include "compact_api_probe_confirmation.cpp"
#undef main
namespace {
std::vector<std::string> splitTab(const std::string& line) {
    std::vector<std::string> out; std::stringstream s(line); std::string v;
    while(std::getline(s,v,'\t')) out.push_back(v);
    return out;
}
struct Metric { double mse=INFINITY,nmse=INFINITY,var=0; std::size_t invalid=0; };
Metric score(const Expression& e,const std::vector<RegressionRow>& rows) {
    Metric m; if(rows.empty())return m;
    long double mean=0; for(const auto&r:rows) mean+=r.target; mean/=rows.size();
    long double var=0,sse=0; for(const auto&r:rows) {
        const auto d=static_cast<long double>(r.target)-mean; var+=d*d;
        const auto v=e.evaluate(r.inputs);
        if(!v.valid()||!std::isfinite(v.value())) {++m.invalid; continue;}
        const auto err=static_cast<long double>(v.value())-r.target; sse+=err*err;
    }
    m.var=static_cast<double>(var/rows.size());
    if(!m.invalid) {m.mse=static_cast<double>(sse/rows.size());m.nmse=m.var>0?m.mse/m.var:(m.mse==0?0:INFINITY);}
    return m;
}
void emit(std::ostream& out,const Metric&m) {
    out<<'\t'<<m.mse<<'\t'<<m.nmse<<'\t'<<m.invalid<<'\t'<<m.var;
}
}
int main(int argc,char**argv) {
    if(argc!=3)return 2;
    std::ifstream in(argv[1]); std::ofstream out(argv[2],std::ios::out|std::ios::trunc);
    if(!in||!out)return 3;
    out<<std::setprecision(17);
    std::string line; std::getline(in,line); const auto header=splitTab(line);
    auto index=[&](const std::string& name){for(std::size_t i=0;i<header.size();++i)if(header[i]==name)return i;throw std::runtime_error("missing field "+name);};
    const auto wiI=index("workload_index"),dsI=index("dataset_seed"),armI=index("arm");
    const auto selI=index("selected_expression"),baseI=index("baseline_final_expression"),refitI=index("refitted_expression");
    out<<"schedule_index\tworkload\tarm\tmodel\ttrain_mse\ttrain_nmse\ttrain_invalid\ttrain_target_var\tinterp_mse\tinterp_nmse\tinterp_invalid\tinterp_target_var\twider_mse\twider_nmse\twider_invalid\twider_target_var\tdriver_train_mse\tdriver_interp_mse\tdriver_wider_mse\n";
    std::size_t row=0;
    while(std::getline(in,line)) {
        const auto f=splitTab(line); if(f.size()!=header.size())throw std::runtime_error("row columns");
        const auto wi=std::stoull(f[wiI]); const auto ds=std::stoull(f[dsI]); const auto arm=f[armI];
        const auto& spec=specs[wi]; const ExpressionLimits limits{31,6,2};
        const auto train=rowsFor(wi,spec.rows,ds,ds,0);
        const auto interp=rowsFor(wi,512,ds+100000,ds,1);
        const auto wider=rowsFor(wi,512,ds+200000,ds,2);
        for(const auto& [label,col] : std::vector<std::pair<std::string,std::size_t>>{
                {"selected",selI},{"baseline",baseI},{"refit",refitI}}) {
            if(f[col].empty())continue;
            const auto expr=parseExpression(f[col],spec.dimensions,{},limits);
            const auto a=score(expr,train),b=score(expr,interp),c=score(expr,wider);
            out<<row<<'\t'<<spec.name<<'\t'<<arm<<'\t'<<label;
            emit(out,a); emit(out,b); emit(out,c);
            out<<'\t'<<f[index("selected_train_mse")]<<'\t'<<f[index("interpolation_mse")]
               <<'\t'<<f[index("wider_domain_mse")]<<'\n';
        }
        ++row;
    }
    if(row!=1120)throw std::runtime_error("expected 1120 primary records");
}
