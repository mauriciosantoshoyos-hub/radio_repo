#include "settings.hpp"

#include <algorithm>
#include <nlohmann/json.hpp>

#include "freq.hpp"
#include "modes.hpp"
#include "fft.hpp"

namespace aerial {

using nlohmann::json;

const std::vector<Hz>& sample_rates() {
    static const std::vector<Hz> kRates{250'000, 1'024'000, 1'400'000, 1'800'000, 1'920'000,
                                        2'048'000, 2'400'000, 2'560'000, 2'880'000, 3'200'000};
    return kRates;
}

namespace {

std::string_view ds_name(DirectSampling ds) {
    switch (ds) {
        case DirectSampling::Off: return "off";
        case DirectSampling::I: return "i";
        case DirectSampling::Q: return "q";
    }
    return "off";
}

/// Read one field: missing keeps the default silently; present but bad keeps the default and is reported.
class Reader {
public:
    Reader(const json& j, std::vector<std::string>& rejected) : j_(j), rejected_(rejected) {}

    template <class T, class Ok>
    void read(const char* key, T& field, Ok ok) {
        if (!j_.contains(key)) return;
        const json& v = j_.at(key);
        bool good = false;
        if constexpr (std::is_same_v<T, bool>) {
            if (v.is_boolean()) {
                const bool b = v.get<bool>();
                good = ok(b);
                if (good) field = b;
            }
        } else if constexpr (std::is_same_v<T, std::string>) {
            if (v.is_string()) {
                const std::string s = v.get<std::string>();
                good = ok(s);
                if (good) field = s;
            }
        } else if constexpr (std::is_floating_point_v<T>) {
            if (v.is_number()) {
                const T x = v.get<T>();
                good = ok(x);
                if (good) field = x;
            }
        } else {
            if (v.is_number_integer()) {
                const T x = v.get<T>();
                good = ok(x);
                if (good) field = x;
            }
        }
        if (!good) rejected_.emplace_back(key);
    }

