/// @file freq_slider.hpp
/// @brief The Frequency Slider strip along the bottom of the window (see spec: Tuning).
#pragma once

#include "model.hpp"
#include "settings.hpp"
#include "theme.hpp"

namespace aerial::ui {

/// Return the height the Frequency Slider strip needs at the current font size.
float freq_slider_height();

/// Draw the Frequency Slider across the available width: Band marks, ticks and a handle at the
/// VFO Frequency. Dragging or clicking the track retunes (Shift: exact, no Step); clicking a Band
/// name jumps to that Band and double-clicking zooms to it; the wheel zooms around the mouse and a
/// right or middle drag pans; the buttons at the end show the whole range or the current Band.
/// @param s the frame's settings draft, edited when the user tunes or zooms.
/// @param ui the frame's UI draft (remembers the VFO it last drew, to follow changes made elsewhere).
/// @param p the palette.
void draw_freq_slider(Settings& s, UiState& ui, const Palette& p);

}  // namespace aerial::ui
