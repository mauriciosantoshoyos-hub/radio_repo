#include "engine.hpp"

#include <chrono>

#include "audio.hpp"
#include "files.hpp"
#include "freq.hpp"
#include "naming.hpp"
#include "simulator.hpp"
#include "wav.hpp"

namespace aerial {

namespace {

constexpr std::size_t kMaxQueuedBlocks = 32;
constexpr std::size_t kMaxQueuedAudioSamples = 48000 * 2 * 4 / 10;  // 0.4 s of stereo
constexpr std::size_t kMaxPendingRows = 240;

}  // namespace

Engine::Engine(Logger& log) : log_(log) {
    dsp_ = std::jthread([this](std::stop_token st) { dsp_loop(st); });
    audio_ = std::jthread([this](std::stop_token st) { audio_loop(st); });
    watch_ = std::jthread([this](std::stop_token st) { watch_outputs(st); });
}

Engine::~Engine() {
    stop();
    stop_iq_recording();
    stop_audio_recording();
    dsp_.request_stop();
    audio_.request_stop();
    watch_.request_stop();
    q_cv_.notify_all();
    a_cv_.notify_all();
    w_cv_.notify_all();
}

void Engine::set_device(const DeviceSettings& settings) {
    const std::lock_guard lock(mu_);
    want_device_ = settings;
}

void Engine::set_chain(const ChainConfig& config) {
    const std::lock_guard lock(mu_);
    chain_config_ = config;
}

void Engine::start() {
    if (running_.exchange(true)) return;
    if (source_.joinable()) {
        source_.request_stop();
        source_.join();
    }
    {
        const std::lock_guard lock(mu_);
        snap_.status = DeviceStatus::Starting;
        snap_.status_text = "Starting";
        snap_.dropped_blocks = 0;
    }
    source_ = std::jthread([this](std::stop_token st) { source_loop(st); });
}

void Engine::stop() {
    if (source_.joinable()) {
        source_.request_stop();
        source_.join();
    }
    running_.store(false);
    const std::lock_guard lock(mu_);
    if (snap_.status != DeviceStatus::Error) {
        snap_.status = DeviceStatus::Stopped;
        snap_.status_text = "Stopped";
    }
}

Snapshot Engine::snapshot() const {
    const std::lock_guard lock(mu_);
    return snap_;
}

std::vector<std::vector<float>> Engine::take_waterfall_rows() {
    const std::lock_guard lock(mu_);
    return std::exchange(rows_, {});
}

std::vector<Notice> Engine::take_notices() {
    const std::lock_guard lock(mu_);
    return std::exchange(notices_, {});
}

void Engine::notify(std::string text, bool error) {
    const std::lock_guard lock(mu_);
    notices_.push_back(Notice{std::move(text), error});
}

void Engine::retry_audio() { audio_retry_.store(true); }

void Engine::set_audio_output(const std::string& sink) {
    const std::lock_guard lock(mu_);
    if (sink == want_output_) return;
    want_output_ = sink;
    output_changed_.store(true);
}

void Engine::watch_outputs(std::stop_token st) {
    // Ask the server for its outputs every 2 s, so plugging in or removing a device
    // shows in the dropdown (and a vanished output falls back to the default).
    while (!st.stop_requested()) {
        auto listed = list_outputs();
        bool changed = false;
        {
            const std::lock_guard lock(mu_);
            std::vector<OutputDevice> now = listed ? std::move(*listed) : std::vector<OutputDevice>{};
            if (snap_.outputs_known != listed.has_value() || now != snap_.outputs) {
                snap_.outputs = std::move(now);
                snap_.outputs_known = listed.has_value();
                changed = true;
            }
        }
        if (changed) output_changed_.store(true);
        std::unique_lock lock(w_mu_);
        w_cv_.wait_for(lock, st, std::chrono::seconds(2), [] { return false; });
    }
}

void Engine::source_loop(std::stop_token st) {
    DeviceSettings want;
    {
        const std::lock_guard lock(mu_);
        want = want_device_;
    }
    auto opened = open_device(want.serial);
    if (!opened) {
        log_.log(LogLevel::Error, "device.open_failed", opened.error().message, {{"kind", opened.error().kind}});
        {
            const std::lock_guard lock(mu_);
            snap_.status = DeviceStatus::Error;
            snap_.status_text = opened.error().message;
        }
        notify(opened.error().message, true);
        running_.store(false);
        return;
    }
    std::unique_ptr<Device> dev = std::move(*opened);
    log_.log(LogLevel::Info, "device.opened", "Device opened", {{"device", dev->name()}});
    {
        const std::lock_guard lock(mu_);
        snap_.device_name = dev->name();
        snap_.gains = dev->gains();
    }
    DeviceSettings applied;
    bool first = true;
    bool lost = false;
    log_.log(LogLevel::Info, "stream.started", "Streaming started");
    while (!st.stop_requested()) {
        {
            const std::lock_guard lock(mu_);
            want = want_device_;
        }
        if (first || want != applied) {
            if (log_.debug_enabled() && want.center != applied.center) {
                log_.log(LogLevel::Debug, "tune.changed", "Center Frequency changed", {{"center_hz", std::to_string(want.center)}});
            }
            if (auto r = dev->apply(want); !r) {
                log_.log(LogLevel::Error, "device.setting_failed", r.error().message);
                notify(r.error().message, true);
            }
            if (first) {
                const std::lock_guard lock(mu_);
                snap_.status = DeviceStatus::Streaming;
                snap_.status_text = "Streaming";
            }
            applied = want;
            first = false;
        }
        auto block = dev->read();
        if (!block) {
            lost = true;
            break;
        }
        {
            const std::lock_guard lock(q_mu_);
            queue_.push_back(Block{std::move(*block), applied.center, applied.sample_rate});
            while (queue_.size() > kMaxQueuedBlocks) {
                queue_.pop_front();
                const std::lock_guard l2(mu_);
                snap_.dropped_blocks += 1;
            }
        }
        q_cv_.notify_one();
    }
    dev.reset();
    if (lost) {
        log_.log(LogLevel::Error, "device.lost", "Device lost while Streaming");
        notify("Device lost. Plug it back in and press Start.", true);
        const std::lock_guard lock(mu_);
        snap_.status = DeviceStatus::Error;
        snap_.status_text = "Device lost";
    } else {
        log_.log(LogLevel::Info, "stream.stopped", "Streaming stopped");
    }
    running_.store(false);
}

void Engine::dsp_loop(std::stop_token st) {
    ChainState chain;
    float load = 0.0f;
    std::uint64_t last_dropped_logged = 0;
    auto last_drop_log = std::chrono::steady_clock::now();
    while (!st.stop_requested()) {
        Block b;
        {
            std::unique_lock lock(q_mu_);
            if (!q_cv_.wait_for(lock, st, std::chrono::milliseconds(100), [this] { return !queue_.empty(); })) continue;
            b = std::move(queue_.front());
            queue_.pop_front();
        }
        ChainConfig cfg;
        {
            const std::lock_guard lock(mu_);
            cfg = chain_config_;
        }
        cfg.center = b.center;
        cfg.sample_rate = b.rate;
        const std::vector<Cf> iq = u8_to_complex(b.bytes);
        const auto t0 = std::chrono::steady_clock::now();
        auto [next, out] = chain_step(std::move(chain), cfg, iq);
        chain = std::move(next);
        const double took = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        const double span = static_cast<double>(iq.size()) / static_cast<double>(b.rate);
        load = 0.95f * load + 0.05f * static_cast<float>(took / span);
        write_recordings(iq, out, b.rate);
        {
            const std::lock_guard lock(a_mu_);
            audio_q_samples_ += out.audio.size();
            audio_q_.push_back(out.audio);
            while (audio_q_samples_ > kMaxQueuedAudioSamples && !audio_q_.empty()) {
                audio_q_samples_ -= audio_q_.front().size();
                audio_q_.pop_front();
            }
        }
        a_cv_.notify_one();
        const std::lock_guard lock(mu_);
        // Lines made before a hardware retune belong to the old Center Frequency; drop them with the change.
        if (b.center != snap_.spectrum_center || b.rate != snap_.spectrum_rate) rows_.clear();
        snap_.spectrum = std::move(out.spectrum);
        snap_.peak = std::move(out.peak);
        snap_.spectrum_center = b.center;
        snap_.spectrum_rate = b.rate;
        snap_.meter = out.meter;
        snap_.squelch_open = out.squelch_open;
        snap_.stereo = out.stereo;
        snap_.rds_active = out.rds_active;
        snap_.rds = out.rds;
        snap_.dsp_load = load;
        for (auto& r : out.waterfall_rows) {
            if (rows_.size() < kMaxPendingRows) rows_.push_back(std::move(r));
        }
        const auto now = std::chrono::steady_clock::now();
        if (snap_.dropped_blocks != last_dropped_logged && now - last_drop_log > std::chrono::minutes(1)) {
            log_.log(LogLevel::Warn, "stream.dropped", "Dropped Sample Blocks",
                     {{"count", std::to_string(snap_.dropped_blocks - last_dropped_logged)}});
            last_dropped_logged = snap_.dropped_blocks;
            last_drop_log = now;
        }
    }
}

void Engine::audio_loop(std::stop_token st) {
    std::unique_ptr<AudioOut> out;
    std::string target;    // the sink to open ("" = System default)
    std::string notified;  // the saved output we last said isn't connected
    const auto set_state = [&](bool ok, const std::string& error, const std::string& sink) {
        const std::lock_guard lock(mu_);
        snap_.audio_ok = ok;
        snap_.audio_error = error;
        snap_.audio_output_in_use = sink;
    };
    const auto open = [&] {
        out.reset();
        auto a = open_audio(target);
        std::string used = target;
        if (!a && !target.empty()) {
            // The chosen output refused (unplugged a moment ago, say): play through the default.
            log_.log(LogLevel::Warn, "audio.output_refused", a.error().message, {{"output", target}});
            a = open_audio("");
            used.clear();
        }
        if (a) {
            out = std::move(*a);
            set_state(true, "", used);
            log_.log(LogLevel::Info, "audio.opened", "Audio output opened", {{"output", used.empty() ? kSystemDefaultOutput : used}});
        } else {
            set_state(false, a.error().message, used);
            log_.log(LogLevel::Warn, "audio.unavailable", a.error().message);
        }
    };
    while (!st.stop_requested()) {
        bool reopen = audio_retry_.exchange(false) && !out;
        if (output_changed_.exchange(false)) {
            std::string want;
            std::vector<OutputDevice> listed;
            bool known = false;
            {
                const std::lock_guard lock(mu_);
                want = want_output_;
                listed = snap_.outputs;
                known = snap_.outputs_known;
            }
            const OutputChoice choice = choose_output(want, listed, known);
            if (choice.fell_back && notified != want) {
                notify(fallback_notice(want), false);
                notified = want;
            } else if (!choice.fell_back) {
                notified.clear();
            }
            if (!out || choice.sink != target) {
                target = choice.sink;
                reopen = true;
            }
        }
        if (reopen) open();
        std::vector<float> chunk;
        {
            std::unique_lock lock(a_mu_);
            if (!a_cv_.wait_for(lock, st, std::chrono::milliseconds(100), [this] { return !audio_q_.empty(); })) continue;
            chunk = std::move(audio_q_.front());
            audio_q_.pop_front();
            audio_q_samples_ -= chunk.size();
        }
        if (!out) continue;  // no output: drop the sound, the meters keep working
        if (auto r = out->write(chunk); !r) {
            out.reset();
            log_.log(LogLevel::Warn, "audio.unavailable", r.error().message);
            set_state(false, r.error().message, target);
        }
    }
}

void Engine::start_iq_recording(const std::filesystem::path& dir, Hz vfo) {
    if (auto mk = make_dirs(dir, 0755); !mk) {
        notify(mk.error().message, true);
        return;
    }
    Hz rate = 0;
    {
        const std::lock_guard lock(mu_);
        rate = want_device_.sample_rate;
    }
    const std::string name = unique_timestamped(local_now(), iq_recording_name(vfo), file_names(dir));
    auto w = WavWriter::create(dir / name, 2, static_cast<std::uint32_t>(rate));
    if (!w) {
        log_.log(LogLevel::Error, "record.failed", w.error().message);
        notify(w.error().message, true);
        return;
    }
    log_.log(LogLevel::Info, "record.started", "IQ Recording started");
    const std::lock_guard lock(rec_mu_);
    iq_rec_ = std::move(*w);
    iq_dir_ = dir;
    iq_vfo_ = vfo;
    const std::lock_guard l2(mu_);
    snap_.iq = RecordingStatus{true, name, 0.0, 0};
}

void Engine::start_audio_recording(const std::filesystem::path& dir, Hz vfo, Mode mode) {
    if (auto mk = make_dirs(dir, 0755); !mk) {
        notify(mk.error().message, true);
        return;
    }
    const std::string name = unique_timestamped(local_now(), audio_recording_name(vfo, mode), file_names(dir));
    const int channels = mode == Mode::WFM ? 2 : 1;
    auto w = WavWriter::create(dir / name, channels, 48000);
    if (!w) {
        log_.log(LogLevel::Error, "record.failed", w.error().message);
        notify(w.error().message, true);
        return;
    }
    log_.log(LogLevel::Info, "record.started", "Audio Recording started");
    const std::lock_guard lock(rec_mu_);
    audio_rec_ = std::move(*w);
    audio_channels_ = channels;
    const std::lock_guard l2(mu_);
    snap_.audio = RecordingStatus{true, name, 0.0, 0};
}

void Engine::stop_iq_recording() {
    const std::lock_guard lock(rec_mu_);
    if (!iq_rec_) return;
    iq_rec_->close();
    iq_rec_.reset();
    log_.log(LogLevel::Info, "record.stopped", "IQ Recording stopped");
    const std::lock_guard l2(mu_);
    snap_.iq.active = false;
}

void Engine::stop_audio_recording() {
    const std::lock_guard lock(rec_mu_);
    if (!audio_rec_) return;
    audio_rec_->close();
    audio_rec_.reset();
    log_.log(LogLevel::Info, "record.stopped", "Audio Recording stopped");
    const std::lock_guard l2(mu_);
    snap_.audio.active = false;
}

void Engine::write_recordings(std::span<const Cf> iq, const ChainOutput& out, Hz rate) {
    const std::lock_guard lock(rec_mu_);
    if (iq_rec_) {
        // A WAV can't describe more than 4 GB, so start a new file before that (spec: Recording).
        if (iq_rec_->data_bytes() + iq.size() * 4 > kWavMaxDataBytes) {
            iq_rec_->close();
            const std::string name = unique_timestamped(local_now(), iq_recording_name(iq_vfo_), file_names(iq_dir_));
            if (auto w = WavWriter::create(iq_dir_ / name, 2, static_cast<std::uint32_t>(rate))) {
                iq_rec_ = std::move(*w);
                const std::lock_guard l2(mu_);
                snap_.iq.file = name;
            } else {
                iq_rec_.reset();
            }
        }
        if (iq_rec_) {
            if (auto r = iq_rec_->write(iq_to_pcm16(iq)); !r) {
                iq_rec_->close();
                iq_rec_.reset();
                log_.log(LogLevel::Error, "record.failed", r.error().message);
                notify("IQ Recording stopped: " + r.error().message, true);
            }
        }
        const std::lock_guard l2(mu_);
        snap_.iq.active = iq_rec_.has_value();
        if (iq_rec_) {
            snap_.iq.bytes = iq_rec_->data_bytes();
            snap_.iq.seconds = static_cast<double>(iq_rec_->data_bytes()) / (4.0 * static_cast<double>(rate));
        }
    }
    if (audio_rec_) {
        std::vector<float> samples;
        if (audio_channels_ == 2) {
            samples = out.audio_unscaled;
        } else {
            samples.reserve(out.audio_unscaled.size() / 2);
            for (std::size_t i = 0; i + 1 < out.audio_unscaled.size(); i += 2) samples.push_back(out.audio_unscaled[i]);
        }
        if (auto r = audio_rec_->write(audio_to_pcm16(samples)); !r) {
            audio_rec_->close();
            audio_rec_.reset();
            log_.log(LogLevel::Error, "record.failed", r.error().message);
            notify("Audio Recording stopped: " + r.error().message, true);
        }
        const std::lock_guard l2(mu_);
        snap_.audio.active = audio_rec_.has_value();
        if (audio_rec_) {
            snap_.audio.bytes = audio_rec_->data_bytes();
            snap_.audio.seconds = static_cast<double>(audio_rec_->data_bytes()) / (2.0 * audio_channels_ * 48000.0);
        }
    }
}

}  // namespace aerial
