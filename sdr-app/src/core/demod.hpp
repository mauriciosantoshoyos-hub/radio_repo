/// @file demod.hpp
/// @brief Demodulators: FM discriminator, AM envelope, and the WFM Stereo decoder with its Pilot PLL.
#pragma once

#include <span>
#include <utility>
#include <vector>

#include "dsp.hpp"
#include "types.hpp"

namespace aerial {

/// FM discriminator state: the previous sample.
struct FmDemod {
    Cf prev{1.0f, 0.0f};
};

/// Turn an FM signal into its modulating audio.
/// @param state the previous sample.
/// @param input channel-filtered complex samples.
/// @param sample_rate samples per second of the input.
/// @param full_deviation_hz deviation that maps to an output of 1.0 (75 kHz for WFM, 5 kHz for NFM).
std::pair<FmDemod, std::vector<float>> fm_demodulate(FmDemod state, std::span<const Cf> input, double sample_rate,
                                                     double full_deviation_hz);

/// Return the envelope (magnitude) of each sample, the AM detector.
/// @param input channel-filtered complex samples.
std::vector<float> am_envelope(std::span<const Cf> input);

/// Pilot PLL state for WFM Stereo.
struct PilotPll {
    double phase = 0.0;    ///< radians of the recovered 19 kHz Pilot
    double freq = 0.0;     ///< correction to the nominal 19 kHz step, radians per sample
    float in_phase = 0.0f; ///< lowpassed in-phase product, about half the Pilot amplitude when locked
    float quad = 0.0f;     ///< lowpassed quadrature product, near zero when locked
};

/// Return whether the PLL is locked on a Pilot.
/// @param pll the PLL state.
bool pilot_locked(const PilotPll& pll);

/// The three references a locked Pilot gives, one per input sample.
struct PilotRefs {
    std::vector<float> sin2;  ///< sin(2 phase), the 38 kHz Stereo subcarrier
    std::vector<Cf> rds;      ///< e^(-j 3 phase), brings the 57 kHz RDS subcarrier to 0 Hz
};

/// Track the Pilot through one block of FM multiplex (MPX) audio.
/// @param state the PLL before the block.
/// @param mpx demodulated multiplex samples, full deviation = 1.0.
/// @param sample_rate samples per second of mpx.
/// @return the PLL after the block and the references for each sample.
std::pair<PilotPll, PilotRefs> track_pilot(PilotPll state, std::span<const float> mpx, double sample_rate);

/// Multiply two equal-length real blocks sample by sample, scaled.
/// @param a first block.
/// @param b second block.
/// @param scale factor applied to every product.
std::vector<float> multiply(std::span<const float> a, std::span<const float> b, float scale);

/// Multiply a real block by a complex reference sample by sample.
/// @param a real block.
/// @param ref complex reference, same length.
std::vector<Cf> multiply_complex(std::span<const float> a, std::span<const Cf> ref);

/// Interleave left and right into L R L R...
/// @param left left channel.
/// @param right right channel; the shorter length wins.
std::vector<float> interleave(std::span<const float> left, std::span<const float> right);

}  // namespace aerial
