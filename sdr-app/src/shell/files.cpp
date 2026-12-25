#include "files.hpp"

#include <cerrno>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <sstream>
#include <sys/stat.h>
#include <sys/wait.h>
#include <spawn.h>
#include <unistd.h>

#include <thread>

#include "naming.hpp"

extern char** environ;

namespace aerial {

namespace fs = std::filesystem;

namespace {

fs::path home() {
    const char* h = std::getenv("HOME");
    return h != nullptr ? fs::path(h) : fs::path("/tmp");
}

fs::path xdg(const char* var, const char* fallback) {
    const char* v = std::getenv(var);
    if (v != nullptr && v[0] == '/') return fs::path(v) / "aerial";
    return home() / fallback / "aerial";
}

}  // namespace

fs::path config_dir() { return xdg("XDG_CONFIG_HOME", ".config"); }

fs::path state_dir() { return xdg("XDG_STATE_HOME", ".local/state"); }

fs::path expand_home(const std::string& path) {
    if (path == "~") return home();
    if (path.starts_with("~/")) return home() / path.substr(2);
    return fs::path(path);
}

Result<std::string> read_text(const fs::path& path) {
    std::error_code ec;
    if (!fs::exists(path, ec)) return fail("missing", path.string() + " doesn't exist");
    std::ifstream in(path, std::ios::binary);
    if (!in) return fail("read_failed", "Can't read " + path.string());
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

Result<void> write_atomic(const fs::path& path, const std::string& text) {
    const fs::path tmp = path.string() + ".tmp";
    FILE* f = std::fopen(tmp.c_str(), "wb");
    if (f == nullptr) return fail("write_failed", std::strerror(errno));
    const bool wrote = std::fwrite(text.data(), 1, text.size(), f) == text.size();
    const bool flushed = std::fflush(f) == 0 && ::fsync(::fileno(f)) == 0;
    const int err = errno;
    std::fclose(f);
    if (!wrote || !flushed) {
        std::remove(tmp.c_str());
        return fail("write_failed", std::strerror(err));
    }
    if (std::rename(tmp.c_str(), path.c_str()) != 0) {
        const int e = errno;
        std::remove(tmp.c_str());
        return fail("write_failed", std::strerror(e));
    }
    return {};
}

Result<void> make_dirs(const fs::path& dir, unsigned mode) {
    std::error_code ec;
    if (fs::is_directory(dir, ec)) return {};
    fs::path built;
    for (const auto& part : dir) {
        built /= part;
        if (fs::is_directory(built, ec)) continue;
        if (::mkdir(built.c_str(), static_cast<mode_t>(mode)) != 0 && errno != EEXIST) {
            return fail("mkdir_failed", "Can't create " + built.string() + ": " + std::strerror(errno));
        }
    }
    return {};
}

std::set<std::string> file_names(const fs::path& dir) {
    std::set<std::string> out;
    std::error_code ec;
    for (const auto& e : fs::directory_iterator(dir, ec)) out.insert(e.path().filename().string());
    return out;
}

std::vector<LogFile> list_files(const fs::path& dir) {
    std::vector<LogFile> out;
    std::error_code ec;
    for (const auto& e : fs::directory_iterator(dir, ec)) {
        struct stat st {};
        if (::stat(e.path().c_str(), &st) != 0 || !S_ISREG(st.st_mode)) continue;
        out.push_back(LogFile{e.path().filename().string(), static_cast<std::uint64_t>(st.st_size), st.st_mtime});
    }
    return out;
}

Result<fs::path> back_up_corrupt(const fs::path& path, const std::tm& now) {
    const std::string name = unique_timestamped(now, path.filename().string() + ".bak", file_names(path.parent_path()));
    const fs::path target = path.parent_path() / name;
    if (std::rename(path.c_str(), target.c_str()) != 0) return fail("rename_failed", std::strerror(errno));
    return target;
}

std::tm local_now() {
    const std::time_t t = std::time(nullptr);
    std::tm out{};
    localtime_r(&t, &out);
    return out;
}

void open_folder(const fs::path& dir) {
    // posix_spawnp keeps the shell out of it: the path is passed as one argument, never parsed.
    std::string arg = dir.string();
    char prog[] = "xdg-open";
    char* argv[] = {prog, arg.data(), nullptr};
    pid_t pid = 0;
    if (posix_spawnp(&pid, "xdg-open", nullptr, nullptr, argv, environ) == 0) {
        // Reap it in the background so it doesn't linger as a zombie.
        std::thread([pid] { int status = 0; ::waitpid(pid, &status, 0); }).detach();
    }
}

}  // namespace aerial
