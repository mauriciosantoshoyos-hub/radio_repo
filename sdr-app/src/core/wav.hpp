/// @file wav.hpp
/// @brief WAV header bytes and sample conversion (see spec: Recording).
#pragma once

#include <array>
#include <cstdint>
#include <span>
#include <vector>

#include "types.hpp"

namespace aerial {

/// Size of the canonical PCM WAV header.
inline constexpr std::size_t kWavHeaderBytes = 44;
/// Largest data size a WAV can describe; recordings start a new file before this.
inline constexpr std::uint64_t kWavMaxDataBytes = 0xFFFFFFFFull - kWavHeaderBytes;

/// Return a 16-bit PCM WAV header.
/// @param channels 1 for mono, 2 for stereo or IQ.
/// @param sample_rate frames per second.
/// @param data_bytes bytes of sample data that follow (0 while still recording).
std::array<std::uint8_t, kWavHeaderBytes> wav_header(int channels, std::uint32_t sample_rate, std::uint32_t data_bytes);

/// Convert IQ samples to little-endian 16-bit I,Q pairs.
/// @param samples IQ, full scale magnitude 1.
std::vector<std::uint8_t> iq_to_pcm16(std::span<const Cf> samples);

/// Convert audio samples to little-endian 16-bit PCM, clipping at full scale.
/// @param samples audio, full scale 1.
std::vector<std::uint8_t> audio_to_pcm16(std::span<const float> samples);

}  // namespace aerial
