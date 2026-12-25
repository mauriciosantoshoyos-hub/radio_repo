#include "demod.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>

namespace aerial {

std::pair<FmDemod, std::vector<float>> fm_demodulate(FmDemod state, std::span<const Cf> input, double sample_rate,
                                                     double full_deviation_hz) {
    std::vector<float> out(input.size());
    const auto scale = static_cast<float>(sample_rate / (2.0 * std::numbers::pi * full_deviation_hz));
    Cf prev = state.prev;
    for (std::size_t i = 0; i < input.size(); ++i) {
        const Cf x = input[i];
        const Cf d{x.real() * prev.real() + x.imag() * prev.imag(), x.imag() * prev.real() - x.real() * prev.imag()};
        out[i] = std::atan2(d.imag(), d.real()) * scale;
        prev = x;
    }
    return {FmDemod{input.empty() ? state.prev : input.back()}, std::move(out)};
}

std::vector<float> am_envelope(std::span<const Cf> input) {
    std::vector<float> out(input.size());
    for (std::size_t i = 0; i < input.size(); ++i) out[i] = std::abs(input[i]);
    return out;
}

bool pilot_locked(const PilotPll& pll) {
    // A stereo Pilot is about 9% of full deviation, so the lowpassed in-phase product sits near 0.045.
    return pll.in_phase > 0.012f && std::fabs(pll.quad) < 0.5f * pll.in_phase;
}

std::pair<PilotPll, PilotRefs> track_pilot(PilotPll state, std::span<const float> mpx, double sample_rate) {
    const double nominal = 2.0 * std::numbers::pi * 19000.0 / sample_rate;
    // Loop about 20 Hz wide, damping 0.707, detector gain assumed 0.045 (a typical Pilot).
    const double wn = 2.0 * std::numbers::pi * 20.0 / sample_rate;
    const double kgain = 0.045;
    const double kp = 2.0 * 0.707 * wn / kgain;
    const double ki = wn * wn / kgain;
    const double max_freq = 2.0 * std::numbers::pi * 30.0 / sample_rate;  // pull-in limit, +-30 Hz
    const auto lock_alpha = static_cast<float>(1.0 - std::exp(-1.0 / (0.05 * sample_rate)));
    PilotPll s = state;
    PilotRefs refs;
    refs.sin2.resize(mpx.size());
    refs.rds.resize(mpx.size());
    for (std::size_t i = 0; i < mpx.size(); ++i) {
        const double sn = std::sin(s.phase);
        const double cs = std::cos(s.phase);
        // Pilot is A sin(theta); A sin(theta) cos(phase) lowpasses to (A/2) sin(theta - phase).
        const double err = mpx[i] * cs;
        s.freq = std::clamp(s.freq + ki * err, -max_freq, max_freq);
        s.in_phase += lock_alpha * (static_cast<float>(mpx[i] * sn) - s.in_phase);
        s.quad += lock_alpha * (static_cast<float>(err) - s.quad);
        const double sin2 = 2.0 * sn * cs;
        const double cos2 = cs * cs - sn * sn;
        const double sin3 = sin2 * cs + cos2 * sn;
        const double cos3 = cos2 * cs - sin2 * sn;
        refs.sin2[i] = static_cast<float>(sin2);
        refs.rds[i] = Cf{static_cast<float>(cos3), static_cast<float>(-sin3)};
        s.phase += nominal + s.freq + kp * err;
        if (s.phase > 2.0 * std::numbers::pi) s.phase -= 2.0 * std::numbers::pi;
    }
    return {s, std::move(refs)};
}

std::vector<float> multiply(std::span<const float> a, std::span<const float> b, float scale) {
    const std::size_t n = std::min(a.size(), b.size());
    std::vector<float> out(n);
    for (std::size_t i = 0; i < n; ++i) out[i] = a[i] * b[i] * scale;
    return out;
}

std::vector<Cf> multiply_complex(std::span<const float> a, std::span<const Cf> ref) {
    const std::size_t n = std::min(a.size(), ref.size());
    std::vector<Cf> out(n);
    for (std::size_t i = 0; i < n; ++i) out[i] = ref[i] * a[i];
    return out;
}

std::vector<float> interleave(std::span<const float> left, std::span<const float> right) {
    const std::size_t n = std::min(left.size(), right.size());
    std::vector<float> out(2 * n);
    for (std::size_t i = 0; i < n; ++i) {
        out[2 * i] = left[i];
        out[2 * i + 1] = right[i];
    }
    return out;
}

}  // namespace aerial
