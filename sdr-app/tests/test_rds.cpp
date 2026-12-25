#include "../src/core/rds.hpp"
#include "check.hpp"

namespace aerial::test {

namespace {

/// Feed the encoder's bits straight into the decoder, as if the radio path were perfect.
RdsDecoder decode_cycles(const RdsStation& st, int cycles, std::size_t start_offset) {
    const auto bits = rds_bits(rds_groups(st));
    std::vector<std::uint8_t> stream;
    for (int k = 0; k < cycles; ++k) stream.insert(stream.end(), bits.begin(), bits.end());
    return rds_decode(RdsDecoder{}, std::span(stream).subspan(start_offset));
}

}  // namespace

void add_rds_tests(Suite& s) {
    s.push_back({"rds: checkword and block types", [](Ctx& c) {
        CHECK(c, rds_checkword(0) == 0);
        for (const RdsBlock b : {RdsBlock::A, RdsBlock::B, RdsBlock::C, RdsBlock::Cprime, RdsBlock::D}) {
            for (const std::uint16_t info : {std::uint16_t{0x1234}, std::uint16_t{0xFFFF}, std::uint16_t{0x0001}}) {
                CHECK(c, rds_block_type(rds_encode_block(info, b)) == b);
            }
        }
        const std::uint32_t good = rds_encode_block(0x1234, RdsBlock::A);
        CHECK(c, rds_block_type(good ^ (1u << 13)) != RdsBlock::A);  // one flipped bit is caught
        CHECK(c, rds_block_type(good ^ 0x3u) != RdsBlock::A);
    }});
    s.push_back({"rds: encode then decode gives PS, RT, PI, PTY", [](Ctx& c) {
        RdsStation st;
        st.pi = 0xC0DE;
        st.pty = 10;
        st.tp = true;
        st.ps = "WXYZ FM";
        st.rt = "Hello from the test";
        const RdsDecoder d = decode_cycles(st, 3, 37);  // start mid-block to exercise sync search
        CHECK(c, d.synced);
        CHECK(c, d.info.pi == 0xC0DE);
        CHECK(c, d.info.pty == 10);
        CHECK(c, d.info.tp);
        CHECK(c, rds_ps(d.info) == "WXYZ FM ");
        CHECK(c, d.info.ps_mask == 0xF);
        CHECK(c, rds_rt(d.info) == "Hello from the test");
        CHECK(c, rbds_pty_name(10) == "Country");
        CHECK(c, rbds_pty_name(5) == "Rock");
    }});
    s.push_back({"rds: bit errors don't crash and don't make a wrong PS", [](Ctx& c) {
        const RdsStation st;
        auto bits = rds_bits(rds_groups(st));
        std::vector<std::uint8_t> stream;
        for (int k = 0; k < 4; ++k) stream.insert(stream.end(), bits.begin(), bits.end());
        std::uint32_t lcg = 1;
        for (std::size_t i = 0; i < stream.size(); ++i) {
            lcg = lcg * 1664525u + 1013904223u;
            if ((lcg >> 24) < 3) stream[i] ^= 1;  // about 1% bit errors
        }
        const RdsDecoder d = rds_decode(RdsDecoder{}, stream);
        const std::string ps = rds_ps(d.info);
        for (std::size_t i = 0; i < 8; ++i) {
            const bool seg_ok = d.info.ps_mask & (1u << (i / 2));
            if (seg_ok) CHECK(c, ps[i] == "AERIAL  "[i]);
        }
        const RdsDecoder junk = rds_decode(RdsDecoder{}, std::vector<std::uint8_t>(5000, 1));
        CHECK(c, !junk.synced);
        CHECK(c, junk.info.ps_mask == 0);
    }});
    s.push_back({"rds: new PI clears old text; A/B flag clears RT", [](Ctx& c) {
        RdsInfo info;
        info = rds_apply_group(info, {0x1111, static_cast<std::uint16_t>(0x0000 | 0), 0, 0x4142}, 0xF);
        CHECK(c, info.ps[0] == 'A' && info.ps[1] == 'B');
        info = rds_apply_group(info, {0x2222, 0x0001, 0, 0x4344}, 0xF);
        CHECK(c, info.pi == 0x2222);
        CHECK(c, info.ps[0] == ' ');
        CHECK(c, info.ps[2] == 'C');
        info = rds_apply_group(info, {0x2222, 0x2000, 0x4142, 0x4344}, 0xF);
        CHECK(c, rds_rt(info) == "ABCD");
        info = rds_apply_group(info, {0x2222, 0x2010, 0x5758, 0x0D20}, 0xF);  // A/B flips
        CHECK(c, rds_rt(info) == "WX");
    }});
}

}  // namespace aerial::test
