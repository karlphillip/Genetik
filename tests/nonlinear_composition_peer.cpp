#include "NonlinearCompositionRegression.hpp"
#include "GuardedCoefficientRefinement.hpp"

const char* nonlinear_composition_peer_reason(NonlinearCompositionFitReason reason) {
    return nonlinearCompositionFitReasonName(reason);
}
