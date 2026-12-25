/// @file device.hpp
/// @brief The Device edge: a Dongle through librtlsdr, or the Simulated Device (see spec: Device).
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "simulator.hpp"
#include "types.hpp"

namespace aerial {

/// The serial that picks the Simulated Device.
inline constexpr const char* kSimSerial = "sim";

/// One entry in the Device picker.
struct DeviceInfo {
    std::string serial;  ///< "sim" for the Simulated Device
    std::string name;    ///< what the picker shows
    int index = -1;      ///< librtlsdr index, -1 for the Simulated Device
};

/// What the Source thread should set on the Device.
struct DeviceSettings {
    std::string serial;
    Hz center = 100'100'000;
    Hz sample_rate = 2'400'000;
    int gain_tenth_db = 297;
    bool tuner_agc = false;
    bool rtl_agc = false;
    bool bias_tee = false;
    bool offset_tuning = false;
    DirectSampling direct_sampling = DirectSampling::Off;
    int ppm = 0;

    bool operator==(const DeviceSettings&) const = default;
};

/// An open Device. Only the Source thread touches it.
class Device {
public:
    virtual ~Device() = default;
    /// Return the name to show.
    virtual std::string name() const = 0;
    /// Return the tuner's Gain steps in tenths of a dB.
    virtual std::vector<int> gains() const = 0;
    /// Apply every setting that differs from what was applied before.
    /// @param want the settings to apply.
    /// @return nothing, or the first refusal (kind "setting_failed") naming the setting.
    virtual Result<void> apply(const DeviceSettings& want) = 0;
    /// Read one Sample Block of interleaved unsigned 8-bit I,Q bytes, blocking.
    /// @return the bytes, or an Error of kind "device_lost".
    virtual Result<std::vector<std::uint8_t>> read() = 0;
};

/// List the Dongles plugged in, plus the Simulated Device last.
std::vector<DeviceInfo> list_devices();

/// Open a Device by serial ("" picks the first Dongle, "sim" the Simulated Device).
/// @param serial which Device.
/// @return the open Device, or an Error of kind "no_device", "busy" or "open_failed" with a hint.
Result<std::unique_ptr<Device>> open_device(const std::string& serial);

/// Return whether this build can talk to real Dongles.
bool have_rtlsdr();

/// Make a Simulated Device.
/// @param scene the band it simulates.
std::unique_ptr<Device> make_sim_device(SimScene scene);

}  // namespace aerial
