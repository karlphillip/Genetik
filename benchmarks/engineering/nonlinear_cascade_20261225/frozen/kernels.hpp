#include "experiment.hpp"
#include <ConstantFitting.hpp>
#include <ExpressionParsing.hpp>
#include <RationalFunctionRegression.hpp>
#include <Regression.hpp>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <random>
#include <tuple>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
constexpr ExpressionLimits limits{31, 8, 2.0};
struct Scored {
    Expression expression;
    double loss = std::numeric_limits<double>::infinity();
    std::string text;
};
double score(const Expression& e, const std::vector<RegressionRow>& data) {
    long double sum = 0;
    for (const auto& row : data) {
        const auto value = e.evaluate(row.inputs);
        if (!value.valid() || !std::isfinite(value.value())) return std::numeric_limits<double>::infinity();
        const long double d = static_cast<long double>(value.value()) - row.target;
        sum += d * d;
    }
    return static_cast<double>(sum / static_cast<long double>(data.size()));
}
bool better(const Scored& a, const Scored& b) {
    if (a.loss != b.loss) return a.loss < b.loss;
    if (a.expression.nodeCount() != b.expression.nodeCount()) return a.expression.nodeCount() < b.expression.nodeCount();
    return a.text < b.text;
}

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
Result run(const Policy& p, const std::vector<Entry>& pool, const Problem& problem, double cpuCap = -1.0, std::uint64_t controlSeed = 0) {
    if (pool.empty()) throw std::invalid_argument("empty candidate pool");
    const auto t = std::clock();
    const auto wall = Clock::now();
    const auto guard = comparison::probes(problem->trainingRows());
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
        cfg.levenbergMarquardt.gradientTolerance = 1e-14;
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
        if (!comparison::valid(checked, guard)) {
            std::cerr << "invalid_fit " << e.generation << " " << e.rank << "\n";
            continue;
        }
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
#include "experiment.hpp"
#include <ExpressionParsing.hpp>
#include <RationalFunctionRegression.hpp>
#include <ConstantFitting.hpp>
#include <SymbolicRegression.hpp>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <ctime>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <numeric>
#include <random>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <unordered_set>
#include <vector>

#include <unordered_map>
#include "dual.hpp"
namespace {
std::string exact(const Expression&e){return genetik_detail::expressionExactKey(e);}
double baselineMse(const std::vector<RegressionRow>&rs){long double mean=0;for(auto&r:rs)mean+=r.target;mean/=rs.size();long double s=0;for(auto&r:rs){long double d=r.target-mean;s+=d*d;}return static_cast<double>(s/rs.size());}
std::vector<std::pair<std::size_t,std::size_t>> intervals(const std::vector<ExpressionNode>&nodes){std::vector<std::pair<std::size_t,std::size_t>> stack,out(nodes.size());for(std::size_t i=0;i<nodes.size();++i){auto ar=expressionArity(nodes[i].kind());std::size_t start=i;if(ar){if(stack.size()<ar)throw std::logic_error("bad postfix");start=stack[stack.size()-ar].first;stack.resize(stack.size()-ar);}out[i]={start,i+1};stack.push_back(out[i]);}if(stack.size()!=1)throw std::logic_error("bad postfix root");return out;}
std::string unaryName(ExpressionKind k){switch(k){case ExpressionKind::Sin:return "sin";case ExpressionKind::Cos:return "cos";case ExpressionKind::Log:return "log";case ExpressionKind::Exp:return "exp";case ExpressionKind::Sqrt:return "sqrt";default:return "unknown";}}
bool variableBearingArithmetic(const std::vector<ExpressionNode>&nodes,std::pair<std::size_t,std::size_t> in){bool has=false;for(std::size_t i=in.first;i<in.second;++i){auto k=nodes[i].kind();if(k==ExpressionKind::Variable)has=true;else if(k==ExpressionKind::Constant){}else if(k==ExpressionKind::Add||k==ExpressionKind::Subtract||k==ExpressionKind::Multiply||k==ExpressionKind::Divide){}else return false;}return has;}
Expression slice(const Expression&e,std::pair<std::size_t,std::size_t> in,ExpressionLimits limits){auto n=e.nodes();return Expression(std::span<const ExpressionNode>(n.data()+in.first,in.second-in.first),e.variableCount(),limits);}

std::vector<Expression> generate(const std::vector<Expression>& members,
        std::size_t dimensions, ExpressionLimits limits, char policy, std::uint64_t seed,
        std::size_t& originalCount) {
    std::size_t invalid=0;
    static const std::array<ExpressionKind,5> ops{ExpressionKind::Sin,ExpressionKind::Cos,
        ExpressionKind::Log,ExpressionKind::Exp,ExpressionKind::Sqrt};
    static const std::array<double,4> starts{-1.0,-0.5,0.5,1.0};
    std::vector<Expression> out;
    std::unordered_map<std::string,std::size_t> seen;
    auto attempt=[&](auto&& fn){
        try { fn(); }
        catch(const std::invalid_argument&) { ++invalid; }
        catch(const std::length_error&) { ++invalid; }
        catch(const std::out_of_range&) { ++invalid; }
    };

    auto add=[&](Expression e,int,std::size_t,const std::string&,const std::string&,
                 std::optional<double>){
        if (seen.emplace(exact(e),out.size()).second) out.push_back(std::move(e));
    };
    int proposal=0;
    for (const auto& parent : members) {
        const auto nodes=parent.nodes();const auto spans=intervals(nodes);
        for(std::size_t i=0;i<nodes.size();++i){
            const auto kind=nodes[i].kind();
            if(std::find(ops.begin(),ops.end(),kind)!=ops.end())
                attempt([&]{add(slice(parent,spans[i],limits),proposal,i,"existing_call",unaryName(kind),{});});
            for(const auto op:ops){
                if(variableBearingArithmetic(nodes,spans[i]))
                    attempt([&]{auto arg=slice(parent,spans[i],limits);add(Expression::unary(op,arg,limits),proposal,i,"direct_wrap",unaryName(op),{});});
                if(kind==ExpressionKind::Variable){
                    const auto var=Expression::variable(nodes[i].variableIndex(),dimensions,limits);
                    for(const auto c:starts){
                        attempt([&]{const auto ce=Expression::constant(c,dimensions,limits);const auto arg=Expression::binary(ExpressionKind::Add,var,ce,limits);add(Expression::unary(op,arg,limits),proposal,i,"variable_shift",unaryName(op),c);});
                        attempt([&]{const auto ce=Expression::constant(c,dimensions,limits);const auto arg=Expression::binary(ExpressionKind::Multiply,var,ce,limits);add(Expression::unary(op,arg,limits),proposal,i,"variable_scale",unaryName(op),c);});
                    }
                }
            }
        }
    }

    originalCount=out.size();
    if (policy!='D') comparison::propose(dimensions,seed,policy=='R',limits,
        [&](Expression e,auto,auto,auto,auto){
            if (seen.emplace(exact(e),out.size()).second) out.push_back(std::move(e));
        });
    return out;
}
struct Term {Expression e;std::string key;std::vector<double> values;double mse{};double intercept{},coef{};};
struct LeastSquares {std::vector<double> coefficients;double pivotRatio;};
Expression materialize(const std::vector<Expression>&terms,const std::vector<double>&coefs,double intercept,std::size_t dims,ExpressionLimits lim){if(terms.size()!=coefs.size())throw std::logic_error("term coefficient mismatch");auto out=Expression::constant(intercept,dims,lim);for(std::size_t i=0;i<terms.size();++i){auto c=Expression::constant(coefs[i],dims,lim);auto scaled=Expression::binary(ExpressionKind::Multiply,c,terms[i],lim);out=Expression::binary(ExpressionKind::Add,out,scaled,lim);}return out;}
bool boundedCoefficients(const std::vector<double>&x){return std::all_of(x.begin(),x.end(),[](double v){return std::isfinite(v)&&std::abs(v)<=2.0;});}
struct Choice {Expression expression;double train{};std::size_t nodes{};std::string text;std::uint64_t fitAttempts{};std::string origin;};
// Used only for candidate ranking. The archived pivoted QR and public scorer
// still decide whether the selected trial is legal and how well it fits.
struct Centered {
    std::vector<double> values;
    double squared{}, cross{};
    template<class Value>
    explicit Centered(std::size_t n, Value at, const Centered* y = nullptr) : values(n) {
        double mean = 0;
        for (std::size_t i = 0; i < n; ++i) mean += at(i);
        mean /= n;
        for (std::size_t i = 0; i < n; ++i) {
            const double x = at(i) - mean;
            values[i] = x;
            squared += x * x;
            if (y) cross += x * y->values[i];
        }
    }
};

struct CachedProjection {
    Centered y;
    std::vector<Centered> cols;

    CachedProjection(const std::vector<Term>& terms, const std::vector<RegressionRow>& train)
        : y(train.size(), [&](auto i) { return train[i].target; }) {
        cols.reserve(terms.size());
        for (const auto& t : terms)
            cols.emplace_back(train.size(), [&](auto i) { return t.values[i]; }, &y);
    }

    double mse(std::size_t i, std::size_t j) const {
        const auto& a = cols[i];
        const auto& b = cols[j];
        const double bad = std::numeric_limits<double>::infinity();
        if (!(a.squared > 0) || !(b.squared > 0)) return bad;
        double dot = 0;
        for (std::size_t k = 0; k < y.values.size(); ++k)
            dot += a.values[k] * b.values[k];
        const double rho = dot / std::sqrt(a.squared * b.squared);
        const double det = 1 - rho * rho;
        if (!(det > 1e-10)) return bad;
        const double v = a.cross / std::sqrt(a.squared);
        const double w = b.cross / std::sqrt(b.squared) - v * rho;
        return ((y.squared - v * v) - w * w / det) / y.values.size();
    }
};
struct WorkStats { std::uint64_t qrSolves{}, qrWork{}, featureRows{}, publicRows{}; };
struct PairResult { std::optional<Choice> choice; std::string status{"qr_invalid"}; };
std::optional<LeastSquares> trackedSolve(const std::vector<std::vector<double>>& design,
                                         const std::vector<double>& y, WorkStats& work) {
    try {
        ++work.qrSolves;
        auto r=genetik_rational_detail::householderLeastSquaresDetailed(
            design,y,10000,3,32*1024*1024,&work.qrWork);
        if(!std::isfinite(r.pivotRatio)||r.pivotRatio<1e-10)return {};
        return LeastSquares{std::move(r.coefficients),r.pivotRatio};
    } catch (const std::invalid_argument&) { return {}; }
      catch (const std::length_error&) { return {}; }
      catch (const std::out_of_range&) { return {}; }
}
PairResult trackedBuildPair(const Term& a,const Term& b,
    const std::vector<RegressionRow>& train,const std::shared_ptr<const RegressionProblem>& problem,
    ExpressionLimits limits,WorkStats& work) {
    std::vector<std::vector<double>> design(train.size(),std::vector<double>(3));
    std::vector<double> y(train.size());
    for(std::size_t i=0;i<train.size();++i){design[i]={1.0,a.values[i],b.values[i]};y[i]=train[i].target;}
    auto c=trackedSolve(design,y,work);if(!c)return {{},"qr_invalid"};
    if(!boundedCoefficients(c->coefficients))return {{},"coefficient_bound"};
    try{auto e=materialize({a.e,b.e},{c->coefficients[1],c->coefficients[2]},c->coefficients[0],problem->dimensions(),limits);
        if(e.nodeCount()>31||e.depth()>8)return {{},"expression_limit"};
        auto checked=problem->checkedExpression(e);work.publicRows+=train.size();auto loss=problem->measure(checked).loss;
        if(loss.state()!=FitnessState::Valid||!std::isfinite(loss.score()))return {{},"training_evaluation_invalid"};
        return {Choice{checked,loss.score(),checked.nodeCount(),checked.toString(),0,"joint_qr"},"ok"};
    }catch(const std::invalid_argument&){return {{},"candidate_invalid"};}
     catch(const std::length_error&){return {{},"expression_limit"};}
     catch(const std::out_of_range&){return {{},"candidate_invalid"};}
}
struct CachedTerm { std::optional<Term> term; std::uint64_t evaluatedRows{}; std::string rejection; };
}
