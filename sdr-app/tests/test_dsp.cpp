#include <cmath>
#include <numbers>
#include <numeric>

#include "../src/core/dsp.hpp"
#include "../src/core/fft.hpp"
#include "../src/core/spectrum.hpp"
#include "check.hpp"

namespace aerial::test {

namespace {

std::vector<Cf> tone(std::size_t n, double freq_norm, float amp) {
    std::vector<Cf> x(n);
    for (std::size_t i = 0; i < n; ++i) {
        const double a = 2.0 * std::numbers::pi * freq_norm * static_cast<double>(i);
        x[i] = amp * Cf{static_cast<float>(std::cos(a)), static_cast<float>(std::sin(a))};
    }
    return x;
}

double rms(const std::vector<Cf>& x, std::size_t skip) {
    double e = 0;
    for (std::size_t i = skip; i < x.size(); ++i) e += std::norm(x[i]);
    return std::sqrt(e / static_cast<double>(x.size() - skip));
}

}  // namespace

void add_dsp_tests(Suite& s) {
    s.push_back({"fft: size check, impulse, tone bin, Parseval", [](Ctx& c) {
        CHECK(c, !make_fft_plan(1000).has_value());
        CHECK(c, make_fft_plan(1000).error().kind == "bad_fft_size");
        CHECK(c, is_power_of_two(1024) && !is_power_of_two(0) && !is_power_of_two(1));
        const auto plan = *make_fft_plan(64);
        std::vector<Cf> imp(64);
        imp[0] = 1.0f;
        for (const Cf v : fft(*plan, imp)) CHECK_NEAR(c, std::abs(v), 1.0, 1e-5);
        const auto x = tone(64, 5.0 / 64.0, 1.0f);
        const auto X = fft(*plan, x);
        CHECK_NEAR(c, std::abs(X[5]), 64.0, 1e-3);
        CHECK_NEAR(c, std::abs(X[6]), 0.0, 1e-3);
        double et = 0, ef = 0;
        for (const Cf v : x) et += std::norm(v);
        for (const Cf v : X) ef += std::norm(v);
        CHECK_NEAR(c, et, ef / 64.0, 1e-3);
    }});
    s.push_back({"spectrum: full-scale tone reads about 0 dBFS at the right bin", [](Ctx& c) {
        const auto plan = *make_fft_plan(1024);
        const auto w = blackman_harris(1024);
        const auto frame = power_spectrum_db(*plan, w, tone(1024, 100.0 / 1024.0, 1.0f));
        const auto peak = std::distance(frame.begin(), std::max_element(frame.begin(), frame.end()));
        CHECK(c, peak == 512 + 100);  // DC in the middle
        CHECK_NEAR(c, frame[static_cast<std::size_t>(peak)], 0.0, 0.1);
        const auto half = power_spectrum_db(*plan, w, tone(1024, 100.0 / 1024.0, 0.5f));
        // A full-scale tone summed over its bins, corrected by the ENBW, is about 0 dBFS of power.
        double sum = 0;
        for (const float v : frame) sum += std::pow(10.0, v / 10.0);
        CHECK_NEAR(c, 10.0 * std::log10(sum / kBlackmanHarrisEnbw), 0.0, 0.05);
        CHECK_NEAR(c, *std::max_element(half.begin(), half.end()), -6.02, 0.1);
    }});
    s.push_back({"spectrum: averaging, peak hold, noise floor", [](Ctx& c) {
        const std::vector<float> a{0, 0, 0}, b{10, 10, 10};
        CHECK(c, average_frames({}, b, 0.5f) == b);
        CHECK_NEAR(c, average_frames(a, b, 0.5f)[0], 5.0, 1e-6);
        CHECK_NEAR(c, average_frames(a, b, 0.0f)[0], 10.0, 1e-6);
        CHECK_NEAR(c, average_frames(a, b, 2.0f)[0], 0.5, 1e-6);  // clamped to 0.95
        const auto p = peak_hold(std::vector<float>{5, -1, 3}, std::vector<float>{2, 4, 3});
        CHECK(c, p == (std::vector<float>{5, 4, 3}));
        CHECK(c, peak_hold(std::vector<float>{}, b) == b);  // reset starts over
        std::vector<float> f(100);
        std::iota(f.begin(), f.end(), -100.0f);
        CHECK_NEAR(c, noise_floor_db(f, 0.2f), -81.0, 1.0);
        CHECK(c, noise_floor_db({}, 0.2f) == kFloorDb);
    }});
    s.push_back({"spectrum: Signal Level and SNR from the Passband", [](Ctx& c) {
        std::vector<float> f(1000, -100.0f);
        for (int i = 495; i <= 505; ++i) f[static_cast<std::size_t>(i)] = -40.0f;
        // 1000 bins over 1 MHz: 1 kHz per bin; Passband of 10 kHz around the middle.
        const Meter m = measure_passband(f, 1e6, -5'000.0, 5'000.0, 1.0);
        CHECK_NEAR(c, m.signal_dbfs, -40.0 + 10.0 * std::log10(11.0), 0.2);
        const Meter w = measure_passband(f, 1e6, -5'000.0, 5'000.0, 2.0);
        CHECK_NEAR(c, w.signal_dbfs, m.signal_dbfs - 3.01, 0.05);
        CHECK_NEAR(c, m.floor_db, -100.0, 0.01);
        CHECK(c, m.snr_db > 55.0f);
        const Meter quiet = measure_passband(f, 1e6, 100'000.0, 110'000.0, 1.0);
        CHECK(c, quiet.snr_db < 1.0f);
    }});
    s.push_back({"spectrum: columns keep narrow peaks", [](Ctx& c) {
        std::vector<float> f(1000, -100.0f);
        f[333] = -10.0f;
        const auto cols = reduce_to_columns(f, 0.0, 1000.0, 10);
        CHECK(c, cols.size() == 10);
        CHECK(c, cols[3] == -10.0f);
        CHECK(c, cols[4] == -100.0f);
        CHECK(c, reduce_to_columns(f, 0, 1000, 0).empty());
        const auto zoomed = reduce_to_columns(f, 330.0, 340.0, 50);  // more columns than bins
        CHECK(c, *std::max_element(zoomed.begin(), zoomed.end()) == -10.0f);
        const std::vector<Cf> tail{1, 2, 3}, block{4, 5};
        CHECK(c, keep_newest(tail, block, 4) == (std::vector<Cf>{2, 3, 4, 5}));
        CHECK(c, keep_newest(tail, block, 10).size() == 5);
    }});
    s.push_back({"filters: lowpass passes low and stops high", [](Ctx& c) {
        const Taps h = design_lowpass(taps_for_transition(0.05, 1023), 0.1);
        CHECK(c, h->size() % 2 == 1);
        CHECK_NEAR(c, std::accumulate(h->begin(), h->end(), 0.0), 1.0, 1e-4);
        auto pass = decimate<Cf>(make_decimator<Cf>(h, 1), tone(4000, 0.05, 1.0f)).second;
        auto stop = decimate<Cf>(make_decimator<Cf>(h, 1), tone(4000, 0.2, 1.0f)).second;
        CHECK_NEAR(c, rms(pass, 500), 1.0, 0.01);
        CHECK(c, rms(stop, 500) < 1e-3);
    }});
    s.push_back({"filters: decimator rate and state carries across blocks", [](Ctx& c) {
        const Taps h = design_lowpass(31, 0.1);
        const auto x = tone(1001, 0.01, 1.0f);
        const auto whole = decimate<Cf>(make_decimator<Cf>(h, 4), x).second;
        CHECK(c, whole.size() == 1001 / 4 + 1 || whole.size() == 1001 / 4);
        auto [st, first] = decimate<Cf>(make_decimator<Cf>(h, 4), std::span(x).subspan(0, 333));
        auto second = decimate<Cf>(std::move(st), std::span(x).subspan(333)).second;
        first.insert(first.end(), second.begin(), second.end());
        CHECK(c, first.size() == whole.size());
        double err = 0;
        for (std::size_t i = 0; i < whole.size() && i < first.size(); ++i) err += std::abs(whole[i] - first[i]);
        CHECK(c, err < 1e-4);
    }});
    s.push_back({"filters: DC blocker removes DC, NCO shifts", [](Ctx& c) {
        std::vector<Cf> dc(200000, Cf{0.5f, -0.3f});
        const auto out = block_dc(DcBlocker{}, dc, 0.9999f).second;
        CHECK(c, std::abs(out.back()) < 1e-3);
        const auto shifted = mix(Nco{}, tone(1024, 0.0, 1.0f), 10.0 / 1024.0).second;
        const auto X = fft(**make_fft_plan(1024), shifted);
        CHECK_NEAR(c, std::abs(X[10]), 1024.0, 0.5);
        auto [n1, a] = mix(Nco{}, tone(100, 0.0, 1.0f), 0.01);
        auto b = mix(n1, tone(100, 0.0, 1.0f), 0.01).second;
        const auto ab = mix(Nco{}, tone(200, 0.0, 1.0f), 0.01).second;
        CHECK(c, std::abs(b[0] - ab[100]) < 1e-4);  // phase continues across blocks
    }});
    s.push_back({"filters: De-emphasis cuts treble, resampler keeps a tone", [](Ctx& c) {
        const float alpha = deemphasis_alpha(48000.0, 75.0);
        const auto gain_at = [alpha](double hz) {
            std::vector<float> x(48000);
            for (std::size_t i = 0; i < x.size(); ++i) x[i] = static_cast<float>(std::sin(2 * std::numbers::pi * hz * static_cast<double>(i) / 48000.0));
            const auto y = deemphasize(Deemphasis{}, x, alpha).second;
            double e = 0;
            for (std::size_t i = 24000; i < y.size(); ++i) e += y[i] * y[i];
            return std::sqrt(e / 24000.0) / std::sqrt(0.5);
        };
        CHECK_NEAR(c, gain_at(100.0), 1.0, 0.02);
        const double g = gain_at(2122.0);  // the 75 us corner: -3 dB
        CHECK_NEAR(c, 20.0 * std::log10(g), -3.0, 0.5);
        std::vector<float> x(50000);
        for (std::size_t i = 0; i < x.size(); ++i) x[i] = static_cast<float>(std::sin(2 * std::numbers::pi * 1000.0 * static_cast<double>(i) / 50000.0));
        auto [rs, y1] = resample(make_resampler(50000.0, 48000.0), std::span(x).subspan(0, 20000));
        auto y2 = resample(std::move(rs), std::span(x).subspan(20000)).second;
        CHECK_NEAR(c, static_cast<double>(y1.size() + y2.size()), 48000.0, 3.0);
        y1.insert(y1.end(), y2.begin(), y2.end());
        double maxerr = 0;
        for (std::size_t i = 100; i + 100 < y1.size(); ++i) {
            // Output i sits at input index i * ratio - 2 (the resampler starts inside its three-sample tail).
            const double t_in = static_cast<double>(i) * (50000.0 / 48000.0) - 2.0;
            const double want = std::sin(2 * std::numbers::pi * 1000.0 * t_in / 50000.0);
            maxerr = std::max(maxerr, std::fabs(y1[i] - want));
        }
        CHECK(c, maxerr < 0.01);
    }});
}

}  // namespace aerial::test
