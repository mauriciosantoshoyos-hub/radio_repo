/// @file model.hpp
/// @brief What the UI draws from and what it asks for.
///
/// Each frame the shell copies Settings and UiState into drafts; drawing functions edit the drafts
/// and append Actions; the shell then compares and applies them. Nothing else changes.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "bookmarks.hpp"
#include "device.hpp"
#include "engine.hpp"
#include "scanner.hpp"
#include "settings.hpp"
#include "view.hpp"

namespace aerial::ui {

/// A message strip above the Spectrum.
struct Banner {
    std::string text;
    bool error = true;
    double expires_s = 0.0;  ///< 0 means it stays until dismissed
};

/// Where the Scanner takes its channels from.
enum class ScanSource : std::uint8_t { Bookmarks, Range };

/// Transient UI state: not saved.
struct UiState {
    View view;
    std::string goto_text;
    std::string goto_error;
    std::string bookmark_query;
    int editing_bookmark = -1;     ///< index being edited, -1 when none
    Bookmark edit_buffer;
    int edit_target = -1;          ///< which Bookmark the editor saves over
    ScanSource scan_source = ScanSource::Bookmarks;
    std::string scan_group;        ///< "" = all groups
    Hz range_start_hz = 146'000'000;
    Hz range_stop_hz = 148'000'000;
    Hz range_step_hz = 12'500;
    Mode range_mode = Mode::NFM;
    std::string scan_error;
    std::vector<Banner> banners;
    std::uint32_t peak_reset = 0;
    std::vector<DeviceInfo> devices;
    // Spectrum drag state.
    int drag = 0;                  ///< 0 none, 1 VFO, 2 low edge, 3 high edge, 4 pan
    double drag_start_x = 0.0;
    Hz drag_start_vfo = 0;
    Hz drag_start_bw = 0;
    View drag_start_view;
    bool request_auto_range = false;
    bool open_all_cards = false;
    Hz slider_seen_vfo = 0;        ///< the VFO the Frequency Slider last drew; a change elsewhere brings it into view   ///< the --check-ids run opens every card so all its widgets are checked
};

/// Requests that need the shell (they touch the Engine, files or the Scanner).
enum class ActionKind : std::uint8_t {
    Start,
    Stop,
    RefreshDevices,
    RecordIq,
    StopIq,
    RecordAudio,
    StopAudio,
    OpenRecordings,
    OpenLogs,
    RetryLogs,
    RetryAudio,
    AddBookmark,
    SaveBookmark,
    DeleteBookmark,
    TuneBookmark,
    ScanStart,
    ScanStop,
    ScanSkip,
    ScanLockout,
    ScanUnlock,
    SquelchAuto,
};

/// One request from the UI.
struct Action {
    ActionKind kind;
    std::size_t index = 0;  ///< Bookmark index for bookmark actions
    Hz hz = 0;              ///< frequency for ScanUnlock
};

/// Everything a frame draws from, read-only.
struct FrameModel {
    const Snapshot& snap;
    const std::vector<Bookmark>& bookmarks;
    const ScanState& scan;
    bool logs_halted;
    std::string logs_dir;
    std::string recordings_dir;
    float dpi;
    double now_s;
};

}  // namespace aerial::ui
