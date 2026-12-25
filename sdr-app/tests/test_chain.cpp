// End-to-end: the Simulated Device through the whole DSP Chain (spec: Tests, End to end).
#include <cmath>
#include <numbers>

#include "../src/core/chain.hpp"
#include "../src/core/fft.hpp"
#include "../src/core/simulator.hpp"
#include "check.hpp"

namespace aerial::test {

namespace {

/// Power of a tone in a signal, by correlating with it (Goertzel-like).
double tone_power(const std::vector<float>& x, double rate, double hz) {
    double re = 0, im = 0;
    for (std::size_t i = 0; i < x.size(); ++i) {
        const double a = 2.0 * std::numbers::pi * hz * static_cast<double>(i) / rate;
        re += x[i] * std::cos(a);
        im += x[i] * std::sin(a);
    }
    return (re * re + im * im) / (static_cast<double>(x.size()) * static_cast<double>(x.size()));
}

struct RunResult {
    std::vector<float> left;
    std::vector<float> right;
    ChainOutput last;
};

RunResult run_scene(const SimScene& scene, const ChainConfig& cfg, double seconds) {
    const auto tables = make_sim_tables(scene);
    SimState sim;
    ChainState chain;
    SimParams p;
    p.center = cfg.center;
    p.sample_rate = cfg.sample_rate;
    p.gain_tenth_db = 297;
    const std::size_t n = sim_block_size(cfg.sample_rate);
    const auto blocks = static_cast<int>(seconds * static_cast<double>(cfg.sample_rate) / static_cast<double>(n));
    RunResult r;
    for (int b = 0; b < blocks; ++b) {
        auto [s2, bytes] = sim_step(scene, *tables, std::move(sim), p, n);
        sim = std::move(s2);
        const auto iq = u8_to_complex(bytes);
        auto [c2, out] = chain_step(std::move(chain), cfg, iq);
        chain = std::move(c2);
        for (std::size_t i = 0; i + 1 < out.audio_unscaled.size(); i += 2) {
            r.left.push_back(out.audio_unscaled[i]);
            r.right.push_back(out.audio_unscaled[i + 1]);
        }
        r.last = std::move(out);
    }
    return r;
}

std::vector<float> last_seconds(const std::vector<float>& x, double seconds) {
    const auto n = static_cast<std::size_t>(seconds * kAudioRate);
    if (x.size() <= n) return x;
    return {x.end() - static_cast<std::ptrdiff_t>(n), x.end()};
}

}  // namespace

void add_chain_tests(Suite& s) {
    s.push_back({"chain: WFM stereo separates left and right, RDS gives PS", [](Ctx& c) {
        SimScene scene;
        scene.noise_db = -75.0f;
        SimSignal fm;
        fm.freq = 100'100'000;
        fm.kind = SimKind::Wfm;
        fm.level_db = -40.0f;
        fm.stereo = true;
        fm.rds = RdsStation{};
        fm.left_notes = {1000.0f};
        fm.right_notes = {2500.0f};
        fm.note_s = 1000.0;
        scene.signals.push_back(fm);
        ChainConfig cfg;
        cfg.center = 100'000'000;
        cfg.vfo = 100'100'000;
        const RunResult r = run_scene(scene, cfg, 4.0);
        const auto l = last_seconds(r.left, 1.0);
        const auto rr = last_seconds(r.right, 1.0);
        CHECK(c, r.last.stereo);
        const double l1 = tone_power(l, kAudioRate, 1000.0), l2 = tone_power(l, kAudioRate, 2500.0);
        const double r1 = tone_power(rr, kAudioRate, 1000.0), r2 = tone_power(rr, kAudioRate, 2500.0);
        std::printf("    L: 1k=%.2e 2.5k=%.2e  R: 1k=%.2e 2.5k=%.2e\n", l1, l2, r1, r2);
        CHECK(c, l1 > 30.0 * l2);
        CHECK(c, r2 > 10.0 * r1);
        std::printf("    RDS: synced=%d groups=%u PS='%s' RT='%s' PI=%04X\n", r.last.rds.synced, r.last.rds.groups,
                    rds_ps(r.last.rds).c_str(), rds_rt(r.last.rds).c_str(), r.last.rds.pi);
        CHECK(c, rds_ps(r.last.rds) == "AERIAL  ");
        CHECK(c, r.last.rds.pi == 0x1234);
        CHECK(c, r.last.rds.pty == 5);
        CHECK(c, r.last.meter.snr_db > 20.0f);
    }});
    s.push_back({"chain: NFM tone recovered at the right pitch", [](Ctx& c) {
        SimScene scene;
        SimSignal nfm;
        nfm.freq = 146'520'000;
        nfm.kind = SimKind::Nfm;
        nfm.level_db = -50.0f;
        nfm.left_notes = {1000.0f};
        nfm.note_s = 1000.0;
        nfm.deviation_hz = 3000.0;
        scene.signals.push_back(nfm);
        ChainConfig cfg;
        cfg.center = 146'400'000;
        cfg.vfo = 146'520'000;
        cfg.mode = Mode::NFM;
        cfg.bandwidth = 12'500;
        const RunResult r = run_scene(scene, cfg, 1.0);
        const auto a = last_seconds(r.left, 0.5);
        const double p1 = tone_power(a, kAudioRate, 1000.0), p2 = tone_power(a, kAudioRate, 1300.0);
        CHECK(c, p1 > 100.0 * p2);
        CHECK(c, p1 > 1e-3);
    }});
    s.push_back({"chain: AM tone recovered", [](Ctx& c) {
        SimScene scene;
        SimSignal am;
        am.freq = 119'100'000;
        am.kind = SimKind::Am;
        am.level_db = -50.0f;
        am.left_notes = {800.0f};
        am.note_s = 1000.0;
        scene.signals.push_back(am);
        ChainConfig cfg;
        cfg.center = 119'000'000;
        cfg.vfo = 119'100'000;
        cfg.mode = Mode::AM;
        cfg.bandwidth = 10'000;
        const RunResult r = run_scene(scene, cfg, 1.5);
        const auto a = last_seconds(r.left, 0.5);
        CHECK(c, tone_power(a, kAudioRate, 800.0) > 100.0 * tone_power(a, kAudioRate, 1200.0));
    }});
    s.push_back({"chain: USB keeps the upper sideband, LSB rejects it", [](Ctx& c) {
        SimScene scene;
        SimSignal usb;
        usb.freq = 28'400'000;
        usb.kind = SimKind::Usb;
        usb.level_db = -50.0f;
        scene.signals.push_back(usb);
        ChainConfig cfg;
        cfg.center = 28'300'000;
        cfg.vfo = 28'400'000;
        cfg.mode = Mode::USB;
        cfg.bandwidth = 2'800;
        const RunResult up = run_scene(scene, cfg, 1.5);
        const auto a = last_seconds(up.left, 0.5);
        const double usb_power = tone_power(a, kAudioRate, 700.0) + tone_power(a, kAudioRate, 1900.0);
        CHECK(c, usb_power > 1e-3);
        cfg.mode = Mode::LSB;
        const RunResult down = run_scene(scene, cfg, 1.5);
        const auto b = last_seconds(down.left, 0.5);
        const double lsb_power = tone_power(b, kAudioRate, 700.0) + tone_power(b, kAudioRate, 1900.0);
        // LSB's AGC lifts the noise, so compare the tones' share of the signal rather than raw power.
        double total = 0;
        for (float v : b) total += v * v;
        total /= static_cast<double>(b.size());
        std::printf("    usb tones=%.2e  lsb tones=%.2e lsb total=%.2e\n", usb_power, lsb_power, total);
        CHECK(c, lsb_power < 0.05 * total);
    }});
    s.push_back({"chain: CW gives a 700 Hz tone", [](Ctx& c) {
        SimScene scene;
        SimSignal cw;
        cw.freq = 144'050'000;
        cw.kind = SimKind::Cw;
        cw.level_db = -50.0f;
        cw.cw_text = "TTTTTTTTTT";
        scene.signals.push_back(cw);
        ChainConfig cfg;
        cfg.center = 144'000'000;
        cfg.vfo = 144'050'000;
        cfg.mode = Mode::CW;
        cfg.bandwidth = 500;
        const RunResult r = run_scene(scene, cfg, 2.0);
        const auto a = last_seconds(r.left, 1.0);
        CHECK(c, tone_power(a, kAudioRate, 700.0) > 30.0 * tone_power(a, kAudioRate, 1000.0));
    }});
    s.push_back({"chain: Squelch closes on an empty channel and mutes", [](Ctx& c) {
        SimScene scene;
        ChainConfig cfg;
        cfg.center = 150'000'000;
        cfg.vfo = 150'000'000;
        cfg.mode = Mode::NFM;
        cfg.bandwidth = 12'500;
        cfg.squelch_db = -30.0f;
        const RunResult r = run_scene(scene, cfg, 0.5);
        CHECK(c, !r.last.squelch_open);
        double e = 0;
        for (float v : r.last.audio) e += std::fabs(v);
        CHECK(c, e == 0.0);
    }});
}

}  // namespace aerial::test
