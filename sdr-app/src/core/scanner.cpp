#include "scanner.hpp"

#include <algorithm>

#include "freq.hpp"
#include "squelch.hpp"

namespace aerial {

Result<std::vector<Channel>> range_channels(Hz start, Hz stop, Hz step, Mode mode, Hz bandwidth) {
    if (step <= 0 || stop < start) return fail("bad_range", "Range needs a start below the stop and a step above zero");
    const Hz count = (stop - start) / step + 1;
    if (count > 100'000) return fail("too_many", "That range has over 100000 channels; use a bigger step");
    std::vector<Channel> out;
    out.reserve(static_cast<std::size_t>(count));
    for (Hz f = start; f <= stop; f += step) out.push_back(Channel{f, mode, bandwidth, ""});
    return out;
}

namespace {

bool is_locked(const ScanState& s, Hz f) { return std::ranges::find(s.locked_out, f) != s.locked_out.end(); }

/// Find the next channel that isn't locked out, starting after `from`.
std::optional<std::size_t> next_index(const ScanState& s, std::size_t from) {
    const std::size_t n = s.list.size();
    for (std::size_t k = 1; k <= n; ++k) {
        const std::size_t i = (from + k) % n;
        if (!is_locked(s, s.list[i].freq)) return i;
    }
    return std::nullopt;
}

ScanStep go_to(ScanState s, std::size_t index, const ScanInput& in, const ScanTiming& t) {
    s.index = index;
    s.phase = ScanPhase::Settling;
    s.phase_started = in.now;
    const Channel& ch = s.list[index];
    s.settle_ms = needs_retune(in.center, in.sample_rate, ch.freq) ? t.settle_retune_ms : t.settle_vfo_ms;
    Channel c = ch;
    return ScanStep{std::move(s), std::move(c)};
}

ScanStep advance(ScanState s, const ScanInput& in, const ScanTiming& t) {
    const auto next = next_index(s, s.index);
    if (!next) return ScanStep{scan_stop(std::move(s)), std::nullopt};
    return go_to(std::move(s), *next, in, t);
}

}  // namespace

Result<ScanStep> scan_start(std::vector<Channel> list, float squelch_db, const ScanInput& input, const ScanTiming& timing) {
    if (list.empty()) return fail("empty_list", "The Scan List is empty");
    if (squelch_off(squelch_db)) return fail("squelch_off", "Set the Squelch first");
    ScanState s;
    s.list = std::move(list);
    return go_to(std::move(s), 0, input, timing);
}

ScanStep scan_tick(ScanState state, const ScanInput& input, const ScanTiming& timing) {
    ScanState s = std::move(state);
    const Millis elapsed = input.now - s.phase_started;
    switch (s.phase) {
        case ScanPhase::Idle: return ScanStep{std::move(s), std::nullopt};
        case ScanPhase::Settling:
            if (elapsed >= s.settle_ms) {
                s.phase = ScanPhase::Listening;
                s.phase_started = input.now;
            }
            return ScanStep{std::move(s), std::nullopt};
        case ScanPhase::Listening:
            if (input.squelch_open) {
                s.phase = ScanPhase::Holding;
                s.phase_started = input.now;
                s.last_open = input.now;
                return ScanStep{std::move(s), std::nullopt};
            }
            if (elapsed >= timing.dwell_ms) return advance(std::move(s), input, timing);
            return ScanStep{std::move(s), std::nullopt};
        case ScanPhase::Holding:
            if (input.squelch_open) {
                s.last_open = input.now;
                return ScanStep{std::move(s), std::nullopt};
            }
            if (input.now - s.last_open >= timing.hang_ms) return advance(std::move(s), input, timing);
            return ScanStep{std::move(s), std::nullopt};
    }
    return ScanStep{std::move(s), std::nullopt};
}

ScanStep scan_skip(ScanState state, const ScanInput& input, const ScanTiming& timing) {
    if (state.phase == ScanPhase::Idle) return ScanStep{std::move(state), std::nullopt};
    return advance(std::move(state), input, timing);
}

ScanStep scan_lockout(ScanState state, const ScanInput& input, const ScanTiming& timing) {
    if (state.phase == ScanPhase::Idle || state.list.empty()) return ScanStep{std::move(state), std::nullopt};
    ScanState s = std::move(state);
    const Hz f = s.list[s.index].freq;
    if (!is_locked(s, f)) s.locked_out.push_back(f);
    return advance(std::move(s), input, timing);
}

ScanState scan_unlock(ScanState state, Hz freq) {
    std::erase(state.locked_out, freq);
    return state;
}

ScanState scan_stop(ScanState state) {
    state.phase = ScanPhase::Idle;
    return state;
}

}  // namespace aerial
