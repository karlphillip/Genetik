#include "NonlinearPair.hpp"
#include <cmath>
#include <future>
#include <iostream>
#include <limits>
#include <stdexcept>
using namespace nonlinear_probe;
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
int main() {
    const ExpressionLimits lim{31,8,2};
    const auto data=inputs();
    auto make=[&](auto v){return RegressionProblem::create(v,lim);};
    const auto p=make(data);
    auto declined=[](const Outcome& f,Status status){
        check(f.status==status && !f.accepted() && !f.expression,"refusal contract");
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
    check(!tiny.accepted()&&!tiny.expression,"MSE underflow");
    auto compute=[&](){return fitPair(p);};
    auto thread=std::async(std::launch::async,compute);
    auto f=compute();
    auto g=thread.get();
    check(f.accepted() && g.accepted(),"representable fit");
    check(f.expression->toString()==g.expression->toString() && f.trainingMse==g.trainingMse &&
          f.work.fitLossAttempts==g.work.fitLossAttempts,"parallel repeat");
    check(f.trainingMse==p->measure(*f.expression).loss.score(),"ordinary public evaluator");
    check(f.work.starts<=12 && f.work.fitLossAttempts<=1536 && f.work.pairVisits<=599352 &&
          f.work.projectionChecks<=32 && f.work.maxFeatures<=768,"work");
    auto exact=fitPair(p,{.maxRelativeResidual=0});
    if(exact.accepted()) {
        for(const auto& row:data) check(exact.expression->evaluate(row.inputs).value()==row.target,"zero tolerance");
    } else declined(exact,Status::residual);
    std::cout<<"CONTRACTS_PASSED\n";
}
