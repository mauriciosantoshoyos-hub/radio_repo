/// @file panels.hpp
/// @brief The top bar, RDS strip, sidebar cards and Status Bar.
#pragma once

#include <vector>

#include "app.hpp"
#include "model.hpp"
#include "theme.hpp"

namespace aerial::ui {

/// Draw the top bar: Start/Stop, Frequency Readout, Modes, meters, Volume, recording buttons.
void draw_top_bar(const FrameModel& m, Settings& s, UiState& ui, std::vector<Action>& out, const Fonts& f, const Palette& p);

/// Draw the RDS strip shown under the top bar in WFM.
void draw_rds_strip(const FrameModel& m, const Fonts& f, const Palette& p);

/// Draw every sidebar card.
void draw_sidebar(const FrameModel& m, Settings& s, UiState& ui, std::vector<Action>& out, const Palette& p);

/// Draw the banners; dismissing one removes it from the draft.
void draw_banners(const FrameModel& m, UiState& ui, std::vector<Action>& out, const Palette& p);

/// Draw the Status Bar.
void draw_status_bar(const FrameModel& m, const Settings& s, const Palette& p);

}  // namespace aerial::ui
