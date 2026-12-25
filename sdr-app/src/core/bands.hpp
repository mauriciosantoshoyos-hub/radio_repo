/// @file bands.hpp
/// @brief The Band table (see spec: Tuning, Bands).
#pragma once

#include <cstdint>
#include <optional>
#include <span>
#include <string_view>

#include "types.hpp"

namespace aerial {

/// A named frequency range with the Mode, Bandwidth and Step it is usually heard with.
struct Band {
    std::string_view name;
    Hz lo;
    Hz hi;
    Hz default_hz;
    Mode mode;
    Hz bandwidth;
    Hz step;
    std::uint32_t rgb;  ///< chip color, 0xRRGGBB
    bool needs_direct_sampling;
};

/// Return every Band, lowest first.
std::span<const Band> all_bands();

/// Return the narrowest Band that contains a frequency.
/// @param hz the frequency to look up.
/// @return the Band, or nothing when the frequency is in no Band.
std::optional<Band> band_at(Hz hz);

}  // namespace aerial
