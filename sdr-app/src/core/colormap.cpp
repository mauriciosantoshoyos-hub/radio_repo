#include "colormap.hpp"

#include <algorithm>
#include <array>
#include <cmath>

namespace aerial {

namespace {

struct Stop {
    float t;
    float r, g, b;
};

constexpr std::array<Stop, 6> kOcean{{{0.0f, 0.02f, 0.03f, 0.08f},
                                      {0.25f, 0.04f, 0.12f, 0.35f},
                                      {0.5f, 0.05f, 0.45f, 0.65f},
                                      {0.7f, 0.25f, 0.80f, 0.75f},
                                      {0.88f, 0.95f, 0.90f, 0.35f},
                                      {1.0f, 1.0f, 1.0f, 0.95f}}};
constexpr std::array<Stop, 6> kFire{{{0.0f, 0.0f, 0.0f, 0.0f},
                                     {0.3f, 0.35f, 0.0f, 0.05f},
                                     {0.55f, 0.80f, 0.15f, 0.0f},
                                     {0.75f, 1.0f, 0.55f, 0.0f},
                                     {0.9f, 1.0f, 0.88f, 0.3f},
                                     {1.0f, 1.0f, 1.0f, 0.9f}}};
constexpr std::array<Stop, 6> kTurbo{{{0.0f, 0.19f, 0.07f, 0.23f},
                                      {0.2f, 0.27f, 0.42f, 0.94f},
                                      {0.4f, 0.13f, 0.85f, 0.78f},
                                      {0.6f, 0.62f, 0.99f, 0.24f},
                                      {0.8f, 0.98f, 0.60f, 0.13f},
                                      {1.0f, 0.70f, 0.05f, 0.01f}}};
constexpr std::array<Stop, 2> kGray{{{0.0f, 0.0f, 0.0f, 0.0f}, {1.0f, 1.0f, 1.0f, 1.0f}}};

std::uint32_t pack(float r, float g, float b) {
    const auto c = [](float v) { return static_cast<std::uint32_t>(std::lround(std::clamp(v, 0.0f, 1.0f) * 255.0f)); };
    return 0xFF000000u | (c(b) << 16) | (c(g) << 8) | c(r);
}

std::uint32_t interpolate(std::span<const Stop> stops, float t) {
    const float x = std::clamp(t, 0.0f, 1.0f);
    for (std::size_t i = 1; i < stops.size(); ++i) {
        if (x <= stops[i].t) {
            const Stop& a = stops[i - 1];
            const Stop& b = stops[i];
            const float u = (x - a.t) / std::max(1e-6f, b.t - a.t);
            return pack(a.r + u * (b.r - a.r), a.g + u * (b.g - a.g), a.b + u * (b.b - a.b));
        }
    }
    const Stop& z = stops.back();
    return pack(z.r, z.g, z.b);
}

}  // namespace

std::string_view colormap_name(Colormap map) {
    switch (map) {
        case Colormap::Ocean: return "ocean";
        case Colormap::Fire: return "fire";
        case Colormap::Turbo: return "turbo";
        case Colormap::Gray: return "gray";
    }
    return "ocean";
}

std::optional<Colormap> parse_colormap(std::string_view name) {
    for (const Colormap m : {Colormap::Ocean, Colormap::Fire, Colormap::Turbo, Colormap::Gray}) {
        if (colormap_name(m) == name) return m;
    }
    return std::nullopt;
}

std::uint32_t colormap_rgba(Colormap map, float t) {
    switch (map) {
        case Colormap::Ocean: return interpolate(kOcean, t);
        case Colormap::Fire: return interpolate(kFire, t);
        case Colormap::Turbo: return interpolate(kTurbo, t);
        case Colormap::Gray: return interpolate(kGray, t);
    }
    return interpolate(kOcean, t);
}

std::vector<std::uint32_t> colorize(std::span<const float> db, float db_bottom, float db_top, Colormap map) {
    // A 256-entry table keeps recoloring the whole Waterfall history cheap.
    std::array<std::uint32_t, 256> lut{};
    for (std::size_t i = 0; i < lut.size(); ++i) lut[i] = colormap_rgba(map, static_cast<float>(i) / 255.0f);
    const float span = std::max(1.0f, db_top - db_bottom);
    std::vector<std::uint32_t> out(db.size());
    for (std::size_t i = 0; i < db.size(); ++i) {
        const float t = std::clamp((db[i] - db_bottom) / span, 0.0f, 1.0f);
        out[i] = lut[static_cast<std::size_t>(t * 255.0f)];
    }
    return out;
}

float brightness(std::uint32_t rgba) {
    const float r = static_cast<float>(rgba & 0xFF) / 255.0f;
    const float g = static_cast<float>((rgba >> 8) & 0xFF) / 255.0f;
    const float b = static_cast<float>((rgba >> 16) & 0xFF) / 255.0f;
    return 0.2126f * r + 0.7152f * g + 0.0722f * b;
}

}  // namespace aerial
