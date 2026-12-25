#include <cmath>
#include <numbers>

#include "../src/core/demod.hpp"
#include "check.hpp"

namespace aerial::test {

void add_demod_tests(Suite& s) {
    s.push_back({"demod: FM discriminator recovers deviation", [](Ctx& c) {
        // A carrier 3 kHz above zero at 48 kHz reads as +0.6 with 5 kHz full deviation.
        std::vector<Cf> x(480);
        for (std::size_t i = 0; i < x.size(); ++i) {
            const double a = 2 * std::numbers::pi * 3000.0 * static_cast<double>(i) / 48000.0;
            x[i] = Cf{static_cast<float>(std::cos(a)), static_cast<float>(std::sin(a))};
        }
        const auto y = fm_demodulate(FmDemod{}, x, 48000.0, 5000.0).second;
        CHECK_NEAR(c, y[100], 0.6, 1e-3);
        CHECK_NEAR(c, y[400], 0.6, 1e-3);
    }});
    s.push_back({"demod: AM envelope", [](Ctx& c) {
        const std::vector<Cf> x{Cf{3, 4}, Cf{0, -2}};
        const auto y = am_envelope(x);
        CHECK_NEAR(c, y[0], 5.0, 1e-6);
        CHECK_NEAR(c, y[1], 2.0, 1e-6);
    }});
    s.push_back({"demod: Pilot PLL locks on 19 kHz and not on silence", [](Ctx& c) {
        const double rate = 240000.0;
        std::vector<float> mpx(static_cast<std::size_t>(rate));
        for (std::size_t i = 0; i < mpx.size(); ++i) {
            const double t = static_cast<double>(i) / rate;
            mpx[i] = static_cast<float>(0.09 * std::sin(2 * std::numbers::pi * 19000.0 * t + 1.0) +
                                        0.4 * std::sin(2 * std::numbers::pi * 440.0 * t));
        }
        const auto locked = track_pilot(PilotPll{}, mpx, rate).first;
        CHECK(c, pilot_locked(locked));
        const std::vector<float> quiet(static_cast<std::size_t>(rate), 0.0f);
        CHECK(c, !pilot_locked(track_pilot(PilotPll{}, quiet, rate).first));
        std::vector<float> mono(mpx.size());
        for (std::size_t i = 0; i < mono.size(); ++i) mono[i] = static_cast<float>(0.4 * std::sin(2 * std::numbers::pi * 440.0 * static_cast<double>(i) / rate));
        CHECK(c, !pilot_locked(track_pilot(PilotPll{}, mono, rate).first));
    }});
    s.push_back({"demod: interleave and multiply", [](Ctx& c) {
        const std::vector<float> l{1, 2}, r{3, 4, 5};
        CHECK(c, interleave(l, r) == (std::vector<float>{1, 3, 2, 4}));
        CHECK(c, multiply(l, r, 2.0f) == (std::vector<float>{6, 16}));
    }});
}

}  // namespace aerial::test
