#include "recorder.hpp"

#include <cerrno>
#include <cstring>
#include <utility>

#include "wav.hpp"

namespace aerial {

Result<WavWriter> WavWriter::create(const std::filesystem::path& path, int channels, std::uint32_t sample_rate) {
    FILE* f = std::fopen(path.c_str(), "wb");
    if (f == nullptr) return fail("open_failed", "Can't create " + path.string() + ": " + std::strerror(errno));
    const auto h = wav_header(channels, sample_rate, 0);
    if (std::fwrite(h.data(), 1, h.size(), f) != h.size()) {
        std::fclose(f);
        return fail("open_failed", "Can't write " + path.string());
    }
    return WavWriter(f, path, channels, sample_rate);
}

WavWriter::WavWriter(FILE* f, std::filesystem::path path, int channels, std::uint32_t rate)
    : file_(f), path_(std::move(path)), channels_(channels), rate_(rate) {}

WavWriter::WavWriter(WavWriter&& o) noexcept
    : file_(std::exchange(o.file_, nullptr)), path_(std::move(o.path_)), channels_(o.channels_), rate_(o.rate_),
      bytes_(o.bytes_) {}

WavWriter& WavWriter::operator=(WavWriter&& o) noexcept {
    if (this != &o) {
        close();
        file_ = std::exchange(o.file_, nullptr);
        path_ = std::move(o.path_);
        channels_ = o.channels_;
        rate_ = o.rate_;
        bytes_ = o.bytes_;
    }
    return *this;
}

WavWriter::~WavWriter() { close(); }

Result<void> WavWriter::write(std::span<const std::uint8_t> bytes) {
    if (file_ == nullptr) return fail("write_failed", "Recording is closed");
    if (std::fwrite(bytes.data(), 1, bytes.size(), file_) != bytes.size()) {
        return fail("write_failed", std::strerror(errno));
    }
    bytes_ += bytes.size();
    return {};
}

void WavWriter::close() {
    if (file_ == nullptr) return;
    const auto data = static_cast<std::uint32_t>(std::min<std::uint64_t>(bytes_, kWavMaxDataBytes));
    const auto h = wav_header(channels_, rate_, data);
    std::fflush(file_);
    if (std::fseek(file_, 0, SEEK_SET) == 0) std::fwrite(h.data(), 1, h.size(), file_);
    std::fclose(file_);
    file_ = nullptr;
}

}  // namespace aerial
