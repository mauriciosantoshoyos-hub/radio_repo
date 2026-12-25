/// @file theme.hpp
/// @brief Light and Dark palettes, and the Dear ImGui style built from them (see spec: Appearance).
#pragma once

#include <cstdint>

#include "imgui.h"
#include "settings.hpp"
#include "types.hpp"

namespace aerial::ui {

/// Every color the app draws with, for one Theme.
struct Palette {
    ImU32 bg, panel, card, card_header, border, text, text_dim, text_faint;
    ImU32 plot_bg, grid, grid_strong, axis_text;
    ImU32 curve, curve_fill_top, curve_fill_bottom, peak, noise_line;
    ImU32 good, warn, bad, info, accent;
    ImU32 digit, digit_dim, digit_hover;
    bool dark;
};

/// Return the palette of a Theme.
/// @param theme Light or Dark.
Palette palette_for(Theme theme);

/// Return the color that marks a Mode everywhere (chips and the VFO band).
/// @param mode the Mode.
/// @param alpha opacity 0 to 255.
ImU32 mode_color(Mode mode, int alpha);

/// Turn 0xRRGGBB into an ImGui color.
/// @param rgb the color.
/// @param alpha opacity 0 to 255.
ImU32 rgb(std::uint32_t rgb, int alpha = 255);

/// Build the Dear ImGui style for a Theme at a DPI scale.
/// @param theme Light or Dark.
/// @param dpi_scale the monitor's content scale (1.0 at 96 dpi).
ImGuiStyle make_style(Theme theme, float dpi_scale);

/// Convert a font size in points to pixels at 96 dpi (scaling for DPI is separate).
/// @param pt size in points.
float points_to_pixels(int pt);

}  // namespace aerial::ui
