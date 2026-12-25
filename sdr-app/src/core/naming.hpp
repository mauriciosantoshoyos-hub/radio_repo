/// @file naming.hpp
/// @brief Timestamp-first file names (see spec: Recording; logging skill: File names).
#pragma once

#include <ctime>
#include <set>
#include <string>
#include <string_view>

#include "types.hpp"

namespace aerial {

/// Return the local-time prefix "YYYY-MM-DDTHHMMSS" (no colons, so names work everywhere).
/// @param local broken-down local time.
std::string timestamp_prefix(const std::tm& local);

/// Return "<timestamp>-<name>", adding "-2", "-3"... right after the timestamp when the name is taken.
/// @param local broken-down local time.
/// @param name what follows the timestamp, such as "aerial.log".
/// @param taken names already in the folder.
std::string unique_timestamped(const std::tm& local, std::string_view name, const std::set<std::string>& taken);

/// Return the name part of an IQ Recording, "iq-100.100MHz.wav".
/// @param vfo the VFO Frequency.
std::string iq_recording_name(Hz vfo);

/// Return the name part of an Audio Recording, "audio-100.100MHz-WFM.wav".
/// @param vfo the VFO Frequency.
/// @param mode the Mode.
std::string audio_recording_name(Hz vfo, Mode mode);

/// Return whether a file name starts with a timestamp prefix and then "-".
/// @param name the file name.
bool has_timestamp_prefix(std::string_view name);

}  // namespace aerial
