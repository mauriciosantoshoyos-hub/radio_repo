/// @file logger.hpp
/// @brief The log writer: JSON lines, rotation, cleanup and the Halted state (logging skill; spec: Logging).
#pragma once

#include <atomic>
#include <chrono>
#include <filesystem>
#include <mutex>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "logplan.hpp"

namespace aerial {

/// Writes Aerial's log. Thread-safe; one per process, made in main and passed down.
class Logger {
public:
    /// Open (or create) the log folder and live file.
    /// @param dir the log folder, made with mode 0700.
    /// @param limits rotation and cleanup limits.
    Logger(std::filesystem::path dir, LogLimits limits);
    ~Logger();
    Logger(const Logger&) = delete;
    Logger& operator=(const Logger&) = delete;

    /// Write one event. Never throws, never blocks real work for long.
    /// @param level the level; debug lines are dropped unless debug is on.
    /// @param ev a dotted event name from the spec's table.
    /// @param msg a short sentence.
    /// @param fields extra flat fields.
    void log(LogLevel level, std::string_view ev, std::string_view msg,
             const std::vector<std::pair<std::string, std::string>>& fields = {});

    /// Return whether debug lines are written; check before building an expensive message.
    bool debug_enabled() const { return debug_.load(); }

    /// Switch debug on or off live.
    /// @param on true to write debug lines.
    void set_debug(bool on) { debug_.store(on); }

    /// Run cleanup if an hour has passed, or retry it every minute while Halted.
    void maintain();

    /// Run cleanup now (the Retry button).
    void retry();

    /// Return whether logging is Halted (logs are full and can't be cleaned).
    bool halted() const { return halted_.load(); }

    /// Return the log folder.
    const std::filesystem::path& dir() const { return dir_; }

private:
    void rotate_locked();
    bool cleanup_locked();
    void open_live_locked();

    std::filesystem::path dir_;
    LogLimits limits_;
    std::mutex mu_;
    FILE* file_ = nullptr;
    std::uint64_t size_ = 0;
    int write_failures_ = 0;
    std::atomic<bool> debug_{false};
    std::atomic<bool> halted_{false};
    std::chrono::steady_clock::time_point last_cleanup_;
};

}  // namespace aerial
