#define main compact_probe_original_main
#include "compact_api_probe_reference.cpp"
#undef main
#include <fstream>

namespace {
std::vector<std::string> splitTab(const std::string& line) {
    std::vector<std::string> v; std::size_t start=0;
    for (;;) { const auto p=line.find('\t',start); if (p==std::string::npos) { v.push_back(line.substr(start)); break; }
        v.push_back(line.substr(start,p-start)); start=p+1; }
    return v;
}
double mse(const RegressionProblem& p,const std::string& text,std::size_t dims) {
    if (text.empty()) return INFINITY;
    try { const auto e=parseExpression(text,dims,{},ExpressionLimits{31,6,2});
        const auto m=p.measure(e).loss; return m.state()==FitnessState::Valid?m.score():INFINITY;
    } catch (...) { return INFINITY; }
}
}
int main(int argc,char**argv) {
    if (argc!=2) { std::cerr<<"usage: stage_score polynomial_refit_10s.tsv\n"; return 2; }
    std::ifstream in(argv[1]); std::string line;
    if (!std::getline(in,line)) return 1;
    const auto header=splitTab(line);
    auto index=[&](const std::string& name) { for (std::size_t i=0;i<header.size();++i) if(header[i]==name)return i;
        throw std::runtime_error("missing column "+name); };
    const auto wiCol=index("workload"), seedCol=index("dataset_seed"), gen0Col=index("generation0_best_expression"),
        incCol=index("evolution_incumbent_expression"), baseCol=index("baseline_final_expression"),
        proposalCol=index("proposal_expression"), refitCol=index("refitted_expression"), selectedCol=index("selected_expression");
    std::cout<<"workload\tarm\tdataset_seed\tgeneration0_train\tgeneration0_interpolation\tgeneration0_wider\t"
      <<"evolution_incumbent_train\tevolution_incumbent_interpolation\tevolution_incumbent_wider\t"
      <<"baseline_final_train\tbaseline_final_interpolation\tbaseline_final_wider\t"
      <<"proposal_train\tproposal_interpolation\tproposal_wider\trefit_train\trefit_interpolation\trefit_wider\t"
      <<"selected_train\tselected_interpolation\tselected_wider\n";
    while (std::getline(in,line)) {
        if (line.empty()) continue; auto v=splitTab(line); if(v.size()!=header.size()) throw std::runtime_error("malformed row");
        std::size_t wi=0; while(wi<std::size(specs) && v[wiCol]!=specs[wi].name)++wi;
        if(wi==std::size(specs))throw std::runtime_error("unknown workload");
        const auto d=std::stoull(v[seedCol]); const auto& spec=specs[wi];
        auto train=RegressionProblem::create(rowsFor(wi,spec.rows,d,d,0),{31,6,2});
        auto inter=RegressionProblem::create(rowsFor(wi,512,d+100000,d,1),{31,6,2});
        auto extra=RegressionProblem::create(rowsFor(wi,512,d+200000,d,2),{31,6,2});
        auto emit=[&](const std::string& text) { return std::array<double,3>{mse(*train,text,spec.dimensions),mse(*inter,text,spec.dimensions),mse(*extra,text,spec.dimensions)}; };
        const auto g=emit(v[gen0Col]), e=emit(v[incCol]), b=emit(v[baseCol]), p=emit(v[proposalCol]), f=emit(v[refitCol]), s=emit(v[selectedCol]);
        std::cout<<std::setprecision(17)<<v[wiCol]<<'\t'<<v[index("arm")]<<'\t'<<d;
        for(const auto* arr:{&g,&e,&b,&p,&f,&s})for(double x:*arr)std::cout<<'\t'<<x;
        std::cout<<'\n';
    }
}
