/// @file chain.hpp
/// @brief The DSP Chain: from a Sample Block to Spectrum, Waterfall lines, audio, meters and RDS.
///
/// Pure: `chain_step(state, config, block) -> {state, output}` (see spec: Architecture).
#pragma once

#include <memory>
#include <span>
#include <utility>
#include <vector>

#include "demod.hpp"
#include "dsp.hpp"
#include "fft.hpp"
#include "rds.hpp"
#include "spectrum.hpp"
#include "types.hpp"

namespace aerial {

/// Audio rate of everything the chain plays or records.
inline constexpr double kAudioRate = 48000.0;

/// Everything the chain needs to know, rebuilt from Settings and Device state by the shell.
struct ChainConfig {
    Hz center = 100'100'000;
    Hz vfo = 100'100'000;
    Hz sample_rate = 2'400'000;
    Mode mode = Mode::WFM;
    Hz bandwidth = 200'000;
    bool dc_removal = true;
    int fft_size = 4096;
    float averaging = 0.6f;
    bool peak_hold = false;
    std::uint32_t peak_reset = 0;   ///< bump to clear Peak Hold
    float squelch_db = -120.0f;
    float volume = 0.6f;            ///< 0 to 1
    bool muted = false;
    int deemphasis_us = 75;
    bool force_mono = false;
    int waterfall_lines_per_s = 25;
};

/// The chain's running state. Copy-in, copy-out; nothing in it is shared with other threads.
struct ChainState {
    // What the filters below were built for.
    Hz built_rate = 0;
    Mode built_mode = Mode::WFM;
    Hz built_bandwidth = 0;
    int built_fft = 0;
    Hz built_center = 0;
    int built_deemph = 0;
    Hz rds_vfo = 0;
    std::uint32_t peak_reset_seen = 0;

    std::shared_ptr<const FftPlan> plan;
    std::shared_ptr<const std::vector<float>> window;
    std::vector<Cf> tail;
    std::vector<float> average;
    std::vector<float> peak;
    double waterfall_due_s = 0.0;

    DcBlocker dc;
    Nco nco;
    int d1 = 1;
    double r1 = 0.0;
    FirDecimator<Cf> stage1;

    // WFM
    FmDemod fm;
    PilotPll pll;
    int d3 = 1;
    FirDecimator<float> mono_lp;
    FirDecimator<float> diff_lp;
    Deemphasis de_left;
    Deemphasis de_right;
    float deemph_alpha = 0.0f;
    Resampler rs_left;
    Resampler rs_right;
    FirDecimator<Cf> rds_lp;
    double rds_rate = 0.0;
    RdsDemod rds_demod;
    RdsDecoder rds;

    // Narrow Modes
    double r2 = 0.0;
    FirDecimator<Cf> stage2;
    FirDecimator<Cf> channel;
    Nco post;
    DcBlockerReal am_dc;
    Agc agc;
    Resampler rs_mono;

    Meter meter;
    bool squelch_open = true;
};

/// What one step produced.
struct ChainOutput {
    std::vector<float> spectrum;                     ///< averaged frame in dBFS, lowest frequency first
    std::vector<float> peak;                         ///< Peak Hold frame, empty when off
    std::vector<std::vector<float>> waterfall_rows;  ///< new Waterfall lines, oldest first
    std::vector<float> audio;                        ///< 48 kHz interleaved L,R, after Squelch and Volume
    std::vector<float> audio_unscaled;               ///< the same before Volume, for Audio Recording
    Meter meter;
    bool squelch_open = true;
    bool stereo = false;
    bool rds_active = false;
    RdsInfo rds;
};

/// Run one Sample Block through the chain.
/// @param state where the last block left off (a default ChainState starts fresh).
/// @param config current settings.
/// @param block the new samples at config.sample_rate.
std::pair<ChainState, ChainOutput> chain_step(ChainState state, const ChainConfig& config, std::span<const Cf> block);

}  // namespace aerial
