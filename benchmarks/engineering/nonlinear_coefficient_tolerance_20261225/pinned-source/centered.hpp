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
