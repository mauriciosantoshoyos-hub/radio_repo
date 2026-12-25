#include "theme.hpp"

namespace aerial::ui {

ImU32 rgb(std::uint32_t c, int alpha) {
    return IM_COL32((c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF, alpha);
}

Palette palette_for(Theme theme) {
    if (theme == Theme::Dark) {
        return Palette{
            rgb(0x0E1117), rgb(0x141922), rgb(0x1A202B), rgb(0x202837), rgb(0x2B3445), rgb(0xE8ECF2), rgb(0x9AA4B5),
            rgb(0x5D6778), rgb(0x0A0D12), rgb(0x1C2330), rgb(0x2C3647), rgb(0x8A95A8), rgb(0x3DD9F5), rgb(0x3DD9F5, 90),
            rgb(0x3DD9F5, 6), rgb(0xFFC24B), rgb(0x9AA4B5, 160), rgb(0x2FD07A), rgb(0xFFB020), rgb(0xFF5A5F),
            rgb(0x6EA8FE), rgb(0x3DD9F5), rgb(0xF4F7FB), rgb(0x3A4456), rgb(0x3DD9F5), true};
    }
    return Palette{
        rgb(0xEEF1F5), rgb(0xF7F8FA), rgb(0xFFFFFF), rgb(0xF2F4F8), rgb(0xD5DBE5), rgb(0x18202C), rgb(0x5B6678),
        rgb(0x9AA3B2), rgb(0xFFFFFF), rgb(0xE9EDF3), rgb(0xCDD4DF), rgb(0x5B6678), rgb(0x0B6FD6), rgb(0x0B6FD6, 70),
        rgb(0x0B6FD6, 5), rgb(0xD9822B), rgb(0x5B6678, 150), rgb(0x1E9E5A), rgb(0xC77700), rgb(0xD93A3F),
        rgb(0x2F6FD0), rgb(0x0B6FD6), rgb(0x111821), rgb(0xC5CCD8), rgb(0x0B6FD6), false};
}

ImU32 mode_color(Mode mode, int alpha) {
    switch (mode) {
        case Mode::WFM: return rgb(0xFF4F8B, alpha);
        case Mode::NFM: return rgb(0x2FD07A, alpha);
        case Mode::AM: return rgb(0x4FA3FF, alpha);
        case Mode::USB: return rgb(0xFFB020, alpha);
        case Mode::LSB: return rgb(0xFF7A3D, alpha);
        case Mode::CW: return rgb(0xB67CFF, alpha);
    }
    return rgb(0xFF4F8B, alpha);
}

float points_to_pixels(int pt) { return static_cast<float>(pt) * 96.0f / 72.0f; }

ImGuiStyle make_style(Theme theme, float dpi_scale) {
    const Palette p = palette_for(theme);
    ImGuiStyle s;
    if (p.dark) ImGui::StyleColorsDark(&s);
    else ImGui::StyleColorsLight(&s);
    s.WindowRounding = 0.0f;
    s.ChildRounding = 8.0f;
    s.FrameRounding = 6.0f;
    s.PopupRounding = 8.0f;
    s.GrabRounding = 6.0f;
    s.TabRounding = 6.0f;
    s.ScrollbarRounding = 8.0f;
    s.WindowPadding = ImVec2(12, 12);
    s.FramePadding = ImVec2(9, 5);
    s.ItemSpacing = ImVec2(8, 7);
    s.ItemInnerSpacing = ImVec2(6, 5);
    s.ScrollbarSize = 12.0f;
    s.GrabMinSize = 12.0f;
    s.WindowBorderSize = 0.0f;
    s.ChildBorderSize = 1.0f;
    s.FrameBorderSize = p.dark ? 0.0f : 1.0f;
    const auto v = [](ImU32 c) { return ImGui::ColorConvertU32ToFloat4(c); };
    const auto accent = [&](int a) { return v(p.dark ? rgb(0x3DD9F5, a) : rgb(0x0B6FD6, a)); };
    ImVec4* c = s.Colors;
    c[ImGuiCol_WindowBg] = v(p.bg);
    c[ImGuiCol_ChildBg] = v(p.panel);
    c[ImGuiCol_PopupBg] = v(p.card);
    c[ImGuiCol_Border] = v(p.border);
    c[ImGuiCol_Text] = v(p.text);
    c[ImGuiCol_TextDisabled] = v(p.text_faint);
    c[ImGuiCol_FrameBg] = v(p.dark ? rgb(0x232B3A) : rgb(0xF3F5F9));
    c[ImGuiCol_FrameBgHovered] = v(p.dark ? rgb(0x2B3546) : rgb(0xE8EDF5));
    c[ImGuiCol_FrameBgActive] = v(p.dark ? rgb(0x334056) : rgb(0xDDE5F0));
    c[ImGuiCol_Button] = v(p.dark ? rgb(0x262F3F) : rgb(0xEDF0F5));
    c[ImGuiCol_ButtonHovered] = v(p.dark ? rgb(0x30394C) : rgb(0xE1E7F0));
    c[ImGuiCol_ButtonActive] = accent(120);
    c[ImGuiCol_Header] = accent(40);
    c[ImGuiCol_HeaderHovered] = accent(70);
    c[ImGuiCol_HeaderActive] = accent(100);
    c[ImGuiCol_CheckMark] = accent(255);
    c[ImGuiCol_SliderGrab] = accent(220);
    c[ImGuiCol_SliderGrabActive] = accent(255);
    c[ImGuiCol_Separator] = v(p.border);
    c[ImGuiCol_SeparatorHovered] = accent(160);
    c[ImGuiCol_SeparatorActive] = accent(255);
    c[ImGuiCol_ScrollbarBg] = v(p.panel);
    c[ImGuiCol_ScrollbarGrab] = v(p.border);
    c[ImGuiCol_TableHeaderBg] = v(p.card_header);
    c[ImGuiCol_TableRowBgAlt] = v(p.dark ? rgb(0xFFFFFF, 8) : rgb(0x000000, 6));
    c[ImGuiCol_TextSelectedBg] = accent(90);
    c[ImGuiCol_NavHighlight] = accent(200);
    s.ScaleAllSizes(dpi_scale);
    return s;
}

}  // namespace aerial::ui
