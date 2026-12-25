#include "audio.hpp"

#include <chrono>

#ifdef AERIAL_HAVE_PULSE
#include <pulse/error.h>
#include <pulse/pulseaudio.h>
#include <pulse/simple.h>
#endif

namespace aerial {

#ifdef AERIAL_HAVE_PULSE

namespace {

class PulseOut final : public AudioOut {
public:
    explicit PulseOut(pa_simple* s) : s_(s) {}
    ~PulseOut() override { pa_simple_free(s_); }
    PulseOut(const PulseOut&) = delete;
    PulseOut& operator=(const PulseOut&) = delete;

    Result<void> write(std::span<const float> samples) override {
        int err = 0;
        if (pa_simple_write(s_, samples.data(), samples.size_bytes(), &err) < 0) {
            return fail("audio_failed", pa_strerror(err));
        }
        return {};
    }

private:
    pa_simple* s_;
};

}  // namespace

Result<std::unique_ptr<AudioOut>> open_audio(const std::string& sink) {
    pa_sample_spec spec{};
    spec.format = PA_SAMPLE_FLOAT32LE;
    spec.rate = 48000;
    spec.channels = 2;
    pa_buffer_attr attr{};
    attr.maxlength = static_cast<std::uint32_t>(-1);
    attr.tlength = 48000 * 2 * 4 / 10;  // 100 ms keeps tuning snappy without dropouts
    attr.prebuf = static_cast<std::uint32_t>(-1);
    attr.minreq = static_cast<std::uint32_t>(-1);
    attr.fragsize = static_cast<std::uint32_t>(-1);
    int err = 0;
    pa_simple* s = pa_simple_new(nullptr, "Aerial", PA_STREAM_PLAYBACK, sink.empty() ? nullptr : sink.c_str(), "Radio",
                                 &spec, nullptr, &attr, &err);
    if (s == nullptr) return fail("audio_unavailable", std::string("No audio: ") + pa_strerror(err));
    return std::unique_ptr<AudioOut>(std::make_unique<PulseOut>(s));
}

namespace {

/// What the server's callbacks fill in while list_outputs() waits.
struct ListState {
    std::vector<OutputDevice> outputs;
    bool done = false;
};

void on_sink(pa_context*, const pa_sink_info* info, int eol, void* user) {
    auto* st = static_cast<ListState*>(user);
    if (eol != 0 || info == nullptr) {
        st->done = true;
        return;
    }
    st->outputs.push_back(OutputDevice{info->name ? info->name : "", info->description ? info->description : ""});
}

}  // namespace

Result<std::vector<OutputDevice>> list_outputs() {
    pa_mainloop* loop = pa_mainloop_new();
    if (loop == nullptr) return fail("audio_unavailable", "Couldn't start the sound server connection");
    pa_context* ctx = pa_context_new(pa_mainloop_get_api(loop), "Aerial");
    ListState st;
    std::string error;
    if (ctx == nullptr || pa_context_connect(ctx, nullptr, PA_CONTEXT_NOAUTOSPAWN, nullptr) < 0) {
        error = "No sound server";
    } else {
        // Step the loop until the list arrives, the connection fails, or a second passes.
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(1);
        pa_operation* op = nullptr;
        while (!st.done && std::chrono::steady_clock::now() < deadline) {
            const pa_context_state_t cs = pa_context_get_state(ctx);
            if (cs == PA_CONTEXT_FAILED || cs == PA_CONTEXT_TERMINATED) {
                error = pa_strerror(pa_context_errno(ctx));
                break;
            }
            if (cs == PA_CONTEXT_READY && op == nullptr) op = pa_context_get_sink_info_list(ctx, on_sink, &st);
            pa_mainloop_prepare(loop, 50'000);  // wait at most 50 ms per step
            pa_mainloop_poll(loop);
            pa_mainloop_dispatch(loop);
        }
        if (op != nullptr) pa_operation_unref(op);
        if (!st.done && error.empty()) error = "The sound server didn't answer";
        pa_context_disconnect(ctx);
    }
    if (ctx != nullptr) pa_context_unref(ctx);
    pa_mainloop_free(loop);
    if (!error.empty()) return fail("audio_unavailable", error);
    return st.outputs;
}

#else

Result<std::unique_ptr<AudioOut>> open_audio(const std::string&) {
    return fail("audio_unavailable", "This build has no audio output");
}

Result<std::vector<OutputDevice>> list_outputs() {
    return fail("audio_unavailable", "This build has no audio output");
}

#endif

}  // namespace aerial
