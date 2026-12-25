#include "fft.hpp"

#include <cmath>
#include <numbers>

namespace aerial {

bool is_power_of_two(std::size_t n) { return n >= 2 && (n & (n - 1)) == 0; }

Result<std::shared_ptr<const FftPlan>> make_fft_plan(std::size_t size) {
    if (!is_power_of_two(size)) return fail("bad_fft_size", "FFT Size must be a power of two");
    FftPlan plan{size, {}, {}};
    plan.twiddles.reserve(size / 2);
    for (std::size_t k = 0; k < size / 2; ++k) {
        const double a = -2.0 * std::numbers::pi * static_cast<double>(k) / static_cast<double>(size);
        plan.twiddles.emplace_back(static_cast<float>(std::cos(a)), static_cast<float>(std::sin(a)));
    }
    int bits = 0;
    while ((std::size_t{1} << bits) < size) ++bits;
    plan.bitrev.resize(size);
    for (std::size_t i = 0; i < size; ++i) {
        std::uint32_t r = 0;
        for (int b = 0; b < bits; ++b) {
            if (i & (std::size_t{1} << b)) r |= 1u << (bits - 1 - b);
        }
        plan.bitrev[i] = r;
    }
    return std::make_shared<const FftPlan>(std::move(plan));
}

std::vector<Cf> fft(const FftPlan& plan, std::span<const Cf> input) {
    const std::size_t n = plan.size;
    std::vector<Cf> a(n);
    for (std::size_t i = 0; i < n && i < input.size(); ++i) a[plan.bitrev[i]] = input[i];
    // Performance exception: in-place butterflies on the local copy; nothing outside sees it.
    for (std::size_t len = 2; len <= n; len <<= 1) {
        const std::size_t half = len / 2;
        const std::size_t stride = n / len;
        for (std::size_t start = 0; start < n; start += len) {
            for (std::size_t k = 0; k < half; ++k) {
                const Cf w = plan.twiddles[k * stride];
                const Cf u = a[start + k];
                const Cf x = a[start + k + half];
                const Cf t{w.real() * x.real() - w.imag() * x.imag(), w.real() * x.imag() + w.imag() * x.real()};
                a[start + k] = u + t;
                a[start + k + half] = u - t;
            }
        }
    }
    return a;
}

std::vector<float> blackman_harris(std::size_t n) {
    std::vector<float> w(n);
    if (n == 1) return {1.0f};
    const double a0 = 0.35875, a1 = 0.48829, a2 = 0.14128, a3 = 0.01168;
    for (std::size_t i = 0; i < n; ++i) {
        const double x = 2.0 * std::numbers::pi * static_cast<double>(i) / static_cast<double>(n - 1);
        w[i] = static_cast<float>(a0 - a1 * std::cos(x) + a2 * std::cos(2 * x) - a3 * std::cos(3 * x));
    }
    return w;
}

}  // namespace aerial
