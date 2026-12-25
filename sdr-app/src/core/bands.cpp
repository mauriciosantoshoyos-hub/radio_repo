#include "bands.hpp"

#include <array>

namespace aerial {

namespace {

constexpr std::array<Band, 14> kBands{{
    {"AM Radio", 530'000, 1'700'000, 1'000'000, Mode::AM, 10'000, 10'000, 0x5C6BC0, true},
    {"Shortwave", 500'000, 24'000'000, 9'650'000, Mode::AM, 8'000, 5'000, 0x8D6E63, true},
    {"CB", 26'965'000, 27'405'000, 27'185'000, Mode::AM, 8'000, 10'000, 0xA1887F, false},
    {"10 m Ham", 28'000'000, 29'700'000, 28'400'000, Mode::USB, 2'800, 100, 0xFF7043, false},
    {"FM Radio", 87'500'000, 108'000'000, 100'100'000, Mode::WFM, 200'000, 200'000, 0xE91E63, false},
    {"Air", 118'000'000, 137'000'000, 119'100'000, Mode::AM, 8'000, 25'000, 0x42A5F5, false},
    {"2 m Ham", 144'000'000, 148'000'000, 146'520'000, Mode::NFM, 12'500, 5'000, 0x66BB6A, false},
    {"MURS", 151'820'000, 154'600'000, 151'880'000, Mode::NFM, 11'250, 5'000, 0x9CCC65, false},
    {"Marine VHF", 156'000'000, 162'025'000, 156'800'000, Mode::NFM, 12'500, 25'000, 0x26C6DA, false},
    {"NOAA Weather", 162'400'000, 162'550'000, 162'550'000, Mode::NFM, 12'500, 25'000, 0xFFCA28, false},
    {"70 cm Ham", 420'000'000, 450'000'000, 446'000'000, Mode::NFM, 12'500, 12'500, 0x7E57C2, false},
    {"ISM 433", 433'050'000, 434'790'000, 433'920'000, Mode::NFM, 25'000, 10'000, 0xBDBDBD, false},
    {"PMR446", 446'000'000, 446'200'000, 446'006'250, Mode::NFM, 12'500, 12'500, 0xAB47BC, false},
    {"GMRS/FRS", 462'550'000, 467'725'000, 462'562'500, Mode::NFM, 12'500, 12'500, 0xEC407A, false},
}};

}  // namespace

std::span<const Band> all_bands() { return kBands; }

std::optional<Band> band_at(Hz hz) {
    std::optional<Band> best;
    for (const Band& b : kBands) {
        if (hz < b.lo || hz > b.hi) continue;
        if (!best || (b.hi - b.lo) < (best->hi - best->lo)) best = b;
    }
    return best;
}

}  // namespace aerial
