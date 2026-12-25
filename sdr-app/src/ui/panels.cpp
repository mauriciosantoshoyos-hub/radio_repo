#include "panels.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <set>
#include <string>

#include "bands.hpp"
#include "freq.hpp"
#include "modes.hpp"
#include "outputs.hpp"
#include "rds.hpp"
#include "spectrum_view.hpp"
#include "squelch.hpp"
#include "widgets.hpp"

namespace aerial::ui {

namespace {

constexpr std::uint32_t kSourceColor = 0x4FA3FF;
constexpr std::uint32_t kGainColor = 0xFFB020;
constexpr std::uint32_t kBandsColor = 0xFF4F8B;
constexpr std::uint32_t kRadioColor = 0x2FD07A;
constexpr std::uint32_t kDisplayColor = 0xB67CFF;
constexpr std::uint32_t kBookmarkColor = 0x26C6DA;
constexpr std::uint32_t kScanColor = 0xFF7A3D;
constexpr std::uint32_t kRecordColor = 0xFF5A5F;
constexpr std::uint32_t kAppearanceColor = 0x9AA4B5;

std::string rate_label(Hz r) {
    char buf[32];
    std::snprintf(buf, sizeof buf, "%.3g MS/s", static_cast<double>(r) / 1e6);
    return buf;
}

std::string size_label(std::uint64_t bytes) {
    char buf[32];
    if (bytes >= 1024ull * 1024 * 1024) std::snprintf(buf, sizeof buf, "%.2f GB", static_cast<double>(bytes) / (1024.0 * 1024 * 1024));
    else std::snprintf(buf, sizeof buf, "%.1f MB", static_cast<double>(bytes) / (1024.0 * 1024));
    return buf;
}

std::string time_label(double s) {
    char buf[32];
    const int t = static_cast<int>(s);
    std::snprintf(buf, sizeof buf, "%d:%02d:%02d", t / 3600, (t / 60) % 60, t % 60);
    return buf;
}

ImVec4 col(ImU32 c) { return ImGui::ColorConvertU32ToFloat4(c); }

/// A labeled row: dim label on the left, the control filling the rest.
void row_label(const char* label, const Palette& p, float label_w) {
    ImGui::AlignTextToFramePadding();
    dim_label(label, p);
    ImGui::SameLine(label_w);
    ImGui::SetNextItemWidth(-1);
}

const std::vector<Hz>& steps() {
    static const std::vector<Hz> kSteps{10,    100,   500,   1'000,  2'500,  5'000,   6'250,   8'333,  9'000,
                                        10'000, 12'500, 25'000, 50'000, 100'000, 200'000, 500'000, 1'000'000};
    return kSteps;
}

// ---------------------------------------------------------------- top bar

void start_button(const FrameModel& m, std::vector<Action>& out, const Palette& p, float h) {
    const bool running = m.snap.status == DeviceStatus::Streaming || m.snap.status == DeviceStatus::Starting;
    const float fh = ImGui::GetFontSize();
    if (running) {
        if (icon_button("##stop", Icon::Stop, "Stop", p.bad, IM_COL32_WHITE, ImVec2(fh * 6.5f, h))) out.push_back({ActionKind::Stop});
        help("Stop listening and release the Dongle");
    } else {
        if (icon_button("##start", Icon::Play, "Start", p.good, IM_COL32(8, 20, 12, 255), ImVec2(fh * 6.5f, h))) {
            out.push_back({ActionKind::Start});
        }
        help("Open the Device and start listening");
    }
}

void readout_group(Settings& s, const Fonts& f, const Palette& p) {
    const float fh = ImGui::GetFontSize();
    ImGui::BeginGroup();
    const Hz next = frequency_readout("vfo", s.vfo_hz, allowed_range(s.direct_sampling), f.mono, fh * 2.5f, p);
    if (next != s.vfo_hz) s = tune(s, next);
    const auto band = band_at(s.vfo_hz);
    if (band) pill(std::string(band->name).c_str(), rgb(band->rgb), true, p);
    else pill("No band", p.text_faint, false, p);
    ImGui::SameLine();
    ImGui::AlignTextToFramePadding();
    ImGui::TextColored(col(p.text_dim), "Center %s", format_mhz(s.center_hz).c_str());
    help("Center Frequency: where the Dongle's hardware is tuned, the middle of the Spectrum");
    ImGui::EndGroup();
}

void mode_group(Settings& s, const Palette& p) {
    const float fh = ImGui::GetFontSize();
    ImGui::BeginGroup();
    dim_label("MODE", p);
    for (const Mode md : kAllModes) {
        const std::string name(mode_name(md));
        if (chip(name.c_str(), s.mode == md, mode_color(md, 255), p, fh * 3.1f) && s.mode != md) s = with_mode(s, md);
        if (md != kAllModes.back()) ImGui::SameLine(0, fh * 0.3f);
    }
    ImGui::AlignTextToFramePadding();
    ImGui::TextColored(col(mode_color(s.mode, 255)), "Bandwidth %s", format_span(static_cast<double>(s.bandwidth_hz)).c_str());
    help("Drag the edges of the colored band on the Spectrum to change it");
    ImGui::SameLine();
    ImGui::TextColored(col(p.text_dim), "  Step %s", format_span(static_cast<double>(s.step_hz)).c_str());
    ImGui::EndGroup();
}

void meter_group(const FrameModel& m, const Settings& s, const Palette& p) {
    const float fh = ImGui::GetFontSize();
    ImGui::BeginGroup();
    dim_label("SIGNAL", p);
    signal_meter(m.snap.meter, s.squelch_dbfs, fh * 13.0f, fh * 1.05f, p);
    help("Signal Level in the Passband. The gray line is the noise, the white marker is the Squelch.");
    char buf[96];
    std::snprintf(buf, sizeof buf, "%.1f dBFS", m.snap.meter.signal_dbfs);
    ImGui::TextUnformatted(buf);
    ImGui::SameLine();
    std::snprintf(buf, sizeof buf, "noise %.0f", m.snap.meter.noise_dbfs);
    ImGui::TextColored(col(p.text_dim), "%s", buf);
    ImGui::SameLine();
    const float snr = m.snap.meter.snr_db;
    const ImU32 c = snr < 6.0f ? p.bad : (snr < 15.0f ? p.warn : p.good);
    std::snprintf(buf, sizeof buf, "SNR %.0f dB", snr);
    ImGui::TextColored(col(c), "%s", buf);
    ImGui::EndGroup();
}

void lights_group(const FrameModel& m, Settings& s, const Palette& p) {
    ImGui::BeginGroup();
    dim_label("STATUS", p);
    if (squelch_off(s.squelch_dbfs)) pill("SQUELCH OFF", p.text_faint, false, p);
    else if (m.snap.squelch_open) pill("SQUELCH OPEN", p.good, true, p);
    else pill("SQUELCH CLOSED", p.text_faint, false, p);
    help("OPEN: sound is passing. CLOSED: muted because the signal is under the Squelch level.");
    if (s.mode == Mode::WFM) {
        if (s.force_mono) pill("MONO", p.text_faint, false, p);
        else if (m.snap.stereo) pill("STEREO", p.good, true, p);
        else pill("STEREO", p.text_faint, false, p);
        help("Lights when the station's 19 kHz Pilot is found and left and right are separated");
    }
    ImGui::EndGroup();
}

void output_combo(const FrameModel& m, Settings& s, float width) {
    // Where the sound plays: System default (what pavucontrol picks) or one named output.
    const std::vector<OutputDevice>& outs = m.snap.outputs;
    ImGui::SetNextItemWidth(width);
    const std::string current = output_label(s.audio_output, outs);
    if (ImGui::BeginCombo("##output", current.c_str())) {
        if (ImGui::Selectable(kSystemDefaultOutput, s.audio_output.empty())) s.audio_output.clear();
        for (const OutputDevice& d : outs) {
            const std::string label = (d.description.empty() ? d.name : d.description) + "##" + d.name;
            if (ImGui::Selectable(label.c_str(), d.name == s.audio_output)) s.audio_output = d.name;
        }
        if (!m.snap.outputs_known) ImGui::TextDisabled("Looking for outputs...");
        ImGui::EndCombo();
    }
    help("Sound output. System default follows your desktop's sound settings.");
}

void volume_group(const FrameModel& m, Settings& s, const Palette& p) {
    const float fh = ImGui::GetFontSize();
    ImGui::BeginGroup();
    dim_label("VOLUME", p);
    const ImU32 fill = s.muted ? p.bad : rgb(p.dark ? 0x262F3F : 0xE1E7F0);
    if (icon_button("##mute", s.muted ? Icon::SpeakerOff : Icon::Speaker, "", fill, s.muted ? IM_COL32_WHITE : p.text,
                    ImVec2(ImGui::GetFrameHeight() * 1.3f, 0))) {
        s.muted = !s.muted;
    }
    help(s.muted ? "Unmute" : "Mute");
    ImGui::SameLine();
    ImGui::SetNextItemWidth(fh * 6.5f);
    ImGui::SliderInt("##vol", &s.volume_pct, 0, 100, "%d%%");
    // The output picker sits under the volume, as wide as the mute button and slider together.
    output_combo(m, s, ImGui::GetFrameHeight() * 1.3f + ImGui::GetStyle().ItemSpacing.x + fh * 6.5f);
    ImGui::EndGroup();
}

void record_group(const FrameModel& m, const Settings& s, std::vector<Action>& out, const Palette& p) {
    const float fh = ImGui::GetFontSize();
    ImGui::BeginGroup();
    dim_label("RECORD", p);
    const auto rec_button = [&](const char* id, const char* label, const RecordingStatus& r, ActionKind start, ActionKind stop) {
        const bool on = r.active;
        const ImU32 fill = on ? p.bad : rgb(p.dark ? 0x262F3F : 0xE1E7F0);
        const ImU32 icon_col = on ? IM_COL32_WHITE : p.bad;
        const std::string text = on ? std::string(label) + " " + time_label(r.seconds) : std::string(label);
        if (icon_button(id, on ? Icon::Stop : Icon::Record, text.c_str(), fill, on ? IM_COL32_WHITE : p.text,
                        ImVec2(fh * (on ? 7.4f : 5.0f), 0))) {
            out.push_back({on ? stop : start});
        }
        (void)icon_col;
    };
    const bool streaming = m.snap.status == DeviceStatus::Streaming;
    ImGui::BeginDisabled(!streaming && !m.snap.iq.active);
    rec_button("##iq", "IQ", m.snap.iq, ActionKind::RecordIq, ActionKind::StopIq);
    ImGui::EndDisabled();
    help("Record the raw samples (WAV, 2 channels, at the Sample Rate)");
    ImGui::SameLine(0, fh * 0.3f);
    ImGui::BeginDisabled(!streaming && !m.snap.audio.active);
    rec_button("##audio", "Audio", m.snap.audio, ActionKind::RecordAudio, ActionKind::StopAudio);
    ImGui::EndDisabled();
    help("Record what you hear (WAV, 48 kHz)");
    (void)s;
    ImGui::EndGroup();
}

void vsep(const Palette& p) {
    ImGui::SameLine(0, ImGui::GetFontSize() * 0.7f);
    const ImVec2 a = ImGui::GetCursorScreenPos();
    const float h = ImGui::GetFontSize() * 3.9f;
    ImGui::GetWindowDrawList()->AddLine(ImVec2(a.x, a.y + 2), ImVec2(a.x, a.y + h), p.border);
    ImGui::Dummy(ImVec2(1, h));
    ImGui::SameLine(0, ImGui::GetFontSize() * 0.7f);
}

// ---------------------------------------------------------------- sidebar cards

void source_card(const FrameModel& m, Settings& s, UiState& ui, std::vector<Action>& out, const Palette& p) {
    if (!card_begin("Source", rgb(kSourceColor), p, true)) return;
    const float lw = ImGui::GetFontSize() * 8.2f;
    std::string current = "Simulated Device";
    for (const DeviceInfo& d : ui.devices) {
        if (d.serial == s.device_serial || (s.device_serial.empty() && d.index >= 0)) {
            current = d.name;
            break;
        }
    }
    if (m.snap.status == DeviceStatus::Streaming && !m.snap.device_name.empty()) current = m.snap.device_name;
    row_label("Device", p, lw);
    ImGui::SetNextItemWidth(-ImGui::GetFrameHeight() * 1.4f);
    if (ImGui::BeginCombo("##device", current.c_str())) {
        for (const DeviceInfo& d : ui.devices) {
            const bool sel = d.serial == s.device_serial;
            if (ImGui::Selectable(d.name.c_str(), sel)) s.device_serial = d.serial;
        }
        ImGui::EndCombo();
    }
    ImGui::SameLine(0, 4);
    if (icon_button("##refresh", Icon::Search, "", rgb(p.dark ? 0x262F3F : 0xE1E7F0), p.text, ImVec2(ImGui::GetFrameHeight() * 1.2f, 0))) {
        out.push_back({ActionKind::RefreshDevices});
    }
    help("Look for Dongles again");
    row_label("Sample Rate", p, lw);
    if (ImGui::BeginCombo("##rate", rate_label(s.sample_rate_hz).c_str())) {
        for (const Hz r : sample_rates()) {
            const std::string label = rate_label(r) + (r > 2'560'000 ? "   may drop samples" : "");
            if (ImGui::Selectable(label.c_str(), r == s.sample_rate_hz)) s = with_sample_rate(s, r);
        }
        ImGui::EndCombo();
    }
    help("Samples per second; also how wide a slice of spectrum you see");
    if (s.sample_rate_hz > 2'560'000) ImGui::TextColored(col(p.warn), "Above 2.56 MS/s some Dongles drop samples");
    row_label("Direct Sampling", p, lw);
    const char* ds_names[] = {"Off", "I branch", "Q branch"};
    int ds = static_cast<int>(s.direct_sampling);
    if (ImGui::Combo("##ds", &ds, ds_names, 3)) s = with_direct_sampling(s, static_cast<DirectSampling>(ds));
    help("Hear 0.5 to 28.8 MHz by feeding the antenna straight to the ADC (most Dongles use the Q branch)");
    row_label("PPM", p, lw);
    ImGui::DragInt("##ppm", &s.ppm, 0.2f, -200, 200, "%d ppm");
    help("Corrects the Dongle's crystal. Tune a known station and adjust until it sits centered.");
    ImGui::Checkbox("DC Removal", &s.dc_removal);
    help("Removes the spike at the Center Frequency");
    ImGui::SameLine();
    ImGui::Checkbox("Offset Tuning", &s.offset_tuning);
    help("E4000 tuners only: avoids the center spike in hardware");
    ImGui::PushStyleColor(ImGuiCol_CheckMark, col(p.warn));
    ImGui::Checkbox("Bias Tee", &s.bias_tee);
    ImGui::PopStyleColor();
    help("Sends 4.5 V up the antenna cable to power an LNA. Never use it with a shorted antenna (some loops, DC-grounded antennas).");
    card_end();
}

void gain_card(const FrameModel& m, Settings& s, const Palette& p) {
    if (!card_begin("Gain", rgb(kGainColor), p, true)) return;
    const std::vector<int>& gains = m.snap.gains.empty() ? r820t_gains() : m.snap.gains;
    ImGui::Checkbox("Tuner AGC", &s.tuner_agc);
    help("Let the tuner pick its own Gain. Simple, but it can pump on strong signals.");
    ImGui::SameLine();
    ImGui::Checkbox("RTL AGC", &s.rtl_agc);
    help("The RTL2832's digital gain. Usually best off.");
    ImGui::BeginDisabled(s.tuner_agc);
    auto it = std::ranges::lower_bound(gains, s.gain_tenth_db);
    int idx = static_cast<int>(std::distance(gains.begin(), it));
    idx = std::clamp(idx, 0, static_cast<int>(gains.size()) - 1);
    char label[32];
    std::snprintf(label, sizeof label, "%.1f dB", static_cast<double>(gains[static_cast<std::size_t>(idx)]) / 10.0);
    ImGui::SetNextItemWidth(-1);
    if (ImGui::SliderInt("##gain", &idx, 0, static_cast<int>(gains.size()) - 1, label)) {
        s.gain_tenth_db = gains[static_cast<std::size_t>(idx)];
    }
    ImGui::EndDisabled();
    if (s.tuner_agc) ImGui::TextColored(col(p.text_dim), "Tuner AGC on");
    else help("Raise until the noise floor lifts a little; too much Gain overloads and adds false signals");
    card_end();
}

void bands_card(Settings& s, const Palette& p) {
    if (!card_begin("Bands", rgb(kBandsColor), p, true)) return;
    const float avail = ImGui::GetContentRegionAvail().x;
    const float fh = ImGui::GetFontSize();
    const float w = (avail - fh * 0.6f) / 2.0f;
    int col_i = 0;
    for (const Band& b : all_bands()) {
        const bool here = s.vfo_hz >= b.lo && s.vfo_hz <= b.hi;
        if (chip(std::string(b.name).c_str(), here, rgb(b.rgb), p, w)) {
            Settings t = s;
            if (b.needs_direct_sampling && t.direct_sampling == DirectSampling::Off) t = with_direct_sampling(t, DirectSampling::Q);
            if (!b.needs_direct_sampling && t.direct_sampling != DirectSampling::Off) t = with_direct_sampling(t, DirectSampling::Off);
            t = with_mode(t, b.mode);
            t.bandwidth_hz = clamp_bandwidth(b.mode, b.bandwidth);
            t.step_hz = b.step;
            s = tune(t, b.default_hz);
        }
        if (ImGui::IsItemHovered()) {
            ImGui::SetTooltip("%s to %s, %s", format_mhz(b.lo).c_str(), format_mhz(b.hi).c_str(), std::string(mode_name(b.mode)).c_str());
        }
        if (++col_i % 2 != 0) ImGui::SameLine(0, fh * 0.6f);
    }
    if (col_i % 2 != 0) ImGui::NewLine();
    card_end();
}

void radio_card(const FrameModel& m, Settings& s, UiState& ui, std::vector<Action>& out, const Palette& p) {
    if (!card_begin("Radio", rgb(kRadioColor), p, true)) return;
    const float lw = ImGui::GetFontSize() * 7.0f;
    row_label("Go to", p, lw);
    char buf[64];
    std::snprintf(buf, sizeof buf, "%s", ui.goto_text.c_str());
    if (!ui.goto_error.empty()) ImGui::PushStyleColor(ImGuiCol_FrameBg, col(rgb(0xFF5A5F, 70)));
    if (ImGui::InputTextWithHint("##goto", "101.1M, 162550k, 1.09G", buf, sizeof buf, ImGuiInputTextFlags_EnterReturnsTrue)) {
        const auto f = parse_frequency(buf).and_then([&](Hz hz) { return check_range(hz, s.direct_sampling); });
        if (f) {
            s = tune(s, *f);
            ui.goto_error.clear();
            ui.goto_text.clear();
        } else {
            ui.goto_error = f.error().message;
            ui.goto_text = buf;
        }
    } else {
        ui.goto_text = buf;
    }
    if (!ui.goto_error.empty()) {
        ImGui::PopStyleColor();
        ImGui::TextColored(col(p.bad), "%s", ui.goto_error.c_str());
    }
    help("Type a frequency and press Enter. A plain number under 30000 means kHz.");
    row_label("Step", p, lw);
    if (ImGui::BeginCombo("##step", format_span(static_cast<double>(s.step_hz)).c_str())) {
        for (const Hz st : steps()) {
            if (ImGui::Selectable(format_span(static_cast<double>(st)).c_str(), st == s.step_hz)) s.step_hz = st;
        }
        ImGui::EndCombo();
    }
    help("How far a click snaps and the arrow keys move the VFO");
    const auto lim = bandwidth_limits(s.mode);
    row_label("Bandwidth", p, lw);
    int bw = static_cast<int>(s.bandwidth_hz);
    if (ImGui::SliderInt("##bw", &bw, static_cast<int>(lim.min), static_cast<int>(lim.max),
                         format_span(static_cast<double>(s.bandwidth_hz)).c_str())) {
        s.bandwidth_hz = clamp_bandwidth(s.mode, bw);
    }
    row_label("Squelch", p, lw);
    ImGui::SetNextItemWidth(-ImGui::GetFontSize() * 4.0f);
    ImGui::SliderFloat("##sq", &s.squelch_dbfs, -120.0f, 0.0f, squelch_off(s.squelch_dbfs) ? "Off" : "%.0f dBFS");
    help("Mutes the sound when the Signal Level is under this. Far left is off.");
    ImGui::SameLine(0, 4);
    if (ImGui::Button("Auto", ImVec2(-1, 0))) out.push_back({ActionKind::SquelchAuto});
    help("Set it 6 dB above the noise in the Passband");
    if (s.mode == Mode::WFM) {
        row_label("De-emphasis", p, lw);
        int de = s.deemphasis_us == 50 ? 0 : 1;
        if (ImGui::RadioButton("50 us", de == 0)) de = 0;
        ImGui::SameLine();
        if (ImGui::RadioButton("75 us", de == 1)) de = 1;
        s.deemphasis_us = de == 0 ? 50 : 75;
        help("75 us in the Americas and South Korea, 50 us elsewhere");
        ImGui::Checkbox("Force Mono", &s.force_mono);
        help("Play mono even when the station is Stereo (less hiss on weak stations)");
    }
    (void)m;
    card_end();
}

void display_card(Settings& s, UiState& ui, const Palette& p) {
    if (!card_begin("Display", rgb(kDisplayColor), p, false)) return;
    const float lw = ImGui::GetFontSize() * 7.0f;
    row_label("FFT Size", p, lw);
    if (ImGui::BeginCombo("##fft", std::to_string(s.fft_size).c_str())) {
        for (int n = 1024; n <= 16384; n *= 2) {
            if (ImGui::Selectable(std::to_string(n).c_str(), n == s.fft_size)) s.fft_size = n;
        }
        ImGui::EndCombo();
    }
    help("More points show finer detail but update a little slower");
    row_label("Averaging", p, lw);
    ImGui::SliderFloat("##avg", &s.averaging, 0.0f, 0.95f, "%.2f");
    help("Smooths the Spectrum over time");
    ImGui::Checkbox("Peak Hold", &s.peak_hold);
    help("Draw the highest level seen at each frequency (amber line)");
    ImGui::SameLine();
    if (ImGui::SmallButton("Reset peaks")) ui.peak_reset += 1;
    row_label("Top", p, lw);
    ImGui::DragFloat("##top", &s.db_top, 0.5f, s.db_bottom + 10.0f, 20.0f, "%.0f dBFS");
    row_label("Bottom", p, lw);
    ImGui::DragFloat("##bottom", &s.db_bottom, 0.5f, -160.0f, s.db_top - 10.0f, "%.0f dBFS");
    if (ImGui::Button("Auto Range", ImVec2(-1, 0))) ui.request_auto_range = true;
    help("Fit the range to the Noise Floor and the strongest signal");
    row_label("Waterfall", p, lw);
    ImGui::SliderInt("##lps", &s.waterfall_lines_per_s, 5, 60, "%d lines/s");
    row_label("Colormap", p, lw);
    const char* maps[] = {"Ocean", "Fire", "Turbo", "Gray"};
    int cm = static_cast<int>(s.colormap);
    if (ImGui::Combo("##cmap", &cm, maps, 4)) s.colormap = static_cast<Colormap>(cm);
    // Color bar preview, weakest on the left.
    const ImVec2 a = ImGui::GetCursorScreenPos();
    const float w = ImGui::GetContentRegionAvail().x, h = ImGui::GetFontSize() * 0.7f;
    for (int i = 0; i < 48; ++i) {
        const float x0 = a.x + w * static_cast<float>(i) / 48.0f, x1 = a.x + w * static_cast<float>(i + 1) / 48.0f;
        ImGui::GetWindowDrawList()->AddRectFilled(ImVec2(x0, a.y), ImVec2(x1, a.y + h), colormap_rgba(s.colormap, (static_cast<float>(i) + 0.5f) / 48.0f));
    }
    ImGui::Dummy(ImVec2(w, h));
    card_end();
}

std::set<std::string> groups_of(const std::vector<Bookmark>& bms) {
    std::set<std::string> g;
    for (const Bookmark& b : bms) g.insert(b.group);
    return g;
}

void bookmark_editor(UiState& ui, std::vector<Action>& out, const Palette& p) {
    if (ui.editing_bookmark == -2) {
        ImGui::OpenPopup("Edit Bookmark");
        ui.editing_bookmark = -3;  // opened; keep the buffer
    }
    if (!ImGui::BeginPopupModal("Edit Bookmark", nullptr, ImGuiWindowFlags_AlwaysAutoResize)) return;
    Bookmark& b = ui.edit_buffer;
    char name[64], group[64], freq[32];
    std::snprintf(name, sizeof name, "%s", b.name.c_str());
    std::snprintf(group, sizeof group, "%s", b.group.c_str());
    std::snprintf(freq, sizeof freq, "%.6f", static_cast<double>(b.freq) / 1e6);
    ImGui::SetNextItemWidth(ImGui::GetFontSize() * 16);
    if (ImGui::InputText("Name", name, sizeof name)) b.name = name;
    ImGui::SetNextItemWidth(ImGui::GetFontSize() * 16);
    if (ImGui::InputText("Frequency (MHz)", freq, sizeof freq, ImGuiInputTextFlags_CharsDecimal)) {
        if (auto f = parse_frequency(std::string(freq) + "M")) b.freq = *f;
    }
    ImGui::SetNextItemWidth(ImGui::GetFontSize() * 16);
    if (ImGui::BeginCombo("Mode", std::string(mode_name(b.mode)).c_str())) {
        for (const Mode md : kAllModes) {
            if (ImGui::Selectable(std::string(mode_name(md)).c_str(), md == b.mode)) {
                b.mode = md;
                b.bandwidth = default_bandwidth(md);
            }
        }
        ImGui::EndCombo();
    }
    ImGui::SetNextItemWidth(ImGui::GetFontSize() * 16);
    int bw = static_cast<int>(b.bandwidth);
    const auto lim = bandwidth_limits(b.mode);
    if (ImGui::SliderInt("Bandwidth", &bw, static_cast<int>(lim.min), static_cast<int>(lim.max), "%d Hz")) b.bandwidth = bw;
    ImGui::SetNextItemWidth(ImGui::GetFontSize() * 16);
    if (ImGui::InputText("Group", group, sizeof group)) b.group = group;
    ImGui::SameLine();
    ImGui::ColorButton("##gc", col(rgb(group_color(b.group))), ImGuiColorEditFlags_NoTooltip);
    ImGui::Spacing();
    if (ImGui::Button("Save", ImVec2(ImGui::GetFontSize() * 6, 0))) {
        out.push_back({ActionKind::SaveBookmark});
        ImGui::CloseCurrentPopup();
    }
    ImGui::SameLine();
    if (ImGui::Button("Cancel", ImVec2(ImGui::GetFontSize() * 6, 0))) {
        ui.editing_bookmark = -1;
        ImGui::CloseCurrentPopup();
    }
    (void)p;
    ImGui::EndPopup();
}

void bookmarks_card(const FrameModel& m, Settings& s, UiState& ui, std::vector<Action>& out, const Palette& p) {
    if (!card_begin("Bookmarks", rgb(kBookmarkColor), p, true)) return;
    if (icon_button("##addbm", Icon::Plus, "Add bookmark", rgb(kBookmarkColor, 200), IM_COL32(8, 20, 24, 255), ImVec2(-1, 0))) {
        out.push_back({ActionKind::AddBookmark});
    }
    help("Save the VFO Frequency, Mode and Bandwidth");
    char q[64];
    std::snprintf(q, sizeof q, "%s", ui.bookmark_query.c_str());
    ImGui::SetNextItemWidth(-1);
    if (ImGui::InputTextWithHint("##bmq", "Search by name, group or MHz", q, sizeof q)) ui.bookmark_query = q;
    const auto shown = filter_bookmarks(m.bookmarks, ui.bookmark_query);
    if (m.bookmarks.empty()) {
        ImGui::PushStyleColor(ImGuiCol_Text, col(p.text_dim));
        ImGui::TextWrapped("No Bookmarks yet. Tune somewhere and press Add bookmark.");
        ImGui::PopStyleColor();
    }
    const float fh = ImGui::GetFontSize();
    if (!shown.empty() &&
        ImGui::BeginTable("##bm", 4, ImGuiTableFlags_RowBg | ImGuiTableFlags_SizingStretchProp | ImGuiTableFlags_ScrollY,
                          ImVec2(0, std::min(fh * 16.0f, (ImGui::GetFrameHeight() + 2.0f) * static_cast<float>(shown.size()) + fh)))) {
        ImGui::TableSetupColumn("Name", ImGuiTableColumnFlags_WidthStretch, 2.2f);
        ImGui::TableSetupColumn("MHz", ImGuiTableColumnFlags_WidthStretch, 1.6f);
        ImGui::TableSetupColumn("Mode", ImGuiTableColumnFlags_WidthFixed, fh * 2.6f);
        ImGui::TableSetupColumn("", ImGuiTableColumnFlags_WidthFixed, fh * 4.4f);
        for (const std::size_t i : shown) {
            const Bookmark& b = m.bookmarks[i];
            ImGui::PushID(static_cast<int>(i));
            ImGui::TableNextRow();
            ImGui::TableNextColumn();
            const ImVec2 cp = ImGui::GetCursorScreenPos();
            ImGui::GetWindowDrawList()->AddRectFilled(ImVec2(cp.x, cp.y + 3), ImVec2(cp.x + 4, cp.y + fh + 3), rgb(group_color(b.group)), 2);
            ImGui::SetCursorScreenPos(ImVec2(cp.x + 9, cp.y));
            const bool here = b.freq == s.vfo_hz;
            if (ImGui::Selectable(b.name.empty() ? "(unnamed)" : b.name.c_str(), here, ImGuiSelectableFlags_SpanAllColumns |
                                                                                    ImGuiSelectableFlags_AllowOverlap)) {
                out.push_back({ActionKind::TuneBookmark, i});
            }
            if (ImGui::IsItemHovered() && !b.group.empty()) ImGui::SetTooltip("Group: %s", b.group.c_str());
            ImGui::TableNextColumn();
            ImGui::TextColored(col(p.text_dim), "%.4f", static_cast<double>(b.freq) / 1e6);
            ImGui::TableNextColumn();
            ImGui::TextColored(col(mode_color(b.mode, 255)), "%s", std::string(mode_name(b.mode)).c_str());
            ImGui::TableNextColumn();
            if (ImGui::SmallButton("Edit")) {
                ui.editing_bookmark = -2;
                ui.edit_buffer = b;
                ui.edit_target = static_cast<int>(i);
            }
            ImGui::SameLine(0, 2);
            ImGui::PushStyleColor(ImGuiCol_Text, col(p.bad));
            if (ImGui::SmallButton("x")) out.push_back({ActionKind::DeleteBookmark, i});
            ImGui::PopStyleColor();
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Delete");
            ImGui::PopID();
        }
        ImGui::EndTable();
    }
    bookmark_editor(ui, out, p);
    card_end();
}

const char* phase_name(ScanPhase ph) {
    switch (ph) {
        case ScanPhase::Idle: return "Idle";
        case ScanPhase::Settling: return "Tuning";
        case ScanPhase::Listening: return "Listening";
        case ScanPhase::Holding: return "Holding";
    }
    return "Idle";
}

void scanner_card(const FrameModel& m, Settings& s, UiState& ui, std::vector<Action>& out, const Palette& p) {
    if (!card_begin("Scanner", rgb(kScanColor), p, false)) return;
    const float lw = ImGui::GetFontSize() * 7.0f;
    const bool scanning = m.scan.phase != ScanPhase::Idle;
    ImGui::BeginDisabled(scanning);
    if (ImGui::RadioButton("Bookmarks", ui.scan_source == ScanSource::Bookmarks)) ui.scan_source = ScanSource::Bookmarks;
    ImGui::SameLine();
    if (ImGui::RadioButton("Range", ui.scan_source == ScanSource::Range)) ui.scan_source = ScanSource::Range;
    if (ui.scan_source == ScanSource::Bookmarks) {
        row_label("Group", p, lw);
        if (ImGui::BeginCombo("##sg", ui.scan_group.empty() ? "All groups" : ui.scan_group.c_str())) {
            if (ImGui::Selectable("All groups", ui.scan_group.empty())) ui.scan_group.clear();
            for (const std::string& g : groups_of(m.bookmarks)) {
                if (!g.empty() && ImGui::Selectable(g.c_str(), g == ui.scan_group)) ui.scan_group = g;
            }
            ImGui::EndCombo();
        }
    } else {
        const auto mhz_field = [&](const char* label, const char* id, Hz& v) {
            row_label(label, p, lw);
            double mhz = static_cast<double>(v) / 1e6;
            if (ImGui::InputDouble(id, &mhz, 0.0, 0.0, "%.4f MHz")) v = static_cast<Hz>(std::llround(mhz * 1e6));
        };
        mhz_field("Start", "##rs", ui.range_start_hz);
        mhz_field("Stop", "##re", ui.range_stop_hz);
        row_label("Step", p, lw);
        if (ImGui::BeginCombo("##rstep", format_span(static_cast<double>(ui.range_step_hz)).c_str())) {
            for (const Hz st : steps()) {
                if (st >= 1000 && ImGui::Selectable(format_span(static_cast<double>(st)).c_str(), st == ui.range_step_hz)) ui.range_step_hz = st;
            }
            ImGui::EndCombo();
        }
        row_label("Mode", p, lw);
        if (ImGui::BeginCombo("##rmode", std::string(mode_name(ui.range_mode)).c_str())) {
            for (const Mode md : kAllModes) {
                if (ImGui::Selectable(std::string(mode_name(md)).c_str(), md == ui.range_mode)) ui.range_mode = md;
            }
            ImGui::EndCombo();
        }
    }
    row_label("Dwell", p, lw);
    ImGui::SliderInt("##dwell", &s.scan_dwell_ms, 50, 2000, "%d ms");
    help("How long to listen on each channel");
    row_label("Hang", p, lw);
    ImGui::SliderInt("##hang", &s.scan_hang_ms, 0, 10000, "%d ms");
    help("How long to stay after a signal ends");
    ImGui::EndDisabled();
    const float fh = ImGui::GetFontSize();
    if (!scanning) {
        if (icon_button("##scanstart", Icon::Scan, "Start Scan", rgb(kScanColor, 220), IM_COL32(24, 12, 4, 255), ImVec2(-1, fh * 2.0f))) {
            out.push_back({ActionKind::ScanStart});
        }
    } else {
        if (icon_button("##scanstop", Icon::Stop, "Stop Scan", p.bad, IM_COL32_WHITE, ImVec2(-1, fh * 2.0f))) out.push_back({ActionKind::ScanStop});
        const Channel& ch = m.scan.list[m.scan.index];
        const ImU32 pc = m.scan.phase == ScanPhase::Holding ? p.good : (m.scan.phase == ScanPhase::Listening ? p.warn : p.info);
        pill(phase_name(m.scan.phase), pc, true, p);
        ImGui::SameLine();
        ImGui::AlignTextToFramePadding();
        ImGui::Text("%s %s", format_mhz(ch.freq).c_str(), ch.label.c_str());
        ImGui::TextColored(col(p.text_dim), "Channel %zu of %zu", m.scan.index + 1, m.scan.list.size());
        if (icon_button("##skip", Icon::Skip, "Skip", rgb(p.dark ? 0x262F3F : 0xE1E7F0), p.text, ImVec2(fh * 6, 0))) out.push_back({ActionKind::ScanSkip});
        ImGui::SameLine();
        if (icon_button("##lock", Icon::Lock, "Lockout", rgb(p.dark ? 0x262F3F : 0xE1E7F0), p.text, ImVec2(fh * 6.5f, 0))) out.push_back({ActionKind::ScanLockout});
        help("Leave this channel out for the rest of this scan");
    }
    if (!ui.scan_error.empty()) {
        ImGui::TextColored(col(p.bad), "%s", ui.scan_error.c_str());
        if (ui.scan_error.find("Squelch") != std::string::npos && ImGui::SmallButton("Set Squelch automatically")) {
            out.push_back({ActionKind::SquelchAuto});
            ui.scan_error.clear();
        }
    }
    if (!m.scan.locked_out.empty()) {
        dim_label("Locked out (click to put back)", p);
        for (const Hz f : m.scan.locked_out) {
            if (ImGui::SmallButton(format_mhz(f).c_str())) out.push_back({ActionKind::ScanUnlock, 0, f});
            ImGui::SameLine();
        }
        ImGui::NewLine();
    }
    card_end();
}

void recording_card(const FrameModel& m, std::vector<Action>& out, const Palette& p) {
    if (!card_begin("Recording", rgb(kRecordColor), p, false)) return;
    const auto line = [&](const char* what, const RecordingStatus& r) {
        if (r.active) {
            pill(what, p.bad, true, p);
            ImGui::SameLine();
            ImGui::AlignTextToFramePadding();
            ImGui::Text("%s   %s", time_label(r.seconds).c_str(), size_label(r.bytes).c_str());
            ImGui::TextColored(col(p.text_dim), "%s", r.file.c_str());
        } else {
            pill(what, p.text_faint, false, p);
            ImGui::SameLine();
            ImGui::AlignTextToFramePadding();
            ImGui::TextColored(col(p.text_dim), r.file.empty() ? "Not recording" : "Last: %s", r.file.c_str());
        }
    };
    line("IQ", m.snap.iq);
    line("Audio", m.snap.audio);
    dim_label("Folder", p);
    ImGui::TextWrapped("%s", m.recordings_dir.c_str());
    if (icon_button("##openrec", Icon::Folder, "Open folder", rgb(p.dark ? 0x262F3F : 0xE1E7F0), p.text, ImVec2(-1, 0))) {
        out.push_back({ActionKind::OpenRecordings});
    }
    card_end();
}

void appearance_card(const FrameModel& m, Settings& s, std::vector<Action>& out, const Palette& p) {
    if (!card_begin("Appearance", rgb(kAppearanceColor), p, false)) return;
    const float fh = ImGui::GetFontSize();
    dim_label("Theme", p);
    if (chip("Light", s.theme == Theme::Light, p.accent, p, fh * 5)) s.theme = Theme::Light;
    ImGui::SameLine();
    if (chip("Dark", s.theme == Theme::Dark, p.accent, p, fh * 5)) s.theme = Theme::Dark;
    dim_label("Font size", p);
    if (ImGui::Button("A-", ImVec2(fh * 2.6f, 0))) s = step_font(s, -1);
    help("Smaller text (1 pt)");
    ImGui::SameLine();
    ImGui::AlignTextToFramePadding();
    ImGui::Text("%d pt", s.font_size_pt);
    ImGui::SameLine();
    if (ImGui::Button("A+", ImVec2(fh * 2.6f, 0))) s = step_font(s, 1);
    help("Bigger text (1 pt)");
    ImGui::SameLine();
    if (ImGui::Button("Reset")) s.font_size_pt = kFontDefaultPt;
    help("Back to 11 pt");
    ImGui::TextColored(col(p.text_dim), "Display scale %.2fx", m.dpi);
    ImGui::Separator();
    ImGui::Checkbox("Debug logging", &s.log_debug);
    help("Writes much more detail to the log; turn on only to chase a problem");
    if (icon_button("##openlogs", Icon::Folder, "Open log folder", rgb(p.dark ? 0x262F3F : 0xE1E7F0), p.text, ImVec2(-1, 0))) {
        out.push_back({ActionKind::OpenLogs});
    }
    card_end();
}

}  // namespace

void draw_top_bar(const FrameModel& m, Settings& s, UiState& ui, std::vector<Action>& out, const Fonts& f, const Palette& p) {
    const float fh = ImGui::GetFontSize();
    (void)ui;
    ImGui::SetCursorPos(ImVec2(fh * 0.8f, fh * 0.6f));
    start_button(m, out, p, fh * 4.0f);
    vsep(p);
    readout_group(s, f, p);
    vsep(p);
    mode_group(s, p);
    vsep(p);
    meter_group(m, s, p);
    vsep(p);
    lights_group(m, s, p);
    vsep(p);
    volume_group(m, s, p);
    vsep(p);
    record_group(m, s, out, p);
}

void draw_rds_strip(const FrameModel& m, const Fonts& f, const Palette& p) {
    const float fh = ImGui::GetFontSize();
    const RdsInfo& r = m.snap.rds;
    ImDrawList* dl = ImGui::GetWindowDrawList();
    const ImVec2 a = ImGui::GetCursorScreenPos();
    const float w = ImGui::GetContentRegionAvail().x;
    const float h = fh * 2.6f;
    dl->AddRectFilled(a, ImVec2(a.x + w, a.y + h), p.card, 8.0f);
    dl->AddRect(a, ImVec2(a.x + w, a.y + h), p.border, 8.0f);
    dl->AddRectFilled(a, ImVec2(a.x + fh * 0.28f, a.y + h), mode_color(Mode::WFM, 255), 3.0f);
    ImGui::SetCursorScreenPos(ImVec2(a.x + fh, a.y + (h - fh * 1.45f) * 0.5f));
    pill("RDS", r.synced ? p.good : p.text_faint, r.synced, p);
    if (ImGui::IsItemHovered()) ImGui::SetTooltip(r.synced ? "RDS data is decoding" : "No RDS data yet");
    ImGui::SameLine(0, fh);
    const std::string ps = r.ps_mask != 0 ? rds_ps(r) : std::string("--------");
    ImGui::PushFont(f.mono, fh * 1.7f);
    const float py = a.y + (h - ImGui::GetFontSize()) * 0.5f;
    ImGui::SetCursorScreenPos(ImVec2(ImGui::GetCursorScreenPos().x, py));
    ImGui::TextColored(col(r.ps_mask != 0 ? p.text : p.text_faint), "%s", ps.c_str());
    ImGui::PopFont();
    if (ImGui::IsItemHovered()) ImGui::SetTooltip("Station name (PS)");
    ImGui::SameLine(0, fh * 1.2f);
    const std::string rt = rds_rt(r);
    ImGui::SetCursorScreenPos(ImVec2(ImGui::GetCursorScreenPos().x, a.y + (h - fh) * 0.5f));
    const float right_w = fh * 18.0f;
    const float rt_w = std::max(fh * 4.0f, a.x + w - right_w - ImGui::GetCursorScreenPos().x);
    ImGui::PushClipRect(ImGui::GetCursorScreenPos(), ImVec2(ImGui::GetCursorScreenPos().x + rt_w, a.y + h), true);
    ImGui::TextColored(col(rt.empty() ? p.text_faint : p.text_dim), "%s", rt.empty() ? "RadioText will show here" : rt.c_str());
    ImGui::PopClipRect();
    ImGui::SetCursorScreenPos(ImVec2(a.x + w - right_w, a.y + (h - fh * 1.45f) * 0.5f));
    char pi[16];
    std::snprintf(pi, sizeof pi, r.has_pi ? "PI %04X" : "PI ----", r.pi);
    pill(pi, r.has_pi ? p.info : p.text_faint, r.has_pi, p);
    ImGui::SameLine(0, fh * 0.4f);
    pill(r.has_pi ? std::string(rbds_pty_name(r.pty)).c_str() : "PTY", r.has_pi ? p.accent : p.text_faint, r.has_pi, p);
    if (ImGui::IsItemHovered()) ImGui::SetTooltip("Program Type");
    ImGui::SameLine(0, fh * 0.4f);
    pill("TP", r.tp ? p.warn : p.text_faint, r.tp, p);
    if (ImGui::IsItemHovered()) ImGui::SetTooltip("Traffic Program: this station carries traffic news");
    ImGui::SameLine(0, fh * 0.4f);
    pill("TA", r.ta ? p.bad : p.text_faint, r.ta, p);
    if (ImGui::IsItemHovered()) ImGui::SetTooltip("Traffic Announcement on air now");
    ImGui::SetCursorScreenPos(ImVec2(a.x, a.y + h + fh * 0.4f));
    ImGui::Dummy(ImVec2(0, 0));
}

void draw_sidebar(const FrameModel& m, Settings& s, UiState& ui, std::vector<Action>& out, const Palette& p) {
    source_card(m, s, ui, out, p);
    gain_card(m, s, p);
    bands_card(s, p);
    radio_card(m, s, ui, out, p);
    bookmarks_card(m, s, ui, out, p);
    scanner_card(m, s, ui, out, p);
    display_card(s, ui, p);
    recording_card(m, out, p);
    appearance_card(m, s, out, p);
}

void draw_banners(const FrameModel& m, UiState& ui, std::vector<Action>& out, const Palette& p) {
    const float fh = ImGui::GetFontSize();
    const auto strip = [&](const std::string& text, ImU32 c, bool closable, int id) -> bool {
        ImDrawList* dl = ImGui::GetWindowDrawList();
        const ImVec2 a = ImGui::GetCursorScreenPos();
        const float w = ImGui::GetContentRegionAvail().x;
        const float h = fh * 2.0f;
        dl->AddRectFilled(a, ImVec2(a.x + w, a.y + h), (c & 0x00FFFFFFu) | 0x30000000u, 6.0f);
        dl->AddRect(a, ImVec2(a.x + w, a.y + h), c, 6.0f);
        dl->AddText(ImVec2(a.x + fh * 0.8f, a.y + (h - fh) * 0.5f), p.text, text.c_str());
        bool closed = false;
        if (closable) {
            ImGui::SetCursorScreenPos(ImVec2(a.x + w - fh * 2.0f, a.y + (h - ImGui::GetFrameHeight()) * 0.5f));
            ImGui::PushID(id);
            closed = ImGui::SmallButton("x");
            ImGui::PopID();
        }
        ImGui::SetCursorScreenPos(ImVec2(a.x, a.y + h + fh * 0.3f));
        ImGui::Dummy(ImVec2(0, 0));
        return closed;
    };
    if (m.logs_halted) {
        strip("Logs are full. Please troubleshoot.  " + m.logs_dir, p.bad, false, -1);
        ImGui::SetCursorScreenPos(ImVec2(ImGui::GetCursorScreenPos().x, ImGui::GetCursorScreenPos().y - fh * 0.2f));
        if (ImGui::Button("Open Folder")) out.push_back({ActionKind::OpenLogs});
        ImGui::SameLine();
        if (ImGui::Button("Retry")) out.push_back({ActionKind::RetryLogs});
    }
    if (!m.snap.audio_ok && !m.snap.audio_error.empty()) {
        // Shown in the Status Bar too; here only as a quiet hint with a retry.
    }
    std::vector<Banner> keep;
    for (std::size_t i = 0; i < ui.banners.size(); ++i) {
        const Banner& b = ui.banners[i];
        if (b.expires_s > 0.0 && m.now_s > b.expires_s) continue;
        if (!strip(b.text, b.error ? p.bad : p.info, true, static_cast<int>(i))) keep.push_back(b);
    }
    ui.banners = std::move(keep);
}

void draw_status_bar(const FrameModel& m, const Settings& s, const Palette& p) {
    const float fh = ImGui::GetFontSize();
    ImGui::SetCursorPos(ImVec2(fh * 0.8f, (ImGui::GetWindowHeight() - fh * 1.45f) * 0.5f));
    switch (m.snap.status) {
        case DeviceStatus::Stopped: pill("Stopped", p.text_faint, false, p); break;
        case DeviceStatus::Starting: pill("Starting", p.warn, true, p); break;
        case DeviceStatus::Streaming: pill("Streaming", p.good, true, p); break;
        case DeviceStatus::Error: pill(("Error: " + m.snap.status_text).c_str(), p.bad, true, p); break;
    }
    const auto text = [&](const std::string& t, ImU32 c) {
        ImGui::SameLine(0, fh * 1.1f);
        ImGui::AlignTextToFramePadding();
        ImGui::TextColored(col(c), "%s", t.c_str());
    };
    text(m.snap.device_name.empty() ? std::string("No Device open") : m.snap.device_name, p.text_dim);
    text(rate_label(s.sample_rate_hz), p.text_dim);
    if (m.snap.dropped_blocks > 0) text("Dropped " + std::to_string(m.snap.dropped_blocks) + " blocks", p.warn);
    char load[32];
    std::snprintf(load, sizeof load, "DSP %.0f%%", static_cast<double>(m.snap.dsp_load) * 100.0);
    text(load, m.snap.dsp_load > 0.8f ? p.warn : p.text_faint);
    if (ImGui::IsItemHovered()) ImGui::SetTooltip("How much of real time the receiver needs; over 100%% drops samples");
    ImGui::SameLine(0, fh * 1.1f);
    if (m.snap.audio_ok) pill("Audio", p.good, false, p);
    else pill("No audio", p.text_faint, false, p);
    if (ImGui::IsItemHovered()) ImGui::SetTooltip("%s", m.snap.audio_ok ? "Playing through PulseAudio" : m.snap.audio_error.c_str());
    if (m.logs_halted) {
        ImGui::SameLine(0, fh * 1.1f);
        pill("Halted", p.bad, true, p);
    }
    if (m.scan.phase != ScanPhase::Idle) {
        ImGui::SameLine(0, fh * 1.1f);
        pill("Scanning", rgb(kScanColor), true, p);
    }
    const char* ver = "Aerial 1.0";
    const ImVec2 ts = ImGui::CalcTextSize(ver);
    ImGui::SameLine(ImGui::GetWindowWidth() - ts.x - fh);
    ImGui::AlignTextToFramePadding();
    ImGui::TextColored(col(p.text_faint), "%s", ver);
}

}  // namespace aerial::ui
