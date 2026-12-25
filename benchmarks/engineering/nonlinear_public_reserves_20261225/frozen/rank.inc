        std::unordered_set<std::string> originalKeys;
        for(std::size_t j=0;j<originalCount;++j) originalKeys.insert(exact(expressions.at(j)));
        std::vector<Term> terms;terms.reserve(expressions.size());
        std::uint64_t hits=0,misses=0;
        for(auto&e:expressions){
            const auto key=exact(e);auto found=cache.find(key);
            if(found!=cache.end()){
                ++hits;if(found->second.term)terms.push_back(*found->second.term);
                else if(found->second.rejection=="domain_invalid")++domainInvalid;
                else if(found->second.rejection=="single_fit_rejected")++singleFitRejected;
                else if(found->second.rejection=="coefficient_bound")++coefficientRejected;
                else if(found->second.rejection=="expression_limit"||found->second.rejection=="expression_invalid")++expressionRejected;
                else ++scoreRejected;
                continue;
            }
            ++misses;CachedTerm cached;std::vector<double> vals;vals.reserve(train.size());bool valid=true;
            for(const auto&row:train){++sharedStats.featureRows;++cached.evaluatedRows;auto v=e.evaluate(row.inputs);if(!v.valid()||!std::isfinite(v.value())){valid=false;break;}vals.push_back(v.value());}
            if(!valid){cached.rejection="domain_invalid";++domainInvalid;}
            if(valid){
                std::vector<std::vector<double>> design(train.size(),std::vector<double>(2));std::vector<double> y(train.size());
                for(std::size_t i=0;i<train.size();++i){design[i]={1.0,vals[i]};y[i]=train[i].target;}
                auto c=trackedSolve(design,y,sharedStats);
                if(!c){cached.rejection="single_fit_rejected";++singleFitRejected;}
                else if(!boundedCoefficients(c->coefficients)){cached.rejection="coefficient_bound";++coefficientRejected;}
                else try{
                    auto model=materialize({e},{c->coefficients[1]},c->coefficients[0],problem->dimensions(),limits);
                    if(model.nodeCount()>31||model.depth()>8){cached.rejection="expression_limit";++expressionRejected;}
                    else {sharedStats.publicRows+=train.size();auto loss=problem->measure(problem->checkedExpression(model)).loss;
                        if(loss.state()==FitnessState::Valid&&std::isfinite(loss.score()))cached.term=Term{e,key,std::move(vals),loss.score(),c->coefficients[0],c->coefficients[1]};
                        else {cached.rejection="score_invalid";++scoreRejected;}}
                }catch(const std::invalid_argument&){cached.rejection="expression_invalid";++expressionRejected;}
                 catch(const std::length_error&){cached.rejection="expression_limit";++expressionRejected;}
                 catch(const std::out_of_range&){cached.rejection="expression_invalid";++expressionRejected;}
            }
            const auto estimate=sizeof(CachedTerm)+key.size()+e.nodeCount()*sizeof(ExpressionNode)+train.size()*sizeof(double);
            if(cacheBytes+estimate<=cacheLimit){cacheBytes+=estimate;cache.emplace(key,cached);}
            if(cached.term)terms.push_back(std::move(*cached.term));
        }
        const double base=baselineMse(train);
        std::stable_sort(terms.begin(),terms.end(),[&](const Term&a,const Term&b){const double ga=base-a.mse,gb=base-b.mse;if(ga!=gb)return ga>gb;if(a.e.nodeCount()!=b.e.nodeCount())return a.e.nodeCount()<b.e.nodeCount();return a.key<b.key;});
        std::vector<bool> isOriginal;
        for(const auto& term:terms) isOriginal.push_back(originalKeys.contains(term.key));
        CachedProjection projection(terms,train);
        const auto ranked = reserved::rank(isOriginal,
            [&](auto i, auto j){ return projection.mse(i,j); });
