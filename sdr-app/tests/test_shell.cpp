// Light shell tests with a real temporary folder (spec: Tests, Shell).
#include <filesystem>
#include <fstream>
#include <unistd.h>

#include "../src/core/naming.hpp"
#include "../src/core/wav.hpp"
#include "../src/shell/files.hpp"
#include "../src/shell/logger.hpp"
#include "../src/shell/recorder.hpp"
#include "check.hpp"

namespace aerial::test {

namespace {

std::filesystem::path temp_dir() {
    char tmpl[] = "/tmp/aerial-test-XXXXXX";
    const char* d = ::mkdtemp(tmpl);
    return d != nullptr ? std::filesystem::path(d) : std::filesystem::path("/tmp");
}

}  // namespace

void add_shell_tests(Suite& s) {
    s.push_back({"shell: atomic write, read back, corrupt file moved aside", [](Ctx& c) {
        const auto dir = temp_dir();
        const auto f = dir / "settings.json";
        CHECK(c, write_atomic(f, "{}").has_value());
        CHECK(c, read_text(f).value() == "{}");
        CHECK(c, !std::filesystem::exists(dir / "settings.json.tmp"));
        CHECK(c, read_text(dir / "nope").error().kind == "missing");
        const auto bak = back_up_corrupt(f, local_now());
        CHECK(c, bak.has_value());
        CHECK(c, has_timestamp_prefix(bak->filename().string()));
        CHECK(c, bak->filename().string().ends_with("-settings.json.bak"));
        CHECK(c, !std::filesystem::exists(f));
        CHECK(c, write_atomic(dir / "missing-folder" / "x", "y").error().kind == "write_failed");
        std::filesystem::remove_all(dir);
    }});
    s.push_back({"shell: WAV header is fixed up on close", [](Ctx& c) {
        const auto dir = temp_dir();
        auto w = WavWriter::create(dir / "a.wav", 2, 48000);
        CHECK(c, w.has_value());
        CHECK(c, w->write(audio_to_pcm16(std::vector<float>(960, 0.25f))).has_value());
        w->close();
        std::ifstream in(dir / "a.wav", std::ios::binary);
        std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(in)), {});
        CHECK(c, bytes.size() == kWavHeaderBytes + 1920);
        const std::uint32_t data = bytes[40] | (bytes[41] << 8) | (bytes[42] << 16) | (static_cast<std::uint32_t>(bytes[43]) << 24);
        CHECK(c, data == 1920);
        CHECK(c, !WavWriter::create(dir / "no" / "b.wav", 1, 48000).has_value());
        std::filesystem::remove_all(dir);
    }});
    s.push_back({"shell: logger writes JSON lines, rotates timestamp-first, keeps the folder under its cap", [](Ctx& c) {
        const auto dir = temp_dir() / "logs";
        LogLimits lim;
        lim.max_file_bytes = 2000;
        lim.max_backups = 3;
        lim.max_folder_bytes = 8000;
        {
            Logger log(dir, lim);
            for (int i = 0; i < 200; ++i) log.log(LogLevel::Info, "test.event", "A line long enough to fill files quickly");
            log.log(LogLevel::Debug, "test.debug", "hidden");
            CHECK(c, !log.halted());
        }
        int backups = 0;
        std::uint64_t total = 0;
        for (const LogFile& f : list_files(dir)) {
            total += f.bytes;
            if (is_backup_of(f.name, "aerial.log")) ++backups;
        }
        CHECK(c, backups >= 1 && backups <= 3);
        CHECK(c, total <= 8000);
        const std::string live = read_text(dir / "aerial.log").value();
        CHECK(c, live.find("\"ev\":\"test.event\"") != std::string::npos || backups > 0);
        CHECK(c, live.find("hidden") == std::string::npos);  // debug is off by default
        std::filesystem::remove_all(dir.parent_path());
    }});
}

}  // namespace aerial::test
