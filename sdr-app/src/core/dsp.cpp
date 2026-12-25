#include "dsp.hpp"

#include <algorithm>
#include <cmath>
#include <complex>
#include <numbers>

namespace aerial {

int taps_for_transition(double transition_norm, int max_taps) {
    const double t = std::max(transition_norm, 1e-6);
    // Blackman needs about 5.5 / transition taps for roughly 74 dB of stopband.
    int n = static_cast<int>(std::ceil(5.5 / t));
    n = std::clamp(n, 3, std::max(3, max_taps));
    return (n % 2 == 0) ? n + 1 : n;
}

Taps design_lowpass(int taps, double cutoff_norm) {
    const int n = std::max(1, taps);
    std::vector<float> h(static_cast<std::size_t>(n));
    const double fc = std::clamp(cutoff_norm, 1e-6, 0.5);
    const double mid = (n - 1) / 2.0;
    double sum = 0.0;
    for (int i = 0; i < n; ++i) {
        const double x = i - mid;
        const double sinc = (x == 0.0) ? 2.0 * fc : std::sin(2.0 * std::numbers::pi * fc * x) / (std::numbers::pi * x);
        const double w = n == 1 ? 1.0
                                : 0.42 - 0.5 * std::cos(2.0 * std::numbers::pi * i / (n - 1)) +
                                      0.08 * std::cos(4.0 * std::numbers::pi * i / (n - 1));
        h[static_cast<std::size_t>(i)] = static_cast<float>(sinc * w);
        sum += sinc * w;
    }
    for (float& v : h) v = static_cast<float>(v / sum);
    return std::make_shared<const std::vector<float>>(std::move(h));
}

template <class T>
FirDecimator<T> make_decimator(Taps taps, int decimation) {
    const std::size_t len = taps->size();
    return FirDecimator<T>{std::move(taps), std::max(1, decimation), std::vector<T>(len - 1, T{}), 0};
}

namespace {

/// Dot product of real taps with complex samples, four partial sums so the compiler can vectorize it.
/// Performance exception: this is the hot loop of the whole receiver. Taps are symmetric (windowed sinc),
/// so h[k] equals h[len-1-k] and no reversal is needed.
Cf dot(const Cf* x, const float* h, std::size_t len) {
    const auto* xf = reinterpret_cast<const float*>(x);  // std::complex<float> is two floats by the standard
    float r0 = 0, r1 = 0, i0 = 0, i1 = 0;
    std::size_t k = 0;
    for (; k + 1 < len; k += 2) {
        r0 += xf[2 * k] * h[k];
        i0 += xf[2 * k + 1] * h[k];
        r1 += xf[2 * k + 2] * h[k + 1];
        i1 += xf[2 * k + 3] * h[k + 1];
    }
    for (; k < len; ++k) {
        r0 += xf[2 * k] * h[k];
        i0 += xf[2 * k + 1] * h[k];
    }
    return Cf{r0 + r1, i0 + i1};
}

float dot(const float* x, const float* h, std::size_t len) {
    float a0 = 0, a1 = 0, a2 = 0, a3 = 0;
    std::size_t k = 0;
    for (; k + 3 < len; k += 4) {
        a0 += x[k] * h[k];
        a1 += x[k + 1] * h[k + 1];
        a2 += x[k + 2] * h[k + 2];
        a3 += x[k + 3] * h[k + 3];
    }
    for (; k < len; ++k) a0 += x[k] * h[k];
    return (a0 + a1) + (a2 + a3);
}

}  // namespace

template <class T>
std::pair<FirDecimator<T>, std::vector<T>> decimate(FirDecimator<T> state, std::span<const T> input) {
    const std::vector<float>& h = *state.taps;
    const std::size_t len = h.size();
    std::vector<T> buf;
    buf.reserve(state.history.size() + input.size());
    buf.insert(buf.end(), state.history.begin(), state.history.end());
    buf.insert(buf.end(), input.begin(), input.end());
    std::vector<T> out;
    out.reserve(input.size() / static_cast<std::size_t>(state.decimation) + 1);
    std::size_t i = state.next;
    for (; i + len <= buf.size(); i += static_cast<std::size_t>(state.decimation)) out.push_back(dot(buf.data() + i, h.data(), len));
    const std::size_t keep = len - 1;
    const std::size_t shift = buf.size() - keep;
    FirDecimator<T> next{state.taps, state.decimation, std::vector<T>(buf.end() - static_cast<std::ptrdiff_t>(keep), buf.end()),
                         i - shift};
    return {std::move(next), std::move(out)};
}

template FirDecimator<Cf> make_decimator<Cf>(Taps, int);
template FirDecimator<float> make_decimator<float>(Taps, int);
template std::pair<FirDecimator<Cf>, std::vector<Cf>> decimate<Cf>(FirDecimator<Cf>, std::span<const Cf>);
template std::pair<FirDecimator<float>, std::vector<float>> decimate<float>(FirDecimator<float>, std::span<const float>);

namespace {

double wrap_phase(double p) {
    const double two_pi = 2.0 * std::numbers::pi;
    p = std::fmod(p, two_pi);
    return p < 0 ? p + two_pi : p;
}

}  // namespace

std::pair<Nco, std::vector<Cf>> mix(Nco state, std::span<const Cf> input, double freq_norm) {
    std::vector<Cf> out(input.size());
    const double step = 2.0 * std::numbers::pi * freq_norm;
    std::complex<double> z = std::polar(1.0, state.phase);
    const std::complex<double> w = std::polar(1.0, step);
    for (std::size_t i = 0; i < input.size(); ++i) {
        out[i] = input[i] * Cf{static_cast<float>(z.real()), static_cast<float>(z.imag())};
        z *= w;
    }
    return {Nco{wrap_phase(state.phase + step * static_cast<double>(input.size()))}, std::move(out)};
}

std::pair<Nco, std::vector<float>> mix_to_real(Nco state, std::span<const Cf> input, double freq_norm) {
    auto [nco, shifted] = mix(state, input, freq_norm);
    std::vector<float> out(shifted.size());
    for (std::size_t i = 0; i < shifted.size(); ++i) out[i] = shifted[i].real();
    return {nco, std::move(out)};
}

std::pair<DcBlocker, std::vector<Cf>> block_dc(DcBlocker state, std::span<const Cf> input, float pole) {
    std::vector<Cf> out(input.size());
    Cf x1 = state.x1;
    Cf y1 = state.y1;
    for (std::size_t i = 0; i < input.size(); ++i) {
        const Cf y = input[i] - x1 + pole * y1;
        x1 = input[i];
        y1 = y;
        out[i] = y;
    }
    return {DcBlocker{x1, y1}, std::move(out)};
}

std::pair<DcBlockerReal, std::vector<float>> block_dc_real(DcBlockerReal state, std::span<const float> input, float pole) {
    std::vector<float> out(input.size());
    float x1 = state.x1;
    float y1 = state.y1;
    for (std::size_t i = 0; i < input.size(); ++i) {
        const float y = input[i] - x1 + pole * y1;
        x1 = input[i];
        y1 = y;
        out[i] = y;
    }
    return {DcBlockerReal{x1, y1}, std::move(out)};
}

float deemphasis_alpha(double sample_rate, double tau_us) {
    return static_cast<float>(1.0 - std::exp(-1.0 / (sample_rate * tau_us * 1e-6)));
}

std::pair<Deemphasis, std::vector<float>> deemphasize(Deemphasis state, std::span<const float> input, float alpha) {
    std::vector<float> out(input.size());
    float y = state.y;
    for (std::size_t i = 0; i < input.size(); ++i) {
        y += alpha * (input[i] - y);
        out[i] = y;
    }
    return {Deemphasis{y}, std::move(out)};
}

Resampler make_resampler(double in_rate, double out_rate) { return Resampler{in_rate / out_rate, 1.0, {0, 0, 0}}; }

std::pair<Resampler, std::vector<float>> resample(Resampler state, std::span<const float> input) {
    std::vector<float> buf(state.tail);
    buf.insert(buf.end(), input.begin(), input.end());
    std::vector<float> out;
    out.reserve(static_cast<std::size_t>(static_cast<double>(input.size()) / state.ratio) + 2);
    double pos = state.pos;
    while (true) {
        const auto i = static_cast<std::size_t>(pos);
        if (i < 1 || i + 2 >= buf.size()) break;
        const double t = pos - static_cast<double>(i);
        const double y0 = buf[i - 1], y1 = buf[i], y2 = buf[i + 1], y3 = buf[i + 2];
        // Catmull-Rom (cubic Hermite) interpolation.
        const double c1 = 0.5 * (y2 - y0);
        const double c2 = y0 - 2.5 * y1 + 2.0 * y2 - 0.5 * y3;
        const double c3 = 0.5 * (y3 - y0) + 1.5 * (y1 - y2);
        out.push_back(static_cast<float>(((c3 * t + c2) * t + c1) * t + y1));
        pos += state.ratio;
    }
    const std::size_t shift = buf.size() - 3;
    return {Resampler{state.ratio, pos - static_cast<double>(shift), std::vector<float>(buf.end() - 3, buf.end())},
            std::move(out)};
}

std::pair<Agc, std::vector<float>> agc(Agc state, std::span<const float> input, double sample_rate) {
    std::vector<float> out(input.size());
    const auto attack = static_cast<float>(1.0 - std::exp(-1.0 / (0.005 * sample_rate)));
    const auto release = static_cast<float>(1.0 - std::exp(-1.0 / (0.5 * sample_rate)));
    constexpr float kTarget = 0.3f;
    float env = state.envelope;
    for (std::size_t i = 0; i < input.size(); ++i) {
        const float a = std::fabs(input[i]);
        env += (a > env ? attack : release) * (a - env);
        out[i] = input[i] * (kTarget / std::max(env, 1e-3f));
    }
    return {Agc{env}, std::move(out)};
}

}  // namespace aerial
