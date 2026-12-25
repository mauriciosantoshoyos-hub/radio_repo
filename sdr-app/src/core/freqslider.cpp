#include "freqslider.hpp"

#include <algorithm>
#include <cmath>
#include <initializer_list>
#include <utility>

#include "freq.hpp"
#include "modes.hpp"

namespace aerial {

namespace {

const double kLogLow = std::log(static_cast<double>(kSliderLowHz));
const double kLogSpan = std::log(static_cast<double>(kSliderHighHz)) - kLogLow;

}  // namespace

double slider_position(Hz hz) {
    const Hz f = std::clamp(hz, kSliderLowHz, kSliderHighHz);
    return (std::log(static_cast<double>(f)) - kLogLow) / kLogSpan;
}

Hz slider_frequency(double pos) {
    const double p = std::clamp(pos, 0.0, 1.0);
    const Hz f = static_cast<Hz>(std::llround(std::exp(kLogLow + p * kLogSpan)));
    return std::clamp(f, kSliderLowHz, kSliderHighHz);
}

double view_position(SliderView view, Hz hz) {
    const double lo = std::log(static_cast<double>(std::max<Hz>(view.lo, 1)));
    const double hi = std::log(static_cast<double>(std::max<Hz>(view.hi, 1)));
    const double f = std::log(static_cast<double>(std::max<Hz>(hz, 1)));
    return hi > lo ? (f - lo) / (hi - lo) : 0.0;
}

Hz view_frequency(SliderView view, double t) {
    const double lo = std::log(static_cast<double>(std::max<Hz>(view.lo, 1)));
    const double hi = std::log(static_cast<double>(std::max<Hz>(view.hi, 1)));
    const Hz f = static_cast<Hz>(std::llround(std::exp(lo + t * (hi - lo))));
    return std::clamp(f, kSliderLowHz, kSliderHighHz);
}

namespace {

/// Shift a range of length span so it sits inside [lo, hi].
std::pair<double, double> keep_inside(double a, double b, double lo, double hi) {
    if (b - a >= hi - lo) return {lo, hi};
    if (a < lo) return {lo, lo + (b - a)};
    if (b > hi) return {hi - (b - a), hi};
    return {a, b};
}

SliderView from_logs(double a, double b) {
    return {static_cast<Hz>(std::llround(std::exp(a))), static_cast<Hz>(std::llround(std::exp(b)))};
}

double log_of(Hz hz) { return std::log(static_cast<double>(std::max<Hz>(hz, 1))); }

}  // namespace

SliderView normalize_view(SliderView view) {
    if (view.hi < view.lo) std::swap(view.lo, view.hi);
    const auto [a, b] = keep_inside(log_of(view.lo), log_of(view.hi), kLogLow, kLogLow + kLogSpan);
    view = from_logs(a, b);
    if (view.hi - view.lo < kSliderMinSpanHz) {
        const Hz mid = view.lo + (view.hi - view.lo) / 2;
        view = {mid - kSliderMinSpanHz / 2, mid + kSliderMinSpanHz / 2};
        if (view.lo < kSliderLowHz) view = {kSliderLowHz, kSliderLowHz + kSliderMinSpanHz};
        if (view.hi > kSliderHighHz) view = {kSliderHighHz - kSliderMinSpanHz, kSliderHighHz};
    }
    return {std::max(view.lo, kSliderLowHz), std::min(view.hi, kSliderHighHz)};
}

SliderView zoom_view(SliderView view, double t, double factor) {
    const double a = log_of(view.lo), b = log_of(view.hi);
    const double width = (b - a) * std::max(factor, 1e-6);
    const double anchor = a + std::clamp(t, 0.0, 1.0) * (b - a);
    const double na = anchor - std::clamp(t, 0.0, 1.0) * width;
    const SliderView wanted = from_logs(na, na + width);
    // Zooming in past the narrowest view would slide the view around the anchor, so stop there.
    if (factor < 1.0 && wanted.hi - wanted.lo < kSliderMinSpanHz) {
        const Hz f = view_frequency(view, t);
        const Hz lo = f - static_cast<Hz>(std::llround(static_cast<double>(kSliderMinSpanHz) * std::clamp(t, 0.0, 1.0)));
        return normalize_view({lo, lo + kSliderMinSpanHz});
    }
    return normalize_view(wanted);
}

SliderView pan_view(SliderView view, double dt) {
    const double a = log_of(view.lo), b = log_of(view.hi);
    const double shift = dt * (b - a);
    const auto [na, nb] = keep_inside(a + shift, b + shift, kLogLow, kLogLow + kLogSpan);
    return normalize_view(from_logs(na, nb));
}

SliderView fit_view(Hz lo, Hz hi) {
    const double a = log_of(lo), b = log_of(hi);
    const double room = std::max(b - a, 0.0) * 0.15 + 1e-9;
    return normalize_view(from_logs(a - room, b + room));
}

SliderView center_view(SliderView view, Hz hz) {
    const double half = (log_of(view.hi) - log_of(view.lo)) / 2.0;
    const double c = log_of(hz);
    const auto [a, b] = keep_inside(c - half, c + half, kLogLow, kLogLow + kLogSpan);
    return normalize_view(from_logs(a, b));
}

std::vector<Hz> view_ticks(SliderView view, int max_ticks) {
    const int most = std::max(max_ticks, 2);
    const auto decade_ticks = [&](std::initializer_list<Hz> muls) {
        std::vector<Hz> out;
        for (Hz decade = 100'000; decade <= kSliderHighHz; decade *= 10) {
            for (const Hz mul : muls) {
                const Hz t = decade * mul;
                if (t >= view.lo && t <= view.hi) out.push_back(t);
            }
        }
        return out;
    };
    for (const auto& muls : {std::initializer_list<Hz>{1, 3}, std::initializer_list<Hz>{1, 2, 5}}) {
        auto ticks = decade_ticks(muls);
        if (std::ssize(ticks) > most) ticks = decade_ticks({1});
        if (std::ssize(ticks) >= 3 && std::ssize(ticks) <= most) return ticks;
    }
    // Zoomed in close: evenly spaced round numbers (1, 2 or 5 times a power of ten).
    const double raw = static_cast<double>(view.hi - view.lo) / static_cast<double>(most);
    const double p10 = std::pow(10.0, std::floor(std::log10(std::max(raw, 1.0))));
    Hz step = static_cast<Hz>(p10);
    for (const double m : {1.0, 2.0, 5.0, 10.0}) {
        step = static_cast<Hz>(std::llround(p10 * m));
        if (static_cast<double>(step) >= raw) break;
    }
    std::vector<Hz> out;
    for (Hz t = (view.lo + step - 1) / step * step; t <= view.hi; t += step) out.push_back(t);
    return out;
}

Hz snap_on_grid(Hz hz, Hz step, Hz anchor) {
    return anchor + snap_to_step(hz - anchor, step);
}

std::vector<Hz> slider_ticks() {
    std::vector<Hz> out;
    for (Hz decade = 1'000'000; decade <= kSliderHighHz; decade *= 10) {
        for (const Hz mul : {1, 3}) {
            const Hz t = decade * mul;
            if (t >= kSliderLowHz && t <= kSliderHighHz) out.push_back(t);
        }
    }
    return out;
}

Settings tune_anywhere(Settings settings, Hz hz, bool snap) {
    const std::optional<Band> band = band_at(hz);
    const Hz anchor = band ? band->default_hz : 0;
    const Hz placed = snap ? snap_on_grid(hz, settings.step_hz, anchor) : hz;
    const Hz f = std::clamp(placed, kSliderLowHz, kSliderHighHz);
    if (f < kTunerMinHz && settings.direct_sampling == DirectSampling::Off) {
        settings = with_direct_sampling(std::move(settings), DirectSampling::Q);
    } else if (f > kDirectMaxHz && settings.direct_sampling != DirectSampling::Off) {
        settings = with_direct_sampling(std::move(settings), DirectSampling::Off);
    }
    const Hz target = clamp_to_range(f, settings.direct_sampling);
    return tune(std::move(settings), target);
}

Settings with_band(Settings settings, const Band& band) {
    if (band.needs_direct_sampling && settings.direct_sampling == DirectSampling::Off) {
        settings = with_direct_sampling(std::move(settings), DirectSampling::Q);
    }
    if (!band.needs_direct_sampling && settings.direct_sampling != DirectSampling::Off) {
        settings = with_direct_sampling(std::move(settings), DirectSampling::Off);
    }
    settings = with_mode(std::move(settings), band.mode);
    settings.bandwidth_hz = clamp_bandwidth(band.mode, band.bandwidth);
    settings.step_hz = band.step;
    return tune(std::move(settings), band.default_hz);
}

}  // namespace aerial
