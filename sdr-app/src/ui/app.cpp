#include "app.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdlib>

#include "bands.hpp"
#include "files.hpp"
#include "freq.hpp"
#include "modes.hpp"
#include "freq_slider.hpp"
#include "panels.hpp"
#include "rds.hpp"
#include "spectrum_view.hpp"
#include "squelch.hpp"

namespace aerial::ui {

namespace {

DeviceSettings device_from(const Settings& s) {
    return DeviceSettings{s.device_serial,  s.center_hz,     s.sample_rate_hz, s.gain_tenth_db, s.tuner_agc,
                          s.rtl_agc,        s.bias_tee,      s.offset_tuning,  s.direct_sampling, s.ppm};
}

ChainConfig chain_from(const Settings& s, std::uint32_t peak_reset) {
    ChainConfig c;
    c.center = s.center_hz;
    c.vfo = s.vfo_hz;
    c.sample_rate = s.sample_rate_hz;
    c.mode = s.mode;
    c.bandwidth = s.bandwidth_hz;
    c.dc_removal = s.dc_removal;
    c.fft_size = s.fft_size;
    c.averaging = s.averaging;
    c.peak_hold = s.peak_hold;
    c.peak_reset = peak_reset;
    c.squelch_db = s.squelch_dbfs;
    c.volume = static_cast<float>(s.volume_pct) / 100.0f;
    c.muted = s.muted;
    c.deemphasis_us = s.deemphasis_us;
    c.force_mono = s.force_mono;
    c.waterfall_lines_per_s = s.waterfall_lines_per_s;
    return c;
}

std::vector<Channel> bookmark_channels(const std::vector<Bookmark>& bms, const std::string& group) {
    std::vector<Channel> out;
    for (const Bookmark& b : bms) {
        if (group.empty() || b.group == group) out.push_back(Channel{b.freq, b.mode, b.bandwidth, b.name});
    }
    return out;
}

/// Pick a name for a new Bookmark: the station's PS if RDS has one, otherwise the Band name.
std::string suggest_name(const Settings& s, const Snapshot& snap) {
    if (s.mode == Mode::WFM && snap.rds.ps_mask == 0xF) {
        std::string ps = rds_ps(snap.rds);
        while (!ps.empty() && ps.back() == ' ') ps.pop_back();
        if (!ps.empty()) return ps;
    }
    if (const auto b = band_at(s.vfo_hz)) return std::string(b->name) + " " + format_mhz(s.vfo_hz);
    return format_mhz(s.vfo_hz);
}

}  // namespace

App::App(Logger& log, Engine& engine, Paths paths, Settings settings, std::vector<Bookmark> bookmarks,
         std::vector<Banner> notices, bool force_sim)
    : log_(log), engine_(engine), paths_(std::move(paths)), settings_(std::move(settings)), saved_(settings_),
      bookmarks_(std::move(bookmarks)), force_sim_(force_sim) {
    ui_.banners = std::move(notices);
    for (Banner& b : ui_.banners) {
        if (!b.error) b.expires_s = 15.0;  // startup information fades; errors stay until dismissed
    }
    ui_.devices = list_devices();
    if (!force_sim_ && settings_.device_serial.empty() && ui_.devices.size() == 1) {
        settings_.device_serial = kSimSerial;
        ui_.banners.push_back(Banner{"No Dongle found, so Aerial is using the Simulated Device. Press Start to listen.", false, 0.0});
    }
    log_.set_debug(settings_.log_debug);
    push_engine_settings();
}

void App::banner(std::string text, bool error, double now_s) {
    // Errors stay until dismissed; information fades after 10 s.
    ui_.banners.push_back(Banner{std::move(text), error, error ? 0.0 : now_s + 10.0});
}

void App::push_engine_settings() {
    DeviceSettings d = device_from(settings_);
    if (force_sim_) d.serial = kSimSerial;
    engine_.set_device(d);
    engine_.set_chain(chain_from(settings_, ui_.peak_reset));
    engine_.set_audio_output(settings_.audio_output);
}

void App::save_bookmarks() {
    if (auto r = write_atomic(paths_.bookmarks_file, encode_bookmarks(bookmarks_)); !r) {
        log_.log(LogLevel::Error, "config.rejected", "Couldn't save Bookmarks", {{"reason", r.error().message}});
        ui_.banners.push_back(Banner{"Couldn't save Bookmarks: " + r.error().message, true, 0.0});
    }
}

void App::show_hidden_views() {
    ui_.scan_source = ScanSource::Range;
    settings_ = with_mode(settings_, Mode::WFM);
    push_engine_settings();
}

void App::flush() {
    if (settings_ == saved_ || !can_save_settings_) return;
    if (auto r = write_atomic(paths_.settings_file, encode_settings(settings_)); r) {
        saved_ = settings_;
    } else {
        can_save_settings_ = false;
        log_.log(LogLevel::Error, "config.rejected", "Couldn't save settings", {{"reason", r.error().message}});
        ui_.banners.push_back(Banner{"Settings can't be saved: " + r.error().message, true, 0.0});
    }
}

std::filesystem::path App::recordings_path() const {
    const char* env = std::getenv(kExportDirEnv);
    return expand_home(recordings_folder(settings_.recordings_dir, env != nullptr ? env : ""));
}

void App::run_action(const Action& a, double now_s) {
    const std::filesystem::path rec_dir = recordings_path();
    switch (a.kind) {
        case ActionKind::Start:
            if (log_.halted()) {
                banner("Aerial is Halted because the logs are full. Fix the log folder, then press Retry.", true, now_s);
                break;
            }
            engine_.retry_audio();
            engine_.start();
            break;
        case ActionKind::Stop:
            scan_ = scan_stop(std::move(scan_));
            engine_.stop();
            break;
        case ActionKind::RefreshDevices: ui_.devices = list_devices(); break;
        case ActionKind::RecordIq: engine_.start_iq_recording(rec_dir, settings_.vfo_hz); break;
        case ActionKind::StopIq: engine_.stop_iq_recording(); break;
        case ActionKind::RecordAudio: engine_.start_audio_recording(rec_dir, settings_.vfo_hz, settings_.mode); break;
        case ActionKind::StopAudio: engine_.stop_audio_recording(); break;
        case ActionKind::OpenRecordings:
            (void)make_dirs(rec_dir, 0755);
            open_folder(rec_dir);
            break;
        case ActionKind::OpenLogs: open_folder(log_.dir()); break;
        case ActionKind::RetryLogs: log_.retry(); break;
        case ActionKind::RetryAudio: engine_.retry_audio(); break;
        case ActionKind::AddBookmark: {
            const auto band = band_at(settings_.vfo_hz);
            bookmarks_ = add_bookmark(std::move(bookmarks_),
                                      Bookmark{suggest_name(settings_, engine_.snapshot()), settings_.vfo_hz, settings_.mode,
                                               settings_.bandwidth_hz, band ? std::string(band->name) : std::string{}});
            save_bookmarks();
            banner("Bookmark added", false, now_s);
            break;
        }
        case ActionKind::SaveBookmark:
            if (ui_.edit_target >= 0) {
                bookmarks_ = replace_bookmark(std::move(bookmarks_), static_cast<std::size_t>(ui_.edit_target), ui_.edit_buffer);
                save_bookmarks();
            }
            ui_.edit_target = -1;
            ui_.editing_bookmark = -1;
            break;
        case ActionKind::DeleteBookmark:
            bookmarks_ = remove_bookmark(std::move(bookmarks_), a.index);
            save_bookmarks();
            break;
        case ActionKind::TuneBookmark:
            if (a.index < bookmarks_.size()) settings_ = apply_bookmark(settings_, bookmarks_[a.index]);
            break;
        case ActionKind::ScanStart: {
            std::vector<Channel> list;
            ui_.scan_error.clear();
            if (ui_.scan_source == ScanSource::Bookmarks) {
                list = bookmark_channels(bookmarks_, ui_.scan_group);
            } else {
                auto r = range_channels(ui_.range_start_hz, ui_.range_stop_hz, ui_.range_step_hz, ui_.range_mode,
                                        default_bandwidth(ui_.range_mode));
                if (!r) {
                    ui_.scan_error = r.error().message;
                    break;
                }
                list = std::move(*r);
            }
            const ScanInput in{static_cast<Millis>(now_s * 1000.0), false, settings_.center_hz, settings_.sample_rate_hz};
            const ScanTiming t{80, 20, settings_.scan_dwell_ms, settings_.scan_hang_ms};
            auto st = scan_start(std::move(list), settings_.squelch_dbfs, in, t);
            if (!st) {
                ui_.scan_error = st.error().message;
                break;
            }
            if (!engine_.running()) engine_.start();
            scan_ = std::move(st->state);
            if (st->tune) settings_ = apply_bookmark(settings_, Bookmark{st->tune->label, st->tune->freq, st->tune->mode, st->tune->bandwidth, ""});
            break;
        }
        case ActionKind::ScanStop: scan_ = scan_stop(std::move(scan_)); break;
        case ActionKind::ScanSkip:
        case ActionKind::ScanLockout: {
            const ScanInput in{static_cast<Millis>(now_s * 1000.0), false, settings_.center_hz, settings_.sample_rate_hz};
            const ScanTiming t{80, 20, settings_.scan_dwell_ms, settings_.scan_hang_ms};
            ScanStep step = a.kind == ActionKind::ScanSkip ? scan_skip(std::move(scan_), in, t) : scan_lockout(std::move(scan_), in, t);
            scan_ = std::move(step.state);
            if (step.tune) settings_ = apply_bookmark(settings_, Bookmark{step.tune->label, step.tune->freq, step.tune->mode, step.tune->bandwidth, ""});
            break;
        }
        case ActionKind::ScanUnlock: scan_ = scan_unlock(std::move(scan_), a.hz); break;
        case ActionKind::SquelchAuto: {
            const Snapshot snap = engine_.snapshot();
            if (snap.status == DeviceStatus::Streaming) settings_.squelch_dbfs = squelch_auto(snap.meter.noise_dbfs);
            else banner("Start the radio first, so Auto can measure the noise", false, now_s);
            break;
        }
    }
}

void App::tick_scanner(double now_s) {
    if (scan_.phase == ScanPhase::Idle) return;
    const Snapshot snap = engine_.snapshot();
    if (snap.status != DeviceStatus::Streaming && snap.status != DeviceStatus::Starting) {
        scan_ = scan_stop(std::move(scan_));
        return;
    }
    const ScanInput in{static_cast<Millis>(now_s * 1000.0), snap.squelch_open, settings_.center_hz, settings_.sample_rate_hz};
    const ScanTiming t{80, 20, settings_.scan_dwell_ms, settings_.scan_hang_ms};
    ScanStep step = scan_tick(std::move(scan_), in, t);
    scan_ = std::move(step.state);
    if (step.tune) {
        settings_ = apply_bookmark(settings_, Bookmark{step.tune->label, step.tune->freq, step.tune->mode, step.tune->bandwidth, ""});
    }
}

void App::apply(const Settings& next, const UiState& next_ui, const std::vector<Action>& actions, double now_s) {
    const bool device_changed = next.device_serial != settings_.device_serial;
    if (device_changed) force_sim_ = false;  // picking a Device in the Source card ends --sim
    settings_ = next;
    ui_ = next_ui;
    for (const Action& a : actions) run_action(a, now_s);
    if (device_changed && engine_.running()) {
        engine_.stop();
        push_engine_settings();
        engine_.start();
    }
    log_.set_debug(settings_.log_debug);
    push_engine_settings();
    if (settings_ != saved_) {
        if (dirty_since_ < 0) dirty_since_ = now_s;
        // Save half a second after the last change (spec: Settings and saved files).
        if (now_s - dirty_since_ > 0.5) {
            flush();
            dirty_since_ = -1;
        }
    } else {
        dirty_since_ = -1;
    }
}

void App::frame(const Fonts& fonts, float dpi, double now_s) {
    const Palette p = palette_for(settings_.theme);
    const Snapshot snap = engine_.snapshot();
    for (const Notice& n : engine_.take_notices()) banner(n.text, n.error, now_s);
    // A hardware retune or new Sample Rate makes the old history lie about frequencies, so start it fresh.
    if (snap.spectrum_rate != waterfall_rate_ || snap.spectrum_center != waterfall_center_) {
        waterfall_.clear();
        waterfall_rate_ = snap.spectrum_rate;
        waterfall_center_ = snap.spectrum_center;
    }
    for (const auto& row : engine_.take_waterfall_rows()) waterfall_.push(row, settings_.db_bottom, settings_.db_top, settings_.colormap);
    waterfall_.recolor_if_changed(settings_.db_bottom, settings_.db_top, settings_.colormap);
    log_.maintain();
    // Logging skill: when logs can't be cleaned, stop all user-facing work but stay open (spec: Logging, Halt).
    if (log_.halted() && engine_.running()) {
        scan_ = scan_stop(std::move(scan_));
        engine_.stop_iq_recording();
        engine_.stop_audio_recording();
        engine_.stop();
    }
    tick_scanner(now_s);

    // Frame drafts: drawing edits these copies; apply() compares and commits them.
    Settings s = settings_;
    UiState ui = ui_;
    std::vector<Action> actions;
    const FrameModel m{snap,
                       bookmarks_,
                       scan_,
                       log_.halted(),
                       log_.dir().string(),
                       recordings_path().string(),
                       dpi,
                       now_s};

    const ImGuiViewport* vp = ImGui::GetMainViewport();
    ImGui::SetNextWindowPos(vp->WorkPos);
    ImGui::SetNextWindowSize(vp->WorkSize);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(0, 0));
    ImGui::Begin("Aerial", nullptr,
                 ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoBringToFrontOnFocus |
                     ImGuiWindowFlags_NoSavedSettings);
    ImGui::PopStyleVar();
    const float fh = ImGui::GetFontSize();
    const float top_h = fh * 6.1f;
    const float status_h = fh * 2.2f;

