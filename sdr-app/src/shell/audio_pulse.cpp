#include "audio.hpp"

#ifdef AERIAL_HAVE_PULSE
#include <pulse/error.h>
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

Result<std::unique_ptr<AudioOut>> open_audio() {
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
    pa_simple* s = pa_simple_new(nullptr, "Aerial", PA_STREAM_PLAYBACK, nullptr, "Radio", &spec, nullptr, &attr, &err);
    if (s == nullptr) return fail("audio_unavailable", std::string("No audio: ") + pa_strerror(err));
    return std::unique_ptr<AudioOut>(std::make_unique<PulseOut>(s));
}

#else

Result<std::unique_ptr<AudioOut>> open_audio() {
    return fail("audio_unavailable", "This build has no audio output");
}

#endif

}  // namespace aerial
