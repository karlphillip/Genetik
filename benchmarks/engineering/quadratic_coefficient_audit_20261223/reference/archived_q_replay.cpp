#define main archived_compact_search_main
#include "reference/compact_api_probe_confirmation.cpp"
#undef main
#include "quadratic_fitter.hpp"

#include <fstream>
#include <map>

using namespace genetik_quadratic_probe;
namespace {
using Poly=std::map<std::vector<unsigned>,double>;
Poly polynomialMap(const Expression& expression) {
    std::vector<Poly> stack;
    for(const auto& node:expression.nodes()) {
        if(node.kind()==ExpressionKind::Constant) stack.push_back({{std::vector<unsigned>(expression.variableCount(),0),node.constantValue()}});
        else if(node.kind()==ExpressionKind::Variable){std::vector<unsigned> p(expression.variableCount());++p[node.variableIndex()];stack.push_back({{std::move(p),1.0}});}
        else {
            if(node.kind()!=ExpressionKind::Add&&node.kind()!=ExpressionKind::Multiply)throw std::runtime_error("unexpected nonpolynomial output");
            auto rhs=std::move(stack.back());stack.pop_back();auto lhs=std::move(stack.back());stack.pop_back();Poly out;
            if(node.kind()==ExpressionKind::Add){out=std::move(lhs);for(const auto&[p,c]:rhs)out[p]+=c;}
            else for(const auto&[a,x]:lhs)for(const auto&[b,y]:rhs){auto p=a;for(std::size_t j=0;j<p.size();++j)p[j]+=b[j];out[p]+=x*y;}
            for(auto i=out.begin();i!=out.end();)if(i->second==0)i=out.erase(i);else++i;stack.push_back(std::move(out));
        }
    }
    return stack.at(0);
}
double score(const std::vector<RegressionRow>& rows,const Expression& expression) {
    long double sum=0;for(const auto& row:rows){const auto p=expression.evaluate(row.inputs);if(!p.valid()||!std::isfinite(p.value()))return INFINITY;const long double e=static_cast<long double>(p.value())-row.target;sum+=e*e;}return static_cast<double>(sum/rows.size());
}
}
int main(int argc,char**argv) {
    if(argc!=4){std::cerr<<"usage: archived_q_replay REF_SUPPORTS.tsv OUTPUT.tsv SOURCE_SHA\n";return 2;}
    std::ifstream input(argv[1]);if(!input)throw std::runtime_error("cannot open archived support list");
    std::ofstream out(argv[2]);if(!out)throw std::runtime_error("cannot create replay output");
    std::string line;std::getline(input,line);
    out<<"workload\tdataset_seed\tstatus\tfactored\tnodes\tdepth\twork_units\testimated_workspace_bytes\tnormalized_train_sse\ttrain_mse\tinterpolation_mse\twider_mse\texact_real_polynomial\texpression\tplain_status\tplain_nodes\tplain_train_mse\tplain_expression\tsource_sha\tfinal_expression\tarm\ttarget_equation\n";
    const auto g=grammar();std::size_t count=0,success=0,factored=0,exact=0,unchanged=0,attempted=0,failedFactor=0,plainSuccess=0;
    while(std::getline(input,line)){
        std::istringstream row(line);std::string workload,seedText,oldExpression;
        if(!std::getline(row,workload,'\t')||!std::getline(row,seedText,'\t')||!std::getline(row,oldExpression))throw std::runtime_error("malformed archived support row");
        const auto seed=std::stoull(seedText);std::size_t wi=std::size(specs);
        for(std::size_t i=0;i<std::size(specs);++i)if(workload==specs[i].name){wi=i;break;}
        if(wi==std::size(specs))throw std::runtime_error("unknown archived workload");
        const auto law=makeLaw(wi,seed);
        const auto trainingRows=rowsFor(wi,specs[wi].rows,seed,seed,0);
        const auto problem=RegressionProblem::create(trainingRows,{31,6,2});
        const auto result=fit(*problem,g);
        Config noFactor;noFactor.allowOneSharedFactor=false;
        const auto plain=fit(*problem,g,noFactor);
        if(!result.factored){
            if(result.decline!=plain.decline || result.retainedFeatureIndices!=plain.retainedFeatureIndices ||
               static_cast<bool>(result.expression)!=static_cast<bool>(plain.expression) ||
               (result.expression && !result.expression->sameRepresentation(*plain.expression)))
                throw std::runtime_error("factor-disabled no-change differential failed on archived input");
            ++unchanged;
        }
        const auto status=declineName(result.decline);
        if(result.factored){++attempted;if(!result.expression)++failedFactor;}
        if(plain.expression)++plainSuccess;
        if(!result.expression && plain.expression)
            throw std::runtime_error("factor-enabled path lost a legal no-factor proposal");
        const auto expression=result.expression?result.expression->toString():std::string{};
        double train=INFINITY,interpolation=INFINITY,wider=INFINITY;bool identity=false;
        if(result.expression){++success;factored+=result.factored;train=score(trainingRows,*result.expression);
            interpolation=score(rowsFor(wi,512,seed+100000,seed,1),*result.expression);
            wider=score(rowsFor(wi,512,seed+200000,seed,2),*result.expression);
            if(!law.polynomial.empty()){
                Poly target;for(const auto&[powers,c]:law.polynomial)target[powers]+=c;
                identity=polynomialMap(*result.expression)==target;exact+=identity;
            }
        }
        out<<workload<<'\t'<<seed<<'\t'<<status<<'\t'<<result.factored<<'\t'<<result.nodes<<'\t'<<result.depth<<'\t'
           <<result.workUnits<<'\t'<<result.estimatedWorkspaceBytes<<'\t'<<std::setprecision(17)<<result.normalizedTrainingSse<<'\t'
           <<train<<'\t'<<interpolation<<'\t'<<wider<<'\t'<<(identity?1:0)<<'\t'<<expression<<'\t'
           <<declineName(plain.decline)<<'\t'<<(plain.expression?plain.nodes:0)<<'\t';
        if(plain.expression) out<<score(trainingRows,*plain.expression); else out<<INFINITY;
        out<<'\t'<<(plain.expression?plain.expression->toString():std::string{})<<'\t'<<argv[3]<<'\t'
           <<expression<<"\tstandalone\t"<<law.targetText<<'\n';
        ++count;
    }
    if(count!=280)throw std::runtime_error("archived replay count did not equal 280");
    std::cerr<<"replayed="<<count<<" success="<<success<<" factored_success="<<factored
             <<" factor_attempts="<<attempted<<" factor_failures="<<failedFactor
             <<" no_factor_success="<<plainSuccess<<" nonfactored differential identical="<<unchanged
             <<" exact polynomial="<<exact<<'\n';
}
