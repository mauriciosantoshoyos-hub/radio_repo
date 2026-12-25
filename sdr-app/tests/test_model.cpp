#include <algorithm>

#include "../src/core/bookmarks.hpp"
#include "../src/core/colormap.hpp"
#include "../src/core/scanner.hpp"
#include "../src/core/outputs.hpp"
#include "../src/core/settings.hpp"
#include "../src/core/squelch.hpp"
#include "../src/core/view.hpp"
#include "check.hpp"

namespace aerial::test {

namespace {

bool rejected(const DecodedSettings& d, const std::string& key) {
    return std::ranges::find(d.rejected, key) != d.rejected.end();
}

ScanInput at(Millis now, bool open) { return ScanInput{now, open, 146'000'000, 2'400'000}; }

std::vector<Channel> three() {
    return {Channel{146'100'000, Mode::NFM, 12'500, "a"}, Channel{146'200'000, Mode::NFM, 12'500, "b"},
            Channel{146'300'000, Mode::NFM, 12'500, "c"}};
}

}  // namespace

void add_model_tests(Suite& s) {
    s.push_back({"settings: round trip and defaults", [](Ctx& c) {
        Settings a;
        a.vfo_hz = 162'550'000;
        a.center_hz = 162'000'000;
        a.mode = Mode::NFM;
        a.bandwidth_hz = 12'500;
        a.theme = Theme::Light;
        a.font_size_pt = 14;
        a.colormap = Colormap::Fire;
        a.direct_sampling = DirectSampling::Off;
        const auto d = decode_settings(encode_settings(a));
        CHECK(c, d.has_value());
        CHECK(c, d->settings == a);
        CHECK(c, d->rejected.empty());
        const auto empty = decode_settings("{}");
        CHECK(c, empty->settings == Settings{});
    }});
    s.push_back({"settings: recordings go to start.scm's exports folder unless the user chose one", [](Ctx& c) {
        CHECK(c, recordings_folder(kDefaultRecordingsDir, "/src/radio_repo/sdr-app/exports") ==
                     "/src/radio_repo/sdr-app/exports");
        CHECK(c, recordings_folder(kDefaultRecordingsDir, "") == kDefaultRecordingsDir);
        CHECK(c, recordings_folder("~/radio", "/src/radio_repo/sdr-app/exports") == "~/radio");
    }});
    s.push_back({"outputs: the saved output is used, or System default when it's gone", [](Ctx& c) {
        const std::vector<OutputDevice> outs{{"alsa_output.usb-Focusrite", "Scarlett 2i2 USB"},
                                             {"alsa_output.pci-hdmi", "HDMI Audio"}};
        CHECK(c, choose_output("", outs, true).sink.empty() && !choose_output("", outs, true).fell_back);
        CHECK(c, choose_output("alsa_output.pci-hdmi", outs, true).sink == "alsa_output.pci-hdmi");
        const auto gone = choose_output("bluez_sink.headphones", outs, true);
        CHECK(c, gone.sink.empty() && gone.fell_back);
        const auto early = choose_output("bluez_sink.headphones", {}, false);  // no list yet: try it as is
        CHECK(c, early.sink == "bluez_sink.headphones" && !early.fell_back);
        CHECK(c, output_label("", outs) == kSystemDefaultOutput);
        CHECK(c, output_label("alsa_output.usb-Focusrite", outs) == "Scarlett 2i2 USB");
        CHECK(c, output_label("bluez_sink.headphones", outs) == "bluez_sink.headphones (not connected)");
        CHECK(c, output_label("x", {{"x", ""}}) == "x");
        CHECK(c, fallback_notice("bluez_sink.headphones").find("bluez_sink.headphones") != std::string::npos);
    }});
    s.push_back({"settings: the sound output is saved and read back", [](Ctx& c) {
        Settings a;
        a.audio_output = "alsa_output.usb-Focusrite";
        const auto d = decode_settings(encode_settings(a));
        CHECK(c, d.has_value() && d->settings.audio_output == "alsa_output.usb-Focusrite");
        CHECK(c, Settings{}.audio_output.empty());
    }});
    s.push_back({"settings: every bad value falls back and is named", [](Ctx& c) {
        const auto d = decode_settings(R"({"vfo_hz": 5, "mode": "FM", "fft_size": 1000, "volume_pct": 300,
            "theme": "blue", "font_size_pt": 40, "sample_rate_hz": 1234567, "deemphasis_us": 60,
            "colormap": "rainbow", "squelch_dbfs": 10, "direct_sampling": "x", "averaging": "lots",
            "db_top": -100, "db_bottom": -95, "unknown_field": true})");
        CHECK(c, d.has_value());
        const Settings def;
        CHECK(c, d->settings.vfo_hz == def.vfo_hz);
        CHECK(c, d->settings.mode == def.mode);
        CHECK(c, d->settings.fft_size == def.fft_size);
        CHECK(c, d->settings.volume_pct == def.volume_pct);
        CHECK(c, d->settings.theme == def.theme);
        CHECK(c, d->settings.font_size_pt == def.font_size_pt);
        CHECK(c, d->settings.db_top == def.db_top && d->settings.db_bottom == def.db_bottom);
        for (const char* k : {"vfo_hz", "mode", "fft_size", "volume_pct", "theme", "font_size_pt", "sample_rate_hz",
                              "deemphasis_us", "colormap", "squelch_dbfs", "direct_sampling", "averaging", "db_top"}) {
            CHECK(c, rejected(*d, k));
        }
        CHECK(c, !rejected(*d, "unknown_field"));
    }});
    s.push_back({"settings: corrupt JSON is an error value; font steps clamp", [](Ctx& c) {
        CHECK(c, decode_settings("{not json").error().kind == "corrupt");
        CHECK(c, decode_settings("[1,2]").error().kind == "corrupt");
        Settings st;
        CHECK(c, step_font(st, 1).font_size_pt == 12);
        CHECK(c, step_font(st, -1).font_size_pt == 10);
        st.font_size_pt = kFontMaxPt;
        CHECK(c, step_font(st, 1).font_size_pt == kFontMaxPt);
        st.font_size_pt = kFontMinPt;
        CHECK(c, step_font(st, -1).font_size_pt == kFontMinPt);
        CHECK(c, with_mode(Settings{}, Mode::USB).bandwidth_hz == 2'800);
    }});
    s.push_back({"settings: VFO outside Direct Sampling range is clamped; far center is recentered", [](Ctx& c) {
        const auto d = decode_settings(R"({"direct_sampling":"q","vfo_hz":100000000,"center_hz":100000000})");
        CHECK(c, d->settings.vfo_hz == 28'800'000);
        CHECK(c, d->settings.center_hz == 28'800'000);
        CHECK(c, rejected(*d, "vfo_hz"));
    }});
    s.push_back({"bookmarks: round trip, bad entries skipped, corrupt file", [](Ctx& c) {
        std::vector<Bookmark> list;
        list = add_bookmark(list, Bookmark{"Weather", 162'550'000, Mode::NFM, 12'500, "WX"});
        list = add_bookmark(list, Bookmark{"Rock", 100'100'000, Mode::WFM, 200'000, "FM"});
        CHECK(c, list.front().name == "Rock");  // sorted by frequency
        const auto d = decode_bookmarks(encode_bookmarks(list));
        CHECK(c, d->first == list);
        CHECK(c, d->second == 0);
        const auto bad = decode_bookmarks(R"([{"name":"x"},{"freq_hz":5,"mode":"NFM"},{"freq_hz":146520000,"mode":"NFM"}])");
        CHECK(c, bad->first.size() == 1);
        CHECK(c, bad->second == 2);
        CHECK(c, decode_bookmarks("{").error().kind == "corrupt");
        CHECK(c, remove_bookmark(list, 0).size() == 1);
        CHECK(c, remove_bookmark(list, 9).size() == 2);
        CHECK(c, replace_bookmark(list, 0, Bookmark{"Z", 500'000'000, Mode::NFM, 12'500, ""}).back().name == "Z");
        CHECK(c, filter_bookmarks(list, "weath").size() == 1);
        CHECK(c, filter_bookmarks(list, "100.1").size() == 1);
        CHECK(c, filter_bookmarks(list, "").size() == 2);
        CHECK(c, group_color("WX") == group_color("WX"));
        CHECK(c, group_color("") == 0x9E9E9Eu);
        CHECK(c, bookmark_near(list, 100'101'000, 5'000)->name == "Rock");
        CHECK(c, bookmark_near(list, 101'000'000, 5'000) == nullptr);
    }});
    s.push_back({"squelch: opens above, closes below with hysteresis, off", [](Ctx& c) {
        CHECK(c, squelch_open(false, -100.0f, kSquelchOffDb));
        CHECK(c, !squelch_open(false, -51.0f, -50.0f));
        CHECK(c, squelch_open(false, -49.0f, -50.0f));
        CHECK(c, squelch_open(true, -51.5f, -50.0f));   // inside hysteresis stays open
        CHECK(c, !squelch_open(true, -52.5f, -50.0f));
        CHECK_NEAR(c, squelch_auto(-90.0f), -84.0, 1e-6);
    }});
    s.push_back({"scanner: settle, dwell, move on", [](Ctx& c) {
        const ScanTiming t;
        auto st = scan_start(three(), -60.0f, at(0, false), t);
        CHECK(c, st.has_value());
        CHECK(c, st->tune->freq == 146'100'000);
        CHECK(c, st->state.settle_ms == t.settle_vfo_ms);  // inside the band: VFO move only
        auto s1 = scan_tick(st->state, at(10, false), t);
        CHECK(c, s1.state.phase == ScanPhase::Settling);
        auto s2 = scan_tick(s1.state, at(25, false), t);
        CHECK(c, s2.state.phase == ScanPhase::Listening);
        auto s3 = scan_tick(s2.state, at(100, false), t);
        CHECK(c, !s3.tune.has_value());
        auto s4 = scan_tick(s3.state, at(180, false), t);
        CHECK(c, s4.tune.has_value() && s4.tune->freq == 146'200'000);
    }});
    s.push_back({"scanner: hold while open, then hang", [](Ctx& c) {
        const ScanTiming t;
        auto st = scan_start(three(), -60.0f, at(0, false), t)->state;
        st = scan_tick(st, at(30, false), t).state;
        st = scan_tick(st, at(40, true), t).state;
        CHECK(c, st.phase == ScanPhase::Holding);
        st = scan_tick(st, at(5000, true), t).state;  // long transmission: still holding
        CHECK(c, st.phase == ScanPhase::Holding);
        auto quiet = scan_tick(st, at(6000, false), t);
        CHECK(c, !quiet.tune.has_value());  // inside the Hang
        auto gone = scan_tick(quiet.state, at(7001, false), t);
        CHECK(c, gone.tune.has_value() && gone.tune->freq == 146'200'000);
    }});
    s.push_back({"scanner: skip, lockout, unlock, wrap, empty, squelch off", [](Ctx& c) {
        const ScanTiming t;
        CHECK(c, scan_start({}, -60.0f, at(0, false), t).error().kind == "empty_list");
        CHECK(c, scan_start(three(), kSquelchOffDb, at(0, false), t).error().kind == "squelch_off");
        auto st = scan_start(three(), -60.0f, at(0, false), t)->state;
        auto sk = scan_skip(st, at(1, false), t);
        CHECK(c, sk.tune->freq == 146'200'000);
        auto lo = scan_lockout(sk.state, at(2, false), t);
        CHECK(c, lo.tune->freq == 146'300'000);
        auto wrap = scan_skip(lo.state, at(3, false), t);
        CHECK(c, wrap.tune->freq == 146'100'000);
        auto skip_locked = scan_skip(wrap.state, at(4, false), t);
        CHECK(c, skip_locked.tune->freq == 146'300'000);  // 146.2 is locked out
        const ScanState un = scan_unlock(skip_locked.state, 146'200'000);
        CHECK(c, un.locked_out.empty());
        ScanState all = skip_locked.state;
        all.locked_out = {146'100'000, 146'200'000, 146'300'000};
        CHECK(c, scan_skip(all, at(5, false), t).state.phase == ScanPhase::Idle);
        CHECK(c, scan_stop(st).phase == ScanPhase::Idle);
    }});
    s.push_back({"scanner: retune settle and range channels", [](Ctx& c) {
        const ScanTiming t;
        auto far = scan_start({Channel{450'000'000, Mode::NFM, 12'500, ""}}, -60.0f, at(0, false), t);
        CHECK(c, far->state.settle_ms == t.settle_retune_ms);
        CHECK(c, range_channels(1000, 2000, 500, Mode::NFM, 12'500)->size() == 3);
        CHECK(c, range_channels(2000, 1000, 500, Mode::NFM, 12'500).error().kind == "bad_range");
        CHECK(c, range_channels(1000, 2000, 0, Mode::NFM, 12'500).error().kind == "bad_range");
        CHECK(c, range_channels(0, 1'000'000'000, 1, Mode::NFM, 12'500).error().kind == "too_many");
    }});
    s.push_back({"view: pixel/frequency round trip, zoom keeps the anchor, pan clamps", [](Ctx& c) {
        const View full;
        CHECK_NEAR(c, view_freq_at(full, 100'000'000, 2'000'000, 0.0), 99'000'000.0, 1e-3);
        CHECK_NEAR(c, view_freq_at(full, 100'000'000, 2'000'000, 0.5), 100'000'000.0, 1e-3);
        const View z = view_zoom(full, 0.25, 4.0, 0.001);
        CHECK_NEAR(c, z.hi - z.lo, 0.25, 1e-9);
        CHECK_NEAR(c, view_freq_at(z, 100'000'000, 2'000'000, 0.25), view_freq_at(full, 100'000'000, 2'000'000, 0.25), 1e-3);
        const double f = 99'700'000.0;
        CHECK_NEAR(c, view_freq_at(z, 100'000'000, 2'000'000, view_x_of(z, 100'000'000, 2'000'000, f)), f, 1e-3);
        const View p = view_pan(z, -10.0);
        CHECK_NEAR(c, p.lo, 0.0, 1e-12);
        CHECK_NEAR(c, p.hi - p.lo, 0.25, 1e-9);
        CHECK_NEAR(c, view_zoom(full, 0.5, 1e9, 0.01).hi - view_zoom(full, 0.5, 1e9, 0.01).lo, 0.01, 1e-12);
        CHECK(c, view_zoom(z, 0.5, 0.0001, 0.01).lo == 0.0);
        const View cen = view_center_on(z, 100'000'000, 2'000'000, 100'000'000.0);
        CHECK_NEAR(c, (cen.lo + cen.hi) / 2.0, 0.5, 1e-9);
    }});
    s.push_back({"view: nice ticks", [](Ctx& c) {
        const auto t = nice_ticks(99'000'000, 101'000'000, 8);
        CHECK(c, !t.empty() && t.size() <= 9);
        CHECK_NEAR(c, t[1] - t[0], 250'000.0 * 2, 1e-3);
        const auto d = nice_ticks(-110, -10, 6);
        CHECK(c, d.front() == -100.0 && d.back() == -20.0);
        CHECK(c, nice_ticks(5, 5, 4).empty());
    }});
    s.push_back({"colormap: ends and brightness rise", [](Ctx& c) {
        for (const Colormap m : {Colormap::Ocean, Colormap::Fire, Colormap::Gray}) {
            float last = -1.0f;
            for (int i = 0; i <= 20; ++i) {
                const float b = brightness(colormap_rgba(m, static_cast<float>(i) / 20.0f));
                CHECK(c, b >= last - 0.01f);
                last = b;
            }
            CHECK(c, brightness(colormap_rgba(m, 0.0f)) < 0.1f);
            CHECK(c, brightness(colormap_rgba(m, 1.0f)) > 0.85f);
        }
        CHECK(c, colormap_rgba(Colormap::Gray, -5.0f) == colormap_rgba(Colormap::Gray, 0.0f));
        CHECK(c, parse_colormap("turbo") == Colormap::Turbo);
        CHECK(c, !parse_colormap("x").has_value());
        const auto row = colorize(std::vector<float>{-200.0f, -60.0f, 50.0f}, -110.0f, -10.0f, Colormap::Gray);
        CHECK(c, row[0] == colormap_rgba(Colormap::Gray, 0.0f));
        CHECK(c, (row[2] & 0xFF) == 0xFF);
    }});
}

}  // namespace aerial::test

namespace aerial::test {
void add_model_tests_tuning(Suite& s) {
    s.push_back({"settings: tune, Direct Sampling and Sample Rate keep things valid", [](Ctx& c) {
        Settings st;  // 100.1 MHz, 2.4 MS/s
        const Settings near = tune(st, 100'500'000);
        CHECK(c, near.center_hz == 100'100'000 && near.vfo_hz == 100'500'000);
        const Settings far = tune(st, 146'520'000);
        CHECK(c, far.center_hz == 146'520'000);
        const Settings low = tune(st, 5);
        CHECK(c, low.vfo_hz == kTunerMinHz);
        const Settings ds = with_direct_sampling(st, DirectSampling::Q);
        CHECK(c, ds.vfo_hz == kDirectMaxHz && ds.center_hz == kDirectMaxHz);
        const Settings narrow = with_sample_rate(near, 250'000);
        CHECK(c, narrow.center_hz == 100'500'000);  // VFO no longer fits: recentered
    }});
}
}  // namespace aerial::test
