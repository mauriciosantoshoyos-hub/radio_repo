/// @file colormap.hpp
/// @brief Waterfall Colormaps (see spec: Waterfall).
#pragma once

#include <cstdint>
#include <optional>
#include <span>
#include <string_view>
#include <vector>

namespace aerial {

/// The Colormaps the Waterfall offers.
enum class Colormap : std::uint8_t { Ocean, Fire, Turbo, Gray };

/// Return a Colormap's saved name ("ocean").
/// @param map the Colormap.
std::string_view colormap_name(Colormap map);

/// Parse a saved Colormap name.
/// @param name the saved name.
std::optional<Colormap> parse_colormap(std::string_view name);

/// Return the RGBA color (0xAABBGGRR, the byte order OpenGL reads) at a position along the Colormap.
/// @param map the Colormap.
/// @param t position from 0 (weakest) to 1 (strongest); clamped.
std::uint32_t colormap_rgba(Colormap map, float t);

/// Color one Waterfall line.
/// @param db levels in dBFS.
/// @param db_bottom level drawn as the weakest color.
/// @param db_top level drawn as the strongest color.
/// @param map the Colormap.
std::vector<std::uint32_t> colorize(std::span<const float> db, float db_bottom, float db_top, Colormap map);

/// Return perceived brightness (0 to 1) of an RGBA color, for tests and for picking text color.
/// @param rgba color in 0xAABBGGRR.
float brightness(std::uint32_t rgba);

}  // namespace aerial
