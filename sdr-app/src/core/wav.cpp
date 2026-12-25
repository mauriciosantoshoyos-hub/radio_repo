#include "wav.hpp"

#include <algorithm>
#include <cmath>

namespace aerial {

namespace {

void put32(std::array<std::uint8_t, kWavHeaderBytes>& h, std::size_t at, std::uint32_t v) {
    for (int i = 0; i < 4; ++i) h[at + static_cast<std::size_t>(i)] = static_cast<std::uint8_t>(v >> (8 * i));
}

void put16(std::array<std::uint8_t, kWavHeaderBytes>& h, std::size_t at, std::uint16_t v) {
    h[at] = static_cast<std::uint8_t>(v);
    h[at + 1] = static_cast<std::uint8_t>(v >> 8);
}

std::int16_t to_i16(float v) { return static_cast<std::int16_t>(std::lround(std::clamp(v, -1.0f, 1.0f) * 32767.0f)); }

void push16(std::vector<std::uint8_t>& out, std::int16_t v) {
    const auto u = static_cast<std::uint16_t>(v);
    out.push_back(static_cast<std::uint8_t>(u));
    out.push_back(static_cast<std::uint8_t>(u >> 8));
}

}  // namespace

std::array<std::uint8_t, kWavHeaderBytes> wav_header(int channels, std::uint32_t sample_rate, std::uint32_t data_bytes) {
    std::array<std::uint8_t, kWavHeaderBytes> h{};
    const auto ch = static_cast<std::uint16_t>(channels);
    const std::uint16_t bits = 16;
    const std::uint16_t block_align = static_cast<std::uint16_t>(ch * bits / 8);
    const auto copy = [&h](std::size_t at, const char* s) {
        for (std::size_t i = 0; i < 4; ++i) h[at + i] = static_cast<std::uint8_t>(s[i]);
    };
    copy(0, "RIFF");
    put32(h, 4, 36 + data_bytes);
    copy(8, "WAVE");
    copy(12, "fmt ");
    put32(h, 16, 16);
    put16(h, 20, 1);
    put16(h, 22, ch);
    put32(h, 24, sample_rate);
    put32(h, 28, sample_rate * block_align);
    put16(h, 32, block_align);
    put16(h, 34, bits);
    copy(36, "data");
    put32(h, 40, data_bytes);
    return h;
}

std::vector<std::uint8_t> iq_to_pcm16(std::span<const Cf> samples) {
    std::vector<std::uint8_t> out;
    out.reserve(samples.size() * 4);
    for (const Cf s : samples) {
        push16(out, to_i16(s.real()));
        push16(out, to_i16(s.imag()));
    }
    return out;
}

std::vector<std::uint8_t> audio_to_pcm16(std::span<const float> samples) {
    std::vector<std::uint8_t> out;
    out.reserve(samples.size() * 2);
    for (const float s : samples) push16(out, to_i16(s));
    return out;
}

}  // namespace aerial
