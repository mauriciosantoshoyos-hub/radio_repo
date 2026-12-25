#include <chrono>
#include <thread>

#include "device.hpp"

namespace aerial {

namespace {

/// The Simulated Device. It paces itself to real time so the rest of the app behaves as with a Dongle.
class SimDevice final : public Device {
public:
    explicit SimDevice(SimScene scene) : scene_(std::move(scene)), tables_(make_sim_tables(scene_)) {}

    std::string name() const override { return "Simulated Device"; }
    std::vector<int> gains() const override { return r820t_gains(); }

    Result<void> apply(const DeviceSettings& want) override {
        if (want.bias_tee) return fail("setting_failed", "The Simulated Device has no Bias Tee");
        if (want.sample_rate != params_.sample_rate) next_ = {};
        params_.center = want.center;
        params_.sample_rate = want.sample_rate;
        params_.gain_tenth_db = want.gain_tenth_db;
        params_.tuner_agc = want.tuner_agc;
        params_.rtl_agc = want.rtl_agc;
        params_.direct_sampling = want.direct_sampling;
        return {};
    }

    Result<std::vector<std::uint8_t>> read() override {
        const std::size_t n = sim_block_size(params_.sample_rate);
        auto [s, bytes] = sim_step(scene_, *tables_, std::move(state_), params_, n);
        state_ = std::move(s);
        const auto now = std::chrono::steady_clock::now();
        if (next_ == std::chrono::steady_clock::time_point{} || now - next_ > std::chrono::milliseconds(200)) next_ = now;
        next_ += std::chrono::nanoseconds(static_cast<std::int64_t>(1e9 * static_cast<double>(n) /
                                                                    static_cast<double>(params_.sample_rate)));
        std::this_thread::sleep_until(next_);
        return bytes;
    }

private:
    SimScene scene_;
    std::shared_ptr<const SimTables> tables_;
    SimState state_;
    SimParams params_;
    std::chrono::steady_clock::time_point next_{};
};

}  // namespace

std::unique_ptr<Device> make_sim_device(SimScene scene) { return std::make_unique<SimDevice>(std::move(scene)); }

}  // namespace aerial
