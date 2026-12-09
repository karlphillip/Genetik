#pragma once
#include "GeneticAlgorithm_i.hpp"
#include "ScalarVariation.hpp"
#include <algorithm>
#include <exception>
#include <limits>
#include <string>
#include <stdexcept>
#include <string_view>
#include <vector>

// One evolve() call is one bounded generation; callers own the stopping policy.
template <typename P, typename C, typename Variation = ScalarVariation<C>>
class GeneticAlgorithm : public GeneticAlgorithm_i<P, C> {
    friend struct RunCheckpointAccess;
public:
    GeneticAlgorithm(const float& crossoverRate, const float& mutationRate, RandomContext& random,
                     Variation variation = {}, std::size_t eliteCount = 0)
        : GeneticAlgorithm_i<P, C>(crossoverRate, mutationRate, random),
          variation_(std::move(variation)), elites_(eliteCount) {}

    Variation& variation() noexcept { return variation_; }
    const Variation& variation() const noexcept { return variation_; }
    std::uint64_t attempts() const noexcept { return attempts_; }
    GenerationOutcome lastOutcome() const noexcept { return outcome_; }
    GenerationOutcome evolve(P& population) override {
        try {
            if (&population.randomContext() != &this->_random)
                throw std::invalid_argument("population and algorithm must share a run context");
            if (this->_evolutions == std::numeric_limits<unsigned int>::max())
                throw std::overflow_error("generation counter exhausted");
            if (!population.generation())
                return outcome_ = GenerationOutcome::NoViableCandidates;
            population.requireReady();
            if (attempts_ == std::numeric_limits<std::uint64_t>::max()) throw std::overflow_error("generation attempts exhausted");
            ++attempts_;
            const auto snapshot = population.creatures();
            const double parentGenerationBest = snapshot->back().fitness();
            if (elites_ >= snapshot->size()) throw std::invalid_argument("elite count must be smaller than population");
            std::vector<C> next;
            next.reserve(snapshot->size());
            struct AuditedOffspring {
                bool left, inserted, produced, singleLegal;
                std::uint64_t tag;
                std::string crossedText, offspringText;
            };
            std::vector<AuditedOffspring> auditedOffspring;
            if constexpr (requires { variation_.recordsCrossoverAttribution(); })
                if (variation_.recordsCrossoverAttribution())
                    auditedOffspring.reserve(snapshot->size());
            for (std::size_t i = 0; i < elites_; ++i) {
                const auto& elite = (*snapshot)[snapshot->size() - 1 - i];
                if (elite.fitnessState() != FitnessState::Valid) break;
                next.push_back(elite);
                if constexpr(requires {variation_.markElite(next.back());}) variation_.markElite(next.back());
            }
            while (next.size() < snapshot->size()) {
                const C father = roulette(population);
                const C mother = roulette(population);
                if (father.fitnessState() != FitnessState::Valid || mother.fitnessState() != FitnessState::Valid)
                    throw std::logic_error("selection must return valid evaluated parents");
                if (father.problemIdentity() != snapshot->front().problemIdentity() ||
                    mother.problemIdentity() != snapshot->front().problemIdentity())
                    throw std::invalid_argument("selected parent belongs to another problem");
                C a = father, b = mother;
                crossover(father, mother, a, b);
                bool producedA = false, producedB = false;
                bool singleLegalA = false, singleLegalB = false;
                if constexpr (requires {
                                  variation_.recordsCrossoverAttribution();
                                  variation_.lastCrossoverProduced(true);
                              })
                    if (variation_.recordsCrossoverAttribution()) {
                        producedA = variation_.lastCrossoverProduced(true);
                        producedB = variation_.lastCrossoverProduced(false);
                        singleLegalA = variation_.lastCrossoverWasSingleLegal(true);
                        singleLegalB = variation_.lastCrossoverWasSingleLegal(false);
                    }
                auto mutatedA = mutation(a);
                if constexpr (requires {
                                  variation_.recordOffspring(std::string_view{}, std::string_view{},
                                                             true, true, true, true, true);
                                  mutatedA.setCrossoverAuditTag(std::uint64_t{});
                              })
                    if (variation_.recordsCrossoverAttribution()) {
                        const auto tag =
                            producedA ? static_cast<std::uint64_t>(auditedOffspring.size() + 1) : 0;
                        mutatedA.setCrossoverAuditTag(tag);
                        auditedOffspring.push_back(
                            {true, true, producedA, singleLegalA, tag, a.text(), mutatedA.text()});
                    }
                next.push_back(std::move(mutatedA));
                if constexpr(requires {variation_.markOffspring(next.back(),father);}) variation_.markOffspring(next.back(),father);
                if (next.size() < snapshot->size()) {
                    auto mutatedB = mutation(b);
                    if constexpr (requires {
                                      variation_.recordOffspring(std::string_view{},
                                                                 std::string_view{}, false, true,
                                                                 true, true, true);
                                      mutatedB.setCrossoverAuditTag(std::uint64_t{});
                                  })
                        if (variation_.recordsCrossoverAttribution()) {
                            const auto tag =
                                producedB ? static_cast<std::uint64_t>(auditedOffspring.size() + 1)
                                          : 0;
                            mutatedB.setCrossoverAuditTag(tag);
                            auditedOffspring.push_back({false, true, producedB, singleLegalB, tag,
                                                        b.text(), mutatedB.text()});
                        }
                    next.push_back(std::move(mutatedB));
                    if constexpr(requires {variation_.markOffspring(next.back(),mother);}) variation_.markOffspring(next.back(),mother);
                } else {
                    if constexpr (requires {
                                      variation_.recordOffspring(std::string_view{},
                                                                 std::string_view{}, false, false,
                                                                 false, false, false);
                                  })
                        if (variation_.recordsCrossoverAttribution())
                            auditedOffspring.push_back(
                                {false, false, producedB, singleLegalB, 0, b.text(), b.text()});
                }
            }
            outcome_ = population.publishGeneration(std::move(next));
            if (outcome_ == GenerationOutcome::Committed) ++this->_evolutions;
            if constexpr (requires {
                              variation_.recordOffspringScored(true, true, true, 0.0, 0.0);
                          })
                if (variation_.recordsCrossoverAttribution()) {
                    const auto* committed = outcome_ == GenerationOutcome::Committed
                                                ? &population.selectionView()
                                                : nullptr;
                    for (const auto& record : auditedOffspring) {
                        const C* candidate = nullptr;
                        if constexpr (requires(const C& value) { value.crossoverAuditTag(); })
                            if (committed && record.tag != 0)
                                for (const auto& member : *committed)
                                    if (member.crossoverAuditTag() == record.tag) {
                                        candidate = &member;
                                        break;
                                    }
                        const bool scored =
                            candidate && candidate->fitnessState() != FitnessState::Unevaluated;
                        const bool valid =
                            scored && candidate->fitnessState() == FitnessState::Valid;
                        variation_.recordOffspring(
                            record.crossedText, record.offspringText, record.left, record.inserted,
                            committed != nullptr, record.produced, record.singleLegal);
                        variation_.recordOffspringScored(
                            record.left, scored && record.inserted && record.produced,
                            record.singleLegal,
                            valid ? candidate->fitness() : std::numeric_limits<double>::infinity(),
                            parentGenerationBest);
                    }
                }
            return outcome_;
        } catch (...) {
            outcome_ = GenerationOutcome::OperationalFailure;
            std::throw_with_nested(std::runtime_error("generation attempt after " +
                std::to_string(this->_evolutions) + " completed evolutions failed"));
        }
    }
    unsigned int evolutions() override { return this->_evolutions; }

