#include "spectrum_view.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>

#include "bands.hpp"
#include "freq.hpp"
#include "modes.hpp"
#include "spectrum.hpp"

namespace aerial::ui {

namespace {

ImU32 with_alpha(ImU32 c, int alpha) { return (c & 0x00FFFFFFu) | (static_cast<ImU32>(alpha) << 24); }

/// Pixel geometry of the area, worked out once per frame.
struct Geometry {
    float left, right;          ///< plot x range (both Spectrum and Waterfall)
    float strip_top, strip_bot;  ///< band strip and Bookmark flags
    float spec_top, spec_bot;
    float axis_top, axis_bot;
    float wf_top, wf_bot;
    float margin;               ///< left margin for dB labels
};

Geometry layout(ImVec2 pos, ImVec2 size, float fh) {
    Geometry g{};
    g.margin = fh * 3.4f;
    g.left = pos.x + g.margin;
    g.right = pos.x + size.x - fh * 0.5f;
    g.strip_top = pos.y;
    g.strip_bot = pos.y + fh * 1.35f;
    const float axis_h = fh * 1.7f;
    const float avail = size.y - (g.strip_bot - pos.y) - axis_h;
    g.spec_top = g.strip_bot + 2.0f;
    g.spec_bot = g.spec_top + std::max(60.0f, avail * 0.42f);
    g.axis_top = g.spec_bot;
    g.axis_bot = g.axis_top + axis_h;
    g.wf_top = g.axis_bot;
    g.wf_bot = pos.y + size.y;
    return g;
}

/// Mapping between pixels and frequencies for this frame.
struct Mapper {
    View view;
    Hz center;
    Hz rate;
    float left, width;
    double x_to_hz(float x) const { return view_freq_at(view, center, rate, (x - left) / width); }
    float hz_to_x(double hz) const { return left + width * static_cast<float>(view_x_of(view, center, rate, hz)); }
    double hz_per_px() const { return (view.hi - view.lo) * static_cast<double>(rate) / width; }
};

std::string axis_label(double hz, double step) {
    const int decimals = std::clamp(static_cast<int>(std::ceil(-std::log10(step / 1e6) - 1e-9)), 0, 6);
    char buf[32];
    std::snprintf(buf, sizeof buf, "%.*f", decimals, hz / 1e6);
    return buf;
}

void draw_band_strip(ImDrawList* dl, const Geometry& g, const Mapper& map, const Settings& s, const Palette& p) {
    dl->AddRectFilled(ImVec2(g.left, g.strip_top), ImVec2(g.right, g.strip_bot), p.panel);
    const double f_lo = map.x_to_hz(g.left), f_hi = map.x_to_hz(g.right);
    for (const Band& b : all_bands()) {
        if (b.needs_direct_sampling != (s.direct_sampling != DirectSampling::Off)) continue;
        if (static_cast<double>(b.hi) < f_lo || static_cast<double>(b.lo) > f_hi) continue;
        const float x0 = std::max(g.left, map.hz_to_x(static_cast<double>(b.lo)));
        const float x1 = std::min(g.right, map.hz_to_x(static_cast<double>(b.hi)));
        const float y0 = g.strip_top + 2, y1 = g.strip_top + (g.strip_bot - g.strip_top) * 0.42f;
        dl->AddRectFilled(ImVec2(x0, y0), ImVec2(x1, y1), rgb(b.rgb, 170), 2.0f);
        const ImVec2 ts = ImGui::CalcTextSize(b.name.data(), b.name.data() + b.name.size());
        if (x1 - x0 > ts.x + 8) {
            dl->AddText(ImGui::GetFont(), ImGui::GetFontSize() * 0.8f, ImVec2(x0 + 4, y1), rgb(b.rgb), b.name.data(),
                        b.name.data() + b.name.size());
        }
    }
}

void draw_flags(ImDrawList* dl, const Geometry& g, const Mapper& map, const std::vector<Bookmark>& bms) {
    for (const Bookmark& b : bms) {
        const float x = map.hz_to_x(static_cast<double>(b.freq));
        if (x < g.left || x > g.right) continue;
        const ImU32 c = rgb(group_color(b.group));
        const float y = g.strip_bot;
        dl->AddLine(ImVec2(x, g.strip_top + 4), ImVec2(x, g.spec_bot), with_alpha(c, 70), 1.0f);
        dl->AddTriangleFilled(ImVec2(x - 5, y - 9), ImVec2(x + 5, y - 9), ImVec2(x, y), c);
    }
}

void draw_grid(ImDrawList* dl, const Geometry& g, const Mapper& map, const Settings& s, const Palette& p, float fh) {
    dl->AddRectFilled(ImVec2(g.left, g.spec_top), ImVec2(g.right, g.spec_bot), p.plot_bg);
    const double f_lo = map.x_to_hz(g.left), f_hi = map.x_to_hz(g.right);
    const auto fticks = nice_ticks(f_lo, f_hi, std::max(2, static_cast<int>((g.right - g.left) / (fh * 7.5f))));
    const double step = fticks.size() > 1 ? fticks[1] - fticks[0] : 1e6;
    for (const double f : fticks) {
        const float x = map.hz_to_x(f);
        dl->AddLine(ImVec2(x, g.spec_top), ImVec2(x, g.spec_bot), p.grid);
        dl->AddLine(ImVec2(x, g.axis_top), ImVec2(x, g.axis_top + fh * 0.35f), p.grid_strong);
        const std::string label = axis_label(f, step);
        const ImVec2 ts = ImGui::CalcTextSize(label.c_str());
        // Skip a label that would run past either edge rather than cut it off.
        if (x - ts.x * 0.5f < g.left || x + ts.x * 0.5f > g.right) continue;
        dl->AddText(ImVec2(x - ts.x * 0.5f, g.axis_top + fh * 0.35f), p.axis_text, label.c_str());
    }
    dl->AddText(ImVec2(g.left - fh * 3.1f, g.axis_top + fh * 0.35f), p.text_faint, "MHz");
    const float span = s.db_top - s.db_bottom;
    const auto dticks = nice_ticks(s.db_bottom, s.db_top, std::max(2, static_cast<int>((g.spec_bot - g.spec_top) / (fh * 2.0f))));
    for (const double d : dticks) {
        const float y = g.spec_top + (s.db_top - static_cast<float>(d)) / span * (g.spec_bot - g.spec_top);
        dl->AddLine(ImVec2(g.left, y), ImVec2(g.right, y), p.grid);
        char buf[16];
        std::snprintf(buf, sizeof buf, "%.0f", d);
        const ImVec2 ts = ImGui::CalcTextSize(buf);
        dl->AddText(ImVec2(g.left - ts.x - fh * 0.4f, y - ts.y * 0.5f), p.axis_text, buf);
    }
    dl->AddText(ImVec2(g.left - fh * 3.1f, g.strip_top), p.text_faint, "dBFS");
}

float y_of(const Geometry& g, const Settings& s, float db) {
    const float t = std::clamp((s.db_top - db) / std::max(1.0f, s.db_top - s.db_bottom), 0.0f, 1.0f);
    return g.spec_top + t * (g.spec_bot - g.spec_top);
}

void draw_curve(ImDrawList* dl, const Geometry& g, const Settings& s, std::span<const float> frame, const View& v,
                ImU32 line, ImU32 fill_top, ImU32 fill_bottom, bool fill) {
    if (frame.empty()) return;
    const int cols = std::max(2, static_cast<int>(g.right - g.left));
    const auto n = static_cast<double>(frame.size());
    const auto c = reduce_to_columns(frame, v.lo * n, v.hi * n, cols);
    std::vector<ImVec2> pts(c.size());
    for (std::size_t i = 0; i < c.size(); ++i) {
        const float x = g.left + (g.right - g.left) * static_cast<float>(i) / static_cast<float>(c.size() - 1);
        pts[i] = ImVec2(x, y_of(g, s, c[i]));
    }
    if (fill) {
        for (std::size_t i = 0; i + 1 < pts.size(); ++i) {
            dl->AddRectFilledMultiColor(ImVec2(pts[i].x, std::min(pts[i].y, pts[i + 1].y)), ImVec2(pts[i + 1].x, g.spec_bot),
                                        fill_top, fill_top, fill_bottom, fill_bottom);
        }
    }
    dl->AddPolyline(pts.data(), static_cast<int>(pts.size()), line, 0, 1.6f);
}

void draw_waterfall(ImDrawList* dl, const Geometry& g, const View& v, const WaterfallTexture& wf, const Settings& s,
                    const Palette& p, float fh) {
    dl->AddRectFilled(ImVec2(g.left, g.wf_top), ImVec2(g.right, g.wf_bot), rgb(0x000000));
    if (wf.texture() != 0 && wf.head() >= 0) {
        const float k = static_cast<float>(wf.height());
        const float row_px = (g.wf_bot - g.wf_top) / k;
        const float h = static_cast<float>(wf.head());
        const ImTextureRef tex(static_cast<ImTextureID>(wf.texture()));
        const auto u0 = static_cast<float>(v.lo), u1 = static_cast<float>(v.hi);
        dl->AddImage(tex, ImVec2(g.left, g.wf_top), ImVec2(g.right, g.wf_top + (h + 1) * row_px), ImVec2(u0, (h + 1) / k),
                     ImVec2(u1, 0.0f));
        dl->AddImage(tex, ImVec2(g.left, g.wf_top + (h + 1) * row_px), ImVec2(g.right, g.wf_bot), ImVec2(u0, 1.0f),
                     ImVec2(u1, (h + 1) / k));
    }
    // Colormap legend in the left margin, strongest at the top.
    const float bx0 = g.left - fh * 1.3f, bx1 = g.left - fh * 0.5f;
    const int steps = 32;
    for (int i = 0; i < steps; ++i) {
        const float t0 = static_cast<float>(i) / steps;
        const float y0 = g.wf_top + (g.wf_bot - g.wf_top) * t0;
        const float y1 = g.wf_top + (g.wf_bot - g.wf_top) * (t0 + 1.0f / steps);
        dl->AddRectFilled(ImVec2(bx0, y0), ImVec2(bx1, y1), colormap_rgba(s.colormap, 1.0f - t0 - 0.5f / steps));
    }
    dl->AddRect(ImVec2(bx0, g.wf_top), ImVec2(bx1, g.wf_bot), p.border);
    char top[16], bot[16];
    std::snprintf(top, sizeof top, "%.0f", s.db_top);
    std::snprintf(bot, sizeof bot, "%.0f", s.db_bottom);
    const float small = fh * 0.78f;
    dl->AddText(ImGui::GetFont(), small, ImVec2(bx0 - fh * 1.9f, g.wf_top), p.axis_text, top);
    dl->AddText(ImGui::GetFont(), small, ImVec2(bx0 - fh * 1.9f, g.wf_bot - small), p.axis_text, bot);
}

void draw_passband(ImDrawList* dl, const Geometry& g, const Mapper& map, const Settings& s) {
    const auto [lo, hi] = passband_edges(s.mode, s.bandwidth_hz);
    const auto vfo = static_cast<double>(s.vfo_hz);
    const float x0 = map.hz_to_x(vfo + lo), x1 = map.hz_to_x(vfo + hi), xc = map.hz_to_x(vfo);
    const ImU32 c = mode_color(s.mode, 255);
    const float l = std::clamp(x0, g.left, g.right), r = std::clamp(x1, g.left, g.right);
    if (r > l) {
        dl->AddRectFilled(ImVec2(l, g.spec_top), ImVec2(r, g.spec_bot), with_alpha(c, 46));
        dl->AddRectFilled(ImVec2(l, g.wf_top), ImVec2(r, g.wf_bot), with_alpha(c, 30));
    }
    for (const float x : {x0, x1}) {
        if (x < g.left || x > g.right) continue;
        dl->AddLine(ImVec2(x, g.spec_top), ImVec2(x, g.wf_bot), with_alpha(c, 150), 1.0f);
        dl->AddRectFilled(ImVec2(x - 3, g.spec_top + 4), ImVec2(x + 3, g.spec_top + 22), c, 2.0f);
    }
    if (xc >= g.left && xc <= g.right) {
        // Kept see-through so a narrow signal under the VFO stays visible.
        dl->AddLine(ImVec2(xc, g.spec_top), ImVec2(xc, g.wf_bot), with_alpha(c, 150), 1.2f);
        dl->AddTriangleFilled(ImVec2(xc - 6, g.spec_top), ImVec2(xc + 6, g.spec_top), ImVec2(xc, g.spec_top + 8), c);
    }
}

void draw_hover(ImDrawList* dl, const Geometry& g, const Mapper& map, std::span<const float> frame, const FrameModel& m,
                const Palette& p, float mx, float my) {
    dl->AddLine(ImVec2(mx, g.spec_top), ImVec2(mx, g.wf_bot), with_alpha(p.text, 90), 1.0f);
    const double f = map.x_to_hz(mx);
    char buf[96];
    float level = kFloorDb;
    if (!frame.empty()) {
        const double frac = (f - static_cast<double>(map.center)) / static_cast<double>(map.rate) + 0.5;
        const auto i = static_cast<std::size_t>(std::clamp(frac * static_cast<double>(frame.size()), 0.0,
                                                           static_cast<double>(frame.size() - 1)));
        level = frame[i];
    }
    const Bookmark* b = bookmark_near(m.bookmarks, f, map.hz_per_px() * 6.0);
    std::snprintf(buf, sizeof buf, "%s   %.1f dBFS%s%s", format_mhz(static_cast<Hz>(std::llround(f))).c_str(), level,
                  b ? "   " : "", b ? b->name.c_str() : "");
    const char* hint = ImGui::GetIO().KeyShift ? "Shift held: tunes exactly here" : "Click to tune to the Step, hold Shift for exact";
    const ImVec2 t1 = ImGui::CalcTextSize(buf);
    const float hs = ImGui::GetFontSize() * 0.8f;
    const ImVec2 t2 = ImGui::GetFont()->CalcTextSizeA(hs, 1e9f, 0.0f, hint);
    const ImVec2 ts(std::max(t1.x, t2.x), t1.y + t2.y + 2.0f);
    float bx = mx + 12;
    if (bx + ts.x + 12 > g.right) bx = mx - ts.x - 22;
    const float by = std::clamp(my - ts.y - 14, g.spec_top + 4, g.wf_bot - ts.y - 10);
    dl->AddRectFilled(ImVec2(bx, by), ImVec2(bx + ts.x + 12, by + ts.y + 8), with_alpha(p.card, 235), 5.0f);
    dl->AddRect(ImVec2(bx, by), ImVec2(bx + ts.x + 12, by + ts.y + 8), p.border, 5.0f);
    dl->AddText(ImVec2(bx + 6, by + 4), p.text, buf);
    dl->AddText(ImGui::GetFont(), hs, ImVec2(bx + 6, by + 4 + t1.y + 2.0f), p.text_dim, hint);
}

/// Handle the mouse over the plot: click to tune, drag the VFO or an edge, wheel zoom, right-drag pan.
void handle_mouse(const Geometry& g, const Mapper& map, const FrameModel& m, Settings& s, UiState& ui) {
    const ImGuiIO& io = ImGui::GetIO();
    const float mx = io.MousePos.x;
    const bool snap = !io.KeyShift;  // Shift places the VFO exactly, off the Step grid
    const auto [lo, hi] = passband_edges(s.mode, s.bandwidth_hz);
    const auto vfo = static_cast<double>(s.vfo_hz);
    const float x0 = map.hz_to_x(vfo + lo), x1 = map.hz_to_x(vfo + hi);
    const bool hovered = ImGui::IsItemHovered();
    if (hovered && io.MouseWheel != 0.0f) {
        const float a = (mx - g.left) / (g.right - g.left);
        const double min_width = 1024.0 / static_cast<double>(std::max(1024, s.fft_size)) / 16.0;
        ui.view = view_zoom(ui.view, a, std::pow(1.25, io.MouseWheel), min_width);
    }
    if (hovered && ImGui::IsMouseDoubleClicked(ImGuiMouseButton_Left)) ui.view = View{};
    if (hovered && ImGui::IsMouseClicked(ImGuiMouseButton_Left)) {
        ui.drag_start_x = mx;
        ui.drag_start_vfo = s.vfo_hz;
        ui.drag_start_bw = s.bandwidth_hz;
        const float grab = 6.0f;
        if (io.MousePos.y < g.strip_bot) {
            ui.drag = 0;
            if (const Bookmark* b = bookmark_near(m.bookmarks, map.x_to_hz(mx), map.hz_per_px() * 6.0)) s = apply_bookmark(s, *b);
        } else if (std::fabs(mx - x0) < grab && s.mode != Mode::USB) {
            ui.drag = 2;
        } else if (std::fabs(mx - x1) < grab && s.mode != Mode::LSB) {
            ui.drag = 3;
        } else if (mx > x0 && mx < x1) {
            ui.drag = 1;
        } else {
            const Hz f = place_on_step(static_cast<Hz>(std::llround(map.x_to_hz(mx))), s.step_hz, snap);
            s = tune(s, f);
            ui.drag = 1;
            ui.drag_start_vfo = s.vfo_hz;
        }
    }
    if (hovered && ImGui::IsMouseClicked(ImGuiMouseButton_Right)) {
        ui.drag = 4;
        ui.drag_start_x = mx;
        ui.drag_start_view = ui.view;
    }
    if (ui.drag != 0 && !ImGui::IsMouseDown(ImGuiMouseButton_Left) && !ImGui::IsMouseDown(ImGuiMouseButton_Right)) ui.drag = 0;
    const double dhz = (mx - ui.drag_start_x) * map.hz_per_px();
    switch (ui.drag) {
        case 1:
            if (std::fabs(mx - ui.drag_start_x) > 1.0f) {
                s = tune(s, place_on_step(ui.drag_start_vfo + static_cast<Hz>(std::llround(dhz)), s.step_hz, snap));
            }
            break;
        case 2:
        case 3: {
            const double f = map.x_to_hz(mx) - vfo;
            Hz bw = 0;
            if (s.mode == Mode::USB) bw = static_cast<Hz>(f);
            else if (s.mode == Mode::LSB) bw = static_cast<Hz>(-f);
            else bw = static_cast<Hz>(2.0 * std::fabs(f));
            s.bandwidth_hz = clamp_bandwidth(s.mode, bw);
            break;
        }
        case 4: ui.view = view_pan(ui.drag_start_view, -(mx - ui.drag_start_x) / (g.right - g.left)); break;
        default: break;
    }
    if (hovered && (ImGui::IsKeyPressed(ImGuiKey_LeftArrow) || ImGui::IsKeyPressed(ImGuiKey_RightArrow))) {
        const Hz dir = ImGui::IsKeyPressed(ImGuiKey_RightArrow) ? 1 : -1;
        s = tune(s, s.vfo_hz + dir * s.step_hz);
    }
    // Keep the VFO on screen when it is dragged or stepped past the edge of a zoomed View.
    const float xv = map.hz_to_x(static_cast<double>(s.vfo_hz));
    if ((xv < g.left || xv > g.right) && ui.drag == 0) {
        ui.view = view_center_on(ui.view, map.center, map.rate, static_cast<double>(s.vfo_hz));
    }
}

}  // namespace

Settings apply_bookmark(Settings s, const Bookmark& b) {
    s.mode = b.mode;
    s.bandwidth_hz = clamp_bandwidth(b.mode, b.bandwidth);
    return tune(std::move(s), b.freq);
}

void draw_spectrum_area(const FrameModel& m, Settings& s, UiState& ui, const WaterfallTexture& wf, const Palette& p,
                        ImVec2 size) {
    const float fh = ImGui::GetFontSize();
    const ImVec2 pos = ImGui::GetCursorScreenPos();
    const Geometry g = layout(pos, size, fh);
    ImDrawList* dl = ImGui::GetWindowDrawList();
    const bool have = !m.snap.spectrum.empty() && m.snap.spectrum_rate > 0;
    const Mapper map{ui.view, have ? m.snap.spectrum_center : s.center_hz, have ? m.snap.spectrum_rate : s.sample_rate_hz,
                     g.left, g.right - g.left};

    ImGui::SetCursorScreenPos(ImVec2(g.left, g.strip_top));
    ImGui::InvisibleButton("##plot", ImVec2(g.right - g.left, g.wf_bot - g.strip_top),
                           ImGuiButtonFlags_MouseButtonLeft | ImGuiButtonFlags_MouseButtonRight);
    const bool hovered = ImGui::IsItemHovered();
    if (hovered) ImGui::SetItemKeyOwner(ImGuiKey_MouseWheelY);
    handle_mouse(g, map, m, s, ui);
    if (ui.request_auto_range && have) {
        const float floor = noise_floor_db(m.snap.spectrum, 0.2f);
        const float peak = *std::max_element(m.snap.spectrum.begin(), m.snap.spectrum.end());
        s.db_bottom = std::floor((floor - 10.0f) / 5.0f) * 5.0f;
        s.db_top = std::max(s.db_bottom + 20.0f, std::ceil((peak + 10.0f) / 5.0f) * 5.0f);
        ui.request_auto_range = false;
    }

    dl->PushClipRect(ImVec2(pos.x, pos.y), ImVec2(pos.x + size.x, pos.y + size.y), true);
    draw_band_strip(dl, g, map, s, p);
    draw_grid(dl, g, map, s, p, fh);
    dl->PushClipRect(ImVec2(g.left, g.strip_top), ImVec2(g.right, g.wf_bot), true);
    draw_waterfall(dl, g, ui.view, wf, s, p, fh);
    if (have) {
        draw_curve(dl, g, s, m.snap.spectrum, ui.view, p.curve, p.curve_fill_top, p.curve_fill_bottom, true);
        if (s.peak_hold) draw_curve(dl, g, s, m.snap.peak, ui.view, p.peak, 0, 0, false);
        const float ny = y_of(g, s, m.snap.meter.floor_db);
        for (float x = g.left; x < g.right; x += 12.0f) dl->AddLine(ImVec2(x, ny), ImVec2(std::min(x + 6.0f, g.right), ny), p.noise_line);
    } else {
        const char* msg = m.snap.status == DeviceStatus::Error ? m.snap.status_text.c_str() : "Press Start to see the spectrum";
        const ImVec2 ts = ImGui::CalcTextSize(msg);
        dl->AddText(ImVec2((g.left + g.right - ts.x) * 0.5f, (g.spec_top + g.spec_bot - ts.y) * 0.5f), p.text_dim, msg);
    }
    draw_passband(dl, g, map, s);
    draw_flags(dl, g, map, m.bookmarks);
    if (hovered && ui.drag == 0 && ImGui::GetIO().MousePos.y > g.spec_top) {
        draw_hover(dl, g, map, m.snap.spectrum, m, p, ImGui::GetIO().MousePos.x, ImGui::GetIO().MousePos.y);
    }
    dl->PopClipRect();
    // Zoom bar: shows which part of the full Sample Rate is in view.
    if (ui.view.hi - ui.view.lo < 0.999) {
        const float zx0 = g.left + (g.right - g.left) * static_cast<float>(ui.view.lo);
        const float zx1 = g.left + (g.right - g.left) * static_cast<float>(ui.view.hi);
        dl->AddRectFilled(ImVec2(g.left, g.axis_bot - 4), ImVec2(g.right, g.axis_bot - 1), p.grid);
        dl->AddRectFilled(ImVec2(zx0, g.axis_bot - 4), ImVec2(zx1, g.axis_bot - 1), p.accent);
    }
    if (hovered && ui.drag == 0) {
        const float mx = ImGui::GetIO().MousePos.x;
        const auto [lo, hi] = passband_edges(s.mode, s.bandwidth_hz);
        const float x0 = map.hz_to_x(static_cast<double>(s.vfo_hz) + lo), x1 = map.hz_to_x(static_cast<double>(s.vfo_hz) + hi);
        if (std::fabs(mx - x0) < 6 || std::fabs(mx - x1) < 6) ImGui::SetMouseCursor(ImGuiMouseCursor_ResizeEW);
        else if (mx > x0 && mx < x1) ImGui::SetMouseCursor(ImGuiMouseCursor_Hand);
    }
    dl->PopClipRect();
}

}  // namespace aerial::ui
