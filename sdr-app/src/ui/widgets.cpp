#include "widgets.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>

#include "freq.hpp"

namespace aerial::ui {

namespace {

ImU32 lighten(ImU32 c, float amount) {
    ImVec4 v = ImGui::ColorConvertU32ToFloat4(c);
    v.x += (1.0f - v.x) * amount;
    v.y += (1.0f - v.y) * amount;
    v.z += (1.0f - v.z) * amount;
    return ImGui::ColorConvertFloat4ToU32(v);
}

ImU32 with_alpha(ImU32 c, int alpha) { return (c & 0x00FFFFFFu) | (static_cast<ImU32>(alpha) << 24); }

}  // namespace

void draw_icon(ImDrawList* dl, Icon kind, ImVec2 c, float s, ImU32 col) {
    const float h = s * 0.5f;
    const float t = std::max(1.0f, s * 0.11f);
    switch (kind) {
        case Icon::Play:
            dl->AddTriangleFilled(ImVec2(c.x - h * 0.55f, c.y - h * 0.75f), ImVec2(c.x - h * 0.55f, c.y + h * 0.75f),
                                  ImVec2(c.x + h * 0.8f, c.y), col);
            break;
        case Icon::Stop:
            dl->AddRectFilled(ImVec2(c.x - h * 0.6f, c.y - h * 0.6f), ImVec2(c.x + h * 0.6f, c.y + h * 0.6f), col, s * 0.1f);
            break;
        case Icon::Record: dl->AddCircleFilled(c, h * 0.62f, col); break;
        case Icon::Plus:
            dl->AddLine(ImVec2(c.x - h * 0.6f, c.y), ImVec2(c.x + h * 0.6f, c.y), col, t * 1.3f);
            dl->AddLine(ImVec2(c.x, c.y - h * 0.6f), ImVec2(c.x, c.y + h * 0.6f), col, t * 1.3f);
            break;
        case Icon::Minus: dl->AddLine(ImVec2(c.x - h * 0.6f, c.y), ImVec2(c.x + h * 0.6f, c.y), col, t * 1.3f); break;
        case Icon::Speaker:
        case Icon::SpeakerOff: {
            dl->AddRectFilled(ImVec2(c.x - h * 0.8f, c.y - h * 0.28f), ImVec2(c.x - h * 0.4f, c.y + h * 0.28f), col);
            dl->AddTriangleFilled(ImVec2(c.x - h * 0.45f, c.y - h * 0.28f), ImVec2(c.x + h * 0.05f, c.y - h * 0.7f),
                                  ImVec2(c.x + h * 0.05f, c.y + h * 0.7f), col);
            dl->AddTriangleFilled(ImVec2(c.x - h * 0.45f, c.y + h * 0.28f), ImVec2(c.x - h * 0.45f, c.y - h * 0.28f),
                                  ImVec2(c.x + h * 0.05f, c.y + h * 0.7f), col);
            if (kind == Icon::Speaker) {
                dl->PathArcTo(ImVec2(c.x + h * 0.05f, c.y), h * 0.45f, -0.9f, 0.9f, 10);
                dl->PathStroke(col, 0, t);
                dl->PathArcTo(ImVec2(c.x + h * 0.05f, c.y), h * 0.8f, -0.9f, 0.9f, 12);
                dl->PathStroke(col, 0, t);
            } else {
                dl->AddLine(ImVec2(c.x + h * 0.3f, c.y - h * 0.35f), ImVec2(c.x + h * 0.85f, c.y + h * 0.35f), col, t);
                dl->AddLine(ImVec2(c.x + h * 0.3f, c.y + h * 0.35f), ImVec2(c.x + h * 0.85f, c.y - h * 0.35f), col, t);
            }
            break;
        }
        case Icon::Folder:
            dl->AddRectFilled(ImVec2(c.x - h * 0.8f, c.y - h * 0.55f), ImVec2(c.x - h * 0.1f, c.y - h * 0.3f), col, 1.0f);
            dl->AddRectFilled(ImVec2(c.x - h * 0.8f, c.y - h * 0.35f), ImVec2(c.x + h * 0.8f, c.y + h * 0.6f), col, 2.0f);
            break;
        case Icon::Search:
            dl->AddCircle(ImVec2(c.x - h * 0.15f, c.y - h * 0.15f), h * 0.45f, col, 16, t);
            dl->AddLine(ImVec2(c.x + h * 0.18f, c.y + h * 0.18f), ImVec2(c.x + h * 0.7f, c.y + h * 0.7f), col, t * 1.4f);
            break;
        case Icon::Scan:
            dl->AddCircle(c, h * 0.7f, col, 20, t);
            dl->AddLine(c, ImVec2(c.x + h * 0.5f, c.y - h * 0.5f), col, t);
            dl->AddCircleFilled(c, t * 1.2f, col);
            break;
        case Icon::Skip:
            dl->AddTriangleFilled(ImVec2(c.x - h * 0.6f, c.y - h * 0.6f), ImVec2(c.x - h * 0.6f, c.y + h * 0.6f),
                                  ImVec2(c.x + h * 0.3f, c.y), col);
            dl->AddRectFilled(ImVec2(c.x + h * 0.35f, c.y - h * 0.6f), ImVec2(c.x + h * 0.6f, c.y + h * 0.6f), col);
            break;
        case Icon::Lock:
            dl->AddRectFilled(ImVec2(c.x - h * 0.55f, c.y - h * 0.05f), ImVec2(c.x + h * 0.55f, c.y + h * 0.65f), col, 2.0f);
            dl->PathArcTo(ImVec2(c.x, c.y - h * 0.1f), h * 0.35f, 3.14159f, 6.28318f, 12);
            dl->PathStroke(col, 0, t * 1.2f);
            break;
    }
}

void pill(const char* text, ImU32 color, bool filled, const Palette& p) {
    ImDrawList* dl = ImGui::GetWindowDrawList();
    const ImVec2 ts = ImGui::CalcTextSize(text);
    const float fh = ImGui::GetFontSize();
    const ImVec2 size(ts.x + fh * 1.6f, fh * 1.45f);
    const ImVec2 pos = ImGui::GetCursorScreenPos();
    ImGui::Dummy(size);
    const ImVec2 end(pos.x + size.x, pos.y + size.y);
    if (filled) dl->AddRectFilled(pos, end, with_alpha(color, 60), size.y * 0.5f);
    dl->AddRect(pos, end, with_alpha(color, filled ? 255 : 120), size.y * 0.5f, 0, 1.2f);
    dl->AddCircleFilled(ImVec2(pos.x + fh * 0.62f, pos.y + size.y * 0.5f), fh * 0.22f, filled ? color : with_alpha(color, 150));
    dl->AddText(ImVec2(pos.x + fh * 1.05f, pos.y + (size.y - ts.y) * 0.5f), filled ? p.text : p.text_dim, text);
}

bool icon_button(const char* id, Icon icon, const char* label, ImU32 fill, ImU32 text_color, ImVec2 size) {
    const float fh = ImGui::GetFontSize();
    const ImVec2 ts = ImGui::CalcTextSize(label, nullptr, true);
    const float icon_s = fh * 1.05f;
    const bool has_label = ts.x > 0.0f;
    ImVec2 sz = size;
    if (sz.x < 0) sz.x = ImGui::GetContentRegionAvail().x;  // -1 means fill the row, as in Dear ImGui
    if (sz.x == 0) sz.x = icon_s + (has_label ? ts.x + fh * 1.4f : fh * 0.9f);
    if (sz.y <= 0) sz.y = ImGui::GetFrameHeight();
    const ImVec2 pos = ImGui::GetCursorScreenPos();
    const bool clicked = ImGui::InvisibleButton(id, sz);
    const bool hovered = ImGui::IsItemHovered();
    const bool held = ImGui::IsItemActive();
    ImDrawList* dl = ImGui::GetWindowDrawList();
    const ImU32 bg = held ? lighten(fill, 0.25f) : (hovered ? lighten(fill, 0.12f) : fill);
    dl->AddRectFilled(pos, ImVec2(pos.x + sz.x, pos.y + sz.y), bg, ImGui::GetStyle().FrameRounding);
    const float content = icon_s + (has_label ? fh * 0.4f + ts.x : 0.0f);
    const float x0 = pos.x + (sz.x - content) * 0.5f;
    draw_icon(dl, icon, ImVec2(x0 + icon_s * 0.5f, pos.y + sz.y * 0.5f), icon_s, text_color);
    if (has_label) dl->AddText(ImVec2(x0 + icon_s + fh * 0.4f, pos.y + (sz.y - ts.y) * 0.5f), text_color, label);
    return clicked;
}

bool chip(const char* label, bool on, ImU32 color, const Palette& p, float min_width) {
    const float fh = ImGui::GetFontSize();
    const ImVec2 ts = ImGui::CalcTextSize(label, nullptr, true);
    const ImVec2 sz(std::max(min_width, ts.x + fh * 1.3f), ImGui::GetFrameHeight());
    const ImVec2 pos = ImGui::GetCursorScreenPos();
    const bool clicked = ImGui::InvisibleButton(label, sz);
    const bool hovered = ImGui::IsItemHovered();
    ImDrawList* dl = ImGui::GetWindowDrawList();
    const ImVec2 end(pos.x + sz.x, pos.y + sz.y);
    const float r = ImGui::GetStyle().FrameRounding;
    if (on) {
        dl->AddRectFilled(pos, end, color, r);
        dl->AddText(ImVec2(pos.x + (sz.x - ts.x) * 0.5f, pos.y + (sz.y - ts.y) * 0.5f), IM_COL32(12, 14, 18, 255), label);
    } else {
        dl->AddRectFilled(pos, end, hovered ? with_alpha(color, 50) : with_alpha(color, 22), r);
        dl->AddRect(pos, end, with_alpha(color, hovered ? 230 : 140), r, 0, 1.2f);
        dl->AddText(ImVec2(pos.x + (sz.x - ts.x) * 0.5f, pos.y + (sz.y - ts.y) * 0.5f), hovered ? p.text : p.text_dim, label);
    }
    return clicked;
}

bool card_begin(const char* title, ImU32 accent, const Palette& p, bool open_by_default) {
    ImGui::PushStyleColor(ImGuiCol_Header, p.card_header);
    ImGui::PushStyleColor(ImGuiCol_HeaderHovered, lighten(p.card_header, p.dark ? 0.06f : 0.0f));
    ImGui::PushStyleColor(ImGuiCol_HeaderActive, p.card_header);
    ImGui::PushStyleVar(ImGuiStyleVar_FramePadding, ImVec2(ImGui::GetFontSize() * 1.1f, ImGui::GetFontSize() * 0.55f));
    const ImVec2 pos = ImGui::GetCursorScreenPos();
    const bool open = ImGui::CollapsingHeader(title, open_by_default ? ImGuiTreeNodeFlags_DefaultOpen : 0);
    const ImVec2 max = ImGui::GetItemRectMax();
    ImGui::GetWindowDrawList()->AddRectFilled(ImVec2(pos.x, pos.y), ImVec2(pos.x + ImGui::GetFontSize() * 0.28f, max.y),
                                              accent, 3.0f);
    ImGui::PopStyleVar();
    ImGui::PopStyleColor(3);
    if (open) {
        ImGui::Indent(ImGui::GetFontSize() * 0.6f);
        ImGui::Spacing();
    }
    return open;
}

void card_end() {
    ImGui::Unindent(ImGui::GetFontSize() * 0.6f);
    ImGui::Spacing();
    ImGui::Spacing();
}

Hz frequency_readout(const char* id, Hz hz, FreqRange range, ImFont* mono, float size_px, const Palette& p) {
    ImGui::PushID(id);
    ImGui::PushFont(mono, size_px);
    const auto digits = readout_digits(hz);
    int first_sig = 3;  // never dim the MHz units digit
    for (int i = 0; i < 3; ++i) {
        if (digits[static_cast<std::size_t>(i)] != 0) {
            first_sig = i;
            break;
        }
    }
    const ImVec2 dw = ImGui::CalcTextSize("0");
    const float sep_w = dw.x * 0.45f;
    ImDrawList* dl = ImGui::GetWindowDrawList();
    Hz result = hz;
    const ImGuiIO& io = ImGui::GetIO();
    const ImVec2 start = ImGui::GetCursorScreenPos();
    float x = start.x;
    for (int i = 0; i < kReadoutDigits; ++i) {
        ImGui::SetCursorScreenPos(ImVec2(x, start.y));
        ImGui::PushID(i);
        ImGui::InvisibleButton("d", ImVec2(dw.x, dw.y));
        const bool hovered = ImGui::IsItemHovered();
        if (hovered) {
            const int wheel = static_cast<int>(io.MouseWheel > 0 ? 1 : (io.MouseWheel < 0 ? -1 : 0));
            if (wheel != 0) result = step_digit(hz, i, wheel, range);
            if (ImGui::IsItemClicked(ImGuiMouseButton_Left)) {
                const bool upper = io.MousePos.y < start.y + dw.y * 0.5f;
                result = step_digit(hz, i, upper ? 1 : -1, range);
            }
            dl->AddRectFilled(ImVec2(x - 1, start.y), ImVec2(x + dw.x + 1, start.y + dw.y), with_alpha(p.accent, 28), 4.0f);
            dl->AddRectFilled(ImVec2(x + 2, start.y + dw.y - 3), ImVec2(x + dw.x - 2, start.y + dw.y - 1), p.accent);
            ImGui::PopFont();
            ImGui::SetTooltip("Wheel or click: top half +1, bottom half -1");
            ImGui::PushFont(mono, size_px);
        }
        ImGui::PopID();
        const char ch[2] = {static_cast<char>('0' + digits[static_cast<std::size_t>(i)]), 0};
        const ImU32 col = hovered ? p.digit_hover : (i < first_sig ? p.digit_dim : p.digit);
        dl->AddText(ImVec2(x, start.y), col, ch);
        x += dw.x;
        if (i == 0 || i == 3 || i == 6) {
            dl->AddText(ImVec2(x - dw.x * 0.27f, start.y), i < first_sig ? p.digit_dim : p.text_dim, ".");
            x += sep_w;
        }
    }
    ImGui::SetCursorScreenPos(start);
    ImGui::Dummy(ImVec2(x - start.x, dw.y));
    ImGui::PopFont();
    ImGui::PopID();
    return result;
}

void signal_meter(const Meter& meter, float squelch_db, float width, float height, const Palette& p) {
    ImDrawList* dl = ImGui::GetWindowDrawList();
    const ImVec2 pos = ImGui::GetCursorScreenPos();
    ImGui::Dummy(ImVec2(width, height));
    const auto x_of = [&](float db) { return pos.x + width * std::clamp((db + 120.0f) / 120.0f, 0.0f, 1.0f); };
    const ImVec2 end(pos.x + width, pos.y + height);
    const float r = height * 0.35f;
    dl->AddRectFilled(pos, end, p.dark ? rgb(0x0A0D12) : rgb(0xE4E9F0), r);
    const ImU32 col = meter.snr_db < 6.0f ? p.bad : (meter.snr_db < 15.0f ? p.warn : p.good);
    const float lx = x_of(meter.signal_dbfs);
    if (lx > pos.x + 1) dl->AddRectFilledMultiColor(pos, ImVec2(lx, end.y), with_alpha(col, 120), col, col, with_alpha(col, 120));
    for (int db = -110; db < 0; db += 10) {
        const float tx = x_of(static_cast<float>(db));
        dl->AddLine(ImVec2(tx, end.y - height * (db % 20 == 0 ? 0.45f : 0.25f)), ImVec2(tx, end.y), with_alpha(p.text_faint, 160));
    }
    const float nx = x_of(meter.noise_dbfs);
    dl->AddLine(ImVec2(nx, pos.y), ImVec2(nx, end.y), p.text_dim, 1.5f);
    if (squelch_db > -120.0f) {
        const float sx = x_of(squelch_db);
        dl->AddTriangleFilled(ImVec2(sx - height * 0.35f, pos.y - 1), ImVec2(sx + height * 0.35f, pos.y - 1), ImVec2(sx, pos.y + height * 0.4f), p.text);
        dl->AddLine(ImVec2(sx, pos.y), ImVec2(sx, end.y), p.text, 1.5f);
    }
    dl->AddRect(pos, end, p.border, r);
}

void help(const char* text) {
    if (ImGui::IsItemHovered(ImGuiHoveredFlags_DelayShort)) ImGui::SetTooltip("%s", text);
}

void dim_label(const char* text, const Palette& p) { ImGui::TextColored(ImGui::ColorConvertU32ToFloat4(p.text_dim), "%s", text); }

}  // namespace aerial::ui
