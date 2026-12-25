#include "waterfall.hpp"

#include <algorithm>

#include "backends/imgui_impl_opengl3_loader.h"
#include "spectrum.hpp"

namespace aerial::ui {

WaterfallTexture::~WaterfallTexture() {
    if (tex_ != 0) glDeleteTextures(1, &tex_);
}

void WaterfallTexture::ensure(int width) {
    if (width == width_ && tex_ != 0) return;
    if (tex_ == 0) glGenTextures(1, &tex_);
    width_ = width;
    head_ = -1;
    filled_ = 0;
    levels_.assign(static_cast<std::size_t>(kRows) * static_cast<std::size_t>(width), kFloorDb);
    glBindTexture(GL_TEXTURE_2D, tex_);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
    const std::vector<std::uint32_t> black(static_cast<std::size_t>(kRows) * static_cast<std::size_t>(width),
                                           colormap_rgba(map_, 0.0f));
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, width, kRows, 0, GL_RGBA, GL_UNSIGNED_BYTE, black.data());
}

void WaterfallTexture::push(std::span<const float> db, float db_bottom, float db_top, Colormap map) {
    if (db.empty()) return;
    ensure(static_cast<int>(db.size()));
    recolor_if_changed(db_bottom, db_top, map);
    head_ = (head_ + 1) % kRows;
    filled_ = std::min(filled_ + 1, kRows);
    std::copy(db.begin(), db.end(), levels_.begin() + static_cast<std::ptrdiff_t>(head_) * width_);
    const std::vector<std::uint32_t> row = colorize(db, db_bottom, db_top, map);
    glBindTexture(GL_TEXTURE_2D, tex_);
    glTexSubImage2D(GL_TEXTURE_2D, 0, 0, head_, width_, 1, GL_RGBA, GL_UNSIGNED_BYTE, row.data());
}

void WaterfallTexture::recolor_if_changed(float db_bottom, float db_top, Colormap map) {
    if (db_bottom == bottom_ && db_top == top_ && map == map_) return;
    bottom_ = db_bottom;
    top_ = db_top;
    map_ = map;
    if (tex_ != 0) upload_all();
}

void WaterfallTexture::upload_all() {
    const std::vector<std::uint32_t> all = colorize(levels_, bottom_, top_, map_);
    glBindTexture(GL_TEXTURE_2D, tex_);
    glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, width_, kRows, GL_RGBA, GL_UNSIGNED_BYTE, all.data());
}

void WaterfallTexture::clear() {
    width_ = 0;
    if (tex_ != 0) ensure(1);
    head_ = -1;
    filled_ = 0;
}

}  // namespace aerial::ui
