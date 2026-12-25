#include "chain.hpp"

#include <algorithm>
#include <cmath>

#include "modes.hpp"
#include "squelch.hpp"

namespace aerial {

namespace {

constexpr double kWfmDeviation = 75'000.0;
constexpr double kNfmDeviation = 5'000.0;

Taps lowpass_for(double rate, double cutoff_hz, double transition_hz, int max_taps) {
    const int taps = taps_for_transition(transition_hz / rate, max_taps);
    return design_lowpass(taps, cutoff_hz / rate);
}

ChainState build_demod(ChainState s, const ChainConfig& c) {
    const auto fs = static_cast<double>(c.sample_rate);
    s.d1 = std::max(1, static_cast<int>(c.sample_rate / 240'000));
    s.r1 = fs / s.d1;
    s.nco = Nco{};
    s.dc = DcBlocker{};
    if (c.mode == Mode::WFM) {
        const double half = std::min(static_cast<double>(c.bandwidth), 0.9 * s.r1) / 2.0;
        const double transition = std::max(s.r1 - 2.0 * half, 0.05 * s.r1);
        s.stage1 = make_decimator<Cf>(lowpass_for(fs, half, transition, 511), s.d1);
        s.fm = FmDemod{};
        s.pll = PilotPll{};
        s.d3 = std::max(1, static_cast<int>(s.r1 / kAudioRate));
        const Taps audio = lowpass_for(s.r1, 15'000.0, 3'500.0, 401);
        s.mono_lp = make_decimator<float>(audio, s.d3);
        s.diff_lp = make_decimator<float>(audio, s.d3);
        const double r3 = s.r1 / s.d3;
        s.rs_left = make_resampler(r3, kAudioRate);
        s.rs_right = make_resampler(r3, kAudioRate);
        s.de_left = Deemphasis{};
        s.de_right = Deemphasis{};
        s.deemph_alpha = deemphasis_alpha(r3, c.deemphasis_us);
        const int d4 = std::max(1, static_cast<int>(std::lround(s.r1 / 12'000.0)));
        s.rds_lp = make_decimator<Cf>(lowpass_for(s.r1, 2'400.0, 2'000.0, 801), d4);
        s.rds_rate = s.r1 / d4;
        s.rds_demod = RdsDemod{};
        s.rds = RdsDecoder{};
    } else {
        s.stage1 = make_decimator<Cf>(lowpass_for(fs, 30'000.0, std::max(s.r1 - 60'000.0, 0.05 * s.r1), 255), s.d1);
        const int d2 = std::max(1, static_cast<int>(s.r1 / kAudioRate));
        s.r2 = s.r1 / d2;
        s.stage2 = make_decimator<Cf>(lowpass_for(s.r1, 0.4 * s.r2, 0.2 * s.r2, 255), d2);
        const double bw = static_cast<double>(c.bandwidth);
        s.channel = make_decimator<Cf>(lowpass_for(s.r2, bw / 2.0, std::max(0.2 * bw, 100.0), 1023), 1);
        s.post = Nco{};
        s.am_dc = DcBlockerReal{};
        s.agc = Agc{};
        s.fm = FmDemod{};
        s.rs_mono = make_resampler(s.r2, kAudioRate);
    }
    s.built_rate = c.sample_rate;
    s.built_mode = c.mode;
    s.built_bandwidth = c.bandwidth;
    s.built_deemph = c.deemphasis_us;
    return s;
}

ChainState ensure_built(ChainState s, const ChainConfig& c) {
    if (s.built_fft != c.fft_size || !s.plan) {
        if (auto plan = make_fft_plan(static_cast<std::size_t>(c.fft_size))) {
            s.plan = *plan;
            s.window = std::make_shared<const std::vector<float>>(blackman_harris(static_cast<std::size_t>(c.fft_size)));
            s.built_fft = c.fft_size;
            s.average.clear();
            s.peak.clear();
        }
    }
    if (s.built_center != c.center || s.built_rate != c.sample_rate) {
        s.average.clear();
        s.peak.clear();
        s.tail.clear();
        s.built_center = c.center;
    }
    if (s.built_rate != c.sample_rate || s.built_mode != c.mode || s.built_bandwidth != c.bandwidth ||
        s.built_deemph != c.deemphasis_us) {
        s = build_demod(std::move(s), c);
    }
    if (s.peak_reset_seen != c.peak_reset || !c.peak_hold) {
        s.peak.clear();
        s.peak_reset_seen = c.peak_reset;
    }
    if (std::llabs(c.vfo - s.rds_vfo) > 50'000) {
        s.rds = RdsDecoder{};
        s.rds_demod = RdsDemod{};
        s.rds_vfo = c.vfo;
    }
    return s;
}

std::pair<ChainState, std::vector<float>> spectrum_step(ChainState s, const ChainConfig& c, std::span<const Cf> block,
                                                       ChainOutput& out) {
    s.tail = keep_newest(s.tail, block, static_cast<std::size_t>(c.fft_size));
    std::vector<float> raw;
    if (s.tail.size() == static_cast<std::size_t>(c.fft_size)) {
        raw = power_spectrum_db(*s.plan, *s.window, s.tail);
        s.average = average_frames(s.average, raw, c.averaging);
        if (c.peak_hold) s.peak = peak_hold(s.peak, raw);
    }
    out.spectrum = s.average;
    out.peak = s.peak;
    const double dt = static_cast<double>(block.size()) / static_cast<double>(c.sample_rate);
    s.waterfall_due_s += dt;
    const double line_s = 1.0 / std::clamp(c.waterfall_lines_per_s, 1, 120);
    int lines = 0;
    while (s.waterfall_due_s >= line_s && !s.average.empty()) {
        s.waterfall_due_s -= line_s;
        if (lines++ < 4) out.waterfall_rows.push_back(s.average);
    }
    if (lines >= 4) s.waterfall_due_s = 0.0;
    return {std::move(s), std::move(raw)};
}

/// WFM: discriminator, Pilot PLL, Stereo matrix, De-emphasis, RDS.
std::pair<ChainState, std::vector<float>> wfm_audio(ChainState s, const ChainConfig& c, std::span<const Cf> chan,
                                                    ChainOutput& out) {
    auto [fm, mpx] = fm_demodulate(s.fm, chan, s.r1, kWfmDeviation);
    s.fm = fm;
    auto [pll, refs] = track_pilot(s.pll, mpx, s.r1);
    s.pll = pll;
    const bool locked = pilot_locked(s.pll);
    auto [mono_lp, mono] = decimate<float>(std::move(s.mono_lp), mpx);
    s.mono_lp = std::move(mono_lp);
    const std::vector<float> diff_in = multiply(mpx, refs.sin2, 2.0f);
    auto [diff_lp, diff] = decimate<float>(std::move(s.diff_lp), diff_in);
    s.diff_lp = std::move(diff_lp);
    const bool stereo = locked && !c.force_mono;
    std::vector<float> left(mono.size()), right(mono.size());
    for (std::size_t i = 0; i < mono.size(); ++i) {
        const float d = stereo && i < diff.size() ? diff[i] : 0.0f;
        left[i] = mono[i] + d;
        right[i] = mono[i] - d;
    }
    auto [dl, l2] = deemphasize(s.de_left, left, s.deemph_alpha);
    auto [dr, r2] = deemphasize(s.de_right, right, s.deemph_alpha);
    s.de_left = dl;
    s.de_right = dr;
    auto [rl, l3] = resample(std::move(s.rs_left), l2);
    auto [rr, r3] = resample(std::move(s.rs_right), r2);
    s.rs_left = std::move(rl);
    s.rs_right = std::move(rr);
    out.stereo = stereo;
    if (locked) {
        const std::vector<Cf> rds_in = multiply_complex(mpx, refs.rds);
        auto [rds_lp, base] = decimate<Cf>(std::move(s.rds_lp), rds_in);
        s.rds_lp = std::move(rds_lp);
        auto [demod, bits] = rds_demodulate(std::move(s.rds_demod), base, s.rds_rate);
        s.rds_demod = std::move(demod);
        s.rds = rds_decode(std::move(s.rds), bits);
    }
    out.rds_active = true;
    out.rds = s.rds.info;
    return {std::move(s), interleave(l3, r3)};
}

/// NFM, AM, USB, LSB and CW at about 48 kHz.
std::pair<ChainState, std::vector<float>> narrow_audio(ChainState s, const ChainConfig& c, std::span<const Cf> stage1_out) {
    auto [st2, x2] = decimate<Cf>(std::move(s.stage2), stage1_out);
    s.stage2 = std::move(st2);
    auto [ch, x3] = decimate<Cf>(std::move(s.channel), x2);
    s.channel = std::move(ch);
    std::vector<float> audio;
    const double bw = static_cast<double>(c.bandwidth);
    switch (c.mode) {
        case Mode::NFM: {
            auto [fm, a] = fm_demodulate(s.fm, x3, s.r2, kNfmDeviation);
            s.fm = fm;
            audio = std::move(a);
            break;
        }
        case Mode::AM: {
            const std::vector<float> env = am_envelope(x3);
            auto [dc, a] = block_dc_real(s.am_dc, env, 0.999f);
            s.am_dc = dc;
            auto [g, b] = agc(s.agc, a, s.r2);
            s.agc = g;
            audio = std::move(b);
            break;
        }
        case Mode::USB:
        case Mode::LSB:
        case Mode::CW: {
            const double shift = c.mode == Mode::CW ? kCwToneHz : (c.mode == Mode::USB ? bw / 2.0 : -bw / 2.0);
            auto [nco, a] = mix_to_real(s.post, x3, shift / s.r2);
            s.post = nco;
            auto [g, b] = agc(s.agc, a, s.r2);
            s.agc = g;
            audio = std::move(b);
            break;
        }
        case Mode::WFM: break;
    }
    auto [rs, out] = resample(std::move(s.rs_mono), audio);
    s.rs_mono = std::move(rs);
    return {std::move(s), interleave(out, out)};
}

}  // namespace

std::pair<ChainState, ChainOutput> chain_step(ChainState state, const ChainConfig& config, std::span<const Cf> block) {
    ChainState s = ensure_built(std::move(state), config);
    ChainOutput out;
    std::vector<Cf> input;
    if (config.dc_removal) {
        auto [dc, x] = block_dc(s.dc, block, 0.9999f);
        s.dc = dc;
        input = std::move(x);
    } else {
        input.assign(block.begin(), block.end());
    }
    auto [s2, raw] = spectrum_step(std::move(s), config, input, out);
    s = std::move(s2);
    const auto [lo, hi] = passband_edges(config.mode, config.bandwidth);
    const auto offset = static_cast<double>(config.vfo - config.center);
    if (!raw.empty()) {
        const Meter m = measure_passband(raw, static_cast<double>(config.sample_rate), offset + lo, offset + hi, kBlackmanHarrisEnbw);
        s.meter = smooth_meter(s.meter, m, 0.7f);
    }
    s.squelch_open = squelch_open(s.squelch_open, s.meter.signal_dbfs, config.squelch_db);
    out.meter = s.meter;
    out.squelch_open = s.squelch_open;

    const double shift = -(offset + passband_center_offset(config.mode, config.bandwidth)) /
                         static_cast<double>(config.sample_rate);
    auto [nco, mixed] = mix(s.nco, input, shift);
    s.nco = nco;
    auto [st1, x1] = decimate<Cf>(std::move(s.stage1), mixed);
    s.stage1 = std::move(st1);
    std::vector<float> audio;
    if (config.mode == Mode::WFM) {
        auto [s3, a] = wfm_audio(std::move(s), config, x1, out);
        s = std::move(s3);
        audio = std::move(a);
    } else {
        auto [s3, a] = narrow_audio(std::move(s), config, x1);
        s = std::move(s3);
        audio = std::move(a);
    }
    if (!s.squelch_open) std::ranges::fill(audio, 0.0f);
    out.audio_unscaled = audio;
    const float gain = config.muted ? 0.0f : config.volume * config.volume;
    for (float& v : audio) v = std::clamp(v * gain, -1.0f, 1.0f);
    out.audio = std::move(audio);
    return {std::move(s), std::move(out)};
}

}  // namespace aerial
