/// @file app.hpp
/// @brief The UI shell: draws a frame from the Engine's Snapshot and applies what the user did.
#pragma once

#include <filesystem>
#include <string>
#include <vector>

#include "engine.hpp"
#include "imgui.h"
#include "logger.hpp"
#include "model.hpp"
#include "theme.hpp"
#include "waterfall.hpp"

namespace aerial::ui {

/// Where the app keeps its files.
struct Paths {
    std::filesystem::path settings_file;
    std::filesystem::path bookmarks_file;
};

/// Fonts the UI draws with.
struct Fonts {
    ImFont* ui = nullptr;
    ImFont* mono = nullptr;
};

/// Owns the UI's state between frames. Lives on the main thread.
class App {
public:
    /// @param log the logger.
    /// @param engine the radio.
    /// @param paths where settings and Bookmarks are saved.
    /// @param settings settings loaded at startup.
    /// @param bookmarks Bookmarks loaded at startup.
    /// @param notices messages to show at startup (corrupt files, first launch).
    /// @param force_sim use the Simulated Device for this run without changing the saved Device.
    App(Logger& log, Engine& engine, Paths paths, Settings settings, std::vector<Bookmark> bookmarks,
        std::vector<Banner> notices, bool force_sim);

    /// Draw one frame and apply its effects.
    /// @param fonts the fonts.
    /// @param dpi the content scale.
    /// @param now_s seconds on a monotonic clock.
    void frame(const Fonts& fonts, float dpi, double now_s);

    /// Return the current settings (the main loop reads Theme and font size from here).
    const Settings& settings() const { return settings_; }

    /// Save settings now if they changed (called on exit).
    void flush();

    /// Keep every sidebar card open (the --check-ids run uses this so every widget is drawn).
    void open_all_cards() { ui_.open_all_cards = true; }

    /// Switch to the views that the defaults hide (WFM with its RDS strip and de-emphasis, the
    /// Scanner's Range fields), so the --check-ids run draws them too.
    void show_hidden_views();

private:
    void apply(const Settings& next, const UiState& next_ui, const std::vector<Action>& actions, double now_s);
    void push_engine_settings();
    void run_action(const Action& a, double now_s);
    /// The recordings folder now in force (the setting, or start.scm's exports folder).
    std::filesystem::path recordings_path() const;
    void tick_scanner(double now_s);
    void save_bookmarks();
    void banner(std::string text, bool error, double now_s);

    Logger& log_;
    Engine& engine_;
    Paths paths_;
    Settings settings_;
    Settings saved_;
    double dirty_since_ = -1.0;
    std::vector<Bookmark> bookmarks_;
    UiState ui_;
    ScanState scan_;
    WaterfallTexture waterfall_;
    Hz waterfall_rate_ = 0;
    Hz waterfall_center_ = 0;
    bool can_save_settings_ = true;
    bool force_sim_ = false;
};

}  // namespace aerial::ui
