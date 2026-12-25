/// @file scanner.hpp
/// @brief The Scanner as a pure state machine (see spec: Scanner).
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "types.hpp"

namespace aerial {

/// One channel the Scanner visits.
struct Channel {
    Hz freq = 0;
    Mode mode = Mode::NFM;
    Hz bandwidth = 12'500;
    std::string label;
};

/// Where the Scanner is on the current channel.
enum class ScanPhase : std::uint8_t { Idle, Settling, Listening, Holding };

/// Timing knobs, in milliseconds.
struct ScanTiming {
    Millis settle_retune_ms = 80;
    Millis settle_vfo_ms = 20;
    Millis dwell_ms = 150;
    Millis hang_ms = 2000;
};

/// The Scanner's whole state.
struct ScanState {
    ScanPhase phase = ScanPhase::Idle;
    std::vector<Channel> list;
    std::size_t index = 0;
    Millis phase_started = 0;
    Millis settle_ms = 0;          ///< settle time chosen for the current channel
    Millis last_open = 0;          ///< last time the Squelch was open while Holding
    std::vector<Hz> locked_out;    ///< frequencies removed for this session
};

/// What the Scanner sees each tick.
struct ScanInput {
    Millis now = 0;
    bool squelch_open = false;
    Hz center = 0;        ///< current Center Frequency, so moving inside the band can skip the retune wait
    Hz sample_rate = 0;
};

/// The Scanner's new state, plus a channel to tune to when it moved.
struct ScanStep {
    ScanState state;
    std::optional<Channel> tune;
};

/// Build Range channels from start to stop inclusive.
/// @param start first frequency in hertz.
/// @param stop last frequency in hertz.
/// @param step spacing in hertz.
/// @param mode Mode for every channel.
/// @param bandwidth Bandwidth for every channel.
/// @return the channels, or an Error of kind "bad_range" (step 0, stop below start) or "too_many" (over 100000).
Result<std::vector<Channel>> range_channels(Hz start, Hz stop, Hz step, Mode mode, Hz bandwidth);

/// Start scanning and tune to the first channel.
/// @param list the Scan List.
/// @param squelch_db the Squelch setting; the Scanner refuses when it is off.
/// @param input the current time and tuning.
/// @param timing the knobs.
/// @return the first step, or an Error of kind "empty_list" or "squelch_off".
Result<ScanStep> scan_start(std::vector<Channel> list, float squelch_db, const ScanInput& input, const ScanTiming& timing);

/// Advance the Scanner by one tick.
/// @param state the Scanner before the tick.
/// @param input what it sees now.
/// @param timing the knobs.
ScanStep scan_tick(ScanState state, const ScanInput& input, const ScanTiming& timing);

/// Move on to the next channel now (the Skip button).
/// @param state the Scanner.
/// @param input what it sees now.
/// @param timing the knobs.
ScanStep scan_skip(ScanState state, const ScanInput& input, const ScanTiming& timing);

/// Lock out the current channel and move on.
/// @param state the Scanner.
/// @param input what it sees now.
/// @param timing the knobs.
ScanStep scan_lockout(ScanState state, const ScanInput& input, const ScanTiming& timing);

/// Put a locked-out frequency back in the scan.
/// @param state the Scanner.
/// @param freq the frequency to restore.
ScanState scan_unlock(ScanState state, Hz freq);

/// Stop scanning.
/// @param state the Scanner.
ScanState scan_stop(ScanState state);

}  // namespace aerial
