#include "ExampleGrammar.hpp"
#include <cmath>
#include <iostream>

int main() {
    std::vector<RegressionRow> rows;
    for (int i=0; i!=128; ++i) {
        const double x=((i%16)-7.5)/10;
        const double y=((i/16)-3.5)/5;
        const double z=((i*43)%127-63)/88.;
        rows.push_back({{x,y,z},0.625*std::cos(.5*(x*y)) + .75*std::sin(.5*z)});
    }
    const auto problem=RegressionProblem::create(rows,{31,8,2});
    const auto fit=fitNonlinearPair(problem, exampleGrammar());
    if (!fit.succeeded()) {
        std::cerr << nonlinearPairFitReasonName(fit.reason) << '\n';
        return 2;
    }
    std::cout << fit.expression->toString() << '\n'
              << "Relative training residual = " << *fit.relativeResidual << '\n';
}
