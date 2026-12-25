/// @file widgets.hpp
/// @brief Small drawing helpers: pills, cards, the Frequency Readout, the Signal meter, icons.
#pragma once

#include <string>

#include "imgui.h"
#include "settings.hpp"
#include "spectrum.hpp"
#include "theme.hpp"

namespace aerial::ui {

/// Shapes drawn as vectors so they look sharp at any DPI.
enum class Icon : std::uint8_t { Play, Stop, Record, Plus, Minus, Speaker, SpeakerOff, Folder, Search, Scan, Skip, Lock };

/// Draw an icon inside a square.
/// @param dl where to draw.
/// @param kind which icon.
/// @param center middle of the square.
/// @param size side of the square in pixels.
/// @param color fill color.
void draw_icon(ImDrawList* dl, Icon kind, ImVec2 center, float size, ImU32 color);

/// Draw a rounded status pill with a dot, as one item.
/// @param text the label.
/// @param color the dot and outline color.
/// @param filled true fills the pill with the color (for "on" states).
/// @param p the palette.
void pill(const char* text, ImU32 color, bool filled, const Palette& p);

/// A button with an icon and a label; returns true when clicked.
/// @param id unique id.
/// @param icon the icon.
/// @param label text after the icon ("" for icon only).
/// @param fill button color.
/// @param text_color label and icon color.
/// @param size button size; zero width fits the text.
bool icon_button(const char* id, Icon icon, const char* label, ImU32 fill, ImU32 text_color, ImVec2 size);

/// A toggle chip: filled with its color when on. Returns true when clicked.
/// @param label the text.
/// @param on whether it is selected.
/// @param color its color.
/// @param p the palette.
/// @param min_width smallest width in pixels.
bool chip(const char* label, bool on, ImU32 color, const Palette& p, float min_width = 0.0f);

/// Start a sidebar card with a colored accent strip and a title. Returns true when open.
/// @param title the heading.
/// @param accent the strip color.
/// @param p the palette.
/// @param open_by_default whether it starts open.
bool card_begin(const char* title, ImU32 accent, const Palette& p, bool open_by_default);

/// End a card started with card_begin (call only when it returned true).
void card_end();

/// Draw the Frequency Readout and return the new VFO Frequency after wheel or clicks on digits.
/// @param id unique id.
/// @param hz the VFO Frequency.
/// @param range allowed range for stepping.
/// @param mono the monospace font.
/// @param size_px digit height.
/// @param p the palette.
Hz frequency_readout(const char* id, Hz hz, FreqRange range, ImFont* mono, float size_px, const Palette& p);

/// Draw the Signal meter bar with a Squelch tick.
/// @param meter levels to show.
/// @param squelch_db the Squelch setting.
/// @param width bar width in pixels.
/// @param height bar height in pixels.
/// @param p the palette.
void signal_meter(const Meter& meter, float squelch_db, float width, float height, const Palette& p);

/// Show a tooltip with a short help sentence when the last item is hovered.
/// @param text the help.
void help(const char* text);

/// Draw a small dimmed label.
/// @param text the label.
/// @param p the palette.
void dim_label(const char* text, const Palette& p);

}  // namespace aerial::ui
