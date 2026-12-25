#include "idcheck.hpp"

#include <cstdio>

#include "imgui_internal.h"

namespace aerial::ui {

void attach_id_check(IdCheck& check) {
    ImGuiContext& g = *ImGui::GetCurrentContext();
    g.TestEngine = &check;
    g.TestEngineHookItems = true;
}

void detach_id_check() {
    ImGuiContext& g = *ImGui::GetCurrentContext();
    g.TestEngineHookItems = false;
    g.TestEngine = nullptr;
}

}  // namespace aerial::ui

// Dear ImGui's test-engine hooks (built with IMGUI_ENABLE_TEST_ENGINE). They run only while
// g.TestEngineHookItems is on, which only the --check-ids run turns on.

void ImGuiTestEngineHook_ItemAdd(ImGuiContext* ctx, ImGuiID id, const ImRect& /*bb*/, const ImGuiLastItemData* item_data) {
    auto* check = static_cast<aerial::ui::IdCheck*>(ctx->TestEngine);
    // A window registers itself here with no item data; appending to a window is allowed.
    if (check == nullptr || item_data == nullptr || id == 0) return;
    if (ctx->FrameCount != check->frame) {
        check->frame = ctx->FrameCount;
        check->counts.clear();
    }
    if (++check->counts[id] == 2 && !check->conflicts.contains(id)) {
        char buf[32];
        std::snprintf(buf, sizeof buf, "0x%08X", id);
        const char* window = ctx->CurrentWindow != nullptr ? ctx->CurrentWindow->Name : "?";
        check->conflicts[id] = std::string(window) + ": item " + buf;
    }
}

void ImGuiTestEngineHook_ItemInfo(ImGuiContext* ctx, ImGuiID id, const char* label, ImGuiItemStatusFlags /*flags*/) {
    auto* check = static_cast<aerial::ui::IdCheck*>(ctx->TestEngine);
    if (check == nullptr || label == nullptr) return;
    const auto it = check->conflicts.find(id);
    if (it == check->conflicts.end() || it->second.find('"') != std::string::npos) return;
    it->second += std::string(" \"") + label + "\"";
}

void ImGuiTestEngineHook_Log(ImGuiContext* /*ctx*/, const char* /*fmt*/, ...) {}

const char* ImGuiTestEngine_FindItemDebugLabel(ImGuiContext* /*ctx*/, ImGuiID /*id*/) { return nullptr; }
