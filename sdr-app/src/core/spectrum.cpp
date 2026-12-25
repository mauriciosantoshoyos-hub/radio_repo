#include "spectrum.hpp"

#include <algorithm>
#include <cmath>
#include <numeric>

namespace aerial {

namespace {

float to_db(double power) {
    if (power <= 1e-16) return kFloorDb;
    return std::max(kFloorDb, static_cast<float>(10.0 * std::log10(power)));
}

}  // namespace

std::vector<float> power_spectrum_db(const FftPlan& plan, std::span<const float> window, std::span<const Cf> samples) {
    const std::size_t n = plan.size;
    std::vector<Cf> windowed(n);
    double wsum = 0.0;
    for (std::size_t i = 0; i < n; ++i) {
        const float w = i < window.size() ? window[i] : 1.0f;
        wsum += w;
        windowed[i] = i < samples.size() ? samples[i] * w : Cf{};
    }
    const std::vector<Cf> spec = fft(plan, windowed);
    const double norm = 1.0 / (wsum * wsum);
    std::vector<float> out(n);
    // fftshift: bin n/2 (most negative frequency) goes first.
    for (std::size_t i = 0; i < n; ++i) {
        const Cf v = spec[(i + n / 2) % n];
        out[i] = to_db((static_cast<double>(v.real()) * v.real() + static_cast<double>(v.imag()) * v.imag()) * norm);
    }
    return out;
}

std::vector<float> average_frames(std::span<const float> previous, std::span<const float> frame, float alpha) {
    if (previous.size() != frame.size()) return {frame.begin(), frame.end()};
    const float a = std::clamp(alpha, 0.0f, 0.95f);
    std::vector<float> out(frame.size());
    for (std::size_t i = 0; i < frame.size(); ++i) out[i] = a * previous[i] + (1.0f - a) * frame[i];
    return out;
}

std::vector<float> peak_hold(std::span<const float> previous, std::span<const float> frame) {
    if (previous.size() != frame.size()) return {frame.begin(), frame.end()};
    std::vector<float> out(frame.size());
    for (std::size_t i = 0; i < frame.size(); ++i) out[i] = std::max(previous[i], frame[i]);
    return out;
}

float noise_floor_db(std::span<const float> frame, float percentile) {
    if (frame.empty()) return kFloorDb;
    std::vector<float> copy(frame.begin(), frame.end());
    const auto k = static_cast<std::size_t>(std::clamp(percentile, 0.0f, 1.0f) * static_cast<float>(copy.size() - 1));
    std::nth_element(copy.begin(), copy.begin() + static_cast<std::ptrdiff_t>(k), copy.end());
    return copy[k];
}

Meter measure_passband(std::span<const float> frame, double sample_rate, double lo_offset, double hi_offset, double enbw_bins) {
    if (frame.empty() || sample_rate <= 0.0) return Meter{};
    const auto n = static_cast<double>(frame.size());
    const double hz_per_bin = sample_rate / n;
    // Bin i covers offset (i - n/2) * hz_per_bin.
    const auto to_bin = [&](double off) { return off / hz_per_bin + n / 2.0; };
    const auto first = static_cast<long>(std::floor(std::clamp(to_bin(lo_offset), 0.0, n - 1)));
    const auto last = static_cast<long>(std::ceil(std::clamp(to_bin(hi_offset), 0.0, n - 1)));
    double sum = 0.0;
    for (long i = first; i <= last; ++i) sum += std::pow(10.0, frame[static_cast<std::size_t>(i)] / 10.0);
    const auto bins = static_cast<double>(last - first + 1);
    const float floor = noise_floor_db(frame, 0.2f);
    Meter m;
    // Each bin's window overlaps its neighbours by the ENBW, so summing bins counts power that many times over.
    const double enbw = std::max(1.0, enbw_bins);
    m.signal_dbfs = to_db(sum / enbw);
    m.floor_db = floor;
    m.noise_dbfs = static_cast<float>(floor + 10.0 * std::log10(std::max(1.0, bins / enbw)));
    m.snr_db = std::max(0.0f, m.signal_dbfs - m.noise_dbfs);
    return m;
}

Meter smooth_meter(const Meter& previous, const Meter& next, float alpha) {
    const float a = std::clamp(alpha, 0.0f, 1.0f);
    const auto mix = [a](float p, float n) { return p <= kFloorDb ? n : a * p + (1.0f - a) * n; };
    Meter m;
    m.signal_dbfs = mix(previous.signal_dbfs, next.signal_dbfs);
    m.noise_dbfs = mix(previous.noise_dbfs, next.noise_dbfs);
    m.floor_db = mix(previous.floor_db, next.floor_db);
    m.snr_db = std::max(0.0f, m.signal_dbfs - m.noise_dbfs);
    return m;
}

std::vector<float> reduce_to_columns(std::span<const float> frame, double first_bin, double last_bin, int columns) {
    if (columns <= 0 || frame.empty()) return {};
    std::vector<float> out(static_cast<std::size_t>(columns), kFloorDb);
    const double per_col = (last_bin - first_bin) / columns;
    const auto n = static_cast<long>(frame.size());
    for (int c = 0; c < columns; ++c) {
        const double a = first_bin + per_col * c;
        const double b = a + per_col;
        auto i0 = static_cast<long>(std::floor(a));
        auto i1 = static_cast<long>(std::ceil(b)) - 1;
        if (i1 < i0) i1 = i0;
        i0 = std::clamp(i0, 0L, n - 1);
        i1 = std::clamp(i1, 0L, n - 1);
        float best = kFloorDb;
        for (long i = i0; i <= i1; ++i) best = std::max(best, frame[static_cast<std::size_t>(i)]);
        out[static_cast<std::size_t>(c)] = best;
    }
    return out;
}

std::vector<Cf> keep_newest(std::span<const Cf> tail, std::span<const Cf> block, std::size_t n) {
    std::vector<Cf> out;
    out.reserve(n);
    const std::size_t total = tail.size() + block.size();
    const std::size_t skip = total > n ? total - n : 0;
    for (std::size_t i = skip; i < total; ++i) out.push_back(i < tail.size() ? tail[i] : block[i - tail.size()]);
    return out;
}

}  // namespace aerial
