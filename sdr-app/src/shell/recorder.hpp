/// @file recorder.hpp
/// @brief WAV file writer for IQ and Audio Recordings (see spec: Recording).
#pragma once

#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <span>

#include "types.hpp"

namespace aerial {

/// An open WAV file being written. The header is fixed up on close.
class WavWriter {
public:
    /// Create the file and write a placeholder header.
    /// @param path where to write.
    /// @param channels 1 or 2.
    /// @param sample_rate frames per second.
    /// @return the writer, or an Error of kind "open_failed".
    static Result<WavWriter> create(const std::filesystem::path& path, int channels, std::uint32_t sample_rate);

    WavWriter(WavWriter&& other) noexcept;
    WavWriter& operator=(WavWriter&& other) noexcept;
    WavWriter(const WavWriter&) = delete;
    WavWriter& operator=(const WavWriter&) = delete;
    ~WavWriter();

    /// Append PCM bytes.
    /// @param bytes 16-bit little-endian samples.
    /// @return nothing, or an Error of kind "write_failed" (disk full, for example).
    Result<void> write(std::span<const std::uint8_t> bytes);

    /// Fix up the header and close. Safe to call twice.
    void close();

    /// Return how many data bytes were written.
    std::uint64_t data_bytes() const { return bytes_; }

    /// Return the file's path.
    const std::filesystem::path& path() const { return path_; }

private:
    WavWriter(FILE* f, std::filesystem::path path, int channels, std::uint32_t rate);

    FILE* file_ = nullptr;
    std::filesystem::path path_;
    int channels_ = 1;
    std::uint32_t rate_ = 48000;
    std::uint64_t bytes_ = 0;
};

}  // namespace aerial