    template <class E, class Parse>
    void read_enum(const char* key, E& field, Parse parse) {
        if (!j_.contains(key)) return;
        const json& v = j_.at(key);
        if (v.is_string()) {
            if (const auto e = parse(v.get<std::string>())) {
                field = *e;
                return;
            }
        }
        rejected_.emplace_back(key);
    }

private:
    const json& j_;
    std::vector<std::string>& rejected_;
};

std::optional<DirectSampling> parse_ds(const std::string& s) {
    if (s == "off") return DirectSampling::Off;
    if (s == "i") return DirectSampling::I;
    if (s == "q") return DirectSampling::Q;
    return std::nullopt;
}

std::optional<Theme> parse_theme(const std::string& s) {
    if (s == "light") return Theme::Light;
    if (s == "dark") return Theme::Dark;
    return std::nullopt;
}

auto in_range(auto lo, auto hi) {
    return [lo, hi](auto v) { return v >= lo && v <= hi; };
}

Settings fix_cross_field(Settings s, std::vector<std::string>& rejected) {
    s.bandwidth_hz = clamp_bandwidth(s.mode, s.bandwidth_hz);
    if (s.db_top - s.db_bottom < 10.0f) {
        rejected.emplace_back("db_top");
        s.db_top = Settings{}.db_top;
        s.db_bottom = Settings{}.db_bottom;
    }
    if (s.slider_view.hi - s.slider_view.lo < kSliderMinSpanHz) {
        rejected.emplace_back("slider_low_hz");
        s.slider_view = SliderView{};
    }
    if (!check_range(s.vfo_hz, s.direct_sampling)) {
        rejected.emplace_back("vfo_hz");
        s.vfo_hz = clamp_to_range(s.vfo_hz, s.direct_sampling);
    }
    if (!check_range(s.center_hz, s.direct_sampling) || needs_retune(s.center_hz, s.sample_rate_hz, s.vfo_hz)) {
        s.center_hz = s.vfo_hz;
    }
    return s;
}

}  // namespace

Result<DecodedSettings> decode_settings(const std::string& text) {
    const json j = json::parse(text, nullptr, false);
    if (j.is_discarded() || !j.is_object()) return fail("corrupt", "Settings file isn't valid JSON");
    Settings s;
    std::vector<std::string> rejected;
    Reader r(j, rejected);
    const auto any = [](const auto&) { return true; };
    r.read("version", s.version, any);
    r.read("device_serial", s.device_serial, any);
    r.read("vfo_hz", s.vfo_hz, in_range(kDirectMinHz, kTunerMaxHz));
    r.read("center_hz", s.center_hz, in_range(kDirectMinHz, kTunerMaxHz));
    r.read_enum("mode", s.mode, [](const std::string& m) { return parse_mode(m); });
    s.bandwidth_hz = default_bandwidth(s.mode);
    r.read("bandwidth_hz", s.bandwidth_hz, [&s](Hz v) {
        const auto lim = bandwidth_limits(s.mode);
        return v >= lim.min && v <= lim.max;
    });
    r.read("step_hz", s.step_hz, in_range(Hz{10}, Hz{1'000'000}));
    r.read("sample_rate_hz", s.sample_rate_hz,
           [](Hz v) { return std::ranges::find(sample_rates(), v) != sample_rates().end(); });
    r.read("gain_tenth_db", s.gain_tenth_db, in_range(0, 600));
    r.read("tuner_agc", s.tuner_agc, any);
    r.read("rtl_agc", s.rtl_agc, any);
    r.read("bias_tee", s.bias_tee, any);
    r.read("offset_tuning", s.offset_tuning, any);
    r.read("dc_removal", s.dc_removal, any);
    r.read_enum("direct_sampling", s.direct_sampling, parse_ds);
    r.read("ppm", s.ppm, in_range(-200, 200));
    r.read("volume_pct", s.volume_pct, in_range(0, 100));
    r.read("muted", s.muted, any);
    r.read("squelch_dbfs", s.squelch_dbfs, in_range(-120.0f, 0.0f));
    r.read("deemphasis_us", s.deemphasis_us, [](int v) { return v == 50 || v == 75; });
    r.read("force_mono", s.force_mono, any);
    r.read("fft_size", s.fft_size,
           [](int v) { return v >= 1024 && v <= 16384 && is_power_of_two(static_cast<std::size_t>(v)); });
    r.read("averaging", s.averaging, in_range(0.0f, 0.95f));
    r.read("peak_hold", s.peak_hold, any);
    r.read("db_top", s.db_top, in_range(-150.0f, 20.0f));
    r.read("db_bottom", s.db_bottom, in_range(-160.0f, 10.0f));
    r.read("waterfall_lines_per_s", s.waterfall_lines_per_s, in_range(5, 60));
    r.read_enum("colormap", s.colormap, [](const std::string& m) { return parse_colormap(m); });
    r.read_enum("theme", s.theme, parse_theme);
    r.read("font_size_pt", s.font_size_pt, in_range(kFontMinPt, kFontMaxPt));
    r.read("sidebar_px", s.sidebar_px, in_range(240, 700));
    r.read("slider_low_hz", s.slider_view.lo, in_range(kDirectMinHz, kTunerMaxHz));
    r.read("slider_high_hz", s.slider_view.hi, in_range(kDirectMinHz, kTunerMaxHz));
    r.read("recordings_dir", s.recordings_dir, [](const std::string& d) { return !d.empty(); });
    r.read("audio_output", s.audio_output, any);
    r.read("scan_dwell_ms", s.scan_dwell_ms, in_range(50, 5000));
    r.read("scan_hang_ms", s.scan_hang_ms, in_range(0, 30000));
    r.read("log_debug", s.log_debug, any);
    s = fix_cross_field(std::move(s), rejected);
    return DecodedSettings{std::move(s), std::move(rejected)};
}

std::string encode_settings(const Settings& s) {
    json j = json::object();
    j["version"] = s.version;
    j["device_serial"] = s.device_serial;
    j["vfo_hz"] = s.vfo_hz;
    j["center_hz"] = s.center_hz;
    j["mode"] = std::string(mode_name(s.mode));
    j["bandwidth_hz"] = s.bandwidth_hz;
    j["step_hz"] = s.step_hz;
    j["sample_rate_hz"] = s.sample_rate_hz;
    j["gain_tenth_db"] = s.gain_tenth_db;
    j["tuner_agc"] = s.tuner_agc;
    j["rtl_agc"] = s.rtl_agc;
    j["bias_tee"] = s.bias_tee;
    j["offset_tuning"] = s.offset_tuning;
    j["dc_removal"] = s.dc_removal;
    j["direct_sampling"] = std::string(ds_name(s.direct_sampling));
    j["ppm"] = s.ppm;
    j["volume_pct"] = s.volume_pct;
    j["muted"] = s.muted;
    j["squelch_dbfs"] = s.squelch_dbfs;
    j["deemphasis_us"] = s.deemphasis_us;
    j["force_mono"] = s.force_mono;
    j["fft_size"] = s.fft_size;
    j["averaging"] = s.averaging;
    j["peak_hold"] = s.peak_hold;
    j["db_top"] = s.db_top;
    j["db_bottom"] = s.db_bottom;
    j["waterfall_lines_per_s"] = s.waterfall_lines_per_s;
    j["colormap"] = std::string(colormap_name(s.colormap));
    j["theme"] = s.theme == Theme::Light ? "light" : "dark";
    j["font_size_pt"] = s.font_size_pt;
    j["sidebar_px"] = s.sidebar_px;
    j["slider_low_hz"] = s.slider_view.lo;
    j["slider_high_hz"] = s.slider_view.hi;
    j["recordings_dir"] = s.recordings_dir;
    j["audio_output"] = s.audio_output;
    j["scan_dwell_ms"] = s.scan_dwell_ms;
    j["scan_hang_ms"] = s.scan_hang_ms;
    j["log_debug"] = s.log_debug;
    return j.dump(2) + "\n";
}

Settings step_font(Settings settings, int delta_pt) {
    settings.font_size_pt = std::clamp(settings.font_size_pt + delta_pt, kFontMinPt, kFontMaxPt);
    return settings;
}

Settings with_mode(Settings settings, Mode mode) {
    settings.mode = mode;
    settings.bandwidth_hz = default_bandwidth(mode);
    if (mode == Mode::WFM) settings.step_hz = std::max<Hz>(settings.step_hz, 100'000);
    return settings;
}

Settings tune(Settings settings, Hz vfo) {
    const Tuning t = retune(Tuning{settings.center_hz, settings.vfo_hz}, vfo, settings.sample_rate_hz,
                            settings.direct_sampling);
    settings.center_hz = t.center;
    settings.vfo_hz = t.vfo;
    return settings;
}

Settings with_direct_sampling(Settings settings, DirectSampling ds) {
    settings.direct_sampling = ds;
    const Hz v = clamp_to_range(settings.vfo_hz, ds);
    settings.vfo_hz = v;
    settings.center_hz = clamp_to_range(settings.center_hz, ds);
    return tune(std::move(settings), v);
}

Settings with_sample_rate(Settings settings, Hz rate) {
    settings.sample_rate_hz = rate;
    return tune(std::move(settings), settings.vfo_hz);
}

std::string recordings_folder(const std::string& setting, const std::string& export_dir) {
    return setting == kDefaultRecordingsDir && !export_dir.empty() ? export_dir : setting;
}

}  // namespace aerial
