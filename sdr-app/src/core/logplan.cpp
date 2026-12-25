#include "logplan.hpp"

#include <algorithm>
#include <cstdio>
#include <nlohmann/json.hpp>

#include "naming.hpp"

namespace aerial {

std::string_view log_level_name(LogLevel level) {
    switch (level) {
        case LogLevel::Debug: return "debug";
        case LogLevel::Info: return "info";
        case LogLevel::Warn: return "warn";
        case LogLevel::Error: return "error";
    }
    return "info";
}

std::string format_log_line(std::string_view time_rfc3339, LogLevel level, std::string_view ev, std::string_view msg,
                            const std::vector<std::pair<std::string, std::string>>& fields) {
    constexpr std::size_t kMaxField = 300;
    const auto cut = [](std::string_view s) { return std::string(s.substr(0, kMaxField)); };
    nlohmann::ordered_json j;
    j["t"] = std::string(time_rfc3339);
    j["lvl"] = std::string(log_level_name(level));
    j["src"] = "aerial";
    j["ev"] = std::string(ev);
    j["msg"] = cut(msg);
    for (const auto& [k, v] : fields) {
        if (k == "t" || k == "lvl" || k == "src" || k == "ev" || k == "msg") continue;
        j[k] = cut(v);
    }
    // Replace bad UTF-8 instead of throwing; log text must never crash the app.
    return j.dump(-1, ' ', false, nlohmann::json::error_handler_t::replace) + "\n";
}

std::string rfc3339_local(const std::tm& local, int millis) {
    const long off = local.tm_gmtoff / 60;
    char buf[128];
    std::snprintf(buf, sizeof buf, "%04d-%02d-%02dT%02d:%02d:%02d.%03d%c%02ld:%02ld", local.tm_year + 1900,
                  local.tm_mon + 1, local.tm_mday, local.tm_hour, local.tm_min, local.tm_sec, millis,
                  off < 0 ? '-' : '+', std::labs(off) / 60, std::labs(off) % 60);
    return buf;
}

bool is_backup_of(std::string_view name, std::string_view live_name) {
    if (!has_timestamp_prefix(name) || name.size() <= live_name.size()) return false;
    if (!name.ends_with(live_name)) return false;
    // Allow "TS-name" and "TS-N-name" (same-second collisions).
    const std::string_view middle = name.substr(18, name.size() - 18 - live_name.size());
    if (middle.empty()) return true;
    if (middle.back() != '-') return false;
    return std::ranges::all_of(middle.substr(0, middle.size() - 1), [](char c) { return c >= '0' && c <= '9'; });
}

CleanupPlan plan_cleanup(const std::vector<LogFile>& files, std::string_view live_name, std::int64_t now_s,
                         const LogLimits& limits) {
    std::vector<LogFile> backups;
    std::uint64_t live_bytes = 0;
    for (const LogFile& f : files) {
        if (f.name == live_name) live_bytes = f.bytes;
        else if (is_backup_of(f.name, live_name)) backups.push_back(f);
    }
    // Names start with the timestamp, so name order is age order.
    std::ranges::sort(backups, {}, &LogFile::name);
    CleanupPlan plan;
    std::vector<LogFile> kept;
    const std::int64_t max_age = limits.keep_days * 86400;
    for (const LogFile& b : backups) {
        if (now_s - b.mtime_s > max_age) plan.delete_names.push_back(b.name);
        else kept.push_back(b);
    }
    while (kept.size() > limits.max_backups) {
        plan.delete_names.push_back(kept.front().name);
        kept.erase(kept.begin());
    }
    std::uint64_t total = live_bytes;
    for (const LogFile& b : kept) total += b.bytes;
    while (total > limits.max_folder_bytes && !kept.empty()) {
        total -= kept.front().bytes;
        plan.delete_names.push_back(kept.front().name);
        kept.erase(kept.begin());
    }
    plan.rotate_live_early = total > limits.max_folder_bytes;
    return plan;
}

std::string rotated_name(const std::tm& local, std::string_view live_name, const std::set<std::string>& taken) {
    return unique_timestamped(local, live_name, taken);
}

}  // namespace aerial
