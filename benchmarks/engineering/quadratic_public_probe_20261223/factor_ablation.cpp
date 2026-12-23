#define QUADRATIC_PUBLIC_PROBE_NO_MAIN
#include "public_compare.cpp"
#undef QUADRATIC_PUBLIC_PROBE_NO_MAIN
#include <fstream>
#include <tuple>

int main(int argc,char**argv) {
    if(argc!=3){std::cerr<<"usage: factor_ablation SCREEN.raw.tsv FACTOR.tsv\n";return 2;}
    std::ifstream in(argv[1]);std::ofstream out(argv[2]);if(!in||!out)throw std::runtime_error("factor replay input/output unavailable");
    std::string line;std::getline(in,line);
    out<<"workload_index\treplicate\tarm\tdataset_seed\ton_status\ton_factored\ton_work\ton_refit_work\ton_workspace\ton_cpu\ton_train\ton_expression\toff_status\toff_factored\toff_work\toff_refit_work\toff_workspace\toff_cpu\toff_train\toff_expression\n";
    while(std::getline(in,line)){
        std::vector<std::string> f;std::size_t p=0;for(;;){auto e=line.find('\t',p);f.push_back(line.substr(p,e==std::string::npos?e:e-p));if(e==std::string::npos)break;p=e+1;}
        if(f.size()<6||f[5].empty())continue;
        const auto wi=std::stoull(f[0]),rep=std::stoull(f[1]),dataset=std::stoull(f[3]);const auto&sp=specs[wi];
        const auto train=RegressionProblem::create(rowsFor(wi,sp.rows,dataset,dataset,0),{31,6,2});auto g=grammar();
        auto one=[&](bool factor){q::Config c;c.allowOneSharedFactor=factor;const auto t=std::clock();auto x=q::fit(*train,g,c);const double cpu=double(std::clock()-t)/CLOCKS_PER_SEC;
            double mse=INFINITY;if(x.expression){auto score=train->measure(*x.expression).loss;if(score.state()==FitnessState::Valid)mse=score.score();}
            return std::tuple<q::Result,double,double>{std::move(x),mse,cpu};};
        auto [on,onMse,onCpu]=one(true);auto [off,offMse,offCpu]=one(false);
        out<<wi<<'\t'<<rep<<'\t'<<f[2]<<'\t'<<dataset<<'\t'<<q::declineName(on.decline)<<'\t'<<on.factored<<'\t'<<on.workUnits<<'\t'<<on.refitWork<<'\t'<<on.estimatedWorkspaceBytes<<'\t'<<std::setprecision(17)<<onCpu<<'\t'<<onMse<<'\t'<<(on.expression?on.expression->toString():"")<<'\t'
           <<q::declineName(off.decline)<<'\t'<<off.factored<<'\t'<<off.workUnits<<'\t'<<off.refitWork<<'\t'<<off.estimatedWorkspaceBytes<<'\t'<<offCpu<<'\t'<<offMse<<'\t'<<(off.expression?off.expression->toString():"")<<'\n';
    }
}
