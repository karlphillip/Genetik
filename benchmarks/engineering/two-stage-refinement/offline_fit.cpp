#include <ConstantFitting.hpp>
#include <ExpressionParsing.hpp>
#include <fstream>
#include <iostream>
#include <iomanip>
static double y(int w, double x, double z) {
    switch (w) {
    case 0:
        return 1.5 * x - .75;
    case 1:
        return .5 * x * x + 1.25 * z - .5;
    case 2:
        return (1.7 * x + .7) * (x - 1.2);
    default:
        return std::sin(1.2 * x) + .3;
    }
}
int main(int argc, char** argv) {
    if (argc != 2)
        return 2;
    std::ifstream in(argv[1]);
    int w;
    unsigned seed;
    size_t rank;
    double original;
    std::string expr;
    while (in >> w >> seed >> rank >> original) {
        std::getline(in, expr);
        if (!expr.empty() && expr[0] == ' ')
            expr.erase(0, 1);
        size_t n = w == 0 ? 32 : 96;
        std::vector<RegressionRow> rows, test;
        for (size_t i = 0; i < n; ++i) {
            double x = -1.5 + 3. * i / (n - 1), z = -1. + 2. * ((i * 37) % n) / (n - 1);
            rows.push_back(
                {w == 1 ? std::vector<double>{x, z} : std::vector<double>{x}, y(w, x, z)});
        }
        for (size_t i = 0; i < 41; ++i) {
            double x = -1.47 + 2.94 * (i + .37) / 41., z = -.93 + 1.86 * ((i * 19 + 7) % 41) / 40.;
            test.push_back(
                {w == 1 ? std::vector<double>{x, z} : std::vector<double>{x}, y(w, x, z)});
        }
        auto p = RegressionProblem::create(rows), tp = RegressionProblem::create(test);
        auto e = parseExpression(expr, w == 1 ? 2 : 1);
        for (int mode = 0; mode < 3; ++mode) {
            auto q = e;
            for (size_t i = 0; i < q.nodeCount(); ++i)
                if (q.nodes()[i].kind() == ExpressionKind::Constant) {
                    double v = q.nodes()[i].constantValue();
                    if (mode == 1)
                        v = .5;
                    else if (mode == 2)
                        v = (i % 2) ? -1. : 1.;
                    q = q.withConstant(i, v);
                }
            TrainingObjective obj(p, 12000);
            ConstantFitConfig c;
            c.lower = -2;
            c.upper = 2;
            c.maxSweeps = 128;
            c.maxProposals = 8192;
            c.maxLossAttempts = 12000;
            c.initialStep = .5;
            c.minimumStep = 1e-10;
            auto t = std::clock();
            auto r = fitConstants(q, obj, c);
            double cpu = double(std::clock() - t) / CLOCKS_PER_SEC;
            double te = tp->measure(r.expression).loss.score();
            std::cout << w << '\t' << seed << '\t' << rank << '\t' << mode << '\t'
                      << std::setprecision(17) << original << '\t' << r.startingLoss.score() << '\t'
                      << r.loss.score() << '\t' << te << '\t' << r.improved << '\t'
                      << r.lossAttempts << '\t' << r.sweeps << '\t' << r.proposals << '\t' << cpu
                      << '\t' << r.expression.toString() << '\t' << constantFitStopName(r.stop)
                      << '\n';
        }
    }
}
