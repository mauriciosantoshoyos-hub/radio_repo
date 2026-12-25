#include "freqslider.hpp"

#include <algorithm>
#include <cmath>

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
