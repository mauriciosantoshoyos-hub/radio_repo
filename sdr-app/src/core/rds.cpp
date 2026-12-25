#include "rds.hpp"

#include <algorithm>
#include <cmath>

namespace aerial {

std::uint16_t rds_checkword(std::uint16_t info) {
    std::uint32_t reg = static_cast<std::uint32_t>(info) << 10;
    for (int bit = 25; bit >= 10; --bit) {
        if (reg & (1u << bit)) reg ^= 0x5B9u << (bit - 10);
    }
    return static_cast<std::uint16_t>(reg & 0x3FF);
}

std::uint16_t rds_offset(RdsBlock block) {
    switch (block) {
        case RdsBlock::A: return 0x0FC;
        case RdsBlock::B: return 0x198;
        case RdsBlock::C: return 0x168;
        case RdsBlock::Cprime: return 0x350;
        case RdsBlock::D: return 0x1B4;
        case RdsBlock::None: return 0;
    }
    return 0;
}

std::uint32_t rds_encode_block(std::uint16_t info, RdsBlock block) {
    return (static_cast<std::uint32_t>(info) << 10) | ((rds_checkword(info) ^ rds_offset(block)) & 0x3FF);
}

RdsBlock rds_block_type(std::uint32_t word) {
    const auto info = static_cast<std::uint16_t>((word >> 10) & 0xFFFF);
    const auto off = static_cast<std::uint16_t>((word & 0x3FF) ^ rds_checkword(info));
    for (const RdsBlock b : {RdsBlock::A, RdsBlock::B, RdsBlock::C, RdsBlock::Cprime, RdsBlock::D}) {
        if (off == rds_offset(b)) return b;
    }
    return RdsBlock::None;
}

namespace {

char rds_char(std::uint8_t c) { return (c >= 0x20 && c < 0x7F) ? static_cast<char>(c) : ' '; }

int block_index(RdsBlock b) { return b == RdsBlock::Cprime ? 2 : static_cast<int>(b); }

}  // namespace

std::string rds_ps(const RdsInfo& info) { return std::string(info.ps.begin(), info.ps.end()); }

std::string rds_rt(const RdsInfo& info) {
    std::string s;
    for (const char c : info.rt) {
        if (c == '\r' || c == '\0') break;
        s.push_back(c);
    }
    while (!s.empty() && s.back() == ' ') s.pop_back();
    return s;
}

std::string_view rbds_pty_name(std::uint8_t pty) {
    static constexpr std::array<std::string_view, 32> kNames{
        "None",         "News",          "Information",    "Sports",           "Talk",           "Rock",
        "Classic Rock", "Adult Hits",    "Soft Rock",      "Top 40",           "Country",        "Oldies",
        "Soft",         "Nostalgia",     "Jazz",           "Classical",        "Rhythm and Blues", "Soft R&B",
        "Language",     "Religious Music", "Religious Talk", "Personality",    "Public",         "College",
        "Unassigned",   "Unassigned",    "Unassigned",     "Unassigned",       "Unassigned",     "Weather",
        "Emergency Test", "Emergency"};
    return kNames[pty & 31];
}

std::pair<RdsDemod, std::vector<std::uint8_t>> rds_demodulate(RdsDemod state, std::span<const Cf> baseband,
                                                              double sample_rate) {
    const double sps = sample_rate / kRdsBitRate;
    const auto win = static_cast<std::size_t>(std::lround(sps));
    const std::size_t half = win / 2;
    RdsDemod s = std::move(state);
    if (s.window.size() != win) s.window.assign(win, 0.0f);
    std::vector<std::uint8_t> bits;
    constexpr float kPhaseAlpha = 0.002f;
    constexpr float kEnergyAlpha = 0.02f;
    for (const Cf z : baseband) {
        s.phase_acc += kPhaseAlpha * (z * z - s.phase_acc);
        const float theta = 0.5f * std::atan2(s.phase_acc.imag(), s.phase_acc.real());
        const float y = z.real() * std::cos(theta) + z.imag() * std::sin(theta);
        // Performance exception: a short fixed-size sliding window, shifted in place.
        std::rotate(s.window.begin(), s.window.begin() + 1, s.window.end());
        s.window.back() = y;
        float mf = 0.0f;
        for (std::size_t k = 0; k < win; ++k) mf += (k < half) ? s.window[k] : -s.window[k];
        // The matched filter peaks once per bit at the right alignment; learn where by averaging |mf| per sixteenth.
        const auto bin = static_cast<std::size_t>(std::clamp(s.bit_phase * 16.0, 0.0, 15.0));
        s.energy[bin] += kEnergyAlpha * (std::fabs(mf) - s.energy[bin]);
        const auto best = static_cast<std::size_t>(std::distance(s.energy.begin(), std::ranges::max_element(s.energy)));
        const double best_center = (static_cast<double>(best) + 0.5) / 16.0;
        const double rel = s.bit_phase - best_center + 1.0;
        const double rel_frac = rel - std::floor(rel);
        if (rel_frac < s.rel_phase) {
            const int symbol = mf > 0.0f ? 1 : 0;
            bits.push_back(static_cast<std::uint8_t>(symbol ^ s.last_symbol));
            s.last_symbol = symbol;
        }
        s.rel_phase = rel_frac;
        s.bit_phase += 1.0 / sps;
        if (s.bit_phase >= 1.0) s.bit_phase -= 1.0;
    }
    return {std::move(s), std::move(bits)};
}

RdsInfo rds_apply_group(RdsInfo info, const std::array<std::uint16_t, 4>& blocks, std::uint8_t present) {
    const bool has_a = present & 1, has_b = present & 2, has_c = present & 4, has_d = present & 8;
    if (has_a) {
        if (info.has_pi && info.pi != blocks[0]) {
            // A new station: forget the old one's text (spec: "clears when you tune to another station").
            info = RdsInfo{.synced = info.synced, .groups = info.groups};
        }
        info.has_pi = true;
        info.pi = blocks[0];
    }
    if (!has_b) return info;
    const std::uint16_t b = blocks[1];
    const int type = b >> 12;
    const int version = (b >> 11) & 1;
    info.tp = (b >> 10) & 1;
    info.pty = static_cast<std::uint8_t>((b >> 5) & 31);
    info.groups += 1;
    if (type == 0) {
        info.ta = (b >> 4) & 1;
        if (has_d) {
            const int seg = b & 3;
            info.ps[static_cast<std::size_t>(2 * seg)] = rds_char(static_cast<std::uint8_t>(blocks[3] >> 8));
            info.ps[static_cast<std::size_t>(2 * seg + 1)] = rds_char(static_cast<std::uint8_t>(blocks[3] & 0xFF));
            info.ps_mask = static_cast<std::uint8_t>(info.ps_mask | (1u << seg));
        }
    } else if (type == 2) {
        const int ab = (b >> 4) & 1;
        if (info.rt_ab != ab) {
            info.rt.fill('\0');
            info.rt_mask = 0;
            info.rt_ab = ab;
        }
        const int seg = b & 15;
        const auto put = [&info](int pos, std::uint8_t c) {
            info.rt[static_cast<std::size_t>(pos)] = (c == 0x0D) ? '\r' : rds_char(c);
        };
        if (version == 0 && has_c && has_d) {
            put(4 * seg, static_cast<std::uint8_t>(blocks[2] >> 8));
            put(4 * seg + 1, static_cast<std::uint8_t>(blocks[2] & 0xFF));
            put(4 * seg + 2, static_cast<std::uint8_t>(blocks[3] >> 8));
            put(4 * seg + 3, static_cast<std::uint8_t>(blocks[3] & 0xFF));
            info.rt_mask |= std::uint64_t{1} << seg;
        } else if (version == 1 && has_d) {
            put(2 * seg, static_cast<std::uint8_t>(blocks[3] >> 8));
            put(2 * seg + 1, static_cast<std::uint8_t>(blocks[3] & 0xFF));
            info.rt_mask |= std::uint64_t{1} << seg;
        }
    }
    return info;
}

namespace {

RdsDecoder finish_group(RdsDecoder d) {
    if (d.present != 0) d.info = rds_apply_group(d.info, d.blocks, d.present);
    d.present = 0;
    return d;
}

RdsDecoder feed_bit(RdsDecoder d, std::uint8_t bit) {
    d.shift = ((d.shift << 1) | (bit & 1u)) & 0x3FFFFFFu;
    d.bits_seen += 1;
    if (!d.synced) {
        const RdsBlock t = rds_block_type(d.shift);
        if (t == RdsBlock::None) return d;
        const int idx = block_index(t);
        const bool follows = d.last_found != RdsBlock::None && d.bits_seen == 26 &&
                             idx == (block_index(d.last_found) + 1) % 4;
        d.last_found = t;
        d.bits_seen = 0;
        if (follows) {
            d.synced = true;
            d.info.synced = true;
            d.bad_in_row = 0;
            d.expected = (idx + 1) % 4;
            d.present = 0;
        }
        return d;
    }
    if (d.bits_seen < 26) return d;
    d.bits_seen = 0;
    const RdsBlock t = rds_block_type(d.shift);
    const bool good = t != RdsBlock::None && block_index(t) == d.expected;
    if (good) {
        d.blocks[static_cast<std::size_t>(d.expected)] = static_cast<std::uint16_t>(d.shift >> 10);
        d.present = static_cast<std::uint8_t>(d.present | (1u << d.expected));
        d.bad_in_row = 0;
    } else if (++d.bad_in_row >= 12) {
        d.synced = false;
        d.info.synced = false;
        d.last_found = RdsBlock::None;
        d.present = 0;
        return d;
    }
    if (d.expected == 3) d = finish_group(std::move(d));
    d.expected = (d.expected + 1) % 4;
    return d;
}

}  // namespace

RdsDecoder rds_decode(RdsDecoder state, std::span<const std::uint8_t> bits) {
    RdsDecoder d = std::move(state);
    for (const std::uint8_t b : bits) d = feed_bit(std::move(d), b);
    return d;
}

std::vector<std::array<std::uint16_t, 4>> rds_groups(const RdsStation& station) {
    std::vector<std::array<std::uint16_t, 4>> groups;
    std::string ps = station.ps.substr(0, 8);
    ps.resize(8, ' ');
    const std::uint16_t common = static_cast<std::uint16_t>((station.tp ? 1u << 10 : 0u) | ((station.pty & 31u) << 5));
    for (int seg = 0; seg < 4; ++seg) {
        const auto b = static_cast<std::uint16_t>((0u << 12) | common | static_cast<unsigned>(seg));
        const auto d = static_cast<std::uint16_t>((static_cast<unsigned char>(ps[static_cast<std::size_t>(2 * seg)]) << 8) |
                                                  static_cast<unsigned char>(ps[static_cast<std::size_t>(2 * seg + 1)]));
        groups.push_back({station.pi, b, 0xE0CD, d});
    }
    std::string rt = station.rt.substr(0, 64);
    if (rt.size() < 64) rt.push_back('\r');
    while (rt.size() % 4 != 0) rt.push_back(' ');
    const int segments = static_cast<int>(rt.size() / 4);
    for (int seg = 0; seg < segments; ++seg) {
        const auto b = static_cast<std::uint16_t>((2u << 12) | common | static_cast<unsigned>(seg));
        const auto ch = [&rt, seg](int k) { return static_cast<unsigned>(static_cast<unsigned char>(rt[static_cast<std::size_t>(4 * seg + k)])); };
        groups.push_back({station.pi, b, static_cast<std::uint16_t>((ch(0) << 8) | ch(1)),
                          static_cast<std::uint16_t>((ch(2) << 8) | ch(3))});
        // Interleave PS so the name appears quickly even while RT is long.
        if (seg % 4 == 3) {
            for (int p = 0; p < 4; ++p) groups.push_back(groups[static_cast<std::size_t>(p)]);
        }
    }
    return groups;
}

std::vector<std::uint8_t> rds_bits(std::span<const std::array<std::uint16_t, 4>> groups) {
    std::vector<std::uint8_t> bits;
    bits.reserve(groups.size() * 104);
    constexpr std::array<RdsBlock, 4> kOrder{RdsBlock::A, RdsBlock::B, RdsBlock::C, RdsBlock::D};
    for (const auto& g : groups) {
        for (std::size_t k = 0; k < 4; ++k) {
            const std::uint32_t word = rds_encode_block(g[k], kOrder[k]);
            for (int bit = 25; bit >= 0; --bit) bits.push_back(static_cast<std::uint8_t>((word >> bit) & 1u));
        }
    }
    return bits;
}

}  // namespace aerial