    void crossover(const C& father, const C& mother, C& a, C& b) override {
        variation_.crossover(father, mother, a, b, this->_crossoverRate, this->_rng);
    }
    C mutation(const C& creature) override {
        return variation_.mutation(creature, this->_mutationRate, this->_rng);
    }
    C roulette(const P& population) override {
        if (&population.randomContext() != &this->_random)
            throw std::invalid_argument("population and algorithm must share a run context");
        population.requireReady();
        if constexpr (requires { population.selectionView(); })
            return select(population.selectionView());
        else return select(*population.creatures());
    }
private:
    Variation variation_;
    std::size_t elites_;
    std::uint64_t attempts_ = 0;
    GenerationOutcome outcome_ = GenerationOutcome::NoViableCandidates;
    C select(const std::vector<C>& creatures) {
        if (creatures.empty()) throw std::invalid_argument("population must be nonempty");
        for (const auto& c : creatures)
            if (c.fitnessState() == FitnessState::Unevaluated)
                throw std::logic_error("unevaluated parent candidate");
        const float draw = std::uniform_real_distribution<float>(0, 100)(this->_rng);
        for (const auto& c : creatures) {
            float start, end;
            c.rouletteRange(start, end);
            if (c.fitnessState() == FitnessState::Valid && draw >= start && draw < end) return c;
        }
        throw std::domain_error("selection ranges do not cover draw; call updateValues()");
    }
};
