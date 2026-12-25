#include "modes.hpp"

#include <algorithm>
#include <cctype>
#include <string>

namespace aerial {

std::string_view mode_name(Mode mode) {
    switch (mode) {
        case Mode::WFM: return "WFM";
        case Mode::NFM: return "NFM";
        case Mode::AM: return "AM";
        case Mode::USB: return "USB";
        case Mode::LSB: return "LSB";
        case Mode::CW: return "CW";
    }
    return "WFM";
}

std::optional<Mode> parse_mode(std::string_view text) {
    std::string upper(text);
    std::ranges::transform(upper, upper.begin(), [](unsigned char c) { return static_cast<char>(std::toupper(c)); });
    for (const Mode m : kAllModes) {
        if (mode_name(m) == upper) return m;
    }
    return std::nullopt;
}

Hz default_bandwidth(Mode mode) {
    switch (mode) {
        case Mode::WFM: return 200'000;
        case Mode::NFM: return 12'500;
        case Mode::AM: return 10'000;
        case Mode::USB:
        case Mode::LSB: return 2'800;
        case Mode::CW: return 500;
    }
    return 200'000;
}

BandwidthLimits bandwidth_limits(Mode mode) {
    switch (mode) {
        case Mode::WFM: return {50'000, 250'000};
        case Mode::NFM: return {3'000, 25'000};
        case Mode::AM: return {2'000, 20'000};
        case Mode::USB:
        case Mode::LSB: return {500, 4'000};
        case Mode::CW: return {100, 2'000};
    }
    return {50'000, 250'000};
}

Hz clamp_bandwidth(Mode mode, Hz bandwidth) {
    const BandwidthLimits lim = bandwidth_limits(mode);
    return std::clamp(bandwidth, lim.min, lim.max);
}

double passband_center_offset(Mode mode, Hz bandwidth) {
    const double half = static_cast<double>(bandwidth) / 2.0;
    switch (mode) {
        case Mode::USB: return half;
        case Mode::LSB: return -half;
        default: return 0.0;
    }
}

std::pair<double, double> passband_edges(Mode mode, Hz bandwidth) {
    const double mid = passband_center_offset(mode, bandwidth);
    const double half = static_cast<double>(bandwidth) / 2.0;
    return {mid - half, mid + half};
}

}  // namespace aerial
