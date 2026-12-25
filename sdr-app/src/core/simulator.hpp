/// @file simulator.hpp
/// @brief The Simulated Device's signal synthesis, as a pure function of time (see spec: Simulated Device).
#pragma once

#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "rds.hpp"
#include "types.hpp"

namespace aerial {

/// What kind of transmitter a simulated signal imitates.
enum class SimKind : std::uint8_t { Wfm, Nfm, Am, Usb, Cw, Ook };

/// One simulated transmitter.
struct SimSignal {
    Hz freq = 0;
    SimKind kind = SimKind::Nfm;
    float level_db = -60.0f;          ///< carrier level in dBFS at 0 dB Gain
    bool stereo = false;              ///< WFM only: send a Pilot and L-R
    std::optional<RdsStation> rds;    ///< WFM only
    std::vector<float> left_notes;    ///< melody in Hz, one per note; 0 is a rest
    std::vector<float> right_notes;   ///< Stereo only; empty copies the left
    double note_s = 0.3;              ///< length of each note in seconds
    Millis on_ms = 0;                 ///< gating: on time, 0 means always on
    Millis off_ms = 0;                ///< gating: off time
    std::string cw_text;              ///< CW only
    double deviation_hz = 75'000.0;   ///< FM peak deviation
    bool direct_sampling_only = false;
};

/// The whole simulated band.
struct SimScene {
    std::vector<SimSignal> signals;
    float noise_db = -70.0f;  ///< total noise across the band in dBFS at 0 dB Gain
};

/// Return the default band described in the spec.
SimScene default_scene();

/// R820T Gain steps in tenths of a dB, as a real Dongle reports them.
const std::vector<int>& r820t_gains();

/// Precomputed tables shared by every simulated block (sine table, noise, RDS bits).
struct SimTables;

/// Make the tables for a scene once.
/// @param scene the band to simulate.
std::shared_ptr<const SimTables> make_sim_tables(const SimScene& scene);

/// Per-signal running state.
struct SimSignalState {
    std::uint32_t carrier_phase = 0;
    double fm_phase = 0.0;
    double last_phase = 0.0;
    Cf last_env{};
    float rds_filter = 0.0f;
    float key_filter = 0.0f;
};

/// The Simulated Device's running state.
struct SimState {
    std::int64_t sample = 0;     ///< samples made since the time base
    double time_base_s = 0.0;    ///< time at sample 0 of the current Sample Rate
    Hz rate = 0;                 ///< Sample Rate the counters refer to
    std::uint64_t rng = 0x9E3779B97F4A7C15ull;
    std::vector<SimSignalState> signals;
};

/// Device settings the simulation honors.
struct SimParams {
    Hz center = 100'100'000;
    Hz sample_rate = 2'400'000;
    int gain_tenth_db = 297;
    bool tuner_agc = false;
    bool rtl_agc = false;
    DirectSampling direct_sampling = DirectSampling::Off;
};

/// Return how many samples a block should hold at a Sample Rate (a whole number of internal sub-steps, about 7 ms).
/// @param sample_rate the Sample Rate.
std::size_t sim_block_size(Hz sample_rate);

/// Make the next Sample Block, as interleaved unsigned 8-bit I,Q bytes like a real Dongle.
/// @param scene the band.
/// @param tables tables from make_sim_tables for this scene.
/// @param state where the last block left off.
/// @param params the current Device settings.
/// @param n samples to make; must be a multiple of the internal sub-step (use sim_block_size).
std::pair<SimState, std::vector<std::uint8_t>> sim_step(const SimScene& scene, const SimTables& tables, SimState state,
                                                         const SimParams& params, std::size_t n);

/// Convert unsigned 8-bit IQ bytes into complex samples, full scale magnitude 1.
/// @param bytes interleaved I,Q bytes, as read from a Dongle.
std::vector<Cf> u8_to_complex(std::span<const std::uint8_t> bytes);

/// Return Morse key states, one per dot-length unit, for a text (letters, digits, spaces).
/// @param text what to send.
std::vector<bool> morse_units(const std::string& text);

}  // namespace aerial
