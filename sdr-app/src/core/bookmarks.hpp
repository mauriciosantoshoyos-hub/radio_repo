/// @file bookmarks.hpp
/// @brief Bookmarks and their JSON form (see spec: Bookmarks).
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "types.hpp"

namespace aerial {

/// A saved frequency.
struct Bookmark {
    std::string name;
    Hz freq = 0;
    Mode mode = Mode::NFM;
    Hz bandwidth = 12'500;
    std::string group;

    bool operator==(const Bookmark&) const = default;
};

/// Read Bookmarks from JSON text. Entries with a bad field are skipped and counted.
/// @param text the file's contents.
/// @return the Bookmarks and how many entries were skipped, or an Error of kind "corrupt".
Result<std::pair<std::vector<Bookmark>, int>> decode_bookmarks(const std::string& text);

/// Write Bookmarks as pretty JSON text, sorted by frequency.
/// @param bookmarks what to save.
std::string encode_bookmarks(const std::vector<Bookmark>& bookmarks);

/// Return the list with one Bookmark added, kept sorted by frequency.
/// @param list current Bookmarks.
/// @param b the new one.
std::vector<Bookmark> add_bookmark(std::vector<Bookmark> list, Bookmark b);

/// Return the list without the Bookmark at an index (unchanged if the index is out of range).
/// @param list current Bookmarks.
/// @param index which to remove.
std::vector<Bookmark> remove_bookmark(std::vector<Bookmark> list, std::size_t index);

/// Return the list with the Bookmark at an index replaced, kept sorted.
/// @param list current Bookmarks.
/// @param index which to replace.
/// @param b the new value.
std::vector<Bookmark> replace_bookmark(std::vector<Bookmark> list, std::size_t index, Bookmark b);

/// Return the indexes of Bookmarks whose name, group or frequency text contains a query (case-insensitive).
/// @param list the Bookmarks.
/// @param query the search box text; empty matches all.
std::vector<std::size_t> filter_bookmarks(const std::vector<Bookmark>& list, std::string_view query);

/// Return the color (0xRRGGBB) of a group, the same every time for the same name.
/// @param group the group name; empty is gray.
std::uint32_t group_color(std::string_view group);

/// Return the Bookmark nearest a frequency within a tolerance, if any.
/// @param list the Bookmarks.
/// @param hz the frequency.
/// @param tolerance how close counts, in hertz.
const Bookmark* bookmark_near(const std::vector<Bookmark>& list, double hz, double tolerance);

}  // namespace aerial
