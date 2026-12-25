#include <algorithm>
#include <cmath>
#include <optional>
#include <string_view>

#include "../src/core/bands.hpp"
#include "../src/core/freq.hpp"
#include "../src/core/freqslider.hpp"
#include "../src/core/settings.hpp"
#include "check.hpp"

namespace aerial::test {

namespace {

Band band_named(std::string_view name) {
    for (const Band& b : all_bands()) {
        if (b.name == name) return b;
    }
    return all_bands().front();
}

}  // namespace

void add_slider_tests(Suite& s) {
    s.push_back({"slider: ends map to 0 and 1, outside clamps", [](Ctx& c) {
        CHECK(c, slider_position(kSliderLowHz) == 0.0);
        CHECK(c, slider_position(kSliderHighHz) == 1.0);
        CHECK(c, slider_position(1) == 0.0);
        CHECK(c, slider_position(5'000'000'000) == 1.0);
        CHECK(c, slider_frequency(-1.0) == kSliderLowHz);
        CHECK(c, slider_frequency(2.0) == kSliderHighHz);
    }});
    s.push_back({"slider: position and frequency round-trip and keep order", [](Ctx& c) {
        for (const Hz f : {Hz{500'000}, Hz{1'000'000}, Hz{27'185'000}, Hz{100'100'000}, Hz{462'562'500}, Hz{1'090'000'000}}) {
            const Hz back = slider_frequency(slider_position(f));
            CHECK(c, std::llabs(back - f) <= f / 1'000'000 + 1);
        }
        double last = -1.0;
        for (Hz f = kSliderLowHz; f <= kSliderHighHz; f = f * 11 / 10) {
            const double pos = slider_position(f);
            CHECK(c, pos > last);
            last = pos;
        }
    }});
    s.push_back({"slider: log scale gives each tenfold step the same width", [](Ctx& c) {
        const double a = slider_position(1'000'000) - slider_position(10'000'000);
        const double b = slider_position(100'000'000) - slider_position(1'000'000'000);
        CHECK(c, std::fabs(a - b) < 1e-9);
    }});
    s.push_back({"slider: snap to the Step, counted from an anchor", [](Ctx& c) {
        CHECK(c, snap_on_grid(146'523'000, 5'000, 0) == 146'525'000);
        CHECK(c, snap_on_grid(146'522'000, 5'000, 0) == 146'520'000);
        CHECK(c, snap_on_grid(146'522'000, 0, 0) == 146'522'000);
        // US FM channels sit on odd tenths: anchored at 100.1 MHz, 95.0 snaps to 94.9 or 95.1, never 95.0.
        CHECK(c, snap_on_grid(95'050'000, 200'000, 100'100'000) == 95'100'000);
        CHECK(c, snap_on_grid(94'940'000, 200'000, 100'100'000) == 94'900'000);
        CHECK(c, snap_on_grid(100'190'000, 200'000, 100'100'000) == 100'100'000);
    }});
    s.push_back({"slider: ticks are 1, 3, 10, 30 … MHz up to 1 GHz", [](Ctx& c) {
        const auto t = slider_ticks();
        CHECK(c, t.size() == 7);
        CHECK(c, t.front() == 1'000'000);
        CHECK(c, t[1] == 3'000'000);
        CHECK(c, t.back() == 1'000'000'000);
    }});
    s.push_back({"slider: tuning anywhere switches Direct Sampling as needed", [](Ctx& c) {
        Settings st;  // starts at 100.1 MHz with Direct Sampling off
        st.step_hz = 10'000;
        const Settings am = tune_anywhere(st, 1'001'000);
        CHECK(c, am.direct_sampling == DirectSampling::Q);
        CHECK(c, am.vfo_hz == 1'000'000);
        // 24–28.8 MHz works both ways, so the current setting stays.
        CHECK(c, tune_anywhere(am, 26'000'000).direct_sampling == DirectSampling::Q);
        CHECK(c, tune_anywhere(st, 26'000'000).direct_sampling == DirectSampling::Off);
        const Settings back = tune_anywhere(am, 146'520'000);
        CHECK(c, back.direct_sampling == DirectSampling::Off);
        CHECK(c, back.vfo_hz == 146'520'000);
    }});
    s.push_back({"tuning: Shift skips the Step, otherwise it snaps", [](Ctx& c) {
        CHECK(c, place_on_step(146'523'417, 5'000, true) == 146'525'000);
        CHECK(c, place_on_step(146'523'417, 5'000, false) == 146'523'417);
        Settings st;
        st.step_hz = 200'000;
        CHECK(c, tune_anywhere(st, 95'020'017, false).vfo_hz == 95'020'017);
        CHECK(c, tune_anywhere(st, 95'020'017, true).vfo_hz == 95'100'000);
        st.step_hz = 10'000;
        const Settings am = tune_anywhere(st, 1'001'234, false);
        CHECK(c, am.vfo_hz == 1'001'234);
        CHECK(c, am.direct_sampling == DirectSampling::Q);  // still switched on without snapping
    }});
    s.push_back({"slider: FM snaps onto US channels", [](Ctx& c) {
        Settings st;
        st.step_hz = 200'000;
        CHECK(c, tune_anywhere(st, 95'020'000).vfo_hz == 95'100'000);
    }});
    s.push_back({"slider zoom: the whole view matches the unzoomed mapping", [](Ctx& c) {
        const SliderView all;
        for (const Hz f : {Hz{500'000}, Hz{9'650'000}, Hz{146'520'000}, Hz{1'766'000'000}}) {
            CHECK(c, std::fabs(view_position(all, f) - slider_position(f)) < 1e-12);
        }
        CHECK(c, view_frequency(all, 0.0) == kSliderLowHz);
        CHECK(c, view_frequency(all, 1.0) == kSliderHighHz);
        const SliderView two_m{144'000'000, 148'000'000};
        CHECK(c, view_position(two_m, 144'000'000) == 0.0);
        CHECK(c, std::fabs(view_position(two_m, 148'000'000) - 1.0) < 1e-12);
        CHECK(c, view_position(two_m, 100'000'000) < 0.0);  // outside the view is not clamped
        CHECK(c, std::llabs(view_frequency(two_m, view_position(two_m, 146'520'000)) - 146'520'000) <= 1);
    }});
    s.push_back({"slider zoom: wheel keeps the frequency under the mouse", [](Ctx& c) {
        const SliderView all;
        const double t = slider_position(146'520'000);
        const SliderView in = zoom_view(all, t, 0.5);
        CHECK(c, in.hi - in.lo < all.hi - all.lo);
        CHECK(c, std::llabs(view_frequency(in, t) - 146'520'000) < 2'000);
        const SliderView out = zoom_view(in, t, 2.0);
        CHECK(c, std::llabs(out.lo - all.lo) < 1'000 && std::llabs(out.hi - all.hi) < 2'000'000);
    }});
    s.push_back({"slider zoom: stops at a few MHz wide and at the ends", [](Ctx& c) {
        SliderView v;
        for (int i = 0; i < 200; ++i) v = zoom_view(v, 0.7, 0.8);
        CHECK(c, v.hi - v.lo == kSliderMinSpanHz);
        CHECK(c, v.lo >= kSliderLowHz && v.hi <= kSliderHighHz);
        SliderView w;
        for (int i = 0; i < 50; ++i) w = zoom_view(w, 0.5, 2.0);
        CHECK(c, w == SliderView{});
        CHECK(c, normalize_view({kSliderLowHz, kSliderLowHz + 10}).hi == kSliderLowHz + kSliderMinSpanHz);
        CHECK(c, normalize_view({kSliderHighHz - 10, kSliderHighHz}).lo == kSliderHighHz - kSliderMinSpanHz);
        CHECK(c, normalize_view({200'000'000, 100'000'000}).lo == 100'000'000);  // swapped ends are fixed
    }});
    s.push_back({"slider zoom: panning moves and stops at the ends", [](Ctx& c) {
        const SliderView v{144'000'000, 148'000'000};
        const SliderView right = pan_view(v, 0.5);
        CHECK(c, right.lo > v.lo && right.hi > v.hi);
        CHECK(c, pan_view(v, -0.5).lo < v.lo);
        const SliderView far = pan_view(v, 1000.0);
        CHECK(c, far.hi == kSliderHighHz);
        CHECK(c, pan_view(v, -1000.0).lo == kSliderLowHz);
        CHECK(c, pan_view(SliderView{}, 0.3) == SliderView{});
    }});
    s.push_back({"slider zoom: fit a Band and center on a frequency", [](Ctx& c) {
        const SliderView gmrs = fit_view(462'550'000, 467'725'000);
        CHECK(c, gmrs.lo < 462'550'000 && gmrs.hi > 467'725'000);
        CHECK(c, gmrs.hi - gmrs.lo < 10'000'000);
        const SliderView noaa = fit_view(162'400'000, 162'550'000);  // narrower than the narrowest view
        CHECK(c, noaa.hi - noaa.lo == kSliderMinSpanHz && noaa.lo < 162'400'000 && noaa.hi > 162'550'000);
        const SliderView moved = center_view(gmrs, 146'520'000);
        CHECK(c, std::fabs(view_position(moved, 146'520'000) - 0.5) < 1e-3);
    }});
    s.push_back({"slider zoom: ticks fit the zoom", [](Ctx& c) {
        CHECK(c, view_ticks(SliderView{}, 20) == slider_ticks());
        const auto t = view_ticks({140'000'000, 170'000'000}, 10);
        CHECK(c, t.size() >= 3 && t.size() <= 10);
        CHECK(c, t.front() >= 140'000'000 && t.back() <= 170'000'000);
        CHECK(c, t[1] - t[0] == 5'000'000);
        const auto close = view_ticks({462'000'000, 464'000'000}, 8);
        CHECK(c, close.size() >= 3 && close.size() <= 8);
        CHECK(c, view_ticks(SliderView{}, 4).size() <= 4);
    }});
    s.push_back({"settings: the slider zoom is saved; a bad one falls back", [](Ctx& c) {
        Settings a;
        a.slider_view = {144'000'000, 148'000'000};
        const auto d = decode_settings(encode_settings(a));
        CHECK(c, d.has_value() && d->settings.slider_view == a.slider_view);
        const auto bad = decode_settings(R"({"slider_low_hz": 146000000, "slider_high_hz": 146000100})");
        CHECK(c, bad.has_value() && bad->settings.slider_view == SliderView{});
        CHECK(c, std::ranges::find(bad->rejected, "slider_low_hz") != bad->rejected.end());
    }});
    s.push_back({"bands: AM Radio turns on Direct Sampling and sets AM with 10 kHz steps", [](Ctx& c) {
        const Band am = band_named("AM Radio");
        CHECK(c, am.name == "AM Radio");
        const Settings st = with_band(Settings{}, am);
        CHECK(c, st.direct_sampling == DirectSampling::Q);
        CHECK(c, st.mode == Mode::AM);
        CHECK(c, st.step_hz == 10'000);
        CHECK(c, st.vfo_hz == am.default_hz);
        CHECK(c, band_at(1'000'000)->name == "AM Radio");
        CHECK(c, band_at(9'650'000)->name == "Shortwave");
    }});
    s.push_back({"bands: FM Radio turns Direct Sampling off and sets WFM with 200 kHz steps", [](Ctx& c) {
        Settings start;
        start.direct_sampling = DirectSampling::Q;
        start.vfo_hz = start.center_hz = 1'000'000;
        const Settings st = with_band(start, band_named("FM Radio"));
        CHECK(c, st.direct_sampling == DirectSampling::Off);
        CHECK(c, st.mode == Mode::WFM);
        CHECK(c, st.step_hz == 200'000);
        CHECK(c, st.vfo_hz == 100'100'000);
    }});
}

}  // namespace aerial::test
