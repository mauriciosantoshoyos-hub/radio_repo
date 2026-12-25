#include "bookmarks.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <nlohmann/json.hpp>

#include "freq.hpp"
#include "modes.hpp"

namespace aerial {

using nlohmann::json;

Result<std::pair<std::vector<Bookmark>, int>> decode_bookmarks(const std::string& text) {
    const json j = json::parse(text, nullptr, false);
    if (j.is_discarded() || !j.is_array()) return fail("corrupt", "Bookmarks file isn't a valid JSON list");
    std::vector<Bookmark> out;
    int skipped = 0;
    for (const json& e : j) {
        if (!e.is_object() || !e.contains("freq_hz") || !e["freq_hz"].is_number_integer()) {
            ++skipped;
            continue;
        }
        Bookmark b;
        b.freq = e["freq_hz"].get<Hz>();
        b.name = e.value("name", std::string{});
        b.group = e.value("group", std::string{});
        const auto m = parse_mode(e.value("mode", std::string{"NFM"}));
        if (!m || b.freq < kDirectMinHz || b.freq > kTunerMaxHz) {
            ++skipped;
            continue;
        }
        b.mode = *m;
        b.bandwidth = clamp_bandwidth(b.mode, e.value("bandwidth_hz", default_bandwidth(b.mode)));
        out.push_back(std::move(b));
    }
    std::ranges::sort(out, {}, &Bookmark::freq);
    return std::pair{std::move(out), skipped};
}

std::string encode_bookmarks(const std::vector<Bookmark>& bookmarks) {
    std::vector<Bookmark> sorted = bookmarks;
    std::ranges::sort(sorted, {}, &Bookmark::freq);
    json j = json::array();
    for (const Bookmark& b : sorted) {
        j.push_back({{"name", b.name},
                     {"freq_hz", b.freq},
                     {"mode", std::string(mode_name(b.mode))},
                     {"bandwidth_hz", b.bandwidth},
                     {"group", b.group}});
    }
    return j.dump(2) + "\n";
}

std::vector<Bookmark> add_bookmark(std::vector<Bookmark> list, Bookmark b) {
    list.push_back(std::move(b));
    std::ranges::stable_sort(list, {}, &Bookmark::freq);
    return list;
}

std::vector<Bookmark> remove_bookmark(std::vector<Bookmark> list, std::size_t index) {
    if (index < list.size()) list.erase(list.begin() + static_cast<std::ptrdiff_t>(index));
    return list;
}

std::vector<Bookmark> replace_bookmark(std::vector<Bookmark> list, std::size_t index, Bookmark b) {
    if (index < list.size()) list[index] = std::move(b);
    std::ranges::stable_sort(list, {}, &Bookmark::freq);
    return list;
}

namespace {

std::string lower(std::string_view s) {
    std::string out(s);
    std::ranges::transform(out, out.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    return out;
}

}  // namespace

std::vector<std::size_t> filter_bookmarks(const std::vector<Bookmark>& list, std::string_view query) {
    const std::string q = lower(query);
    std::vector<std::size_t> out;
    for (std::size_t i = 0; i < list.size(); ++i) {
        const Bookmark& b = list[i];
        const std::string hay = lower(b.name + " " + b.group + " " + format_mhz(b.freq));
        if (q.empty() || hay.find(q) != std::string::npos) out.push_back(i);
    }
    return out;
}

std::uint32_t group_color(std::string_view group) {
    static constexpr std::array<std::uint32_t, 8> kPalette{0x42A5F5, 0x66BB6A, 0xFFCA28, 0xEF5350,
                                                           0xAB47BC, 0x26C6DA, 0xFF7043, 0xEC407A};
    if (group.empty()) return 0x9E9E9E;
    std::uint32_t h = 2166136261u;  // FNV-1a, so the color doesn't change between runs.
    for (const unsigned char c : group) h = (h ^ c) * 16777619u;
    return kPalette[h % kPalette.size()];
}

const Bookmark* bookmark_near(const std::vector<Bookmark>& list, double hz, double tolerance) {
    const Bookmark* best = nullptr;
    double best_d = tolerance;
    for (const Bookmark& b : list) {
        const double d = std::fabs(static_cast<double>(b.freq) - hz);
        if (d <= best_d) {
            best = &b;
            best_d = d;
        }
    }
    return best;
}

}  // namespace aerial
