// Offline diagnostic only. Use the pinned driver's inputs, row generator,
// limits, scoring and ordering. Never run its benchmark main.
#define main archived_driver_main
#include "assembly_refine.cpp"
#undef main
#include <unordered_map>
#ifdef GENETIK_RENAME_MAIN
#define main nonlinear_probe_main
#endif

namespace {
using Problem = std::shared_ptr<const RegressionProblem>;
using Signature = std::array<ExpressionKind, 2>;
struct Entry {
    std::size_t generation, rank;
    Scored initial;
    Signature signature;
    std::size_t leftSize, rightSize;
    std::string leftText, rightText;
};
struct FitObservation { std::size_t generation{}, rank{}; double start{}, finish{}; std::size_t attempts{}, jacobians{}, solves{}; std::string stop, expression; };
struct Result {
    Scored best;
    std::size_t generation, rank;
    unsigned fits{}, inserted{}, skipped{};
    std::size_t calls{}, jacobians{}, solves{};
    std::string stops;
    double cpu{}, wall{};
    std::vector<FitObservation> fitHistory;
};
void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

// Verify the exact affine shell and its two complete unary subtrees.
// Refuse drift in the archive layout rather than guessing node positions.
Entry decode(const std::vector<std::string>& f, const Problem& problem, std::size_t dims) {
    auto left = parseExpression(f[3], dims, {}, limits);
    auto right = parseExpression(f[4], dims, {}, limits);
    auto expr = parseExpression(f[7], dims, {}, limits);
    auto n = expr.nodes();
    const auto a = left.nodeCount(), b = right.nodeCount();
    require(n.size() == a + b + 7, "unexpected size");
    const auto rebuilt = materialize(left, right, {n[0].constantValue(), n[1].constantValue(),
                                                 n[a + 4].constantValue()}, dims);
    require(expr.sameRepresentation(rebuilt), "affine shell differs");
    Signature s{left.nodes().back().kind(), right.nodes().back().kind()};
    for (auto k : s) require(expressionArity(k) == 1, "expected unary roots");
    std::sort(s.begin(), s.end());
    auto loss = problem->measure(problem->checkedExpression(expr)).loss;
    require(loss.state() == FitnessState::Valid && std::isfinite(loss.score()) &&
            std::abs(loss.score() - std::stod(f[6])) <= 2e-12, "invalid initial loss");
    return {std::stoul(f[1]), std::stoul(f[2]), {expr, loss.score(), expr.toString()}, s, a, b, left.toString(), right.toString()};
}

Expression withScales(const Entry& e, Result& work, std::size_t& leftSize) {
    const auto& original = e.initial.expression;
    auto n = original.nodes();
    // Insert right to left to preserve the original offsets.
    unsigned count = 0;
    bool leftChanged = false;
    for (auto [start, size] : {std::pair{e.leftSize + 5, e.rightSize},
                               std::pair{std::size_t{2}, e.leftSize}}) {
        const auto root = n.begin() + start + size - 1;
        if (std::any_of(n.begin() + start, root, [](const auto& node) {
                return node.kind() == ExpressionKind::Constant;
            })) continue;
        n.insert(root, {ExpressionNode::constant(1.0), ExpressionNode::binary(ExpressionKind::Multiply)});
        if (start == 2) leftChanged = true;
        ++count;
    }
    try {
        Expression scaled(n, original.variableCount(), limits);
        work.inserted += count;
        if (leftChanged) leftSize += 2;
        return scaled;
    } catch (const std::length_error&) {
        ++work.skipped;
        return original;
    }
}

struct Policy {
    std::string name;
    bool lm, expand, diverse;
    unsigned k;
    bool restrictInner = false;
    bool priorCoordinate = false;
    bool randomDifferent = false;
};
const std::vector<Policy> policies{
    {"B20", false, false, false, 20, false, true},
    {"C20", false, false, false, 20}, {"LM20", true, false, false, 20},
    {"LM1", true, false, false, 1}, {"LM2", true, false, false, 2},
    {"LM2scale", true, true, false, 2}, {"LMdiv", true, false, true, 2},
    {"LMdivScale", true, true, true, 2}, {"CdivScale", false, true, true, 2},
    {"S1", true, false, false, 1, true}, {"S2", true, false, false, 2, true},
    {"S2scale", true, true, false, 2, true}, {"Sdiv", true, false, true, 2, true},
    {"SdivScale", true, true, true, 2, true},
    {"SrandDivScale", true, true, true, 2, true, false, true}
};

Result run(const Policy& p, const std::vector<Entry>& pool, const Problem& problem, double cpuCap = -1.0, std::uint64_t controlSeed = 0) {
    if (pool.empty()) throw std::invalid_argument("empty candidate pool");
    const auto t = std::clock();
    const auto wall = Clock::now();
    const auto& first = pool.front();
    Result out{first.initial, first.generation, first.rank};
    std::vector<const Entry*> ordered;
    if (p.randomDifferent) {
        ordered.push_back(&pool.front());
        std::vector<const Entry*> eligible;
        for (const auto& e : pool) if (!(e.signature == first.signature)) eligible.push_back(&e);
        if (!eligible.empty()) {
            std::mt19937_64 controlRng(controlSeed);
            std::uniform_int_distribution<std::size_t> pick(0, eligible.size()-1);
            ordered.push_back(eligible[pick(controlRng)]);
        }
    } else {
        for (const auto& e : pool) ordered.push_back(&e);
    }
    for (const auto* ep : ordered) {
        const auto& e = *ep;
        if (out.fits >= p.k) break;
        if (cpuCap >= 0.0 && double(std::clock() - t) / CLOCKS_PER_SEC >= cpuCap) break;
        if (p.diverse && !p.randomDifferent && out.fits && e.signature == first.signature) continue;
        auto leftSize = e.leftSize;
        const auto x = p.expand ? withScales(e, out, leftSize) : e.initial.expression;
        ConstantFitConfig cfg;
        cfg.lower = -2; cfg.upper = 2;
        cfg.initialStep = 0.5; cfg.minimumStep = 1e-8;
        cfg.maxSweeps = p.priorCoordinate ? 4 : 1024; cfg.maxProposals = p.priorCoordinate ? 64 : 2048; cfg.maxLossAttempts = 128;
        if (p.lm) cfg.method = ConstantFitMethod::LevenbergMarquardt;
        TrainingObjective objective(problem, cfg.maxLossAttempts);
        // Fit the affine coefficients and at most one literal per term.
        // This is a fixed mask, never an optimizer retry or a rank test.
        std::vector<std::size_t> selected;
        if (p.restrictInner) {
            const auto nodes = x.nodes();
            selected = {0, 1};
            auto first = [&](std::size_t start, std::size_t end) {
                for (auto i = start; i < end; ++i) {
                    if (nodes[i].kind() == ExpressionKind::Constant) {
                        selected.push_back(i);
                        break;
                    }
                }
            };
            first(2, 2 + leftSize);
            selected.push_back(4 + leftSize);
            first(5 + leftSize, nodes.size() - 2);
        }
        auto fit = p.restrictInner ? fitSelectedConstants(x, objective, selected, cfg)
                                   : fitConstants(x, objective, cfg);
        require(fit.startingLoss.state() == FitnessState::Valid &&
                fit.startingLoss.score() == e.initial.loss, "changed starting loss");
        require(fit.lossAttempts <= cfg.maxLossAttempts && fit.loss.state() == FitnessState::Valid,
                "invalid fit");
        const auto checked = problem->checkedExpression(fit.expression);
        auto loss = problem->measure(checked).loss;
        require(loss.state() == FitnessState::Valid && std::isfinite(loss.score()) &&
                loss.score() == fit.loss.score(), "rescore mismatch");
        ++out.fits;
        out.calls += fit.lossAttempts;
        out.jacobians += fit.optimizerWork.jacobianEvaluations;
        out.solves += fit.optimizerWork.linearSolves;
        const std::string stop = fit.optimizerStop ? genetik_rational_detail::lmStopName(*fit.optimizerStop)
                                                   : constantFitStopName(fit.stop);
        out.stops += std::to_string(e.generation) + "/" + std::to_string(e.rank) + "=" + stop + ",";
        out.fitHistory.push_back({e.generation, e.rank, e.initial.loss, loss.score(), fit.lossAttempts,
                                  fit.optimizerWork.jacobianEvaluations, fit.optimizerWork.linearSolves,
                                  stop, checked.toString()});
        Scored current{checked, loss.score(), checked.toString()};
        if (better(current, out.best)) {
            out.best = std::move(current);
            out.generation = e.generation;
            out.rank = e.rank;
        }
    }
    out.cpu = double(std::clock() - t) / CLOCKS_PER_SEC;
    out.wall = std::chrono::duration<double>(Clock::now() - wall).count();
    return out;
}

bool earlier(const Entry& a, const Entry& b) {
    if (better(a.initial, b.initial)) return true;
    if (better(b.initial, a.initial)) return false;
    return std::tie(a.generation, a.rank) < std::tie(b.generation, b.rank);
}
} // namespace

