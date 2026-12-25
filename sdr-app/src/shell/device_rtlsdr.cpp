#include <cstring>

#include "device.hpp"

#ifdef AERIAL_HAVE_RTLSDR
#include <rtl-sdr.h>
#endif

namespace aerial {

#ifdef AERIAL_HAVE_RTLSDR

namespace {

std::string usb_serial(int index) {
    char manufact[256] = {}, product[256] = {}, serial[256] = {};
    if (rtlsdr_get_device_usb_strings(static_cast<std::uint32_t>(index), manufact, product, serial) != 0) return {};
    return serial;
}

Error setting_error(const char* what, int rc) {
    return Error{"setting_failed", std::string("The Dongle refused ") + what + " (code " + std::to_string(rc) + ")"};
}

class RtlDevice final : public Device {
public:
    RtlDevice(rtlsdr_dev_t* dev, std::string name) : dev_(dev), name_(std::move(name)) {
        const int n = rtlsdr_get_tuner_gains(dev_, nullptr);
        if (n > 0) {
            gains_.resize(static_cast<std::size_t>(n));
            rtlsdr_get_tuner_gains(dev_, gains_.data());
        }
    }
    ~RtlDevice() override { rtlsdr_close(dev_); }
    RtlDevice(const RtlDevice&) = delete;
    RtlDevice& operator=(const RtlDevice&) = delete;

    std::string name() const override { return name_; }
    std::vector<int> gains() const override { return gains_; }

    Result<void> apply(const DeviceSettings& w) override {
        const bool first = !applied_;
        const DeviceSettings& h = have_;
        bool restart = false;
        if (first || w.sample_rate != h.sample_rate) {
            if (const int rc = rtlsdr_set_sample_rate(dev_, static_cast<std::uint32_t>(w.sample_rate)); rc != 0)
                return std::unexpected(setting_error("that Sample Rate", rc));
            restart = true;
        }
        if (first || w.direct_sampling != h.direct_sampling) {
            const int mode = w.direct_sampling == DirectSampling::Off ? 0 : (w.direct_sampling == DirectSampling::I ? 1 : 2);
            if (const int rc = rtlsdr_set_direct_sampling(dev_, mode); rc != 0 && mode != 0)
                return std::unexpected(setting_error("Direct Sampling", rc));
        }
        if (first || w.offset_tuning != h.offset_tuning) {
            const int rc = rtlsdr_set_offset_tuning(dev_, w.offset_tuning ? 1 : 0);
            if (rc != 0 && w.offset_tuning) return std::unexpected(setting_error("Offset Tuning (E4000 tuners only)", rc));
        }
        if (first || w.ppm != h.ppm) {
            // librtlsdr returns -2 when the value is unchanged; that isn't a failure.
            const int rc = rtlsdr_set_freq_correction(dev_, w.ppm);
            if (rc != 0 && rc != -2) return std::unexpected(setting_error("the PPM correction", rc));
        }
        if (first || w.center != h.center) {
            if (const int rc = rtlsdr_set_center_freq(dev_, static_cast<std::uint32_t>(w.center)); rc != 0)
                return std::unexpected(setting_error("that frequency", rc));
        }
        if (first || w.tuner_agc != h.tuner_agc || w.gain_tenth_db != h.gain_tenth_db) {
            rtlsdr_set_tuner_gain_mode(dev_, w.tuner_agc ? 0 : 1);
            if (!w.tuner_agc) {
                if (const int rc = rtlsdr_set_tuner_gain(dev_, w.gain_tenth_db); rc != 0)
                    return std::unexpected(setting_error("that Gain", rc));
            }
        }
        if (first || w.rtl_agc != h.rtl_agc) rtlsdr_set_agc_mode(dev_, w.rtl_agc ? 1 : 0);
#ifdef AERIAL_HAVE_BIAS_TEE
        if (first || w.bias_tee != h.bias_tee) {
            if (const int rc = rtlsdr_set_bias_tee(dev_, w.bias_tee ? 1 : 0); rc != 0 && w.bias_tee)
                return std::unexpected(setting_error("the Bias Tee", rc));
        }
#else
        if (w.bias_tee) return fail("setting_failed", "This build's librtlsdr has no Bias Tee support");
#endif
        if (first || restart) rtlsdr_reset_buffer(dev_);
        have_ = w;
        applied_ = true;
        return {};
    }

    Result<std::vector<std::uint8_t>> read() override {
        // About 7 ms at 2.4 MS/s; a multiple of 512 as librtlsdr requires.
        const int len = have_.sample_rate >= 1'000'000 ? 32768 : 8192;
        std::vector<std::uint8_t> buf(static_cast<std::size_t>(len));
        int got = 0;
        if (rtlsdr_read_sync(dev_, buf.data(), len, &got) != 0 || got <= 0) return fail("device_lost", "Device lost");
        buf.resize(static_cast<std::size_t>(got));
        return buf;
    }

private:
    rtlsdr_dev_t* dev_;
    std::string name_;
    std::vector<int> gains_;
    DeviceSettings have_;
    bool applied_ = false;
};

}  // namespace

bool have_rtlsdr() { return true; }

std::vector<DeviceInfo> list_devices() {
    std::vector<DeviceInfo> out;
    const std::uint32_t n = rtlsdr_get_device_count();
    for (std::uint32_t i = 0; i < n; ++i) {
        const std::string serial = usb_serial(static_cast<int>(i));
        const char* name = rtlsdr_get_device_name(i);
        out.push_back(DeviceInfo{serial.empty() ? std::to_string(i) : serial,
                                 std::string(name ? name : "RTL-SDR") + (serial.empty() ? "" : "  SN " + serial),
                                 static_cast<int>(i)});
    }
    out.push_back(DeviceInfo{kSimSerial, "Simulated Device", -1});
    return out;
}

Result<std::unique_ptr<Device>> open_device(const std::string& serial) {
    if (serial == kSimSerial) return make_sim_device(default_scene());
    const auto devices = list_devices();
    int index = -1;
    std::string name;
    for (const DeviceInfo& d : devices) {
        if (d.index < 0) continue;
        if (serial.empty() || d.serial == serial) {
            index = d.index;
            name = d.name;
            break;
        }
    }
    if (index < 0) return fail("no_device", serial.empty() ? "No RTL-SDR Dongle is plugged in" : "That Dongle isn't plugged in");
    rtlsdr_dev_t* dev = nullptr;
    const int rc = rtlsdr_open(&dev, static_cast<std::uint32_t>(index));
    if (rc != 0 || dev == nullptr) {
        if (rc == -6) return fail("busy", "The Dongle is busy: another program, or the DVB kernel driver, has it (README, \"Dongle access on Guix System\")");
        if (rc == -3) return fail("open_failed", "No permission to open the Dongle: switch on the RTL-SDR udev rule (README, \"Dongle access on Guix System\")");
        return fail("open_failed", "Couldn't open the Dongle (code " + std::to_string(rc) +
                                       "); see README, \"Dongle access on Guix System\"");
    }
    return std::unique_ptr<Device>(std::make_unique<RtlDevice>(dev, name));
}

#else

bool have_rtlsdr() { return false; }

std::vector<DeviceInfo> list_devices() { return {DeviceInfo{kSimSerial, "Simulated Device", -1}}; }

Result<std::unique_ptr<Device>> open_device(const std::string& serial) {
    if (serial == kSimSerial) return make_sim_device(default_scene());
    return fail("no_device", "This build has no RTL-SDR support; only the Simulated Device works");
}

#endif

}  // namespace aerial
