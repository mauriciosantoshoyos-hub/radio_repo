/// @file idcheck.hpp
/// @brief The --check-ids run: finds widgets that share an ID in one frame, the mistake behind
/// Dear ImGui's "conflicting ID" error. Dear ImGui only reports a clash under the mouse; this
/// sees every item through its test-engine hooks, so a clash can't hide in a corner.
#pragma once

#include <map>
#include <string>
#include <unordered_map>

#include "imgui.h"

namespace aerial::ui {

/// What the check has seen. Attach it with attach_id_check before the frames to check.
struct IdCheck {
    int frame = -1;                              ///< the frame the counts belong to
    std::unordered_map<ImGuiID, int> counts;     ///< items seen per ID in this frame
    std::map<ImGuiID, std::string> conflicts;    ///< every clash found, with where it was drawn
};

/// Start checking: every item drawn from now on is counted per frame.
/// @param check where results go; must outlive the checking.
void attach_id_check(IdCheck& check);

/// Stop checking.
void detach_id_check();

}  // namespace aerial::ui
