#include <CoefficientReconstruction.hpp>

const char* coefficient_reconstruction_peer(CoefficientReconstructionReason reason) {
    return coefficientReconstructionReasonName(reason);
}
