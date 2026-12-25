#include "ExampleGrammar.hpp"
#include <chrono>
#include <future>
#include <iostream>
#include <map>
#include <random>
#include <stdexcept>
#include <string_view>

using Status = NonlinearPairFitReason;
using Outcome = NonlinearPairFitResult;
const char* reasonInSecondUnit(Status);
static Outcome fitPair(const std::shared_ptr<const RegressionProblem>& problem,
                       NonlinearPairFitConfig options = {}) {
    return fitNonlinearPair(problem, exampleGrammar(), options);
}
static void check(bool valid,const char* why) {
    if(!valid) throw std::logic_error(why);
}
static std::vector<RegressionRow> inputs() {
    std::vector<RegressionRow> rows;
    for(int i=0;i<128;++i) {
        const double x=((i%16)-7.5)/10;
        const double y=((i/16)-3.5)/5;
        const double z=((i*43)%127-63)/88.;
        rows.push_back({{x,y,z},0.625*std::cos(.5*(x*y)) + .75*std::sin(.5*z)});
    }
    return rows;
}

// Compare with the unbounded map used in the original implementation.
// Small key spaces stress replacement. Large ones stress eviction and re-entry.
static void rankings() {
    using namespace genetik_pair_detail;
    std::mt19937 engine(1776);
    for (unsigned n : {3, 5, 11, 144}) {
        for (int rep = 0; rep < 40; ++rep) {
            std::map<Shortlist::Key, Trial> best;
            Shortlist list;
            for (size_t i = 1; i <= 4096; ++i) {
                const auto key = std::pair<size_t,size_t>{engine()%n, engine()%n};
                const Trial trial{double(engine()%100), i, i-1, 0, 0, 0};
                auto [it, fresh] = best.try_emplace(key, trial);
                if (!fresh && earlierTrial(trial, it->second)) it->second = trial;
                list.offer(key, trial);
            }
            std::vector<Trial> ordered;
            for (auto& entry : best) ordered.push_back(entry.second);
            std::sort(ordered.begin(), ordered.end(), earlierTrial);
            check(list.size == std::min(ordered.size(), list.trials.size()), "shortlist size");
            for (size_t i=0; i<list.size; ++i)
                check(list.trials[i].i == ordered[i].i, "different shortlisted trial");
        }
    }
}

static void projections() {
    using namespace genetik_pair_detail;
    Matrix design, singular;
    std::vector<double> y;
    for (int i=0; i<128; ++i) {
        const double x = (i-64)/64.;
        const double z = i%2 ? 1. : -1.;
        design.push_back({x,z,1.});
        singular.push_back({x,x+z*1e-12,1.});
        y.push_back(0.25*x-0.75*z+0.125);
    }
    Trial trial{0,1,0,0.25,-0.75,0.125};
    check(verified(trial,design,y,true), "correct projection");
    check(!verified(trial,singular,y,true), "ill-conditioned columns");
    trial.offset+=1e-4;
    check(!verified(trial,design,y,true), "inconsistent intercept");
    trial.offset=0.125;
    trial.a-=1e-3;
    check(!verified(trial,design,y,true), "inconsistent slope");
    for (double& value:y) value*=4;
    check(!verified(Trial{0,1,0,1.,-3.,0.5},design,y,true), "coefficient bound");
}

