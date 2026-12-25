#include "freq.hpp"

#include <algorithm>
#include <cctype>
#include <charconv>
#include <cmath>
#include <cstdio>

namespace aerial {

FreqRange allowed_range(DirectSampling ds) {
    if (ds == DirectSampling::Off) return {kTunerMinHz, kTunerMaxHz};
    return {kDirectMinHz, kDirectMaxHz};
}

namespace {

std::string squeeze_lower(std::string_view text) {
    std::string out;
    out.reserve(text.size());
    for (const unsigned char c : text) {
        if (std::isspace(c) || c == '_' || c == ',') continue;
        out.push_back(static_cast<char>(std::tolower(c)));
    }
    return out;
}

/// Return the multiplier for a unit suffix, or a negative value when the suffix is unknown.
double unit_multiplier(std::string_view unit) {
    if (unit == "hz") return 1.0;
    if (unit == "k" || unit == "khz") return 1e3;
    if (unit == "m" || unit == "mhz") return 1e6;
    if (unit == "g" || unit == "ghz") return 1e9;
    return -1.0;
}

}  // namespace

Result<Hz> parse_frequency(std::string_view text) {
    const std::string s = squeeze_lower(text);
    if (s.empty()) return fail("empty", "Type a frequency, like 101.1M");
    if (s.front() == '-') return fail("negative", "Frequencies can't be negative");
    double value = 0.0;
    const auto [end, ec] = std::from_chars(s.data(), s.data() + s.size(), value);
    if (ec != std::errc{} || end == s.data()) return fail("not_a_number", "That isn't a number");
    const std::string_view unit(end, static_cast<std::size_t>(s.data() + s.size() - end));
    double multiplier = 1.0;
    if (unit.empty()) {
        // Spec: a bare number below 30000 is kHz (people type "7200" meaning 7.2 MHz).
        multiplier = value < 30000.0 ? 1e3 : 1.0;
    } else {
        multiplier = unit_multiplier(unit);
        if (multiplier < 0.0) return fail("bad_unit", "Unknown unit; use Hz, k, M or G");
    }
    const double hz = value * multiplier;
    if (!std::isfinite(hz) || hz > 1e13) return fail("not_a_number", "That number is too large");
    return static_cast<Hz>(std::llround(hz));
}

Result<Hz> check_range(Hz hz, DirectSampling ds) {
    const FreqRange r = allowed_range(ds);
    if (hz < r.min || hz > r.max) {
        return fail("out_of_range", "Out of range: " + format_mhz(r.min) + " to " + format_mhz(r.max) +
                                        (ds == DirectSampling::Off ? "" : " with Direct Sampling"));
    }
    return hz;
}

Hz clamp_to_range(Hz hz, DirectSampling ds) {
    const FreqRange r = allowed_range(ds);
    return std::clamp(hz, r.min, r.max);
}

std::array<int, kReadoutDigits> readout_digits(Hz hz) {
    Hz v = std::clamp<Hz>(hz, 0, 9'999'999'999);
    std::array<int, kReadoutDigits> out{};
    for (int i = kReadoutDigits - 1; i >= 0; --i) {
        out[static_cast<std::size_t>(i)] = static_cast<int>(v % 10);
        v /= 10;
    }
    return out;
}

std::string format_grouped(Hz hz) {
    const auto d = readout_digits(hz);
    std::string out;
    for (int i = 0; i < kReadoutDigits; ++i) {
        out.push_back(static_cast<char>('0' + d[static_cast<std::size_t>(i)]));
        if (i == 0 || i == 3 || i == 6) out.push_back('.');
    }
    return out;
}

Hz step_digit(Hz hz, int digit_index, int delta, FreqRange range) {
    const int clamped = std::clamp(digit_index, 0, kReadoutDigits - 1);
    Hz unit = 1;
    for (int i = 0; i < kReadoutDigits - 1 - clamped; ++i) unit *= 10;
    return std::clamp(hz + unit * delta, range.min, range.max);
}

std::string format_mhz(Hz hz) {
    char buf[48];
    std::snprintf(buf, sizeof buf, "%.6f", static_cast<double>(hz) / 1e6);
    std::string s(buf);
    // Keep three decimals at least, so 100.1 MHz reads as the familiar "100.100".
    const std::size_t dot = s.find('.');
    while (s.size() > dot + 4 && s.back() == '0') s.pop_back();
    return s + " MHz";
}

std::string format_mhz_compact(Hz hz) {
    char buf[48];
    std::snprintf(buf, sizeof buf, "%.3fMHz", static_cast<double>(hz) / 1e6);
    return buf;
}

std::string format_span(double hz) {
    char buf[48];
    const double a = std::fabs(hz);
    if (a >= 1e6) {
        std::snprintf(buf, sizeof buf, "%g MHz", hz / 1e6);
    } else if (a >= 1e3) {
        std::snprintf(buf, sizeof buf, "%g kHz", hz / 1e3);
    } else {
        std::snprintf(buf, sizeof buf, "%g Hz", hz);
    }
    return buf;
}

bool needs_retune(Hz center, Hz sample_rate, Hz vfo) {
    const double limit = 0.45 * static_cast<double>(sample_rate);
    return std::fabs(static_cast<double>(vfo - center)) > limit;
}

Tuning retune(Tuning current, Hz vfo, Hz sample_rate, DirectSampling ds) {
    const Hz v = clamp_to_range(vfo, ds);
    if (!needs_retune(current.center, sample_rate, v)) return Tuning{current.center, v};
    return Tuning{clamp_to_range(v, ds), v};
}

Hz place_on_step(Hz hz, Hz step, bool snap) { return snap ? snap_to_step(hz, step) : hz; }

Hz snap_to_step(Hz hz, Hz step) {
    if (step <= 0) return hz;
    const Hz half = step / 2;
    const Hz base = (hz >= 0 ? hz + half : hz - half) / step;
    return base * step;
}

}  // namespace aerial
