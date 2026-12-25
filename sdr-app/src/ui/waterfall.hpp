/// @file waterfall.hpp
/// @brief The Waterfall's GPU texture: a ring of lines, recolored when the Colormap or dB range changes.
#pragma once

#include <cstdint>
#include <span>
#include <vector>

#include "colormap.hpp"

namespace aerial::ui {

/// Waterfall history on the GPU, plus the levels on the CPU so it can be recolored. Lives on the UI thread.
class WaterfallTexture {
public:
    WaterfallTexture() = default;
    ~WaterfallTexture();
    WaterfallTexture(const WaterfallTexture&) = delete;
    WaterfallTexture& operator=(const WaterfallTexture&) = delete;

    /// Add the newest line; a different width than before clears the history.
    /// @param db the line's levels in dBFS.
    /// @param db_bottom weakest level of the Colormap.
    /// @param db_top strongest level of the Colormap.
    /// @param map the Colormap.
    void push(std::span<const float> db, float db_bottom, float db_top, Colormap map);

    /// Recolor every line if the Colormap or range changed since the last call.
    void recolor_if_changed(float db_bottom, float db_top, Colormap map);

    /// Forget the history (after a Sample Rate change).
    void clear();

    /// Return the OpenGL texture name, or 0 before the first line.
    std::uint32_t texture() const { return tex_; }
    /// Return how many lines the ring holds.
    int height() const { return kRows; }
    /// Return the ring row of the newest line.
    int head() const { return head_; }
    /// Return how many lines have been added since the last clear, up to height().
    int filled() const { return filled_; }

    static constexpr int kRows = 512;

private:
    void ensure(int width);
    void upload_all();

    std::uint32_t tex_ = 0;
    int width_ = 0;
    int head_ = -1;
    int filled_ = 0;
    std::vector<float> levels_;  // kRows * width_
    float bottom_ = 0.0f, top_ = 0.0f;
    Colormap map_ = Colormap::Ocean;
};

}  // namespace aerial::ui