int main() {
    rankings();
    projections();
    const ExpressionLimits lim{31,8,2};
    const auto data=inputs();
    auto make=[&](auto v){return RegressionProblem::create(v,lim);};
    const auto p=make(data);
    auto declined=[](const Outcome& f,Status status){
        check(f.reason==status && !f.succeeded() && !f.expression,"refusal contract");
    };
    declined(fitPair(nullptr),Status::unsupportedProblem);
    declined(fitPair(RegressionProblem::create(data)),Status::unsupportedProblem);
    declined(fitPair(RegressionProblem::create(data,lim,RegressionLoss::MeanAbsoluteError)),
             Status::unsupportedProblem);
    auto rows=data;
    rows.pop_back();
    declined(fitPair(make(rows)),Status::unsupportedProblem);
    rows=data;
    for(auto& row:rows) row.inputs.push_back(1.);
    declined(fitPair(make(rows)),Status::unsupportedProblem);
    rows=data;
    for(auto& row:rows) row.inputs[2]=row.inputs[0];
    declined(fitPair(make(rows)),Status::deficientDesign);
    rows=data;
    rows[0].inputs[1]=2.01;
    declined(fitPair(make(rows)),Status::inputRange);
    declined(fitPair(p,{.maxRelativeResidual=-1}),Status::invalidOptions);
    declined(fitPair(p,{.maxRelativeResidual=std::numeric_limits<double>::quiet_NaN()}),Status::invalidOptions);
    auto small=fitPair(p,{.maxPairVisits=599351});
    declined(small,Status::budget);
    check(small.work.starts==0 && small.work.pairVisits==0,"early refusal");
    declined(fitPair(p,{.maxFitLossAttempts=1535}),Status::budget);
    rows=data;
    for(auto& r:rows) r.target=std::ldexp(r.inputs[0]*r.inputs[0]*r.inputs[0],-600);
    auto tiny=fitPair(make(rows));
    check(!tiny.succeeded()&&!tiny.expression,"MSE underflow");
    // Almost flat cosine columns can pass the centered determinant screen
    // and still be unreliable in the uncentered design with an intercept.
    // The tiny target also makes absolute training MSE a misleading metric.
    std::vector<RegressionRow> stress;
    for (const auto& r:data) {
        const double x=r.inputs[0], y=r.inputs[1];
        stress.push_back({{2e-5*x,y},1e-11*(x*x+y*y*y)});
    }
    const auto difficult=fitPair(make(stress));
    declined(difficult,Status::residual);
    check(difficult.work.rejectedProjections>0 && difficult.trainingMse.value()<1e-22 &&
          difficult.relativeResidual.value()>0.1, "reject inaccurate small-target fit");
    std::cout << "rejected projections " << difficult.work.rejectedProjections << "/"
              << difficult.work.projectionChecks << "\n";
    auto compute=[&](){return fitPair(p);};
    auto thread=std::async(std::launch::async,compute);
    auto f=compute();
    auto g=thread.get();
    check(f.succeeded() && g.succeeded(),"representable fit");
    check(f.expression->toString()==g.expression->toString() && f.trainingMse==g.trainingMse &&
          f.work.fitLossAttempts==g.work.fitLossAttempts,"parallel repeat");
    check(f.trainingMse==p->measure(*f.expression).loss.score(),"ordinary public evaluator");
    check(f.work.starts<=12 && f.work.fitLossAttempts<=1536 && f.work.pairVisits<=599352 &&
          f.work.projectionChecks<=32 && f.work.maxFeatures<=768,"work");
    auto exact=fitPair(p,{.maxRelativeResidual=0});
    if(exact.succeeded()) {
        for(const auto& row:data) check(exact.expression->evaluate(row.inputs).value()==row.target,"zero tolerance");
    } else declined(exact,Status::residual);
    check(std::string_view(reasonInSecondUnit(f.reason)) == "accepted", "second TU");
    for (double target : {0., 0.75}) {
        rows=data;
        for (auto& r:rows) r.target=target;
        auto flat=fitPair(make(rows));
        declined(flat,Status::constantResponse);
        check(!flat.work.pairVisits && !flat.work.starts, "constant response preflight");
    }
    declined(fitNonlinearPair(p,ExpressionGrammar{}),Status::operatorExcluded);
    ExecutionContext stopping;
    stopping.requestStop();
    auto cancelled=fitPair(p,{.cancellation=&stopping});
    declined(cancelled,Status::cancelled);
    check(!cancelled.work.pairVisits && !cancelled.work.starts,"precancelled");
    ExecutionContext running;
    std::promise<void> entered;
    auto ready=entered.get_future();
    auto job=std::async(std::launch::async,[&](){
        entered.set_value();
        return fitPair(p,{.cancellation=&running});
    });
    ready.wait();
    std::this_thread::sleep_for(std::chrono::milliseconds(12));
    running.requestStop();
    auto done=job.get();
    // A very fast worker may finish before the stop request is scheduled.
    if (!done.succeeded()) {
        declined(done,Status::cancelled);
        check(done.work.fitLossAttempts<=128*done.work.starts,"cancellation accounting");
    }
    std::cout << "async " << nonlinearPairFitReasonName(done.reason)
              << " starts " << done.work.starts << " attempts " << done.work.fitLossAttempts
              << "\nCONTRACTS_PASSED\n";
}
