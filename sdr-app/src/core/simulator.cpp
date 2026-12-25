#include "simulator.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <numbers>
#include <random>

namespace aerial {

struct SimTables {
    std::vector<float> cos_table;                ///< 65536 entries of cos
    std::vector<float> noise;                    ///< standard normal values
    std::vector<std::vector<std::uint8_t>> rds;  ///< per signal: differentially coded RDS bits (empty if none)
    std::vector<std::vector<bool>> morse;        ///< per signal: key units (empty if none)
};

namespace {

constexpr double kTwoPi = 2.0 * std::numbers::pi;
constexpr std::size_t kTable = 65536;
constexpr std::size_t kNoise = 1u << 17;

std::vector<float> make_cos_table() {
    std::vector<float> t(kTable);
    for (std::size_t i = 0; i < kTable; ++i) t[i] = static_cast<float>(std::cos(kTwoPi * static_cast<double>(i) / kTable));
    return t;
}

std::vector<float> make_noise() {
    std::mt19937 gen(12345);  // fixed seed: the simulation is reproducible
    std::normal_distribution<float> dist(0.0f, 1.0f);
    std::vector<float> v(kNoise);
    for (float& x : v) x = dist(gen);
    return v;
}

/// RDS bits after differential coding, so e_b depends only on b (cycle length is even in groups of 104 bits).
std::vector<std::uint8_t> make_rds(const RdsStation& station) {
    const auto groups = rds_groups(station);
    const auto bits = rds_bits(groups);
    std::vector<std::uint8_t> coded(bits.size());
    std::uint8_t e = 0;
    for (std::size_t i = 0; i < bits.size(); ++i) {
        e = static_cast<std::uint8_t>(e ^ bits[i]);
        coded[i] = e;
    }
    // If the cycle has an odd number of ones, the second cycle is inverted; double it so it repeats cleanly.
    if (e != 0) {
        const std::size_t n = coded.size();
        for (std::size_t i = 0; i < n; ++i) coded.push_back(static_cast<std::uint8_t>(coded[i] ^ 1u));
    }
    return coded;
}

float note_at(const std::vector<float>& notes, double note_s, double t, double* local) {
    if (notes.empty()) return 0.0f;
    const double idx = std::floor(t / note_s);
    *local = t - idx * note_s;
    const auto i = static_cast<std::size_t>(static_cast<long long>(idx) % static_cast<long long>(notes.size()));
    return notes[i];
}

/// A soft-edged tone with one overtone, so it sounds like an instrument and doesn't click between notes.
float melody(const std::vector<float>& notes, double note_s, double t) {
    double local = 0.0;
    const float f = note_at(notes, note_s, t, &local);
    if (f <= 0.0f) return 0.0f;
    // 10 ms attack and 40 ms release, so notes don't click.
    const double env = std::min(1.0, local / 0.01) * std::clamp((note_s - local) / 0.04, 0.0, 1.0);
    const double x = kTwoPi * f * local;
    return static_cast<float>(env * (0.8 * std::sin(x) + 0.2 * std::sin(2.0 * x)));
}

bool gate_on(const SimSignal& s, double t) {
    if (s.on_ms <= 0) return true;
    const double period = static_cast<double>(s.on_ms + s.off_ms) / 1000.0;
    const double pos = t - std::floor(t / period) * period;
    return pos < static_cast<double>(s.on_ms) / 1000.0;
}

bool visible(const SimSignal& s, const SimParams& p) {
    const bool ds = p.direct_sampling != DirectSampling::Off;
    if (s.direct_sampling_only != ds) return false;
    const double off = static_cast<double>(s.freq - p.center);
    return std::fabs(off) < static_cast<double>(p.sample_rate) / 2.0 + 150'000.0;
}

Cf table_cis(const std::vector<float>& t, std::uint32_t phase) {
    const std::uint32_t i = phase >> 16;
    return Cf{t[i], t[(i - kTable / 4) & (kTable - 1)]};
}

struct SubBlock {
    std::vector<double> phase;  ///< FM kinds
    std::vector<Cf> env;        ///< other kinds
};

double wfm_mpx(const SimSignal& s, const SimTables& tab, std::size_t index, SimSignalState& st, double t, double rs) {
    const float l = melody(s.left_notes, s.note_s, t);
    const float r = s.stereo ? melody(s.right_notes.empty() ? s.left_notes : s.right_notes, s.note_s, t) : l;
    const double pilot_phase = kTwoPi * 19000.0 * t;
    double mpx = 0.8 * 0.5 * (l + r);
    if (s.stereo) mpx += 0.8 * 0.5 * (l - r) * std::sin(2.0 * pilot_phase) + 0.09 * std::sin(pilot_phase);
    const auto& bits = tab.rds[index];
    if (!bits.empty() && s.stereo) {
        const auto chip = static_cast<std::int64_t>(std::floor(t * 2.0 * kRdsBitRate));
        const std::uint8_t e = bits[static_cast<std::size_t>((chip / 2) % static_cast<std::int64_t>(bits.size()))];
        const float level = ((chip % 2 == 0) == (e == 1)) ? 1.0f : -1.0f;
        const auto a = static_cast<float>(1.0 - std::exp(-kTwoPi * 2400.0 / rs));
        st.rds_filter += a * (level - st.rds_filter);
        mpx += 0.05 * st.rds_filter * std::sin(3.0 * pilot_phase);
    }
    return mpx;
}

SubBlock make_sub(const SimSignal& s, const SimTables& tab, std::size_t index, SimSignalState& st, double t0, double rs,
                  std::size_t nsub) {
    SubBlock out;
    const bool fm = s.kind == SimKind::Wfm || s.kind == SimKind::Nfm;
    if (fm) out.phase.resize(nsub);
    else out.env.resize(nsub);
    const double unit = 1.2 / 18.0;  // 18 words per minute
    const auto key_alpha = static_cast<float>(1.0 - std::exp(-1.0 / (0.004 * rs)));
    for (std::size_t k = 0; k < nsub; ++k) {
        const double t = t0 + static_cast<double>(k) / rs;
        const bool on = gate_on(s, t);
        switch (s.kind) {
            case SimKind::Wfm: {
                st.fm_phase += kTwoPi * s.deviation_hz * wfm_mpx(s, tab, index, st, t, rs) / rs;
                out.phase[k] = st.fm_phase;
                break;
            }
            case SimKind::Nfm: {
                const float a = on ? melody(s.left_notes, s.note_s, t) : 0.0f;
                st.fm_phase += kTwoPi * s.deviation_hz * a / rs;
                out.phase[k] = on ? st.fm_phase : std::nan("");
                break;
            }
            case SimKind::Am: {
                const float a = melody(s.left_notes, s.note_s, t);
                out.env[k] = on ? Cf{1.0f + 0.7f * a, 0.0f} : Cf{};
                break;
            }
            case SimKind::Usb: {
                const double x1 = kTwoPi * 700.0 * t, x2 = kTwoPi * 1900.0 * t;
                out.env[k] = on ? Cf{static_cast<float>(0.5 * (std::cos(x1) + std::cos(x2))),
                                     static_cast<float>(0.5 * (std::sin(x1) + std::sin(x2)))}
                                : Cf{};
                break;
            }
            case SimKind::Cw: {
                const auto& m = tab.morse[index];
                const bool key = !m.empty() && m[static_cast<std::size_t>(static_cast<long long>(t / unit) %
                                                                         static_cast<long long>(m.size()))];
                st.key_filter += key_alpha * ((key && on ? 1.0f : 0.0f) - st.key_filter);
                out.env[k] = Cf{st.key_filter, 0.0f};
                break;
            }
            case SimKind::Ook: {
                const double pos = t - std::floor(t);
                const bool burst = pos < 0.1 && std::fmod(pos, 0.005) < 0.0025;
                out.env[k] = Cf{burst ? 1.0f : 0.0f, 0.0f};
                break;
            }
        }
    }
    return out;
}

/// Add one signal's full-rate samples into the sum; linear interpolation between sub-steps.
void add_signal(const SimSignal& s, const SimTables& tab, std::size_t index, SimSignalState& st, const SimParams& p,
                double t0, std::size_t r, std::vector<Cf>& sum) {
    const std::size_t n = sum.size();
    const std::size_t nsub = n / r;
    const double rs = static_cast<double>(p.sample_rate) / static_cast<double>(r);
    const SubBlock sub = make_sub(s, tab, index, st, t0, rs, nsub);
    const float amp = static_cast<float>(std::pow(10.0, s.level_db / 20.0));
    const double off = static_cast<double>(s.freq - p.center) / static_cast<double>(p.sample_rate);
    const auto inc = static_cast<std::uint32_t>(static_cast<std::int64_t>(std::llround(off * 4294967296.0)));
    const double to_units = 4294967296.0 / kTwoPi;
    std::uint32_t ph = st.carrier_phase;
    const bool fm = s.kind == SimKind::Wfm || s.kind == SimKind::Nfm;
    // Performance exception: this loop runs millions of times a second, so it writes into the caller's sum.
    for (std::size_t j = 0; j < n; ++j) {
        const std::size_t k = j / r;
        const float frac = static_cast<float>(j % r) / static_cast<float>(r);
        if (fm) {
            const double cur = sub.phase[k];
            const double prev = k == 0 ? st.last_phase : sub.phase[k - 1];
            if (!std::isnan(cur) && !std::isnan(prev)) {
                const double phi = prev + frac * (cur - prev);
                const auto units = static_cast<std::uint32_t>(static_cast<std::int64_t>(std::fmod(phi, kTwoPi) * to_units));
                sum[j] += amp * table_cis(tab.cos_table, ph + units);
            }
        } else {
            const Cf cur = sub.env[k];
            const Cf prev = k == 0 ? st.last_env : sub.env[k - 1];
            sum[j] += amp * (prev + frac * (cur - prev)) * table_cis(tab.cos_table, ph);
        }
        ph += inc;
    }
    st.carrier_phase = ph;
    if (fm && nsub > 0) st.last_phase = sub.phase[nsub - 1];
    if (!fm && nsub > 0) st.last_env = sub.env[nsub - 1];
    if (std::isnan(st.last_phase)) st.last_phase = st.fm_phase;
}

std::size_t sub_ratio(Hz rate) { return std::max<std::size_t>(1, static_cast<std::size_t>(rate / 200'000)); }

}  // namespace

const std::vector<int>& r820t_gains() {
    static const std::vector<int> kGains{0,   9,   14,  27,  37,  77,  87,  125, 144, 157, 166, 197, 207, 229, 254,
                                         280, 297, 328, 338, 364, 372, 386, 402, 421, 434, 439, 445, 480, 496};
    return kGains;
}

SimScene default_scene() {
    SimScene scene;
    SimSignal fm;
    fm.freq = 100'100'000;
    fm.kind = SimKind::Wfm;
    fm.level_db = -38.0f;
    fm.stereo = true;
    fm.rds = RdsStation{};
    fm.left_notes = {523.25f, 659.25f, 783.99f, 1046.5f, 783.99f, 659.25f};
    fm.right_notes = {130.81f, 130.81f, 196.0f, 196.0f, 164.81f, 196.0f};
    fm.note_s = 0.28;
    scene.signals.push_back(fm);

    SimSignal fm2;
    fm2.freq = 98'500'000;
    fm2.kind = SimKind::Wfm;
    fm2.level_db = -56.0f;
    fm2.left_notes = {440.0f, 554.37f, 659.25f, 554.37f};
    fm2.note_s = 0.4;
    scene.signals.push_back(fm2);

    SimSignal am;
    am.freq = 119'100'000;
    am.kind = SimKind::Am;
    am.level_db = -58.0f;
    am.left_notes = {300.0f, 360.0f, 420.0f, 380.0f, 0.0f, 340.0f, 410.0f, 0.0f};
    am.note_s = 0.17;
    am.on_ms = 4000;
    am.off_ms = 3000;
    scene.signals.push_back(am);

    SimSignal cw;
    cw.freq = 144'050'000;
    cw.kind = SimKind::Cw;
    cw.level_db = -62.0f;
    cw.cw_text = "CQ AERIAL  ";
    scene.signals.push_back(cw);

    SimSignal bursts;
    bursts.freq = 146'520'000;
    bursts.kind = SimKind::Nfm;
    bursts.level_db = -58.0f;
    bursts.left_notes = {1000.0f};
    bursts.note_s = 3.0;
    bursts.on_ms = 3000;
    bursts.off_ms = 2000;
    bursts.deviation_hz = 3000.0;
    scene.signals.push_back(bursts);

    SimSignal wx;
    wx.freq = 162'550'000;
    wx.kind = SimKind::Nfm;
    wx.level_db = -50.0f;
    wx.left_notes = {250.0f, 320.0f, 290.0f, 0.0f, 400.0f, 360.0f, 300.0f, 0.0f};
    wx.note_s = 0.16;
    wx.deviation_hz = 3000.0;
    scene.signals.push_back(wx);

    SimSignal usb;
    usb.freq = 28'400'000;
    usb.kind = SimKind::Usb;
    usb.level_db = -60.0f;
    scene.signals.push_back(usb);

    SimSignal ook;
    ook.freq = 433'920'000;
    ook.kind = SimKind::Ook;
    ook.level_db = -50.0f;
    scene.signals.push_back(ook);

    SimSignal sw;
    sw.freq = 9'650'000;
    sw.kind = SimKind::Am;
    sw.level_db = -45.0f;
    sw.left_notes = {392.0f, 440.0f, 493.88f, 523.25f};
    sw.note_s = 0.35;
    sw.direct_sampling_only = true;
    scene.signals.push_back(sw);
    return scene;
}

std::shared_ptr<const SimTables> make_sim_tables(const SimScene& scene) {
    auto t = std::make_shared<SimTables>();
    t->cos_table = make_cos_table();
    t->noise = make_noise();
    for (const SimSignal& s : scene.signals) {
        t->rds.push_back(s.rds ? make_rds(*s.rds) : std::vector<std::uint8_t>{});
        t->morse.push_back(s.kind == SimKind::Cw ? morse_units(s.cw_text) : std::vector<bool>{});
    }
    return t;
}

std::size_t sim_block_size(Hz sample_rate) {
    const std::size_t r = sub_ratio(sample_rate);
    const auto target = static_cast<std::size_t>(static_cast<double>(sample_rate) * 0.007);
    return std::max<std::size_t>(r, (target / r) * r);
}

std::pair<SimState, std::vector<std::uint8_t>> sim_step(const SimScene& scene, const SimTables& tables, SimState state,
                                                         const SimParams& params, std::size_t n) {
    SimState s = std::move(state);
    if (s.rate != params.sample_rate) {
        s.time_base_s += s.rate > 0 ? static_cast<double>(s.sample) / static_cast<double>(s.rate) : 0.0;
        s.sample = 0;
        s.rate = params.sample_rate;
    }
    if (s.signals.size() != scene.signals.size()) s.signals.assign(scene.signals.size(), SimSignalState{});
    const double t0 = s.time_base_s + static_cast<double>(s.sample) / static_cast<double>(params.sample_rate);
    const std::size_t r = sub_ratio(params.sample_rate);
    std::vector<Cf> sum(n);
    for (std::size_t i = 0; i < scene.signals.size(); ++i) {
        if (visible(scene.signals[i], params)) add_signal(scene.signals[i], tables, i, s.signals[i], params, t0, r, sum);
    }
    const double gain_db = params.tuner_agc ? 35.0 : params.gain_tenth_db / 10.0;
    const float g = static_cast<float>(std::pow(10.0, (gain_db + (params.rtl_agc ? 6.0 : 0.0)) / 20.0));
    const float noise_amp = static_cast<float>(std::pow(10.0, scene.noise_db / 20.0) / std::numbers::sqrt2);
    s.rng = s.rng * 6364136223846793005ull + 1442695040888963407ull;
    std::size_t at = static_cast<std::size_t>(s.rng >> 33) % kNoise;
    const std::size_t stride = (static_cast<std::size_t>(s.rng >> 13) % 997) * 2 + 1;
    std::vector<std::uint8_t> out(2 * n);
    const auto q = [](float v) {
        return static_cast<std::uint8_t>(std::clamp(std::lround(v * 127.5f + 127.5f), 0L, 255L));
    };
    for (std::size_t j = 0; j < n; ++j) {
        const float ni = tables.noise[at];
        at = (at + stride) % kNoise;
        const float nq = tables.noise[at];
        at = (at + stride) % kNoise;
        const Cf v = g * (sum[j] + noise_amp * Cf{ni, nq});
        out[2 * j] = q(v.real());
        out[2 * j + 1] = q(v.imag());
    }
    s.sample += static_cast<std::int64_t>(n);
    return {std::move(s), std::move(out)};
}

std::vector<Cf> u8_to_complex(std::span<const std::uint8_t> bytes) {
    std::vector<Cf> out(bytes.size() / 2);
    for (std::size_t i = 0; i < out.size(); ++i) {
        out[i] = Cf{(static_cast<float>(bytes[2 * i]) - 127.5f) / 127.5f, (static_cast<float>(bytes[2 * i + 1]) - 127.5f) / 127.5f};
    }
    return out;
}

std::vector<bool> morse_units(const std::string& text) {
    static constexpr std::array<const char*, 36> kCodes{
        ".-",   "-...", "-.-.", "-..",  ".",    "..-.", "--.",  "....", "..",   ".---", "-.-",  ".-..",
        "--",   "-.",   "---",  ".--.", "--.-", ".-.",  "...",  "-",    "..-",  "...-", ".--",  "-..-",
        "-.--", "--..", "-----", ".----", "..---", "...--", "....-", ".....", "-....", "--...", "---..", "----."};
    std::vector<bool> u;
    for (const unsigned char c : text) {
        if (c == ' ') {
            u.insert(u.end(), 4, false);  // with the 3 after the letter, a word gap is 7
            continue;
        }
        const char* code = nullptr;
        if (std::isalpha(c)) code = kCodes[static_cast<std::size_t>(std::toupper(c) - 'A')];
        else if (std::isdigit(c)) code = kCodes[static_cast<std::size_t>(26 + (c - '0'))];
        if (code == nullptr) continue;
        for (const char* p = code; *p; ++p) {
            u.insert(u.end(), *p == '-' ? 3 : 1, true);
            u.push_back(false);
        }
        u.insert(u.end(), 2, false);
    }
    return u;
}

}  // namespace aerial
