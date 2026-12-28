#include "CoefficientReconstruction.hpp"
#include <ctime>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
using namespace reconstruction;
const char* verdict(Verdict v) {
    return v == Verdict::admitted ? "admitted" : v == Verdict::residual ? "residual" : "invalid";
}
char label(Source s) {
    return s==Source::rational ? 'R' : s==Source::hundredths ? 'D' : 'A';
}
int main(int argc, char** argv) try {
    if (argc != 2) return 2;
    std::vector<RegressionRow> rows;
    std::string line;
    while (std::getline(std::cin,line)) {
        std::istringstream input(line);
        RegressionRow row;
        double v;
        while(input >> v) row.inputs.push_back(v);
        if (!input.eof() || row.inputs.size()<2) throw std::runtime_error("row");
        row.target = row.inputs.back();
        row.inputs.pop_back();
        rows.push_back(std::move(row));
    }
    RegressionProblem p(rows,{31,8,2});
    const auto e = parseExpression(argv[1],p.dimensions(),{},p.limits());
    ExpressionGrammar g;
    using K=ExpressionKind;
    g.operators={K::Add,K::Subtract,K::Multiply,K::Sin,K::Cos,K::Exp,K::Log,K::Sqrt};
    const auto start=std::clock();
    auto out = reconstructCoefficients(p,e,{Policy::combined,g});
    const auto finish=std::clock();
    if (start<0 || finish<start || (out.reason!=Reason::improved && out.reason!=Reason::unchanged))
        throw std::runtime_error("unexpected native result "+std::to_string(int(out.reason)));
    const auto& best = out.replacement ? *out.trials[*out.replacement].expression : e;
    const auto loss = p.measure(best).loss;
    if (loss.state()!=FitnessState::Valid || loss.score()!=out.selected->mse) throw std::runtime_error("stale fitness");
    const auto& w=out.work;
    std::cout<<std::setprecision(17)<<label(out.source)<<'\t'<<best.toString()<<'\t'
             <<out.selected->mse<<'\t'<<out.selected->l2<<'\t'<<w.proposals<<'\t'<<w.admitted<<'\t'
             <<w.rows<<'\t'<<w.probes<<'\t'<<w.lossRows<<'\t'<<w.estimatedScratchBytes<<'\t'
             <<double(finish-start)/CLOCKS_PER_SEC<<'\n';
    for (std::size_t i=0;i<w.proposals;++i) {
        const auto& t=out.trials[i];
        std::cout<<label(t.source)<<'\t'<<t.radius<<'\t'<<verdict(t.score->verdict)<<'\t'
                 <<t.expression->toString()<<'\t'<<t.score->l2<<'\t'<<t.score->relative<<'\t'<<t.score->mse<<'\n';
    }
} catch (const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
