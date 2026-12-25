#include "ExampleGrammar.hpp"
#include <iomanip>
#include <iostream>
#include <sstream>
int main() try {
    std::vector<RegressionRow> rows;
    std::string line;
    while(std::getline(std::cin,line)) {
        std::istringstream input(line);
        std::vector<double> fields;
        double v;
        while(input>>std::ws && !input.eof()) {
            if(!(input>>v) || !std::isfinite(v)) return 2;
            fields.push_back(v);
        }
        if(fields.size()!=3 && fields.size()!=4) return 2;
        const double y=fields.back();
        fields.pop_back();
        rows.push_back({std::move(fields),y});
    }
    const auto problem=RegressionProblem::create(rows,{31,8,2});
    const auto fit=fitNonlinearPair(problem, exampleGrammar());
    const auto& w=fit.work;
    std::cout<<std::setprecision(17)<<nonlinearPairFitReasonName(fit.reason)<<'\t'<<int(fit.stage)<<'\t'
        <<w.pairVisits<<'\t'<<w.starts<<'\t'<<w.fitLossAttempts<<'\t'
        <<w.projectionChecks<<'\t'<<w.rejectedProjections<<'\t'<<w.maxFeatures<<'\t'
        <<fit.trainingMse.value_or(-1)<<'\t'<<fit.relativeResidual.value_or(-1)<<'\t'
        <<(fit.expression?fit.expression->toString():".")<<'\n';
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 2;
}
