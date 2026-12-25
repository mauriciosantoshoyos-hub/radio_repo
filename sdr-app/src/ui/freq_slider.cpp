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
    SliderView view;
    float left, right, top;
    float label_h;     // height of one row of Band names
    float track_top, track_bot;
    float tick_top;
};

/// Width of the zoom buttons at the right end, with their gap.
float buttons_width() { return ImGui::GetFontSize() * 7.6f; }

Strip strip_at(ImVec2 origin, float width, SliderView view) {
    const float fh = ImGui::GetFontSize();
    const float pad_x = fh * 1.2f;
    const float lh = fh * kLabelScale * 1.25f;
    const float top = origin.y + fh * 0.25f;
    const float track_top = top + 2.0f * lh + fh * 0.2f;
    const float track_bot = track_top + fh * 0.5f;
    return {view, origin.x + pad_x, origin.x + width - pad_x - buttons_width(), top, lh, track_top, track_bot, track_bot + fh * 0.25f};
}

float x_of(const Strip& g, Hz hz) {
    return g.left + static_cast<float>(view_position(g.view, hz)) * (g.right - g.left);
}

double pos_of(const Strip& g, float x) {
    return g.right > g.left ? static_cast<double>((x - g.left) / (g.right - g.left)) : 0.0;
}

/// Short tick text: "500k", "1M", "30M", "1G".
std::string tick_text(Hz hz) {
    char buf[24];
    if (hz >= 1'000'000'000 && hz % 1'000'000 == 0) std::snprintf(buf, sizeof buf, "%.7gG", static_cast<double>(hz) / 1e9);
    else if (hz >= 1'000'000) std::snprintf(buf, sizeof buf, "%.7gM", static_cast<double>(hz) / 1e6);
    else std::snprintf(buf, sizeof buf, "%.7gk", static_cast<double>(hz) / 1e3);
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
        if (b.hi < g.view.lo || b.lo > g.view.hi) continue;  // outside the zoomed view
        const float x0 = std::max(x_of(g, b.lo), g.left), x1 = std::max(std::min(x_of(g, b.hi), g.right), x0 + 3.0f);
        const float tw = ImGui::GetFont()->CalcTextSizeA(fs, 1e9f, 0.0f, b.name.data(), b.name.data() + b.name.size()).x;
        const float mid = (x0 + x1) * 0.5f;
        const float lx0 = std::clamp(mid - tw * 0.5f, g.left - fs, std::max(g.left - fs, g.right + fs - tw));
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
    ImGui::SetTooltip("%s: %s to %s, %s\nClick to jump there, double-click to zoom to it", std::string(b.name).c_str(), format_mhz(b.lo).c_str(),
                      format_mhz(b.hi).c_str(), std::string(mode_name(b.mode)).c_str());
}

}  // namespace

float freq_slider_height() {
    const float fh = ImGui::GetFontSize();
    return fh * 0.25f + 2.0f * fh * kLabelScale * 1.25f + fh * 0.2f + fh * 0.5f + fh * 0.25f + fh * kLabelScale * 1.3f + fh * 0.2f;
}

