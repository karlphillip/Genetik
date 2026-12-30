#include <GuardedCoefficientRefinement.hpp>

const char* guarded_refinement_peer(GuardedCoefficientRefinementReason reason) {
    return guardedCoefficientRefinementReasonName(reason);
}
