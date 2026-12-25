/// @file settings.hpp
/// @brief Settings and their JSON form (see spec: Settings and saved files).
#pragma once

#include <string>
#include <vector>

#include "colormap.hpp"
#include "freq.hpp"
#include "types.hpp"

namespace aerial {

/// Light or Dark, chosen explicitly (spec: Appearance).
enum class Theme : std::uint8_t { Light, Dark };

/// Font size limits in points (spec: Appearance).
inline constexpr int kFontMinPt = 7;
inline constexpr int kFontMaxPt = 24;
inline constexpr int kFontDefaultPt = 11;

/// The built-in recordings folder, used when start.scm gives no exports folder.
inline constexpr const char* kDefaultRecordingsDir = "~/aerial-recordings";

/// Environment variable start.scm sets to the checkout's sdr-app/exports folder (ignored by git).
inline constexpr const char* kExportDirEnv = "AERIAL_EXPORT_DIR";

/// Every saved setting. Field names match settings.json, units are in the names.
struct Settings {
    int version = 1;
    std::string device_serial;  ///< "" = first Dongle, "sim" = Simulated Device
    Hz vfo_hz = 100'100'000;
    Hz center_hz = 100'100'000;
    Mode mode = Mode::WFM;
    Hz bandwidth_hz = 200'000;
    Hz step_hz = 100'000;
    Hz sample_rate_hz = 2'400'000;
    int gain_tenth_db = 297;
    bool tuner_agc = false;
    bool rtl_agc = false;
    bool bias_tee = false;
    bool offset_tuning = false;
    bool dc_removal = true;
    DirectSampling direct_sampling = DirectSampling::Off;
    int ppm = 0;
    int volume_pct = 60;
    bool muted = false;
    float squelch_dbfs = -120.0f;
    int deemphasis_us = 75;
    bool force_mono = false;
    int fft_size = 4096;
    float averaging = 0.6f;
    bool peak_hold = false;
    float db_top = -10.0f;
    float db_bottom = -110.0f;
    int waterfall_lines_per_s = 25;
    Colormap colormap = Colormap::Ocean;
    Theme theme = Theme::Dark;
    int font_size_pt = kFontDefaultPt;
    int sidebar_px = 340;
    SliderView slider_view;  ///< the Frequency Slider's zoom, kept across launches
    std::string recordings_dir = kDefaultRecordingsDir;
    std::string audio_output;  ///< sound output (PulseAudio sink name); "" = System default
    int scan_dwell_ms = 150;
    int scan_hang_ms = 2000;
    bool log_debug = false;

    bool operator==(const Settings&) const = default;
};

/// The Sample Rates the Dongle offers, in samples per second (spec: Gain and Device settings).
const std::vector<Hz>& sample_rates();

/// Settings read from a file, with the names of fields that were bad and fell back to defaults.
struct DecodedSettings {
    Settings settings;
    std::vector<std::string> rejected;
};

/// Read settings from JSON text.
/// Unknown fields are ignored; each bad value falls back to its default and is named in `rejected`.
/// @param text the file's contents.
/// @return the settings, or an Error of kind "corrupt" when the text isn't a JSON object.
Result<DecodedSettings> decode_settings(const std::string& text);

/// Write settings as pretty JSON text.
/// @param settings what to save.
std::string encode_settings(const Settings& settings);

/// Return a copy with the font size moved by a number of points, kept inside the limits.
/// @param settings current settings.
/// @param delta_pt +1 for A+, -1 for A-.
Settings step_font(Settings settings, int delta_pt);

/// Return a copy that switches Mode and takes that Mode's default Bandwidth.
/// @param settings current settings.
/// @param mode the new Mode.
Settings with_mode(Settings settings, Mode mode);

/// Return a copy tuned to a VFO Frequency, using the retune rule and the allowed range.
/// @param settings current settings.
/// @param vfo the wanted VFO Frequency.
Settings tune(Settings settings, Hz vfo);

/// Return a copy with Direct Sampling changed; the VFO moves into the new range if it falls outside.
/// @param settings current settings.
/// @param ds the new Direct Sampling setting.
Settings with_direct_sampling(Settings settings, DirectSampling ds);

/// Return a copy with the Sample Rate changed and the Center Frequency kept valid.
/// @param settings current settings.
/// @param rate the new Sample Rate.
Settings with_sample_rate(Settings settings, Hz rate);

/// Return the folder recordings go to: the user's chosen folder, except that the built-in
/// default gives way to the exports folder start.scm names, so recordings stay in the checkout.
/// @param setting the recordings_dir setting.
/// @param export_dir the value of kExportDirEnv, or "" when unset.
std::string recordings_folder(const std::string& setting, const std::string& export_dir);

}  // namespace aerial
