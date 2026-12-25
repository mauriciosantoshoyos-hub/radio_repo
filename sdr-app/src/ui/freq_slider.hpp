/// @file freq_slider.hpp
/// @brief The Frequency Slider strip along the bottom of the window (see spec: Tuning).
#pragma once

#include "settings.hpp"
#include "theme.hpp"

namespace aerial::ui {

/// Return the height the Frequency Slider strip needs at the current font size.
float freq_slider_height();

/// Draw the Frequency Slider across the available width: Band marks, ticks and a handle at the
/// VFO Frequency. Dragging or clicking the track retunes; clicking a Band name jumps to that Band;
/// the mouse wheel over it moves one Step.
/// @param s the frame's settings draft, edited when the user tunes.
/// @param p the palette.
void draw_freq_slider(Settings& s, const Palette& p);

}  // namespace aerial::ui
