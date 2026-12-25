/// @file files.hpp
/// @brief File system edges: XDG folders, reading, atomic writes, folder listing (see spec: Settings and saved files).
#pragma once

#include <ctime>
#include <filesystem>
#include <optional>
#include <set>
#include <string>
#include <vector>

#include "logplan.hpp"
#include "types.hpp"

namespace aerial {

/// Return $XDG_CONFIG_HOME/aerial, falling back to ~/.config/aerial.
std::filesystem::path config_dir();

/// Return $XDG_STATE_HOME/aerial, falling back to ~/.local/state/aerial.
std::filesystem::path state_dir();

/// Expand a leading "~/" to the home folder.
/// @param path a path as the user wrote it.
std::filesystem::path expand_home(const std::string& path);

/// Read a whole file.
/// @param path the file.
/// @return the contents, or an Error of kind "missing" or "read_failed".
Result<std::string> read_text(const std::filesystem::path& path);

/// Write a file atomically: write "<name>.tmp", flush, then rename over the target.
/// @param path the target file.
/// @param text the contents.
/// @return nothing, or an Error of kind "write_failed" with the reason.
Result<void> write_atomic(const std::filesystem::path& path, const std::string& text);

/// Create a folder and its parents with the given permissions.
/// @param dir the folder.
/// @param mode permission bits for folders this call creates.
Result<void> make_dirs(const std::filesystem::path& dir, unsigned mode);

/// Return the names of every file in a folder (empty if it can't be read).
/// @param dir the folder.
std::set<std::string> file_names(const std::filesystem::path& dir);

/// Return name, size and modified time of every regular file in a folder.
/// @param dir the folder.
std::vector<LogFile> list_files(const std::filesystem::path& dir);

/// Move a corrupt file aside as "<timestamp>-<name>.bak" so the user can still look at it.
/// @param path the corrupt file.
/// @param now local time for the name.
/// @return the backup's path, or an Error of kind "rename_failed".
Result<std::filesystem::path> back_up_corrupt(const std::filesystem::path& path, const std::tm& now);

/// Return the current local time broken down.
std::tm local_now();

/// Open a folder in the desktop's file manager (xdg-open), without waiting.
/// @param dir the folder.
void open_folder(const std::filesystem::path& dir);

}  // namespace aerial
