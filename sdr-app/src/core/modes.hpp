/// @file modes.hpp
/// @brief Mode facts: names, default Bandwidths, limits and Passband placement (see spec: Modes and demodulation).
#pragma once

#include <array>
#include <optional>
#include <string_view>

#include "types.hpp"

namespace aerial {

/// Every Mode in the order the UI shows them.
inline constexpr std::array<Mode, 6> kAllModes{Mode::WFM, Mode::NFM, Mode::AM, Mode::USB, Mode::LSB, Mode::CW};

/// The CW tone pitch in hertz (spec: CW "tone at 700 Hz").
inline constexpr double kCwToneHz = 700.0;

/// Allowed Bandwidth range of one Mode, in hertz.
struct BandwidthLimits {
    Hz min;
    Hz max;
};

/// Return the short name of a Mode as shown in the UI and saved in files ("WFM").
/// @param mode the Mode to name.
std::string_view mode_name(Mode mode);

/// Parse a Mode name, ignoring case.
/// @param text a name such as "nfm" or "USB".
/// @return the Mode, or nothing when the text names no Mode.
std::optional<Mode> parse_mode(std::string_view text);

/// Return the default Bandwidth of a Mode in hertz.
/// @param mode the Mode whose default is wanted.
Hz default_bandwidth(Mode mode);

/// Return the Bandwidth limits of a Mode.
/// @param mode the Mode whose limits are wanted.
BandwidthLimits bandwidth_limits(Mode mode);

/// Clamp a Bandwidth into a Mode's limits.
/// @param mode the Mode that sets the limits.
/// @param bandwidth the requested Bandwidth in hertz.
/// @return the nearest allowed Bandwidth.
Hz clamp_bandwidth(Mode mode, Hz bandwidth);

/// Return where the Passband's middle sits relative to the VFO Frequency, in hertz.
/// USB sits above the VFO, LSB below, every other Mode is centered on it.
/// @param mode the Mode in use.
/// @param bandwidth the Bandwidth in hertz.
double passband_center_offset(Mode mode, Hz bandwidth);

/// Return the Passband edges relative to the VFO Frequency, in hertz, low edge first.
/// @param mode the Mode in use.
/// @param bandwidth the Bandwidth in hertz.
std::pair<double, double> passband_edges(Mode mode, Hz bandwidth);

}  // namespace aerial
