#include "../src/core/bands.hpp"
#include "../src/core/freq.hpp"
#include "../src/core/modes.hpp"
#include "check.hpp"

namespace aerial::test {

void add_freq_tests(Suite& s) {
    s.push_back({"freq: parse every Go-to form", [](Ctx& c) {
        CHECK(c, parse_frequency("101.1M").value() == 101'100'000);
        CHECK(c, parse_frequency("101.1 MHz").value() == 101'100'000);
        CHECK(c, parse_frequency("162550k").value() == 162'550'000);
        CHECK(c, parse_frequency("1.09G").value() == 1'090'000'000);
        CHECK(c, parse_frequency("7200000").value() == 7'200'000);
        CHECK(c, parse_frequency(" 146.520 mhz ").value() == 146'520'000);
        CHECK(c, parse_frequency("433_920 kHz").value() == 433'920'000);
        CHECK(c, parse_frequency("100100000 Hz").value() == 100'100'000);
    }});
    s.push_back({"freq: a bare number below 30000 is kHz", [](Ctx& c) {
        CHECK(c, parse_frequency("7200").value() == 7'200'000);
        CHECK(c, parse_frequency("29999").value() == 29'999'000);
        CHECK(c, parse_frequency("30000").value() == 30'000);
    }});
    s.push_back({"freq: bad input gives errors with kinds", [](Ctx& c) {
        CHECK(c, parse_frequency("").error().kind == "empty");
        CHECK(c, parse_frequency("   ").error().kind == "empty");
        CHECK(c, parse_frequency("abc").error().kind == "not_a_number");
        CHECK(c, parse_frequency("100 furlongs").error().kind == "bad_unit");
        CHECK(c, parse_frequency("-5M").error().kind == "negative");
        CHECK(c, parse_frequency("1e20").error().kind == "not_a_number");
    }});
    s.push_back({"freq: range checks, with and without Direct Sampling", [](Ctx& c) {
        CHECK(c, check_range(100'000'000, DirectSampling::Off).has_value());
        CHECK(c, check_range(10'000'000, DirectSampling::Off).error().kind == "out_of_range");
        CHECK(c, check_range(10'000'000, DirectSampling::Q).has_value());
        CHECK(c, !check_range(100'000'000, DirectSampling::I).has_value());
        CHECK(c, check_range(kTunerMaxHz, DirectSampling::Off).has_value());
        CHECK(c, !check_range(kTunerMaxHz + 1, DirectSampling::Off).has_value());
        CHECK(c, clamp_to_range(5, DirectSampling::Off) == kTunerMinHz);
    }});
    s.push_back({"freq: grouped format and digits", [](Ctx& c) {
        CHECK(c, format_grouped(100'100'000) == "0.100.100.000");
        CHECK(c, format_grouped(1'090'000'000) == "1.090.000.000");
        const auto d = readout_digits(162'550'000);
        CHECK(c, d[0] == 0 && d[1] == 1 && d[2] == 6 && d[3] == 2 && d[4] == 5 && d[5] == 5 && d[9] == 0);
        CHECK(c, format_mhz(100'100'000) == "100.100 MHz");
        CHECK(c, format_mhz(146'520'000) == "146.520 MHz");
        CHECK(c, format_mhz(100'125'300) == "100.1253 MHz");
        CHECK(c, format_mhz_compact(100'100'000) == "100.100MHz");
        CHECK(c, format_span(200'000) == "200 kHz");
        CHECK(c, format_span(2'800) == "2.8 kHz");
        CHECK(c, format_span(500) == "500 Hz");
    }});
    s.push_back({"freq: digit step carries, borrows and clamps", [](Ctx& c) {
        const FreqRange r = allowed_range(DirectSampling::Off);
        CHECK(c, step_digit(100'900'000, 4, 1, r) == 101'000'000);  // 100 kHz digit carries into MHz
        CHECK(c, step_digit(101'000'000, 4, -1, r) == 100'900'000);  // and borrows back
        CHECK(c, step_digit(100'000'000, 9, 1, r) == 100'000'001);
        CHECK(c, step_digit(30'000'000, 2, -1, r) == kTunerMinHz);   // clamps at the bottom
        CHECK(c, step_digit(1'700'000'000, 0, 1, r) == kTunerMaxHz); // and the top
    }});
    s.push_back({"freq: retune rule moves only the VFO inside 90%", [](Ctx& c) {
        const Tuning t{100'000'000, 100'000'000};
        const Tuning inside = retune(t, 101'000'000, 2'400'000, DirectSampling::Off);
        CHECK(c, inside.center == 100'000'000 && inside.vfo == 101'000'000);
        const Tuning edge = retune(t, 101'080'000, 2'400'000, DirectSampling::Off);
        CHECK(c, edge.center == 100'000'000);
        const Tuning outside = retune(t, 101'090'000, 2'400'000, DirectSampling::Off);
        CHECK(c, outside.center == 101'090'000 && outside.vfo == 101'090'000);
        CHECK(c, !needs_retune(100'000'000, 2'400'000, 98'920'000));
        CHECK(c, needs_retune(100'000'000, 2'400'000, 98'900'000));
        CHECK(c, snap_to_step(100'149'000, 100'000) == 100'100'000);
        CHECK(c, snap_to_step(100'151'000, 100'000) == 100'200'000);
        CHECK(c, snap_to_step(123, 0) == 123);
    }});
    s.push_back({"bands: lookup at edges, outside, defaults inside", [](Ctx& c) {
        CHECK(c, band_at(100'100'000)->name == "FM Broadcast");
        CHECK(c, band_at(87'500'000)->name == "FM Broadcast");
        CHECK(c, band_at(108'000'000)->name == "FM Broadcast");
        CHECK(c, !band_at(110'000'000).has_value());
        CHECK(c, band_at(433'920'000)->name == "ISM 433");      // narrower than 70 cm Ham, which also contains it
        CHECK(c, band_at(446'100'000)->name == "PMR446");
        CHECK(c, band_at(162'550'000)->name == "NOAA Weather");
        for (const Band& b : all_bands()) {
            CHECK(c, b.default_hz >= b.lo && b.default_hz <= b.hi);
            CHECK(c, clamp_bandwidth(b.mode, b.bandwidth) == b.bandwidth);
            CHECK(c, check_range(b.default_hz, b.needs_direct_sampling ? DirectSampling::Q : DirectSampling::Off).has_value());
        }
    }});
    s.push_back({"modes: names, limits, passband placement", [](Ctx& c) {
        for (const Mode m : kAllModes) {
            CHECK(c, parse_mode(mode_name(m)) == m);
            const auto lim = bandwidth_limits(m);
            CHECK(c, default_bandwidth(m) >= lim.min && default_bandwidth(m) <= lim.max);
        }
        CHECK(c, parse_mode("usb") == Mode::USB);
        CHECK(c, !parse_mode("FM").has_value());
        CHECK(c, clamp_bandwidth(Mode::NFM, 100'000) == 25'000);
        CHECK(c, passband_edges(Mode::USB, 2800).first == 0.0);
        CHECK(c, passband_edges(Mode::LSB, 2800).second == 0.0);
        CHECK(c, passband_edges(Mode::WFM, 200'000).first == -100'000.0);
    }});
}

}  // namespace aerial::test
