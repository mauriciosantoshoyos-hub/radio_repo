/// @file squelch.hpp
/// @brief Squelch with hysteresis (see spec: Squelch).
#pragma once

namespace aerial {

/// The Squelch slider's far left: at or below this the Squelch is off and always open.
inline constexpr float kSquelchOffDb = -120.0f;
/// How far below the threshold the level must fall before an open Squelch closes.
inline constexpr float kSquelchHysteresisDb = 2.0f;
/// How far above the Passband noise the Auto button puts the threshold.
inline constexpr float kSquelchAutoMarginDb = 6.0f;

/// Return whether the Squelch is off at this threshold.
/// @param threshold_db the Squelch setting in dBFS.
bool squelch_off(float threshold_db);

/// Decide whether sound passes, given the last decision.
/// @param was_open the previous decision.
/// @param level_db the Signal Level in dBFS.
/// @param threshold_db the Squelch setting in dBFS.
bool squelch_open(bool was_open, float level_db, float threshold_db);

/// Return the threshold the Auto button sets.
/// @param passband_noise_db noise in the Passband in dBFS.
float squelch_auto(float passband_noise_db);

}  // namespace aerial
