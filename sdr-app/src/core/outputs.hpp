/// @file outputs.hpp
/// @brief Choosing the sound output: the saved choice against the devices that exist now (pure).
#pragma once

#include <string>
#include <vector>

namespace aerial {

/// The dropdown's first entry: let PulseAudio/PipeWire pick (whatever pavucontrol says).
inline constexpr const char* kSystemDefaultOutput = "System default";

/// One sound output (a PulseAudio/PipeWire sink).
struct OutputDevice {
    std::string name;         ///< the server's id, saved in settings.json ("" never appears here)
    std::string description;  ///< the readable name the dropdown shows

    bool operator==(const OutputDevice&) const = default;
};

/// Which output to open now.
struct OutputChoice {
    std::string sink;        ///< "" = System default
    bool fell_back = false;  ///< the saved output isn't connected, so System default is used
};

/// Decide which output to open.
/// @param wanted the saved choice ("" = System default).
/// @param available the outputs the server lists now.
/// @param list_known false until the first list arrived; the saved choice is then tried as is.
/// @return the sink to open and whether that is a fallback.
OutputChoice choose_output(const std::string& wanted, const std::vector<OutputDevice>& available, bool list_known);

/// The text the dropdown shows for a choice.
/// @param wanted the saved choice ("" = System default).
/// @param available the outputs the server lists now.
/// @return its readable name, "System default", or the saved id marked "(not connected)".
std::string output_label(const std::string& wanted, const std::vector<OutputDevice>& available);

/// The notice shown when the saved output isn't connected.
/// @param wanted the saved choice.
std::string fallback_notice(const std::string& wanted);

}  // namespace aerial
