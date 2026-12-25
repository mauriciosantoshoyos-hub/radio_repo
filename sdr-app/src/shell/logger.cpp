#include "logger.hpp"

#include <cerrno>
#include <cstdio>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <unistd.h>

#include "files.hpp"

namespace aerial {

namespace fs = std::filesystem;

namespace {

constexpr const char* kLive = "aerial.log";

std::string now_rfc3339() {
    timeval tv{};
    ::gettimeofday(&tv, nullptr);
    std::tm local{};
    const std::time_t secs = tv.tv_sec;
    localtime_r(&secs, &local);
    return rfc3339_local(local, static_cast<int>(tv.tv_usec / 1000));
}

}  // namespace

Logger::Logger(fs::path dir, LogLimits limits) : dir_(std::move(dir)), limits_(limits) {
    (void)make_dirs(dir_, 0700);  // a failure shows up as write failures, then Halted
    const std::lock_guard lock(mu_);
    open_live_locked();
    if (!cleanup_locked()) halted_.store(true);
    last_cleanup_ = std::chrono::steady_clock::now();
}

Logger::~Logger() {
    const std::lock_guard lock(mu_);
    if (file_ != nullptr) std::fclose(file_);
}

void Logger::open_live_locked() {
    const fs::path live = dir_ / kLive;
    const int fd = ::open(live.c_str(), O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0600);
    file_ = fd >= 0 ? ::fdopen(fd, "a") : nullptr;
    struct stat st {};
    size_ = (fd >= 0 && ::fstat(fd, &st) == 0) ? static_cast<std::uint64_t>(st.st_size) : 0;
}

void Logger::log(LogLevel level, std::string_view ev, std::string_view msg,
                 const std::vector<std::pair<std::string, std::string>>& fields) {
    if (level == LogLevel::Debug && !debug_.load()) return;
    const std::string line = format_log_line(now_rfc3339(), level, ev, msg, fields);
    const std::lock_guard lock(mu_);
    if (halted_.load()) return;
    const bool ok = file_ != nullptr && std::fwrite(line.data(), 1, line.size(), file_) == line.size() &&
                    std::fflush(file_) == 0;
    if (!ok) {
        // Logging skill: after 3 failed writes in a row, clean up; if that fails, halt.
        if (++write_failures_ >= 3) {
            write_failures_ = 0;
            if (!cleanup_locked()) halted_.store(true);
            if (file_ == nullptr) open_live_locked();
        }
        return;
    }
    write_failures_ = 0;
    size_ += line.size();
    if (size_ >= limits_.max_file_bytes) {
        rotate_locked();
        if (!cleanup_locked()) halted_.store(true);
    }
}

void Logger::rotate_locked() {
    if (file_ != nullptr) std::fclose(file_);
    file_ = nullptr;
    const std::string name = rotated_name(local_now(), kLive, file_names(dir_));
    // rename() is atomic: a crash here leaves either the live file or the backup, never neither.
    std::rename((dir_ / kLive).c_str(), (dir_ / name).c_str());
    open_live_locked();
}

bool Logger::cleanup_locked() {
    const auto now = static_cast<std::int64_t>(std::time(nullptr));
    CleanupPlan plan = plan_cleanup(list_files(dir_), kLive, now, limits_);
    bool ok = true;
    for (const std::string& name : plan.delete_names) {
        if (::unlink((dir_ / name).c_str()) != 0 && errno != ENOENT) ok = false;
    }
    if (plan.rotate_live_early) {
        rotate_locked();
        plan = plan_cleanup(list_files(dir_), kLive, now, limits_);
        for (const std::string& name : plan.delete_names) {
            if (::unlink((dir_ / name).c_str()) != 0 && errno != ENOENT) ok = false;
        }
    }
    const CleanupPlan after = plan_cleanup(list_files(dir_), kLive, now, limits_);
    last_cleanup_ = std::chrono::steady_clock::now();
    return ok && after.delete_names.empty() && !after.rotate_live_early;
}

void Logger::maintain() {
    const auto now = std::chrono::steady_clock::now();
    const auto wait = halted_.load() ? std::chrono::seconds(60) : std::chrono::seconds(3600);
    {
        const std::lock_guard lock(mu_);
        if (now - last_cleanup_ < wait) return;
    }
    retry();
}

void Logger::retry() {
    bool resumed = false;
    {
        const std::lock_guard lock(mu_);
        const bool was = halted_.load();
        const bool ok = cleanup_locked();
        if (file_ == nullptr) open_live_locked();
        halted_.store(!ok || file_ == nullptr);
        resumed = was && !halted_.load();
    }
    if (resumed) log(LogLevel::Info, "log.resumed", "Log cleanup worked; logging resumed");
}

}  // namespace aerial
