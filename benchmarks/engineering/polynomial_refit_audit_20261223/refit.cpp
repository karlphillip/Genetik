// Offline diagnostic. Compile with the pinned investigation directory on the include path.
#define main archived_compact_main
#include "compact_api_probe_reference.cpp"
#undef main

namespace {
// For this specific proposal language, every additive term has exactly one
// scalar coefficient. A one-hot evaluation extracts its design column.
std::vector<std::size_t> coefficientIndices(const Expression& expression) {
    std::vector<std::size_t> indices;
    std::vector<int> degree;
    const auto nodes = expression.nodes();
    for (std::size_t i = 0; i < nodes.size(); ++i) {
        const auto kind = nodes[i].kind();
        if (kind == ExpressionKind::Variable) {
            degree.push_back(0);
        } else if (kind == ExpressionKind::Constant) {
            if (std::abs(nodes[i].constantValue()) != 1)
                throw std::invalid_argument("expected the signed unit scaffold");
            indices.push_back(i);
            degree.push_back(1);
        } else {
            if (degree.size() < 2)
                throw std::invalid_argument("invalid proposal");
            const int right = degree.back();
            degree.pop_back();
            int& left = degree.back();
            if (kind == ExpressionKind::Multiply && left + right <= 1)
                left += right;
            else if (kind != ExpressionKind::Add || left != 1 || right != 1)
                throw std::invalid_argument("outside the linear proposal language");
        }
    }
    if (degree.size() != 1 || degree.front() != 1)
        throw std::invalid_argument("expected a homogeneous linear combination");
    return indices;
}

std::optional<Expression> refit(const RegressionProblem& training, const Expression& scaffold) {
    const auto indices = coefficientIndices(scaffold);
    const auto rows = training.trainingRows();
    std::vector<std::vector<double>> design(rows.size(), std::vector<double>(indices.size()));
    std::vector<double> y;
    for (const auto& row : rows)
        y.push_back(row.target);
    auto zero = scaffold;
    for (auto index : indices)
        zero = zero.withConstant(index, 0.0);
    for (std::size_t col = 0; col < indices.size(); ++col) {
        const auto feature = zero.withConstant(indices[col], 1.0);
        for (std::size_t i = 0; i < rows.size(); ++i) {
            const auto v = feature.evaluate(rows[i].inputs);
            if (!v.valid())
                throw std::runtime_error("invalid design column");
            design[i][col] = v.value();
        }
    }
    const auto fit = genetik_rational_detail::householderLeastSquaresDetailed(
        design, y, 10000, indices.size(), 64 * 1024 * 1024);
    if (fit.coefficients.size() != indices.size())
        throw std::runtime_error("wrong coefficient count");
    auto result = scaffold;
    for (std::size_t i = 0; i < indices.size(); ++i) {
        const double value = fit.coefficients[i];
        if (!std::isfinite(value) || std::abs(value) > training.limits().maxAbsConstant)
            return std::nullopt;
        result = result.withConstant(indices[i], value);
    }
    if (!genetik_constructive_detail::expressionAllowedBy(result, grammar(), training.limits()))
        throw std::runtime_error("invalid fitted expression");
    return result;
}

double score(const RegressionProblem& problem, const Expression& expression) {
    const auto loss = problem.measure(expression).loss;
    if (loss.state() != FitnessState::Valid)
        return std::numeric_limits<double>::infinity();
    return loss.score();
}

void replay(const std::string& line) {
    std::istringstream input(line);
    std::string workload, seedText, baseline, proposal, target;
    if (!std::getline(input, workload, '\t') || !std::getline(input, seedText, '\t') ||
        !std::getline(input, baseline, '\t') || !std::getline(input, proposal, '\t') ||
        !std::getline(input, target))
        throw std::invalid_argument("invalid input");
    const auto seed = std::stoull(seedText);
    std::size_t wi = 0;
    while (wi < std::size(specs) && workload != specs[wi].name)
        ++wi;
    if (wi == std::size(specs) || makeLaw(wi, seed).targetText != target)
        throw std::runtime_error("target mismatch");
    const auto& spec = specs[wi];
    const ExpressionLimits limits{31, 6, 2};
    const auto train = RegressionProblem::create(rowsFor(wi, spec.rows, seed, seed, 0), limits);
    const auto b = parseExpression(baseline, spec.dimensions, {}, limits);
    const auto raw = parseExpression(proposal, spec.dimensions, {}, limits);
    const auto fitted = refit(*train, raw);
    const double bLoss = score(*train, b);
    const double fLoss = fitted ? score(*train, *fitted) : std::numeric_limits<double>::infinity();
    const bool take = fLoss < bLoss;
    // Both choices (model and support) are fixed before generating either test split.
    const auto interp = RegressionProblem::create(rowsFor(wi, 512, seed + 100000, seed, 1), limits);
    const auto extra = RegressionProblem::create(rowsFor(wi, 512, seed + 200000, seed, 2), limits);
    std::cout << (take ? "fit" : "B") << '\t' << bLoss << '\t' << score(*interp, b)
              << '\t' << score(*extra, b) << '\t' << fLoss << '\t';
    if (fitted)
        std::cout << score(*interp, *fitted) << '\t' << score(*extra, *fitted)
                  << '\t' << fitted->nodeCount() << '\t' << fitted->toString();
    else
        std::cout << "inf\tinf\t0\tdeclined";
    std::cout << '\n';
}
} // namespace

int main() {
    std::cout << std::setprecision(17);
    std::string line;
    try {
        while (std::getline(std::cin, line))
            replay(line);
    } catch (const std::exception& e) {
        std::cerr << e.what() << " in " << line << '\n';
        return 1;
    }
}
