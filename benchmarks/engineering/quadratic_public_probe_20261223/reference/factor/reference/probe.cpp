// Offline support probe only. No evolution, incumbent selection or performance claim.
int main() {
    std::cout << std::setprecision(17);
    std::string workload;
    std::uint64_t seed;
    while (std::cin >> workload >> seed) {
        std::size_t wi = 0;
        while (wi < std::size(specs) && workload != specs[wi].name)
            ++wi;
        if (wi == std::size(specs))
            throw std::invalid_argument("unknown workload");
        const auto& spec = specs[wi];
        const ExpressionLimits limits{31, 6, 2};
        const auto train = RegressionProblem::create(rowsFor(wi, spec.rows, seed, seed, 0), limits);
        const auto basis = quadraticBasis(spec.dimensions);
        const auto g = grammar();
        for (bool enabled : {false, true}) {
            tryFactoring = enabled;
            const auto pp = buildPolynomialProposal(*train, g, basis, 100000000);
            if (!pp.expression)
                throw std::runtime_error("missing support");
            const auto fit = refitRetainedTerms(*train, g, *pp.expression,
                                                 100000000 - pp.workUnits, 64 * 1024 * 1024);
            if (!fit.expression)
                throw std::runtime_error("missing fit");
            const auto& expr = *fit.expression;
            if (expr.nodeCount() > limits.maxNodes || expr.depth() > limits.maxDepth ||
                !genetik_constructive_detail::expressionAllowedBy(expr, g, limits))
                throw std::runtime_error("illegal result");
            const auto score = [&](const RegressionProblem& data) {
                const auto f = data.measure(expr).loss;
                if (f.state() != FitnessState::Valid)
                    throw std::runtime_error("invalid score");
                return f.score();
            };
            const auto training = score(*train);
            const auto interp = RegressionProblem::create(rowsFor(wi, 512, seed + 100000, seed, 1), limits);
            const auto wider = RegressionProblem::create(rowsFor(wi, 512, seed + 200000, seed, 2), limits);
            std::cout << workload << '\t' << seed << '\t' << enabled << '\t' << pp.status << '\t'
                      << training << '\t' << score(*interp) << '\t' << score(*wider) << '\t'
                      << expr.nodeCount() << '\t' << expr.depth() << '\t' << expr.toString() << '\n';
        }
    }
}
