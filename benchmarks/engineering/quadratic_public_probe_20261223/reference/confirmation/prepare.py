"""Instrument the pinned proposal builder in a new file, leaving its logic intact."""
import hashlib
from pathlib import Path
import sys


def prepare(root, new_path):
    source = (root / "polynomial_refit_probe.cpp").read_bytes()
    if hashlib.sha256(source).hexdigest() != "9fdf1265ddbb2cc16ff28b30aab644255cdaad8f48e65e66ced4746eb8b2d368":
        raise ValueError("unexpected source")
    text = source.decode("utf-8")
    marker = "    const auto activeTerms = selected.size() + (hasIntercept ? 1 : 0);"
    if text.count(marker) != 1 or text.count("\nint main(") != 1:
        raise ValueError("unexpected source layout")
    text = text.replace("struct PolyProposal {", "std::vector<double> retainedCoefficients;\nstruct PolyProposal {")
    text = text.replace(marker, """    retainedCoefficients.clear();
    if (hasIntercept)
        retainedCoefficients.push_back(coefficients[0]);
    for (auto index : selected)
        retainedCoefficients.push_back(coefficients[index + 1]);
""" + marker)
    text = text.split("\nint main(", 1)[0]
    with new_path.open("x") as stream:
        stream.write(text + "\n" + Path(__file__).with_name("one_solve.cpp").read_text())


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
