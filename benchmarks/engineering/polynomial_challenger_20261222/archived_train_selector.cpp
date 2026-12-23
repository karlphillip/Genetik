#define main compact_probe_original_main
#include "compact_api_probe_reference.cpp"
#undef main

#include <map>
#include <fstream>

namespace {
std::vector<std::string> splitTabs(const std::string& line) {
    std::vector<std::string> fields;
    std::size_t start = 0;
    while (true) {
        const auto end = line.find('\t', start);
        fields.push_back(line.substr(start, end == std::string::npos ? end : end - start));
        if (end == std::string::npos)
            break;
        start = end + 1;
    }
    return fields;
}
double score(const RegressionProblem& problem, const Expression& expression) {
    const auto loss = problem.measure(expression).loss;
    return loss.state() == FitnessState::Valid ? loss.score() : INFINITY;
}
struct Choice {
    std::string source;
    std::string text;
    double training = INFINITY;
    std::size_t nodes = 0;
};
bool better(const Choice& a, const Choice& b) {
    if (a.training != b.training)
        return a.training < b.training;
    if (a.nodes != b.nodes)
        return a.nodes < b.nodes;
    return a.text < b.text;
}
} // namespace

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "usage: archived_train_selector confirmation.tsv raw_initializers.tsv\n";
        return 2;
    }
    std::ifstream finalIn(argv[1]), rawIn(argv[2]);
    if (!finalIn || !rawIn)
        throw std::runtime_error("cannot open archived measurements");
    std::string line;
    std::getline(finalIn, line);
    const auto finalHeader = splitTabs(line);
    std::map<std::string, std::size_t> finalCol;
    for (std::size_t i = 0; i < finalHeader.size(); ++i)
        finalCol[finalHeader[i]] = i;
    std::map<std::pair<std::string, std::uint64_t>, std::string> releasedFinal;
    while (std::getline(finalIn, line)) {
        const auto f = splitTabs(line);
        if (f.at(finalCol.at("arm")) != "B")
            continue;
        releasedFinal[{f.at(finalCol.at("workload")), std::stoull(f.at(finalCol.at("dataset_seed")))}] =
            f.at(finalCol.at("final_expression"));
    }
    std::getline(rawIn, line);
    std::map<std::pair<std::string, std::uint64_t>, std::vector<std::string>> compactRaw;
    while (std::getline(rawIn, line)) {
        const auto f = splitTabs(line);
        if (f.at(1) == "C")
            compactRaw[{f.at(0), std::stoull(f.at(2))}].push_back(f.at(4));
    }
    std::cout << "workload\tdataset_seed\traw_compact_count\tB_train_mse\tB_interpolation_mse\t"
                 "B_extrapolation_mse\tselected_source\tselected_train_mse\t"
                 "selected_interpolation_mse\tselected_extrapolation_mse\tselected_nodes\t"
                 "selected_expression\n";
    std::uint64_t keyCount = 0;
    std::uint64_t selectedCompact = 0;
    std::uint64_t selectedB = 0;
    std::uint64_t bRecovered = 0;
    std::uint64_t selectedRecovered = 0;
    for (const auto& [key, bText] : releasedFinal) {
        const auto wiIt = std::find_if(std::begin(specs), std::end(specs),
                                       [&](const Spec& spec) { return spec.name == key.first; });
        if (wiIt == std::end(specs))
            throw std::runtime_error("unknown archived workload");
        const auto wi = static_cast<std::size_t>(wiIt - std::begin(specs));
        const auto seed = key.second;
        const auto& spec = *wiIt;
        const auto trainingRows = rowsFor(wi, spec.rows, seed, seed, 0);
        const auto interpolationRows = rowsFor(wi, 512, seed + 100000, seed, 1);
        const auto extrapolationRows = rowsFor(wi, 512, seed + 200000, seed, 2);
        const auto training = RegressionProblem::create(trainingRows, {31, 6, 2});
        const auto interpolation = RegressionProblem::create(interpolationRows, {31, 6, 2});
        const auto extrapolation = RegressionProblem::create(extrapolationRows, {31, 6, 2});
        Choice best;
        std::vector<std::pair<std::string, std::string>> choices{{"B_final", bText}};
        for (const auto& text : compactRaw.at(key))
            choices.emplace_back("C_raw", text);
        for (const auto& [source, text] : choices) {
            const auto expression = parseExpression(text, spec.dimensions, {}, {31, 6, 2});
            const Choice candidate{source, text, score(*training, expression), expression.nodeCount()};
            if (best.source.empty() || better(candidate, best))
                best = candidate;
        }
        const auto bExpression = parseExpression(bText, spec.dimensions, {}, {31, 6, 2});
        const auto bestExpression = parseExpression(best.text, spec.dimensions, {}, {31, 6, 2});
        const double bTrain = score(*training, bExpression);
        const double bInterp = score(*interpolation, bExpression);
        const double bExtra = score(*extrapolation, bExpression);
        const double selectedInterp = score(*interpolation, bestExpression);
        const double selectedExtra = score(*extrapolation, bestExpression);
        ++keyCount;
        selectedCompact += best.source == "C_raw";
        selectedB += best.source == "B_final";
        bRecovered += bTrain <= 1e-4 && bInterp <= 1e-4;
        selectedRecovered += best.training <= 1e-4 && selectedInterp <= 1e-4;
        std::cout << std::setprecision(17) << spec.name << '\t' << seed << '\t'
                  << compactRaw.at(key).size() << '\t' << bTrain << '\t' << bInterp << '\t'
                  << bExtra << '\t' << best.source << '\t' << best.training << '\t'
                  << selectedInterp << '\t' << selectedExtra << '\t' << best.nodes << '\t'
                  << best.text << '\n';
    }
    std::cerr << "datasets=" << keyCount << " selected_B=" << selectedB
              << " selected_C_raw=" << selectedCompact << " B_recovery=" << bRecovered
              << " training_selected_recovery=" << selectedRecovered << '\n';
    return keyCount == 240 && selectedB + selectedCompact == keyCount ? 0 : 1;
}
