/// @file audio.hpp
/// @brief Sound output through PulseAudio's simple API (works with PipeWire too).
#pragma once

#include <memory>
#include <span>
#include <string>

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

/// Open the default output.
/// @return the stream, or an Error of kind "audio_unavailable" with the reason.
Result<std::unique_ptr<AudioOut>> open_audio();

}  // namespace aerial
