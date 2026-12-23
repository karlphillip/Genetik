// Append to the instrumented copy of the archived probe via prepare.py.
// No call to symbolicRegression. Evaluate only the archived development inputs.
int main() {
    std::cout << std::setprecision(17);
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream input(line);
        std::string workload, seedText, expectedSupport;
        if (!std::getline(input, workload, '\t') || !std::getline(input, seedText, '\t') ||
            !std::getline(input, expectedSupport))
            throw std::invalid_argument("missing archived support");
        const auto seed = std::stoull(seedText);
        std::size_t wi = 0;
        while (wi < std::size(specs) && workload != specs[wi].name)
            ++wi;
        if (wi == std::size(specs))
            throw std::invalid_argument("unknown workload");

        const auto& spec = specs[wi];
        const ExpressionLimits limits{31, 6, 2};
        const auto train = RegressionProblem::create(rowsFor(wi, spec.rows, seed, seed, 0), limits);
        const auto basis = quadraticBasis(spec.dimensions);
        const auto pp = buildPolynomialProposal(*train, grammar(), basis, 100000000);
        if (!pp.expression || pp.expression->toString() != expectedSupport)
            throw std::runtime_error("support differs for " + workload + " " + seedText);
        const auto& scaffold = *pp.expression;
        const auto nodes = scaffold.nodes();
        auto direct = scaffold;
        std::size_t k = 0;
        bool legal = true;
        for (std::size_t i = 0; i < nodes.size(); ++i) {
            if (nodes[i].kind() != ExpressionKind::Constant)
                continue;
            const double c = retainedCoefficients.at(k++);
            if (std::copysign(1., c) != nodes[i].constantValue())
                throw std::runtime_error("coefficient order mismatch");
            if (!std::isfinite(c) || std::abs(c) > limits.maxAbsConstant)
                legal = false;
            else
                direct = direct.withConstant(i, c);
        }
        if (k != retainedCoefficients.size())
            throw std::runtime_error("wrong column count");
        legal = legal && genetik_constructive_detail::expressionAllowedBy(direct, grammar(), limits);
        const auto second = refitRetainedTerms(*train, grammar(), scaffold,
                                               100000000 - pp.workUnits, 64 * 1024 * 1024);
        if (!second.expression)
            throw std::runtime_error("unexpected second-solve failure");

        // Predictions on both validation sets are produced only after both fits.
        const auto interp = RegressionProblem::create(rowsFor(wi, 512, seed + 100000, seed, 1), limits);
        const auto wider = RegressionProblem::create(rowsFor(wi, 512, seed + 200000, seed, 2), limits);
        const auto emit = [&](const Expression& model) {
            for (const auto& data : {train, interp, wider}) {
                const auto f = data->measure(model).loss;
                if (f.state() != FitnessState::Valid)
                    throw std::runtime_error("invalid MSE");
                std::cout << '\t' << f.score();
            }
            std::cout << '\t' << model.toString();
        };
        std::cout << workload << '\t' << seedText;
        if (legal)
            emit(direct);
        else
            std::cout << "\tinf\tinf\tinf\tdeclined";
        emit(*second.expression);
        std::cout << '\n';
    }
}