void draw_freq_slider(Settings& s, UiState& ui, const Palette& p) {
    ImDrawList* dl = ImGui::GetWindowDrawList();
    const ImVec2 origin = ImGui::GetCursorScreenPos();
    const float width = ImGui::GetContentRegionAvail().x;
    const float height = freq_slider_height();
    s.slider_view = normalize_view(s.slider_view);
    // The VFO moved somewhere else (a Band button, the Readout, a Bookmark) and left the view: follow it.
    if (s.vfo_hz != ui.slider_seen_vfo && (s.vfo_hz < s.slider_view.lo || s.vfo_hz > s.slider_view.hi)) {
        s.slider_view = center_view(s.slider_view, s.vfo_hz);
    }
    const Strip g = strip_at(origin, width, s.slider_view);
    const float fs = ImGui::GetFontSize() * kLabelScale;
    const std::vector<Placed> placed = place_bands(g);

    dl->PushClipRect(ImVec2(g.left - ImGui::GetFontSize(), origin.y), ImVec2(g.right + ImGui::GetFontSize() * 0.6f, origin.y + height), true);
    // Track and Band segments.
    dl->AddRectFilled(ImVec2(g.left, g.track_top), ImVec2(g.right, g.track_bot), p.plot_bg, 4.0f);
    // Wide Bands first, so a narrow one inside a wide one (AM Radio inside Shortwave) stays visible.
    std::vector<Placed> by_width = placed;
    std::stable_sort(by_width.begin(), by_width.end(), [](const Placed& a, const Placed& b) { return a.x1 - a.x0 > b.x1 - b.x0; });
    for (const Placed& pl : by_width) {
        dl->AddRectFilled(ImVec2(pl.x0, g.track_top + 1), ImVec2(pl.x1, g.track_bot - 1), rgb(pl.band.rgb, 200), 2.0f);
    }
    dl->AddRect(ImVec2(g.left, g.track_top), ImVec2(g.right, g.track_bot), p.border, 4.0f);

    // Ticks, as many as fit at the current zoom.
    const int max_ticks = std::max(2, static_cast<int>((g.right - g.left) / (fs * 6.0f)));
    for (const Hz t : view_ticks(g.view, max_ticks)) {
        const float x = x_of(g, t);
        dl->AddLine(ImVec2(x, g.track_bot), ImVec2(x, g.tick_top), p.grid_strong);
        const std::string txt = tick_text(t);
        const float tw = ImGui::GetFont()->CalcTextSizeA(fs, 1e9f, 0.0f, txt.c_str()).x;
        // Keep end labels whole inside the strip rather than cut off.
        const float lx = std::clamp(x - tw * 0.5f, g.left - ImGui::GetFontSize(), g.right + ImGui::GetFontSize() * 0.6f - tw);
        dl->AddText(ImGui::GetFont(), fs, ImVec2(lx, g.tick_top), p.axis_text, txt.c_str());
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
        if (hovered && ImGui::IsMouseDoubleClicked(ImGuiMouseButton_Left)) s.slider_view = fit_view(pl.band.lo, pl.band.hi);
    }

    dl->PopClipRect();

    // The track: press or drag to tune; the wheel zooms; right or middle drag pans.
    ImGui::SetCursorScreenPos(ImVec2(g.left - 6.0f, g.track_top - 4.0f));
    ImGui::InvisibleButton("##track", ImVec2(g.right - g.left + 12.0f, g.tick_top + fs - g.track_top + 4.0f),
                           ImGuiButtonFlags_MouseButtonLeft | ImGuiButtonFlags_MouseButtonRight | ImGuiButtonFlags_MouseButtonMiddle);
    const ImGuiIO& io = ImGui::GetIO();
    const float mx = io.MousePos.x;
    const bool snap = !io.KeyShift;  // Shift tunes exactly, off the Step grid
    if (ImGui::IsItemActive()) {
        if (ImGui::IsMouseDown(ImGuiMouseButton_Left)) {
            const Settings next = tune_anywhere(s, view_frequency(g.view, pos_of(g, mx)), snap);
            if (next.vfo_hz != s.vfo_hz || next.direct_sampling != s.direct_sampling) {
                const SliderView keep = s.slider_view;
                s = next;
                s.slider_view = keep;
            }
        } else if (io.MouseDelta.x != 0.0f) {  // right or middle drag: pan
            s.slider_view = pan_view(s.slider_view, -static_cast<double>(io.MouseDelta.x / (g.right - g.left)));
        }
    }
    if (ImGui::IsItemHovered()) {
        ImGui::SetItemKeyOwner(ImGuiKey_MouseWheelY);
        ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
        if (io.MouseWheel != 0.0f) {
            s.slider_view = zoom_view(s.slider_view, std::clamp(pos_of(g, mx), 0.0, 1.0), std::pow(0.8, static_cast<double>(io.MouseWheel)));
        }
        if (!ImGui::IsItemActive()) {
            const Hz f = view_frequency(g.view, pos_of(g, mx));
            const std::optional<Band> b = band_at(f);
            ImGui::SetTooltip("%s%s%s\nDrag to tune (hold Shift for exact, no Step)\nWheel to zoom, right-drag to pan", format_mhz(f).c_str(),
                              b ? "  " : "", b ? std::string(b->name).c_str() : "");
        }
    }

    // Zoom buttons at the right end.
    {
        const float fh = ImGui::GetFontSize();
        const float bw = fh * 3.3f;
        const float bh = ImGui::GetFrameHeight();
        const float by = (g.track_top + g.track_bot) * 0.5f - bh * 0.5f;
        ImGui::SetCursorScreenPos(ImVec2(g.right + fh * 0.9f, by));
        ImGui::BeginDisabled(s.slider_view == SliderView{});
        if (ImGui::Button("All##slider_zoom", ImVec2(bw, bh))) s.slider_view = SliderView{};
        ImGui::EndDisabled();
        if (ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled)) ImGui::SetTooltip("Show the whole range");
        ImGui::SameLine(0, fh * 0.3f);
        const std::optional<Band> here = band_at(s.vfo_hz);
        ImGui::BeginDisabled(!here);
        if (ImGui::Button("Band##slider_zoom", ImVec2(bw, bh)) && here) s.slider_view = fit_view(here->lo, here->hi);
        ImGui::EndDisabled();
        if (ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled)) {
            ImGui::SetTooltip("%s", here ? ("Zoom to " + std::string(here->name)).c_str() : "Not in a Band");
        }
    }

    // Handle at the VFO Frequency, or an arrow at the edge when it is outside the zoomed view.
    const float hx = x_of(g, s.vfo_hz);
    const float cy = (g.track_top + g.track_bot) * 0.5f;
    const float r = ImGui::GetFontSize() * 0.45f;
    if (hx < g.left - 0.5f || hx > g.right + 0.5f) {
        const float ex = hx < g.left ? g.left - r : g.right + r;
        const float dir = hx < g.left ? -1.0f : 1.0f;
        dl->AddTriangleFilled(ImVec2(ex + dir * r, cy), ImVec2(ex - dir * r * 0.4f, cy - r), ImVec2(ex - dir * r * 0.4f, cy + r), p.accent);
    } else {
        dl->AddLine(ImVec2(hx, g.track_top - r * 0.6f), ImVec2(hx, g.track_bot + r * 0.6f), p.accent, 2.0f);
        dl->AddCircleFilled(ImVec2(hx, cy), r, p.accent);
        dl->AddCircle(ImVec2(hx, cy), r, p.bg, 0, 2.0f);
    }
    ui.slider_seen_vfo = s.vfo_hz;

    ImGui::SetCursorScreenPos(origin);
    ImGui::Dummy(ImVec2(width, height));
}

}  // namespace aerial::ui
