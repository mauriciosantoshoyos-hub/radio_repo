#include "view.hpp"

#include <algorithm>
#include <cmath>

namespace aerial {

double view_freq_at(const View& view, Hz center, Hz sample_rate, double x01) {
    const double frac = view.lo + x01 * (view.hi - view.lo);
    return static_cast<double>(center) - static_cast<double>(sample_rate) / 2.0 + frac * static_cast<double>(sample_rate);
}

double view_x_of(const View& view, Hz center, Hz sample_rate, double hz) {
    const double frac = (hz - static_cast<double>(center)) / static_cast<double>(sample_rate) + 0.5;
    return (frac - view.lo) / (view.hi - view.lo);
}

namespace {

View clamp_view(double lo, double width) {
    const double w = std::clamp(width, 1e-6, 1.0);
    const double l = std::clamp(lo, 0.0, 1.0 - w);
    return View{l, l + w};
}

}  // namespace

View view_zoom(const View& view, double anchor01, double factor, double min_width) {
    const double width = view.hi - view.lo;
    const double new_width = std::clamp(width / std::max(factor, 1e-6), std::min(min_width, 1.0), 1.0);
    const double anchor = view.lo + std::clamp(anchor01, 0.0, 1.0) * width;
    return clamp_view(anchor - std::clamp(anchor01, 0.0, 1.0) * new_width, new_width);
}

View view_pan(const View& view, double delta01) {
    const double width = view.hi - view.lo;
    return clamp_view(view.lo + delta01 * width, width);
}

View view_center_on(const View& view, Hz center, Hz sample_rate, double hz) {
    const double width = view.hi - view.lo;
    const double frac = (hz - static_cast<double>(center)) / static_cast<double>(sample_rate) + 0.5;
    return clamp_view(frac - width / 2.0, width);
}

std::vector<double> nice_ticks(double lo, double hi, int max_ticks) {
    if (!(hi > lo) || max_ticks < 1) return {};
    const double raw = (hi - lo) / max_ticks;
    const double mag = std::pow(10.0, std::floor(std::log10(raw)));
    double step = mag;
    for (const double m : {1.0, 2.0, 5.0, 10.0}) {
        step = m * mag;
        if (step >= raw) break;
    }
    std::vector<double> ticks;
    for (double v = std::ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) {
        ticks.push_back(std::fabs(v) < step * 1e-9 ? 0.0 : v);
    }
    return ticks;
}

}  // namespace aerial
