#include "naming.hpp"

#include <cctype>
#include <cstdio>

#include "freq.hpp"
#include "modes.hpp"

namespace aerial {

std::string timestamp_prefix(const std::tm& local) {
    char buf[96];
    std::snprintf(buf, sizeof buf, "%04d-%02d-%02dT%02d%02d%02d", local.tm_year + 1900, local.tm_mon + 1, local.tm_mday,
                  local.tm_hour, local.tm_min, local.tm_sec);
    return buf;
}

std::string unique_timestamped(const std::tm& local, std::string_view name, const std::set<std::string>& taken) {
    const std::string ts = timestamp_prefix(local);
    std::string candidate = ts + "-" + std::string(name);
    for (int n = 2; taken.contains(candidate); ++n) candidate = ts + "-" + std::to_string(n) + "-" + std::string(name);
    return candidate;
}

std::string iq_recording_name(Hz vfo) { return "iq-" + format_mhz_compact(vfo) + ".wav"; }

std::string audio_recording_name(Hz vfo, Mode mode) {
    return "audio-" + format_mhz_compact(vfo) + "-" + std::string(mode_name(mode)) + ".wav";
}

bool has_timestamp_prefix(std::string_view name) {
    // "YYYY-MM-DDTHHMMSS-" is 18 characters.
    if (name.size() < 18) return false;
    static constexpr std::string_view kShape = "dddd-dd-ddTdddddd-";
    for (std::size_t i = 0; i < kShape.size(); ++i) {
        const char want = kShape[i];
        const auto c = static_cast<unsigned char>(name[i]);
        if (want == 'd' ? !std::isdigit(c) : name[i] != want) return false;
    }
    return true;
}

}  // namespace aerial
