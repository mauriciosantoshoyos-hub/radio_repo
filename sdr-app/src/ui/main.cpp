/// @file main.cpp
/// @brief Aerial's entry point: load files, open the window, run the frame loop.
// The ImGui OpenGL loader supplies the few GL calls used here, so Aerial needs no GL link of its own.
#include "backends/imgui_impl_opengl3_loader.h"
#define GLFW_INCLUDE_NONE
#include <GLFW/glfw3.h>

#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <string>

#include "app.hpp"
#include "idcheck.hpp"
#include "backends/imgui_impl_glfw.h"
#include "backends/imgui_impl_opengl3.h"
#include "files.hpp"
#include "imgui.h"
#include "theme.hpp"

namespace {

#include "cousine.inc"
#include "roboto.inc"

using namespace aerial;

// The one piece of process-wide state: a signal handler can only set a flag. The frame loop reads it
// so Ctrl+C or a session logout closes Aerial cleanly (recordings finalized, settings saved).
volatile std::sig_atomic_t g_quit = 0;

void on_signal(int) { g_quit = 1; }

struct Loaded {
    Settings settings;
    std::vector<Bookmark> bookmarks;
    std::vector<ui::Banner> notices;
};

/// Read settings and Bookmarks; a corrupt file is moved aside and the defaults are used (spec: Settings).
Loaded load_files(Logger& log, const ui::Paths& paths) {
    Loaded out;
    if (auto text = read_text(paths.settings_file)) {
        if (auto d = decode_settings(*text)) {
            out.settings = d->settings;
            for (const std::string& f : d->rejected) {
                log.log(LogLevel::Warn, "config.rejected", "Bad setting replaced by its default", {{"field", f}});
            }
            log.log(LogLevel::Info, "config.accepted", "Settings loaded");
        } else {
            const auto bak = back_up_corrupt(paths.settings_file, local_now());
            log.log(LogLevel::Warn, "config.rejected", "Settings file was corrupt; defaults used");
            out.notices.push_back({"Your settings file was damaged, so Aerial started with defaults." +
                                       (bak ? " The old file is saved as " + bak->filename().string() : std::string{}),
                                   true, 0.0});
        }
    } else {
        out.notices.push_back({"Welcome to Aerial. Press Start to listen.", false, 0.0});
    }
    if (auto text = read_text(paths.bookmarks_file)) {
        if (auto d = decode_bookmarks(*text)) {
            out.bookmarks = d->first;
            if (d->second > 0) {
                log.log(LogLevel::Warn, "config.rejected", "Some Bookmarks were unreadable", {{"count", std::to_string(d->second)}});
            }
        } else {
            const auto bak = back_up_corrupt(paths.bookmarks_file, local_now());
            log.log(LogLevel::Warn, "config.rejected", "Bookmarks file was corrupt");
            out.notices.push_back({"Your Bookmarks file was damaged, so the list starts empty." +
                                       (bak ? " The old file is saved as " + bak->filename().string() : std::string{}),
                                   true, 0.0});
        }
    }
    return out;
}

/// Load fonts once; sizes change per frame through style.FontSizeBase (Dear ImGui 1.92 dynamic fonts).
ui::Fonts load_fonts() {
    ImGuiIO& io = ImGui::GetIO();
    ImFontConfig cfg;
    cfg.OversampleH = 2;
    ui::Fonts f;
    f.ui = io.Fonts->AddFontFromMemoryCompressedTTF(roboto_compressed_data, static_cast<int>(roboto_compressed_size), 16.0f, &cfg);
    f.mono = io.Fonts->AddFontFromMemoryCompressedTTF(cousine_compressed_data, static_cast<int>(cousine_compressed_size), 16.0f, &cfg);
    return f;
}

void print_help() {
    std::puts("Usage: aerial [--sim] [--check-ids] [--version]\n"
              "  --sim        use the Simulated Device for this run\n"
              "  --check-ids  run a few seconds with every card open, report widgets that share an ID, exit\n"
              "  --version    print the version\n"
              "Settings: $XDG_CONFIG_HOME/aerial, logs: $XDG_STATE_HOME/aerial");
}

}  // namespace

