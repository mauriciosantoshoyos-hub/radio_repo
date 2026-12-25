/// @file freqslider.hpp
/// @brief The Frequency Slider along the bottom: frequency ⇄ position on a log scale,
/// snapping, ticks, and tuning anywhere in the Dongle's range (pure; see spec: Tuning).
#pragma once

#include <vector>

#include "bands.hpp"
#include "settings.hpp"
#include "types.hpp"

namespace aerial {

/// The slider's ends: the lowest Direct Sampling frequency to the top of the tuner.
inline constexpr Hz kSliderLowHz = 500'000;
inline constexpr Hz kSliderHighHz = 1'766'000'000;

/// Return where a frequency sits along the slider, 0 at the left end, 1 at the right.
/// A log scale, so each tenfold step takes the same width and VHF/UHF aren't squeezed.
/// @param hz the frequency; outside the ends it clamps.
double slider_position(Hz hz);

/// Return the frequency at a position along the slider.
/// @param pos 0 to 1 (clamped).
Hz slider_frequency(double pos);

/// Round a frequency to the nearest Step counted from an anchor, so a Band's channel grid is kept.
/// @param hz the frequency.
/// @param step the Step in hertz; 0 or less leaves hz as it is.
/// @param anchor a frequency on the grid, such as a Band's default (US FM channels sit on
///        odd tenths, 88.1, 88.3 …, so they are counted from 100.1 MHz, not from 0).
Hz snap_on_grid(Hz hz, Hz step, Hz anchor);

/// Return the labelled ticks between the ends: 1, 3, 10, 30 … MHz and 1 GHz.
std::vector<Hz> slider_ticks();

/// Return a copy tuned to any frequency on the slider: Direct Sampling (Q branch) is switched
/// on below the tuner's range and off above the Direct Sampling range; in the overlap the
/// current setting is kept. The result snaps to the Step, counted from the Band's default
/// frequency when it falls inside a Band.
/// @param settings current settings.
/// @param hz the wanted VFO Frequency.
/// @param snap false skips the Step (the user holds Shift) and tunes to hz exactly.
Settings tune_anywhere(Settings settings, Hz hz, bool snap = true);

/// Return a copy set up for a Band: its Mode, Bandwidth, Step and default frequency, with
/// Direct Sampling switched to suit it (the same as pressing its button in the Bands card).
/// @param settings current settings.
/// @param band the Band.
Settings with_band(Settings settings, const Band& band);

}  // namespace aerial
