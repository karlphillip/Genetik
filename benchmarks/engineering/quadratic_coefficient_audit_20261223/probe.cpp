// Frozen-expression diagnostic. No genetic search or candidate generation.
#define main archived_main
#include "reference/compact_api_probe_confirmation.cpp"
#undef main
#include <stdexcept>

namespace {
double mse(const RegressionProblem& p, const Expression& e) {
    auto f = p.measure(e).loss;
    if (f.state() != FitnessState::Valid || !std::isfinite(f.score()))
        throw std::runtime_error("invalid score");
    return f.score();
}

// Decisions depend exclusively on the frozen fitted expression and training rows.
Expression polish(const RegressionProblem& p, Expression e, int radius, int& calls) {
    double best = mse(p, e);
    ++calls;
    const auto nodes = e.nodes();
    for (int pass = 0; pass < 2; ++pass) {
        const double start = best;
        for (std::size_t i = 0; i < nodes.size() && best > 0; ++i) {
            if (nodes[i].kind() != ExpressionKind::Constant) continue;
            const auto center = e.nodes().at(i).constantValue();
            double accepted = center;
            for (double direction : {-INFINITY, INFINITY}) {
                double x = center;
                for (int j = 1; j <= radius; ++j) {
                    x = std::nextafter(x, direction);
                    if (std::abs(x) > p.limits().maxAbsConstant) break;
                    if ((j & (j - 1)) != 0) continue;
                    const double score = mse(p, e.withConstant(i, x));
                    ++calls;
                    if (score < best) {
                        accepted = x;
                        best = score;
                    }
                }
            }
            if (accepted != center) e = e.withConstant(i, accepted);
        }
        if (best == start) break;
    }
    return e;
}

void replay(const std::string& line) {
    std::istringstream input(line);
    std::string id, sample, candidate, oracle;
    if (!std::getline(input, id, '\t') || !std::getline(input, sample, '\t') ||
        !std::getline(input, candidate, '\t') || !std::getline(input, oracle))
        throw std::runtime_error("invalid input record");
    const auto wi = std::stoul(id);
    const auto seed = std::stoull(sample);
    if (wi >= std::size(specs)) throw std::runtime_error("unknown family");
    const auto& spec = specs[wi];
    const RegressionProblem train(rowsFor(wi, spec.rows, seed, seed, 0), {31,6,2});
    const auto e = parseExpression(candidate, spec.dimensions, {}, train.limits());
    if (e.toString() != candidate) throw std::runtime_error("parse round trip");
    int small = 0, wide = 0;
    const auto one = polish(train, e, 1, small);
    const auto eight = polish(train, e, 8, wide);
    // Negative/positive controls are scored after all decisions. The oracle
    // uses known coefficients in the archived candidate's operation order.
    const auto truth = parseExpression(oracle, spec.dimensions, {}, train.limits());
    const RegressionProblem interpolation(rowsFor(wi, 512, seed+100000, seed, 1), {31,6,2});
    const RegressionProblem broader(rowsFor(wi, 512, seed+200000, seed, 2), {31,6,2});
    auto report = [&](const char* variant, const Expression& expr, int calls) {
        std::cout << spec.name << '\t' << seed << '\t' << variant << '\t' << calls << '\t'
                  << mse(train,expr) << '\t' << mse(interpolation,expr) << '\t'
                  << mse(broader,expr) << '\t' << expr.toString() << '\n';
    };
    report("original", e, 0);
    report("one", one, small);
    report("eight", eight, wide);
    report("oracle", truth, 0);
}
}

int main() {
    std::cout << std::setprecision(17)
              << "family\tseed\tvariant\tobjective_calls\ttrain\tinterpolation\twider\texpression\n";
    std::string line;
    while (std::getline(std::cin,line)) replay(line);
    if (!std::cin.eof()) throw std::runtime_error("input failure");
}