int main(int argc, char** argv) {
    bool force_sim = false;
    bool check_ids = false;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--sim") == 0) force_sim = true;
        else if (std::strcmp(argv[i], "--check-ids") == 0) check_ids = force_sim = true;
        else if (std::strcmp(argv[i], "--version") == 0) {
            std::puts("Aerial 1.0.0");
            return 0;
        } else {
            print_help();
            return std::strcmp(argv[i], "--help") == 0 ? 0 : 2;
        }
    }
    std::signal(SIGINT, on_signal);
    std::signal(SIGTERM, on_signal);
    Logger log(state_dir(), LogLimits{});
    log.log(LogLevel::Info, "app.start", "Aerial started", {{"version", "1.0.0"}});
    (void)make_dirs(config_dir(), 0700);
    const ui::Paths paths{config_dir() / "settings.json", config_dir() / "bookmarks.json"};
    Loaded loaded = load_files(log, paths);

    glfwSetErrorCallback([](int code, const char* desc) { std::fprintf(stderr, "GLFW error %d: %s\n", code, desc); });
    if (!glfwInit()) {
        log.log(LogLevel::Error, "app.stop", "No display: GLFW couldn't start");
        std::fputs("Aerial needs an X11 display.\n", stderr);
        return 1;
    }
    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
    glfwWindowHint(GLFW_SCALE_TO_MONITOR, GLFW_TRUE);
    GLFWwindow* window = glfwCreateWindow(1480, 920, "Aerial", nullptr, nullptr);
    if (window == nullptr) {
        log.log(LogLevel::Error, "app.stop", "Couldn't open a window with OpenGL 3.3");
        glfwTerminate();
        return 1;
    }
    glfwMakeContextCurrent(window);
    glfwSwapInterval(1);

    IMGUI_CHECKVERSION();
    ImGui::CreateContext();
    ImGuiIO& io = ImGui::GetIO();
    io.IniFilename = nullptr;  // layout comes from settings.json, not imgui.ini
    io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;
    ImGui_ImplGlfw_InitForOpenGL(window, true);
    ImGui_ImplOpenGL3_Init("#version 330");
    const ui::Fonts fonts = load_fonts();

    int exit_code = 0;
    {
        Engine engine(log);
        ui::App app(log, engine, paths, loaded.settings, loaded.bookmarks, loaded.notices, force_sim);
        ui::IdCheck id_check;
        bool shown_hidden = false;
        if (check_ids) {
            app.open_all_cards();
            ui::attach_id_check(id_check);
        }
        Theme styled_theme = app.settings().theme;
        float styled_dpi = -1.0f;
        const auto t0 = std::chrono::steady_clock::now();
        while (!glfwWindowShouldClose(window) && g_quit == 0) {
            glfwPollEvents();
            if (glfwGetWindowAttrib(window, GLFW_ICONIFIED) != 0) {
                ImGui_ImplGlfw_Sleep(50);
                continue;
            }
            float xs = 1.0f, ys = 1.0f;
            glfwGetWindowContentScale(window, &xs, &ys);
            const float dpi = std::max(0.5f, xs);
            if (dpi != styled_dpi || styled_theme != app.settings().theme) {
                ImGui::GetStyle() = ui::make_style(app.settings().theme, dpi);
                styled_dpi = dpi;
                styled_theme = app.settings().theme;
            }
            ImGuiStyle& style = ImGui::GetStyle();
            style.FontScaleDpi = dpi;
            style.FontSizeBase = ui::points_to_pixels(app.settings().font_size_pt);
            style._NextFrameFontSizeBase = style.FontSizeBase;

            ImGui_ImplOpenGL3_NewFrame();
            ImGui_ImplGlfw_NewFrame();
            ImGui::NewFrame();
            const double now = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            app.frame(fonts, dpi, now);
            if (check_ids && !shown_hidden && now > 2.0) {
                app.show_hidden_views();
                shown_hidden = true;
            }
            if (check_ids && now > 4.0) glfwSetWindowShouldClose(window, GLFW_TRUE);
            ImGui::Render();
            int w = 0, h = 0;
            glfwGetFramebufferSize(window, &w, &h);
            glViewport(0, 0, w, h);
            const ImVec4 bg = ImGui::ColorConvertU32ToFloat4(ui::palette_for(app.settings().theme).bg);
            glClearColor(bg.x, bg.y, bg.z, 1.0f);
            glClear(GL_COLOR_BUFFER_BIT);
            ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
            glfwSwapBuffers(window);
        }
        app.flush();
        if (check_ids) {
            ui::detach_id_check();
            for (const auto& [id, where] : id_check.conflicts) std::fprintf(stderr, "ID clash: %s\n", where.c_str());
            if (!id_check.conflicts.empty()) exit_code = 3;
            else std::puts("ok: no widgets share an ID");
        }
    }
    log.log(LogLevel::Info, "app.stop", "Aerial closed", {{"reason", g_quit != 0 ? "signal" : "window closed"}});
    ImGui_ImplOpenGL3_Shutdown();
    ImGui_ImplGlfw_Shutdown();
    ImGui::DestroyContext();
    glfwDestroyWindow(window);
    glfwTerminate();
    return exit_code;
}
