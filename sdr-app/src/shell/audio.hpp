/// @file audio.hpp
/// @brief Sound output through PulseAudio's simple API (works with PipeWire too).
#pragma once

#include <memory>
#include <span>
#include <string>
#include <vector>

#include "outputs.hpp"
#include "types.hpp"

namespace aerial {

/// An open playback stream of 48 kHz stereo float audio. Only the Audio thread touches it.
class AudioOut {
public:
    virtual ~AudioOut() = default;
    /// Play interleaved L,R samples, blocking until the server takes them.
    /// @param samples interleaved stereo, full scale 1.
    /// @return nothing, or an Error of kind "audio_failed".
    virtual Result<void> write(std::span<const float> samples) = 0;
};

/// Open a sound output.
/// @param sink the PulseAudio/PipeWire sink name; "" for the System default.
/// @return the stream, or an Error of kind "audio_unavailable" with the reason.
Result<std::unique_ptr<AudioOut>> open_audio(const std::string& sink);

/// Ask the sound server which outputs exist (blocks for at most about a second).
/// @return the outputs with readable names, or an Error of kind "audio_unavailable".
Result<std::vector<OutputDevice>> list_outputs();

}  // namespace aerial
