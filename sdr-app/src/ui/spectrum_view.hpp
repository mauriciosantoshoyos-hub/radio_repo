/// @file spectrum_view.hpp
/// @brief The Spectrum and Waterfall area, with click-to-tune, drag, zoom and pan (see spec: Spectrum, Waterfall).
#pragma once

#include "imgui.h"
#include "model.hpp"
#include "theme.hpp"
#include "waterfall.hpp"

namespace aerial::ui {

/// Draw the Spectrum, band strip, frequency axis and Waterfall, and handle the mouse.
/// @param m what to draw from.
/// @param s this frame's Settings draft (tuning and Bandwidth change here).
/// @param ui this frame's UiState draft (View and drag state).
/// @param wf the Waterfall texture.
/// @param p the palette.
/// @param size the area's size in pixels.
void draw_spectrum_area(const FrameModel& m, Settings& s, UiState& ui, const WaterfallTexture& wf, const Palette& p,
                        ImVec2 size);

/// Apply a Bookmark: Mode, Bandwidth and tuning.
/// @param s current settings.
/// @param b the Bookmark.
Settings apply_bookmark(Settings s, const Bookmark& b);

}  // namespace aerial::ui