int main(int argc, char** argv) try {
    if (argc == 2 && std::string(argv[1]) == "--score") {
        std::string line; std::cout << std::setprecision(17);
        while (std::getline(std::cin, line)) {
            const auto f = splitTab(line); require(f.size()==2, "expected seed and expression");
            const auto seed=std::stoull(f[0]);
            const auto e=parseExpression(f[1],dimensionsFor(familyFor(seed)),{},limits);
            const auto train=rows(seed,128,seed+0x10000,false);
            const auto interp=rows(seed,256,seed+0x20000,false);
            const auto wider=rows(seed,256,seed+0x30000,true);
            auto outside=wider; const bool logFamily=familyFor(seed)=="log_radical";
            outside.erase(std::remove_if(outside.begin(),outside.end(),[&](const auto& row){
                for(double x:row.inputs){const double lo=logFamily?0.15:-0.8,hi=logFamily?1.6:0.8;if(x<lo||x>hi)return false;}return true;
            }),outside.end());
            std::cout<<seed<<'\t'<<score(e,train)<<'\t'<<score(e,interp)<<'\t'<<score(e,wider)<<'\t'<<score(e,outside)<<'\t'<<outside.size()<<'\n';
        }
        return 0;
    }
    require(argc>=2&&argc<=5,"usage: probe_fresh pair-slots.tsv [seed-list.tsv [cpu-cap-by-seed.tsv [both|fixed|cpu]]]");
    const std::string requestedMode=argc>=5?argv[4]:"both";
    require(requestedMode=="both"||requestedMode=="fixed"||requestedMode=="cpu"||
            requestedMode=="fixed-primary"||requestedMode=="cpu-primary","invalid requested mode");
    const auto start=std::clock(); std::ofstream fitFile("fit-history.tsv"); require(bool(fitFile),"open fit history");
    fitFile<<"seed\tmode\tarm\tgeneration\trank\tstart_mse\tfinish_mse\tloss_attempts\tjacobians\tlinear_solves\tstop\texpression\n";
    std::ifstream input(argv[1]); require(bool(input),"open pair slots");
    std::string line; require(bool(std::getline(input,line)),"missing header");
    std::map<std::uint64_t,std::vector<std::vector<std::string>>> groups;
    std::set<std::uint64_t> selectedSeeds;
    if(argc>=3){std::ifstream sf(argv[2]);require(bool(sf),"open seed list");while(std::getline(sf,line))if(!line.empty())require(selectedSeeds.insert(std::stoull(line)).second,"duplicate selected seed");require(!selectedSeeds.empty(),"empty selected seed list");}
    std::unordered_map<std::uint64_t,double> cpuCaps;
    if(argc>=4){std::ifstream cf(argv[3]);require(bool(cf),"open CPU cap file");while(std::getline(cf,line)){if(line.empty())continue;const auto f=splitTab(line);require(f.size()==2,"bad CPU cap row");const auto seed=std::stoull(f[0]);const auto cap=std::stod(f[1]);require(std::isfinite(cap)&&cap>0&&cpuCaps.emplace(seed,cap).second,"invalid or duplicate CPU cap");}require(cpuCaps.size()==selectedSeeds.size(),"CPU cap coverage mismatch");for(auto seed:selectedSeeds)require(cpuCaps.count(seed),"missing CPU cap");}
    while(std::getline(input,line)){auto f=splitTab(line);require(f.size()==8,"pair slot fields");groups[std::stoull(f[0])].push_back(std::move(f));}
    if(argc==2) require(groups.size()==40,"expected forty trajectories");
    else {for(auto it=groups.begin();it!=groups.end();)if(!selectedSeeds.count(it->first))it=groups.erase(it);else ++it;require(groups.size()==selectedSeeds.size(),"seed list/group identity mismatch");}
    struct Out { std::uint64_t seed; std::string mode,arm; Result result; };
    std::vector<Out> out; std::ofstream frozen("frozen-pairs.tsv");
    frozen<<"seed\tgeneration\trank\tleft\tright\ttraining_mse\texpression\n";
    for(auto& [seed, entries]:groups){
        const auto train=rows(seed,128,seed+0x10000,false); const auto prob=RegressionProblem::create(train,limits);
        std::vector<Entry> all,winners; std::set<std::pair<std::size_t,std::size_t>> seen;
        for(const auto& f:entries){
            const auto generation=std::stoul(f[1]), rank=std::stoul(f[2]);
            require(std::stoull(f[0])==seed&&generation>=1&&generation<=20&&rank>=1&&rank<=8&&seen.emplace(generation,rank).second,"pair identity");
            if(f[5]=="ok") all.push_back(decode(f,prob,train.front().inputs.size()));
            else require(f[5]=="missing"||f[5]=="qr_invalid"||f[5]=="coefficient_bound"||
                         f[5]=="expression_limit"||f[5]=="training_evaluation_invalid"||
                         f[5]=="candidate_invalid","pair status");
        }
        require(seen.size()==160,"missing retained trial slot");
        std::sort(all.begin(),all.end(),earlier);
        std::set<std::size_t> generations;
        for(const auto& e:all) if(generations.insert(e.generation).second) winners.push_back(e);
        for(const auto& e:winners) frozen<<seed<<'\t'<<e.generation<<'\t'<<e.rank<<'\t'<<e.leftText<<'\t'<<e.rightText<<'\t'<<std::setprecision(17)<<e.initial.loss<<'\t'<<e.initial.text<<'\n';
        if(winners.empty()) { std::cerr<<"no valid pair for "<<seed<<'\n'; continue; }
        const auto controlSeed=seed^0xD1B54A32D192ED03ULL;
        const double cpuCap=cpuCaps.count(seed)?cpuCaps.at(seed):-1.0;
        for(const auto& policy:policies){
            const bool primaryOnly=requestedMode.ends_with("-primary");
            if(primaryOnly&&policy.name!="SdivScale")continue;
            if(requestedMode=="fixed"&&policy.name!="S1"&&policy.name!="S2scale"&&
               policy.name!="Sdiv"&&policy.name!="LMdivScale"&&policy.name!="SdivScale"&&
               policy.name!="SrandDivScale")continue;
            const auto& pool=policy.k==2?all:winners;
            if(requestedMode=="both"||requestedMode=="fixed"||requestedMode=="fixed-primary")
                out.push_back({seed,"fixed",policy.name,run(policy,pool,prob,-1.0,controlSeed)});
            if(requestedMode=="both"||requestedMode=="cpu"||requestedMode=="cpu-primary")
                out.push_back({seed,"cpu",policy.name,run(policy,pool,prob,cpuCap,controlSeed)});
        }
        Policy noFit{"A",false,false,false,0};
        if(requestedMode=="both"||requestedMode=="fixed"||requestedMode=="fixed-primary")
            out.push_back({seed,"fixed","A",run(noFit,winners,prob,-1.0,controlSeed)});
        if(requestedMode=="both"||requestedMode=="cpu"||requestedMode=="cpu-primary")
            out.push_back({seed,"cpu","A",run(noFit,winners,prob,cpuCap,controlSeed)});
    }
    std::cerr<<"refit_cpu_s="<<double(std::clock()-start)/CLOCKS_PER_SEC<<" records="<<out.size()<<'\n';
    std::cout<<"seed\tmode\tarm\tgeneration\trank\tfits\tscales\tskipped\tloss_attempts\tjacobians\tlinear_solves\tcpu_s\twall_s\ttraining_mse\tinterpolation_mse\textrapolation_mse\tnodes\tdepth\texpression\tstops\n"<<std::setprecision(17);
    for(const auto& o:out){const auto& r=o.result; const auto& e=r.best.expression;
        const auto train=rows(o.seed,128,o.seed+0x10000,false), interp=rows(o.seed,256,o.seed+0x20000,false), wider=rows(o.seed,256,o.seed+0x30000,true);
        for (const auto& f : r.fitHistory) fitFile<<o.seed<<'\t'<<o.mode<<'\t'<<o.arm<<'\t'<<f.generation<<'\t'<<f.rank<<'\t'<<std::setprecision(17)<<f.start<<'\t'<<f.finish<<'\t'<<f.attempts<<'\t'<<f.jacobians<<'\t'<<f.solves<<'\t'<<f.stop<<'\t'<<f.expression<<'\n';
        std::cout<<o.seed<<'\t'<<o.mode<<'\t'<<o.arm<<'\t'<<r.generation<<'\t'<<r.rank<<'\t'<<r.fits<<'\t'<<r.inserted<<'\t'<<r.skipped<<'\t'<<r.calls<<'\t'<<r.jacobians<<'\t'<<r.solves<<'\t'<<r.cpu<<'\t'<<r.wall<<'\t'<<score(e,train)<<'\t'<<score(e,interp)<<'\t'<<score(e,wider)<<'\t'<<e.nodeCount()<<'\t'<<e.depth()<<'\t'<<r.best.text<<'\t'<<r.stops<<'\n';
    }
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
#ifdef GENETIK_RENAME_MAIN
#undef main
#endif
