        const auto ranked = reserved::rank(isOriginal,
            [&](auto i, auto j){ return projection.mse(i,j); });
        WorkStats work;
        std::map<std::pair<std::size_t,std::size_t>,PairResult> built;
        auto writeSlots = [&](PairOutput& output,const reserved::Ranking& ranking) {
            auto& stream = output.slots;
            for (std::size_t k=0; k<8; ++k) {
                stream << seed << '\t' << batch.generation << '\t' << k+1 << '\t';
                if (k>=ranking.size) {
                    stream << ".\t.\tmissing\tinf\t.\n";
                    continue;
                }
                const auto& p = ranking.entries[k];
                auto [it,inserted] = built.try_emplace(std::pair{p.a,p.b});
                if (inserted) {
                    it->second = trackedBuildPair(terms[p.a],terms[p.b],train,problem,limits,work);
                }
                const auto& result = it->second;
                stream << terms[p.a].e.toString() << '\t' << terms[p.b].e.toString() << '\t';
                if (!result.choice) {
                    stream << result.status << "\tinf\t.\n";
                } else {
                    const auto& choice = *result.choice;
                    stream << "ok\t" << std::setprecision(17) << choice.train << '\t' << choice.text << '\n';
                }
            }
            stream.flush();
            if (!stream) throw std::runtime_error("pair slot write failed");
        };
        writeSlots(originalOut,ranked.original);
        writeSlots(fullOut,ranked.augmented);
        shared << seed << '\t' << batch.generation << '\t' << terms.size() << '\t'
               << std::count(isOriginal.begin(),isOriginal.end(),true) << '\t'
               << ranked.projections << '\t' << ranked.original.finite << '\t'
               << ranked.augmented.finite << '\t' << built.size() << '\t'
               << sharedStats.qrSolves+work.qrSolves << '\t' << sharedStats.qrWork+work.qrWork << '\t'
               << sharedStats.featureRows << '\t' << sharedStats.publicRows+work.publicRows << '\t'
               << hits << '\t' << misses << '\t' << sizeof(ranked) << '\t'
               << double(std::clock()-batchStart)/CLOCKS_PER_SEC << '\n';
        shared.flush();
        if (!shared) throw std::runtime_error("shared counters write failed");
