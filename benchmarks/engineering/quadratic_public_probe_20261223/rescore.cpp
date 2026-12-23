#define QUADRATIC_PUBLIC_PROBE_NO_MAIN
#include "public_compare.cpp"
#undef QUADRATIC_PUBLIC_PROBE_NO_MAIN
#include <fstream>

int main(int argc, char** argv) {
    if (argc != 3) { std::cerr << "usage: rescore SCREEN.raw.tsv SCORES.tsv\n"; return 2; }
    std::ifstream in(argv[1]); std::ofstream out(argv[2]);
    if (!in || !out) throw std::runtime_error("cannot open score input/output");
    std::string line; std::getline(in,line);
    out << "workload_index\treplicate\tarm\tdataset_seed\tstatus\traw_best_train_mse\tprepared_best_train_mse\tgeneration0_train_mse\tevolution_incumbent_train_mse\tpublic_result_train_mse\tproposal_train_mse\trefit_train_mse\ttrain_mse\tinterpolation_mse\twider_mse\tnodes\tdepth\tfinal_expression\n";
    while (std::getline(in,line)) {
        std::vector<std::string> fields; std::size_t begin=0;
        for (;;) { const auto end=line.find('\t',begin); fields.push_back(line.substr(begin,end==std::string::npos?end:end-begin)); if(end==std::string::npos)break; begin=end+1; }
        if (fields.size()<12 || fields[11].empty()) continue;
        const auto wi=std::stoull(fields[0]); const auto replicate=std::stoull(fields[1]);
        const auto arm=fields[2]; const auto dataset=std::stoull(fields[3]);
        const auto& spec=specs[wi];
        const auto train=RegressionProblem::create(rowsFor(wi,spec.rows,dataset,dataset,0),{31,6,2});
        const auto interp=RegressionProblem::create(rowsFor(wi,512,dataset+100000,dataset,1),{31,6,2});
        const auto wider=RegressionProblem::create(rowsFor(wi,512,dataset+200000,dataset,2),{31,6,2});
        const auto score=[](const RegressionProblem& p,const Expression& e) {
            const auto m=p.measure(e).loss;
            return m.state()==FitnessState::Valid && std::isfinite(m.score())?m.score():INFINITY;
        };
        auto bestPacked=[&](const std::string& packed){double best=INFINITY;std::istringstream expressions(packed);std::string value;
            while(std::getline(expressions,value,'|')){if(!value.empty()&&value[0]==' ')value.erase(0,1);if(!value.empty()&&value.back()==' ')value.pop_back();
                if(value.empty())continue;try{const auto e=parseExpression(value,spec.dimensions,{},train->limits());best=std::min(best,score(*train,e));}catch(const std::exception&){} }
            return best;};
        const double rawBest=bestPacked(fields[4]),preparedBest=bestPacked(fields[5]);
        const auto generation0=parseExpression(fields[6],spec.dimensions,{},train->limits());
        const auto evoIncumbent=parseExpression(fields[7],spec.dimensions,{},train->limits());
        const auto publicResult=parseExpression(fields[8],spec.dimensions,{},train->limits());
        auto oneScore=[&](const std::string& text)->double{if(text.empty())return std::numeric_limits<double>::infinity();try{return score(*train,parseExpression(text,spec.dimensions,{},train->limits()));}catch(const std::exception&){return std::numeric_limits<double>::infinity();}};
        const double proposalScore=oneScore(fields[9]),refitScore=oneScore(fields[10]);
        const auto expression=parseExpression(fields[11],spec.dimensions,{},train->limits());
        out << wi << '\t' << replicate << '\t' << arm << '\t' << dataset << "\tvalid\t"
            << std::setprecision(17) << rawBest << '\t' << preparedBest << '\t' << score(*train,generation0) << '\t'
            << score(*train,evoIncumbent) << '\t' << score(*train,publicResult) << '\t' << proposalScore << '\t'
            << refitScore << '\t' << score(*train,expression) << '\t' << score(*interp,expression) << '\t'
            << score(*wider,expression) << '\t' << expression.nodeCount() << '\t' << expression.depth()
            << '\t' << expression.toString() << '\n';
    }
}