    ImGui::PushStyleColor(ImGuiCol_ChildBg, ImGui::ColorConvertU32ToFloat4(p.panel));
    ImGui::BeginChild("top", ImVec2(0, top_h), ImGuiChildFlags_None, ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
    draw_top_bar(m, s, ui, actions, fonts, p);
    ImGui::EndChild();
    ImGui::PopStyleColor();
    ImGui::GetWindowDrawList()->AddLine(ImVec2(vp->WorkPos.x, vp->WorkPos.y + top_h), ImVec2(vp->WorkPos.x + vp->WorkSize.x, vp->WorkPos.y + top_h), p.border);

    const float slider_h = freq_slider_height();
    const float body_h = ImGui::GetContentRegionAvail().y - status_h - slider_h;
    const float sidebar_w = std::clamp(static_cast<float>(s.sidebar_px) * dpi, 200.0f, vp->WorkSize.x * 0.5f);
    ImGui::PushStyleColor(ImGuiCol_ChildBg, ImGui::ColorConvertU32ToFloat4(p.panel));
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(fh * 0.7f, fh * 0.7f));
    ImGui::BeginChild("sidebar", ImVec2(sidebar_w, body_h), ImGuiChildFlags_AlwaysUseWindowPadding);
    draw_sidebar(m, s, ui, actions, p);
    ImGui::EndChild();
    ImGui::PopStyleVar();
    ImGui::PopStyleColor();

