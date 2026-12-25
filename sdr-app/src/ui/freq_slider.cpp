#include "freq_slider.hpp"

#include <algorithm>
#include <array>
#include <optional>
#include <string_view>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

#include "bands.hpp"
#include "freq.hpp"
#include "freqslider.hpp"
#include "imgui.h"
#include "modes.hpp"

namespace aerial::ui {

namespace {

constexpr float kLabelScale = 0.85f;

struct Strip {
    float left, right, top;
    float label_h;     // height of one row of Band names
    float track_top, track_bot;
    float tick_top;
};

Strip strip_at(ImVec2 origin, float width) {
    const float fh = ImGui::GetFontSize();
    const float pad_x = fh * 1.2f;
    const float lh = fh * kLabelScale * 1.25f;
    const float top = origin.y + fh * 0.25f;
    const float track_top = top + 2.0f * lh + fh * 0.2f;
    const float track_bot = track_top + fh * 0.5f;
    return {origin.x + pad_x, origin.x + width - pad_x, top, lh, track_top, track_bot, track_bot + fh * 0.25f};
}

float x_of(const Strip& g, Hz hz) {
    return g.left + static_cast<float>(slider_position(hz)) * (g.right - g.left);
}

double pos_of(const Strip& g, float x) {
    return g.right > g.left ? static_cast<double>((x - g.left) / (g.right - g.left)) : 0.0;
}

/// Short tick text: "500k", "1M", "30M", "1G".
std::string tick_text(Hz hz) {
    char buf[16];
    if (hz >= 1'000'000'000) std::snprintf(buf, sizeof buf, "%gG", static_cast<double>(hz) / 1e9);
    else if (hz >= 1'000'000) std::snprintf(buf, sizeof buf, "%gM", static_cast<double>(hz) / 1e6);
    else std::snprintf(buf, sizeof buf, "%gk", static_cast<double>(hz) / 1e3);
    return buf;
}

/// Where a Band's name goes: row 0 or 1 above the track, or hidden (-1) when both rows are full.
struct Placed {
    Band band;
    float x0, x1;  // the Band's span on the track
    int row;
    float lx0, lx1;  // the name's box
};

/// Bands whose names matter most are placed first, so a crowded stretch keeps them.
int priority(const Band& b) {
    static constexpr std::array<std::string_view, 6> kFirst{"AM Radio", "FM Radio", "Air", "Shortwave", "GMRS/FRS", "70 cm Ham"};
    const auto it = std::find(kFirst.begin(), kFirst.end(), b.name);
    return it == kFirst.end() ? static_cast<int>(kFirst.size()) : static_cast<int>(it - kFirst.begin());
}

std::vector<Placed> place_bands(const Strip& g) {
    std::vector<Band> order(all_bands().begin(), all_bands().end());
    std::stable_sort(order.begin(), order.end(), [](const Band& a, const Band& b) { return priority(a) < priority(b); });
    const float fs = ImGui::GetFontSize() * kLabelScale;
    const float gap = fs * 0.5f;
    std::vector<Placed> out;
    for (const Band& b : order) {
        const float x0 = x_of(g, b.lo), x1 = std::max(x_of(g, b.hi), x0 + 3.0f);
        const float tw = ImGui::GetFont()->CalcTextSizeA(fs, 1e9f, 0.0f, b.name.data(), b.name.data() + b.name.size()).x;
        const float mid = (x0 + x1) * 0.5f;
        const float lx0 = std::clamp(mid - tw * 0.5f, g.left - fs, g.right + fs - tw);
        Placed pl{b, x0, x1, -1, lx0, lx0 + tw};
        for (int row = 0; row < 2 && pl.row < 0; ++row) {
            const bool clash = std::any_of(out.begin(), out.end(), [&](const Placed& o) {
                return o.row == row && pl.lx0 < o.lx1 + gap && o.lx0 < pl.lx1 + gap;
            });
            if (!clash) pl.row = row;
        }
        out.push_back(pl);
    }
    return out;
}

void band_tooltip(const Band& b) {
    ImGui::SetTooltip("%s: %s to %s, %s\nClick to jump there", std::string(b.name).c_str(), format_mhz(b.lo).c_str(),
                      format_mhz(b.hi).c_str(), std::string(mode_name(b.mode)).c_str());
}

}  // namespace

float freq_slider_height() {
    const float fh = ImGui::GetFontSize();
    return fh * 0.25f + 2.0f * fh * kLabelScale * 1.25f + fh * 0.2f + fh * 0.5f + fh * 0.25f + fh * kLabelScale * 1.3f + fh * 0.2f;
}

void draw_freq_slider(Settings& s, const Palette& p) {
    ImDrawList* dl = ImGui::GetWindowDrawList();
    const ImVec2 origin = ImGui::GetCursorScreenPos();
    const float width = ImGui::GetContentRegionAvail().x;
    const float height = freq_slider_height();
    const Strip g = strip_at(origin, width);
    const float fs = ImGui::GetFontSize() * kLabelScale;
    const std::vector<Placed> placed = place_bands(g);

    // Track and Band segments.
    dl->AddRectFilled(ImVec2(g.left, g.track_top), ImVec2(g.right, g.track_bot), p.plot_bg, 4.0f);
    // Wide Bands first, so a narrow one inside a wide one (AM Radio inside Shortwave) stays visible.
    std::vector<Placed> by_width = placed;
    std::stable_sort(by_width.begin(), by_width.end(), [](const Placed& a, const Placed& b) { return a.x1 - a.x0 > b.x1 - b.x0; });
    for (const Placed& pl : by_width) {
        dl->AddRectFilled(ImVec2(pl.x0, g.track_top + 1), ImVec2(pl.x1, g.track_bot - 1), rgb(pl.band.rgb, 200), 2.0f);
    }
    dl->AddRect(ImVec2(g.left, g.track_top), ImVec2(g.right, g.track_bot), p.border, 4.0f);

    // Ticks.
    for (const Hz t : slider_ticks()) {
        const float x = x_of(g, t);
        dl->AddLine(ImVec2(x, g.track_bot), ImVec2(x, g.tick_top), p.grid_strong);
        const std::string txt = tick_text(t);
        const float tw = ImGui::GetFont()->CalcTextSizeA(fs, 1e9f, 0.0f, txt.c_str()).x;
        dl->AddText(ImGui::GetFont(), fs, ImVec2(x - tw * 0.5f, g.tick_top), p.axis_text, txt.c_str());
    }

    // Band names: each is a button that jumps to the Band.
    int i = 0;
    for (const Placed& pl : placed) {
        ++i;
        if (pl.row < 0) continue;
        const float y = g.top + static_cast<float>(pl.row) * g.label_h;
        ImGui::SetCursorScreenPos(ImVec2(pl.lx0, y));
        ImGui::PushID(i);
        const bool clicked = ImGui::InvisibleButton("##band", ImVec2(pl.lx1 - pl.lx0, g.label_h));
        const bool hovered = ImGui::IsItemHovered();
        ImGui::PopID();
        const bool here = s.vfo_hz >= pl.band.lo && s.vfo_hz <= pl.band.hi;
        const ImU32 c = rgb(pl.band.rgb, hovered || here ? 255 : 200);
        dl->AddText(ImGui::GetFont(), fs, ImVec2(pl.lx0, y), c, pl.band.name.data(), pl.band.name.data() + pl.band.name.size());
        if (hovered || here) dl->AddLine(ImVec2(pl.lx0, y + fs + 1), ImVec2(pl.lx1, y + fs + 1), c);
        // A thin leader from the name down to its segment, so crowded names stay readable.
        const float mid = (pl.x0 + pl.x1) * 0.5f;
        dl->AddLine(ImVec2(mid, y + fs + 2), ImVec2(mid, g.track_top), rgb(pl.band.rgb, 90));
        if (hovered) band_tooltip(pl.band);
        if (clicked) s = with_band(s, pl.band);
    }

    // The track: press or drag to tune; the wheel moves one Step.
    ImGui::SetCursorScreenPos(ImVec2(g.left - 6.0f, g.track_top - 4.0f));
    ImGui::InvisibleButton("##track", ImVec2(g.right - g.left + 12.0f, g.tick_top + fs - g.track_top + 4.0f));
    const float mx = ImGui::GetIO().MousePos.x;
    const bool snap = !ImGui::GetIO().KeyShift;  // Shift tunes exactly, off the Step grid
    if (ImGui::IsItemActive()) {
        const Settings next = tune_anywhere(s, slider_frequency(pos_of(g, mx)), snap);
        if (next.vfo_hz != s.vfo_hz || next.direct_sampling != s.direct_sampling) s = next;
    }
    if (ImGui::IsItemHovered()) {
        ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
        const float wheel = ImGui::GetIO().MouseWheel;
        if (wheel != 0.0f) s = tune_anywhere(s, s.vfo_hz + static_cast<Hz>(wheel) * s.step_hz);
        if (!ImGui::IsItemActive()) {
            const Hz f = slider_frequency(pos_of(g, mx));
            const std::optional<Band> b = band_at(f);
            ImGui::SetTooltip("%s%s%s\nDrag to tune (hold Shift for exact, no Step), wheel for one Step", format_mhz(f).c_str(), b ? "  " : "",
                              b ? std::string(b->name).c_str() : "");
        }
    }

    // Handle at the VFO Frequency.
    const float hx = x_of(g, s.vfo_hz);
    const float cy = (g.track_top + g.track_bot) * 0.5f;
    const float r = ImGui::GetFontSize() * 0.45f;
    dl->AddLine(ImVec2(hx, g.track_top - r * 0.6f), ImVec2(hx, g.track_bot + r * 0.6f), p.accent, 2.0f);
    dl->AddCircleFilled(ImVec2(hx, cy), r, p.accent);
    dl->AddCircle(ImVec2(hx, cy), r, p.bg, 0, 2.0f);

    ImGui::SetCursorScreenPos(origin);
    ImGui::Dummy(ImVec2(width, height));
}

}  // namespace aerial::ui
