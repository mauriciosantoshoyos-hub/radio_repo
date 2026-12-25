/// @file logplan.hpp
/// @brief Pure parts of logging: the JSON line, rotation names and the cleanup plan (logging skill; spec: Logging).
#pragma once

#include <cstdint>
#include <ctime>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace aerial {

/// Log levels, lowest to highest.
enum class LogLevel : std::uint8_t { Debug, Info, Warn, Error };

/// Return the level's name as written in log lines ("info").
/// @param level the level.
std::string_view log_level_name(LogLevel level);

/// Format one JSON log line ending in a newline, cut to about 1 KB.
/// @param time_rfc3339 local time with milliseconds, like "2026-12-25T10:15:00.123-05:00".
/// @param level the level.
/// @param ev a dotted event name from the spec's event table.
/// @param msg a short sentence a person can read.
/// @param fields extra flat fields, written as strings.
std::string format_log_line(std::string_view time_rfc3339, LogLevel level, std::string_view ev, std::string_view msg,
                            const std::vector<std::pair<std::string, std::string>>& fields);

/// Format a local time as RFC 3339 with milliseconds and the UTC offset.
/// @param local broken-down local time (tm_gmtoff must be set).
/// @param millis milliseconds past the second.
std::string rfc3339_local(const std::tm& local, int millis);

/// Logging limits (logging skill: Limits).
struct LogLimits {
    std::uint64_t max_file_bytes = 5ull * 1024 * 1024;
    std::int64_t keep_days = 10;
    std::size_t max_backups = 20;
    std::uint64_t max_folder_bytes = 50ull * 1024 * 1024;
};

/// One file in the log folder.
struct LogFile {
    std::string name;
    std::uint64_t bytes = 0;
    std::int64_t mtime_s = 0;
};

/// What cleanup should do.
struct CleanupPlan {
    std::vector<std::string> delete_names;  ///< backups to delete, oldest first
    bool rotate_live_early = false;         ///< the live file alone is over the folder cap
};

/// Return whether a name is one of this program's backups ("<timestamp>-aerial.log").
/// @param name the file name.
/// @param live_name the live file's name, such as "aerial.log".
bool is_backup_of(std::string_view name, std::string_view live_name);

/// Plan a cleanup: first backups past the age limit, then past the count limit, then oldest until under the cap.
/// The live file is never deleted; only this program's files count.
/// @param files everything in the folder.
/// @param live_name the live file's name.
/// @param now_s current time in seconds since the epoch.
/// @param limits the limits.
CleanupPlan plan_cleanup(const std::vector<LogFile>& files, std::string_view live_name, std::int64_t now_s,
                         const LogLimits& limits);

/// Return the name a live file gets when it rotates.
/// @param local the current local time.
/// @param live_name the live file's name.
/// @param taken names already in the folder.
std::string rotated_name(const std::tm& local, std::string_view live_name, const std::set<std::string>& taken);

}  // namespace aerial
