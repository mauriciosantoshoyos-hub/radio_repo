#include <algorithm>

#include "../src/core/logplan.hpp"
#include "../src/core/naming.hpp"
#include "../src/core/wav.hpp"
#include "check.hpp"

namespace aerial::test {

namespace {

std::tm make_tm(int h, int m, int sec) {
    std::tm t{};
    t.tm_year = 126;
    t.tm_mon = 11;
    t.tm_mday = 25;
    t.tm_hour = h;
    t.tm_min = m;
    t.tm_sec = sec;
    t.tm_gmtoff = -5 * 3600;
    return t;
}

std::uint32_t read32(const std::array<std::uint8_t, kWavHeaderBytes>& h, std::size_t at) {
    return h[at] | (h[at + 1] << 8) | (h[at + 2] << 16) | (static_cast<std::uint32_t>(h[at + 3]) << 24);
}

}  // namespace

void add_files_tests(Suite& s) {
    s.push_back({"naming: timestamp first, -2 on collisions, sorts by time", [](Ctx& c) {
        const std::tm t = make_tm(10, 15, 0);
        CHECK(c, timestamp_prefix(t) == "2026-12-25T101500");
        CHECK(c, unique_timestamped(t, "aerial.log", {}) == "2026-12-25T101500-aerial.log");
        CHECK(c, unique_timestamped(t, "aerial.log", {"2026-12-25T101500-aerial.log"}) == "2026-12-25T101500-2-aerial.log");
        CHECK(c, unique_timestamped(t, "x", {"2026-12-25T101500-x", "2026-12-25T101500-2-x"}) == "2026-12-25T101500-3-x");
        CHECK(c, iq_recording_name(100'100'000) == "iq-100.100MHz.wav");
        CHECK(c, audio_recording_name(162'550'000, Mode::NFM) == "audio-162.550MHz-NFM.wav");
        std::vector<std::string> names{unique_timestamped(make_tm(11, 0, 0), "a", {}), unique_timestamped(make_tm(9, 59, 59), "a", {}),
                                       unique_timestamped(make_tm(10, 0, 0), "a", {})};
        std::ranges::sort(names);
        CHECK(c, names[0].starts_with("2026-12-25T095959"));
        CHECK(c, names[2].starts_with("2026-12-25T110000"));
        CHECK(c, has_timestamp_prefix("2026-12-25T101500-x.wav"));
        CHECK(c, !has_timestamp_prefix("2026-12-25 101500-x.wav"));
        CHECK(c, !has_timestamp_prefix("short"));
    }});
    s.push_back({"wav: header bytes and sizes", [](Ctx& c) {
        const auto h = wav_header(2, 48000, 1000);
        CHECK(c, h[0] == 'R' && h[8] == 'W' && h[36] == 'd');
        CHECK(c, read32(h, 4) == 1036);
        CHECK(c, read32(h, 24) == 48000);
        CHECK(c, read32(h, 28) == 48000 * 4);
        CHECK(c, read32(h, 40) == 1000);
        CHECK(c, h[22] == 2 && h[34] == 16);
        const auto pcm = audio_to_pcm16(std::vector<float>{1.0f, -1.0f, 2.0f, 0.0f});
        CHECK(c, pcm.size() == 8);
        CHECK(c, pcm[0] == 0xFF && pcm[1] == 0x7F);
        CHECK(c, pcm[4] == 0xFF && pcm[5] == 0x7F);  // clipped
        CHECK(c, iq_to_pcm16(std::vector<Cf>{Cf{0.5f, -0.5f}}).size() == 4);
    }});
    s.push_back({"logging: line format and privacy of extra keys", [](Ctx& c) {
        const std::string line = format_log_line("2026-12-25T10:15:00.123-05:00", LogLevel::Info, "app.start", "Aerial started",
                                                 {{"version", "1.0.0"}, {"msg", "sneaky"}});
        CHECK(c, line.back() == '\n');
        CHECK(c, line.starts_with(R"({"t":"2026-12-25T10:15:00.123-05:00","lvl":"info","src":"aerial","ev":"app.start")"));
        CHECK(c, line.find("sneaky") == std::string::npos);
        CHECK(c, format_log_line("t", LogLevel::Error, "e", std::string(5000, 'x'), {}).size() < 1024);
        CHECK(c, format_log_line("t", LogLevel::Warn, "e", "bad \xff utf8", {}).find("warn") != std::string::npos);
        CHECK(c, rfc3339_local(make_tm(10, 15, 0), 7) == "2026-12-25T10:15:00.007-05:00");
    }});
    s.push_back({"logging: backups recognised and named", [](Ctx& c) {
        CHECK(c, is_backup_of("2026-12-25T101500-aerial.log", "aerial.log"));
        CHECK(c, is_backup_of("2026-12-25T101500-2-aerial.log", "aerial.log"));
        CHECK(c, !is_backup_of("aerial.log", "aerial.log"));
        CHECK(c, !is_backup_of("2026-12-25T101500-other.log", "aerial.log"));
        CHECK(c, !is_backup_of("2026-12-25T101500-x-aerial.log", "aerial.log"));
        CHECK(c, rotated_name(make_tm(10, 15, 0), "aerial.log", {"2026-12-25T101500-aerial.log"}) ==
                     "2026-12-25T101500-2-aerial.log");
    }});
    s.push_back({"logging: each limit alone, then together; live file never deleted", [](Ctx& c) {
        const std::int64_t now = 2'000'000'000;
        const auto backup = [](int i, std::uint64_t bytes, std::int64_t mtime) {
            char name[64];
            std::snprintf(name, sizeof name, "2026-12-%02dT000000-aerial.log", i);
            return LogFile{name, bytes, mtime};
        };
        LogLimits lim;
        // Age: two backups older than 10 days.
        std::vector<LogFile> files{LogFile{"aerial.log", 100, now}, backup(1, 10, now - 11 * 86400),
                                   backup(2, 10, now - 10 * 86400 - 1), backup(3, 10, now - 86400)};
        auto plan = plan_cleanup(files, "aerial.log", now, lim);
        CHECK(c, plan.delete_names.size() == 2);
        // Count: 25 recent backups, keep 20.
        files = {LogFile{"aerial.log", 100, now}};
        for (int i = 1; i <= 25; ++i) files.push_back(backup(i, 10, now));
        plan = plan_cleanup(files, "aerial.log", now, lim);
        CHECK(c, plan.delete_names.size() == 5);
        CHECK(c, plan.delete_names.front() == "2026-12-01T000000-aerial.log");  // oldest first
        // Folder cap: 3 backups of 20 MB plus a 5 MB live file.
        const std::uint64_t mb = 1024 * 1024;
        files = {LogFile{"aerial.log", 5 * mb, now}, backup(1, 20 * mb, now), backup(2, 20 * mb, now), backup(3, 20 * mb, now)};
        plan = plan_cleanup(files, "aerial.log", now, lim);
        CHECK(c, plan.delete_names.size() == 1);
        CHECK(c, !plan.rotate_live_early);
        // Live file alone over the cap: nothing to delete, rotate early instead.
        plan = plan_cleanup({LogFile{"aerial.log", 60 * mb, now}}, "aerial.log", now, lim);
        CHECK(c, plan.delete_names.empty());
        CHECK(c, plan.rotate_live_early);
        // Other programs' files never count or get deleted.
        plan = plan_cleanup({LogFile{"aerial.log", 1, now}, LogFile{"notes.txt", 900 * mb, now - 99 * 86400}}, "aerial.log", now, lim);
        CHECK(c, plan.delete_names.empty() && !plan.rotate_live_early);
        // All together.
        files = {LogFile{"aerial.log", 4 * mb, now}};
        for (int i = 1; i <= 28; ++i) files.push_back(backup(i, 3 * mb, i <= 3 ? now - 20 * 86400 : now));
        plan = plan_cleanup(files, "aerial.log", now, lim);
        // 3 by age, 5 by count (25 -> 20), then 20*3+4 = 64 MB > 50: drop 5 more (49 MB).
        CHECK(c, plan.delete_names.size() == 13);
        CHECK(c, std::ranges::find(plan.delete_names, "aerial.log") == plan.delete_names.end());
    }});
}

}  // namespace aerial::test