    // Splitter: drag to resize the sidebar.
    ImGui::SameLine(0, 0);
    ImGui::InvisibleButton("##split", ImVec2(fh * 0.45f, body_h));
    if (ImGui::IsItemHovered() || ImGui::IsItemActive()) ImGui::SetMouseCursor(ImGuiMouseCursor_ResizeEW);
    if (ImGui::IsItemActive()) s.sidebar_px = std::clamp(static_cast<int>((sidebar_w + ImGui::GetIO().MouseDelta.x) / dpi), 240, 700);
    {
        const ImVec2 a = ImGui::GetItemRectMin(), b = ImGui::GetItemRectMax();
        const float x = (a.x + b.x) * 0.5f;
        ImGui::GetWindowDrawList()->AddLine(ImVec2(x, a.y), ImVec2(x, b.y), ImGui::IsItemActive() ? p.accent : p.border);
    }
    ImGui::SameLine(0, 0);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(fh * 0.6f, fh * 0.6f));
    ImGui::PushStyleColor(ImGuiCol_ChildBg, ImGui::ColorConvertU32ToFloat4(p.bg));
    ImGui::BeginChild("main", ImVec2(0, body_h), ImGuiChildFlags_AlwaysUseWindowPadding, ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
    draw_banners(m, ui, actions, p);
    if (s.mode == Mode::WFM) draw_rds_strip(m, fonts, p);
    draw_spectrum_area(m, s, ui, waterfall_, p, ImGui::GetContentRegionAvail());
    ImGui::EndChild();
    ImGui::PopStyleColor();
    ImGui::PopStyleVar();

    // Frequency Slider: the whole tunable range under the waterfall.
    ImGui::PushStyleColor(ImGuiCol_ChildBg, ImGui::ColorConvertU32ToFloat4(p.panel));
    ImGui::BeginChild("freq_slider", ImVec2(0, slider_h), ImGuiChildFlags_None, ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
    {
        const ImVec2 a = ImGui::GetWindowPos();
        ImGui::GetWindowDrawList()->AddLine(a, ImVec2(a.x + ImGui::GetWindowWidth(), a.y), p.border);
    }
    draw_freq_slider(s, ui, p);
    ImGui::EndChild();
    ImGui::PopStyleColor();

    ImGui::PushStyleColor(ImGuiCol_ChildBg, ImGui::ColorConvertU32ToFloat4(p.panel));
    ImGui::BeginChild("status", ImVec2(0, status_h), ImGuiChildFlags_None, ImGuiWindowFlags_NoScrollbar);
    draw_status_bar(m, s, p);
    ImGui::EndChild();
    ImGui::PopStyleColor();
    ImGui::End();

    apply(s, ui, actions, now_s);
}

}  // namespace aerial::ui
