/// @file freq.hpp
/// @brief Frequency parsing, formatting, digit stepping, range checks and the retune rule (see spec: Tuning).
#pragma once

#include <array>
#include <string>
#include <string_view>

#include "types.hpp"

namespace aerial {

/// Lowest and highest frequency the tuner path reaches, in hertz.
inline constexpr Hz kTunerMinHz = 24'000'000;
inline constexpr Hz kTunerMaxHz = 1'766'000'000;
/// Lowest and highest frequency Direct Sampling reaches, in hertz.
inline constexpr Hz kDirectMinHz = 500'000;
inline constexpr Hz kDirectMaxHz = 28'800'000;
/// The stretch of frequencies the Frequency Slider shows; the whole range until the user zooms.
struct SliderView {
    Hz lo = kDirectMinHz;
    Hz hi = kTunerMaxHz;
    bool operator==(const SliderView&) const = default;
};
/// The narrowest the Frequency Slider zooms, in hertz.
inline constexpr Hz kSliderMinSpanHz = 2'000'000;
/// How many digits the Frequency Readout shows (one GHz digit plus three groups of three).
inline constexpr int kReadoutDigits = 10;

/// Allowed tuning range in hertz.
struct FreqRange {
    Hz min;
    Hz max;
};

/// Return the allowed range for the given Direct Sampling setting.
/// @param ds Off for the tuner path, I or Q for Direct Sampling.
FreqRange allowed_range(DirectSampling ds);

/// Parse what the user typed in the Go to box.
/// Accepts an optional unit (Hz, k, kHz, M, MHz, G, GHz, any case, spaces allowed).
/// A bare number below 30000 is read as kHz, otherwise as Hz (spec: Tuning, Go to box).
/// @param text the typed text.
/// @return the frequency in hertz, or an Error of kind "empty", "not_a_number", "bad_unit" or "negative".
Result<Hz> parse_frequency(std::string_view text);

/// Check a frequency against the allowed range.
/// @param hz the frequency to check.
/// @param ds the Direct Sampling setting that decides the range.
/// @return the same frequency, or an Error of kind "out_of_range" naming the limits.
Result<Hz> check_range(Hz hz, DirectSampling ds);

/// Clamp a frequency into the allowed range.
/// @param hz the frequency to clamp.
/// @param ds the Direct Sampling setting that decides the range.
Hz clamp_to_range(Hz hz, DirectSampling ds);

/// Split a frequency into the Readout's digits, most significant first (index 0 is the GHz digit).
/// @param hz the frequency, clamped to 0..9,999,999,999.
std::array<int, kReadoutDigits> readout_digits(Hz hz);

/// Format a frequency in the Readout's grouping, "0.100.100.000".
/// @param hz the frequency in hertz.
std::string format_grouped(Hz hz);

/// Step one Readout digit up or down, letting carries and borrows ripple, then clamp to a range.
/// @param hz the current frequency.
/// @param digit_index which digit, 0 for the GHz digit up to 9 for the 1 Hz digit.
/// @param delta how many units of that digit to add (negative to go down).
/// @param range the range the result is clamped into.
Hz step_digit(Hz hz, int digit_index, int delta, FreqRange range);

/// Format a frequency as MHz for people, trimming needless zeros but keeping at least three decimals ("100.100 MHz").
/// @param hz the frequency in hertz.
std::string format_mhz(Hz hz);

/// Format a frequency as MHz with exactly three decimals and no space, for file names ("100.100MHz").
/// @param hz the frequency in hertz.
std::string format_mhz_compact(Hz hz);

/// Format a frequency offset or span compactly ("200 kHz", "2.8 kHz", "500 Hz", "2.4 MHz").
/// @param hz the span in hertz.
std::string format_span(double hz);

/// Where the hardware and the VFO are tuned.
struct Tuning {
    Hz center;
    Hz vfo;
};

/// Return whether moving the VFO to a frequency needs a hardware retune.
/// True when the VFO would leave the middle 90% of the Sample Rate (spec: Tuning, Retune rule).
/// @param center the current Center Frequency.
/// @param sample_rate the Sample Rate in samples per second.
/// @param vfo the wanted VFO Frequency.
bool needs_retune(Hz center, Hz sample_rate, Hz vfo);

/// Apply the retune rule: move only the VFO when it stays inside, otherwise recenter on it.
/// @param current where things are tuned now.
/// @param vfo the wanted VFO Frequency.
/// @param sample_rate the Sample Rate in samples per second.
/// @param ds the Direct Sampling setting, so the new Center Frequency stays reachable.
Tuning retune(Tuning current, Hz vfo, Hz sample_rate, DirectSampling ds);

/// Snap a frequency to the nearest multiple of a Step.
/// @param hz the frequency to snap.
/// @param step the Step in hertz; zero or less returns hz unchanged.
Hz snap_to_step(Hz hz, Hz step);

/// Return where a click or drag tunes: snapped to the Step, or the exact frequency when snapping
/// is off (the user holds Shift to place the VFO on a signal between channels).
/// @param hz the frequency under the mouse.
/// @param step the Step in hertz.
/// @param snap false keeps hz as it is (to the nearest hertz, which it already is).
Hz place_on_step(Hz hz, Hz step, bool snap);

}  // namespace aerial
