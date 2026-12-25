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

/// Return where a frequency sits in a zoomed view, 0 at its left edge and 1 at its right, on the
/// same log scale. Not clamped: frequencies outside the view fall below 0 or above 1.
/// @param view the stretch shown.
/// @param hz the frequency.
double view_position(SliderView view, Hz hz);

/// Return the frequency at a position in a zoomed view.
/// @param view the stretch shown.
/// @param t 0 to 1 across the view; the result is clamped to the slider's ends.
Hz view_frequency(SliderView view, double t);

/// Return a valid view: inside the slider's ends, at least kSliderMinSpanHz wide, low below high.
/// @param view any view.
SliderView normalize_view(SliderView view);

/// Return the view zoomed around a point, which stays under the mouse.
/// @param view the stretch shown.
/// @param t where the mouse is across the view, 0 to 1.
/// @param factor new width over old width on the log scale (below 1 zooms in).
SliderView zoom_view(SliderView view, double t, double factor);

/// Return the view moved sideways, stopping at the slider's ends.
/// @param view the stretch shown.
/// @param dt how far, as a fraction of the view's width (positive moves to higher frequencies).
SliderView pan_view(SliderView view, double dt);

/// Return a view that fits a frequency range with a little room either side.
/// @param lo low end of the range.
/// @param hi high end of the range.
SliderView fit_view(Hz lo, Hz hi);

/// Return the view moved so a frequency is in the middle, keeping its zoom.
/// @param view the stretch shown.
/// @param hz the frequency to center.
SliderView center_view(SliderView view, Hz hz);

/// Return labelled ticks for a view: 1-3-10 steps when it spans decades, then 1-2-5, then evenly
/// spaced round numbers when zoomed in close.
/// @param view the stretch shown.
/// @param max_ticks how many labels fit across the strip (at least 2).
std::vector<Hz> view_ticks(SliderView view, int max_ticks);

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
