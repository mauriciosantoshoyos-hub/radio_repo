/// @file rds.hpp
/// @brief RDS: biphase symbol recovery, block sync with checkwords, and group decoding (see spec: RDS).
///
/// Also holds a small encoder, used by the Simulated Device and the tests.
#pragma once

#include <array>
#include <cstdint>
#include <span>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "types.hpp"

namespace aerial {

/// RDS bit rate in bits per second.
inline constexpr double kRdsBitRate = 1187.5;

/// The four block positions of a group; C' is reported as C.
enum class RdsBlock : std::uint8_t { A = 0, B = 1, C = 2, D = 3, Cprime = 4, None = 5 };

/// Return the 10-bit checkword of 16 information bits (generator x^10+x^8+x^7+x^5+x^4+x^3+1).
/// @param info the information word.
std::uint16_t rds_checkword(std::uint16_t info);

/// Return the 10-bit offset word added to a block's checkword.
/// @param block which block position.
std::uint16_t rds_offset(RdsBlock block);

/// Return the 26-bit block for 16 information bits at a block position.
/// @param info the information word.
/// @param block which block position (decides the offset word).
std::uint32_t rds_encode_block(std::uint16_t info, RdsBlock block);

/// Return which block position a received 26-bit word is, or None when the checkword doesn't match any.
/// @param word the 26 most recent bits, oldest in the high bit.
RdsBlock rds_block_type(std::uint32_t word);

/// What the decoder knows about the station (spec: RDS card).
struct RdsInfo {
    bool has_pi = false;
    std::uint16_t pi = 0;
    std::uint8_t pty = 0;
    bool tp = false;
    bool ta = false;
    std::array<char, 8> ps{' ', ' ', ' ', ' ', ' ', ' ', ' ', ' '};
    std::uint8_t ps_mask = 0;  ///< bit n set when PS segment n (two characters) has arrived
    std::array<char, 64> rt{};
    std::uint64_t rt_mask = 0;  ///< bit n set when RT segment n has arrived
    int rt_ab = -1;             ///< the text A/B flag, -1 before any RT
    bool synced = false;
    std::uint32_t groups = 0;  ///< groups decoded since the last reset
};

/// Return the PS as a string, trailing spaces kept (always 8 characters).
/// @param info decoded RDS.
std::string rds_ps(const RdsInfo& info);

/// Return the RT up to its end marker, trailing spaces removed.
/// @param info decoded RDS.
std::string rds_rt(const RdsInfo& info);

/// Return the US RBDS Program Type name ("Rock").
/// @param pty the 5-bit PTY code.
std::string_view rbds_pty_name(std::uint8_t pty);

/// Symbol recovery state: carrier phase, matched filter, and the bit clock.
struct RdsDemod {
    Cf phase_acc{0.0f, 0.0f};         ///< average of z squared; half its angle is the carrier phase
    std::vector<float> window;         ///< last samples-per-bit carrier-corrected values
    std::array<float, 16> energy{};    ///< mean |matched filter| at each sixteenth of a bit
    double bit_phase = 0.0;            ///< position inside the current bit, 0 to 1
    double rel_phase = 0.0;            ///< position relative to the best decision point
    int last_symbol = 0;               ///< previous biphase symbol, for differential decoding
};

/// Turn RDS baseband samples into data bits.
/// @param state where the previous block left off.
/// @param baseband the 57 kHz subcarrier brought to 0 Hz and lowpassed.
/// @param sample_rate samples per second of baseband (about 10 samples per bit works well).
std::pair<RdsDemod, std::vector<std::uint8_t>> rds_demodulate(RdsDemod state, std::span<const Cf> baseband,
                                                              double sample_rate);

/// Block sync and group assembly state.
struct RdsDecoder {
    std::uint32_t shift = 0;     ///< the last 26 bits
    int bits_seen = 0;           ///< bits since the last block boundary (synced) or since the last found block (searching)
    RdsBlock last_found = RdsBlock::None;
    bool synced = false;
    int expected = 0;            ///< next block position, 0 to 3, while synced
    int bad_in_row = 0;
    std::array<std::uint16_t, 4> blocks{};
    std::uint8_t present = 0;    ///< bit n set when block n of the current group is good
    RdsInfo info;
};

/// Feed data bits to the decoder.
/// @param state the decoder before these bits.
/// @param bits data bits, one per byte, 0 or 1.
RdsDecoder rds_decode(RdsDecoder state, std::span<const std::uint8_t> bits);

/// Apply one complete group to the station info.
/// @param info what is known so far.
/// @param blocks the four blocks.
/// @param present which blocks are good (bit n for block n).
RdsInfo rds_apply_group(RdsInfo info, const std::array<std::uint16_t, 4>& blocks, std::uint8_t present);

/// What the encoder sends.
struct RdsStation {
    std::uint16_t pi = 0x1234;
    std::uint8_t pty = 5;
    bool tp = false;
    std::string ps = "AERIAL";
    std::string rt = "Simulated station - Aerial SDR";
};

/// Return the groups a station repeats: four 0A groups for PS, then 2A groups for RT.
/// @param station what to send.
std::vector<std::array<std::uint16_t, 4>> rds_groups(const RdsStation& station);

/// Return every bit of the groups in send order (104 bits per group), before differential coding.
/// @param groups the groups from rds_groups.
std::vector<std::uint8_t> rds_bits(std::span<const std::array<std::uint16_t, 4>> groups);

}  // namespace aerial
