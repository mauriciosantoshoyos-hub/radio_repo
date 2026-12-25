/// @file engine.hpp
/// @brief The Engine: Source, DSP and Audio threads, and the Snapshot they share with the UI (see spec: Architecture).
#pragma once

#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <deque>
#include <filesystem>
#include <mutex>
#include <optional>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include "chain.hpp"
#include "device.hpp"
#include "logger.hpp"
#include "outputs.hpp"
#include "recorder.hpp"

namespace aerial {

/// Device Status (spec: Device).
enum class DeviceStatus : std::uint8_t { Stopped, Starting, Streaming, Error };

/// One recording's state for the UI.
struct RecordingStatus {
    bool active = false;
    std::string file;
    double seconds = 0.0;
    std::uint64_t bytes = 0;
};

/// The latest results, copied to the UI once a frame.
struct Snapshot {
    DeviceStatus status = DeviceStatus::Stopped;
    std::string status_text;
    std::string device_name;
    std::vector<int> gains;
    std::vector<float> spectrum;
    std::vector<float> peak;
    Hz spectrum_center = 0;
    Hz spectrum_rate = 0;
    Meter meter;
    bool squelch_open = true;
    bool stereo = false;
    bool rds_active = false;
    RdsInfo rds;
    std::uint64_t dropped_blocks = 0;
    bool audio_ok = false;
    std::string audio_error;
    std::vector<OutputDevice> outputs;  ///< sound outputs the server lists now
    bool outputs_known = false;         ///< false until the server answered once
    std::string audio_output_in_use;    ///< the sink playing now ("" = System default)
    RecordingStatus iq;
    RecordingStatus audio;
    float dsp_load = 0.0f;  ///< fraction of real time the DSP Chain needs
};

/// Something the user should be told about (shown as a banner).
struct Notice {
    std::string text;
    bool error = true;
};

/// Runs the radio. Made once in main; the UI calls its methods from the main thread.
class Engine {
public:
    /// Start the DSP and Audio threads (the Source starts on start()).
    /// @param log the app's logger.
    explicit Engine(Logger& log);
    ~Engine();
    Engine(const Engine&) = delete;
    Engine& operator=(const Engine&) = delete;

    /// Set what the Device should be tuned and set to. Applied by the Source thread.
    /// @param settings the wanted Device settings.
    void set_device(const DeviceSettings& settings);

    /// Set the DSP Chain's settings. Center Frequency and Sample Rate come from each Sample Block.
    /// @param config the chain settings.
    void set_chain(const ChainConfig& config);

    /// Open the Device and start Streaming.
    void start();

    /// Stop Streaming and close the Device.
    void stop();

    /// Return whether the Source is running (Starting or Streaming).
    bool running() const { return running_.load(); }

    /// Copy the latest Snapshot.
    Snapshot snapshot() const;

    /// Take the Waterfall lines made since the last call, oldest first.
    std::vector<std::vector<float>> take_waterfall_rows();

    /// Take the notices raised since the last call.
    std::vector<Notice> take_notices();

    /// Start an IQ Recording into a folder.
    /// @param dir the recordings folder.
    /// @param vfo the VFO Frequency, for the file name.
    void start_iq_recording(const std::filesystem::path& dir, Hz vfo);
    /// Start an Audio Recording into a folder.
    /// @param dir the recordings folder.
    /// @param vfo the VFO Frequency, for the file name.
    /// @param mode the Mode, for the file name and channel count.
    void start_audio_recording(const std::filesystem::path& dir, Hz vfo, Mode mode);
    void stop_iq_recording();
    void stop_audio_recording();

    /// Retry opening the audio output.
    void retry_audio();

    /// Choose the sound output; takes effect at once, without stopping the stream.
    /// @param sink the PulseAudio/PipeWire sink name; "" for the System default.
    void set_audio_output(const std::string& sink);

private:
    struct Block {
        std::vector<std::uint8_t> bytes;
        Hz center;
        Hz rate;
    };

    void source_loop(std::stop_token st);
    void dsp_loop(std::stop_token st);
    void audio_loop(std::stop_token st);
    void watch_outputs(std::stop_token st);
    void notify(std::string text, bool error);
    void write_recordings(std::span<const Cf> iq, const ChainOutput& out, Hz rate);

    Logger& log_;
    mutable std::mutex mu_;
    DeviceSettings want_device_;
    ChainConfig chain_config_;
    Snapshot snap_;
    std::vector<std::vector<float>> rows_;
    std::vector<Notice> notices_;

    std::mutex q_mu_;
    std::condition_variable_any q_cv_;
    std::deque<Block> queue_;

    std::mutex a_mu_;
    std::condition_variable_any a_cv_;
    std::deque<std::vector<float>> audio_q_;
    std::size_t audio_q_samples_ = 0;
    std::atomic<bool> audio_retry_{false};
    std::string want_output_;                  ///< guarded by mu_
    std::atomic<bool> output_changed_{true};   ///< the choice or the device list changed
    std::mutex w_mu_;
    std::condition_variable_any w_cv_;

    std::mutex rec_mu_;
    std::optional<WavWriter> iq_rec_;
    std::optional<WavWriter> audio_rec_;
    std::filesystem::path iq_dir_;
    Hz iq_vfo_ = 0;
    int audio_channels_ = 1;

    std::atomic<bool> running_{false};
    std::jthread source_;
    std::jthread dsp_;
    std::jthread audio_;
    std::jthread watch_;
};

}  // namespace aerial
