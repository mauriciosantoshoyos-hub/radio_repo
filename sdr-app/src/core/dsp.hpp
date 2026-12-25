/// @file dsp.hpp
/// @brief DSP building blocks as values: each block is `step(state, input) -> {new state, output}`.
///
/// States are small (filter history, a phase) and are copied, never shared, so blocks are pure.
/// Filter taps are immutable and shared through shared_ptr<const ...>.
#pragma once

#include <memory>
#include <span>
#include <utility>
#include <vector>

#include "types.hpp"

namespace aerial {

/// Immutable FIR taps.
using Taps = std::shared_ptr<const std::vector<float>>;

/// Return how many taps a Blackman-windowed lowpass needs for a transition width, odd and clamped.
/// @param transition_norm transition width as a fraction of the sample rate (0 to 0.5).
/// @param max_taps the most taps allowed, to bound CPU use.
int taps_for_transition(double transition_norm, int max_taps);

/// Design a Blackman-windowed sinc lowpass with unity gain at DC.
/// @param taps how many taps (odd keeps the delay a whole number of samples).
/// @param cutoff_norm cutoff as a fraction of the sample rate (0 to 0.5).
Taps design_lowpass(int taps, double cutoff_norm);

/// A FIR filter that keeps one output in every `decimation` inputs.
template <class T>
struct FirDecimator {
    Taps taps;
    int decimation = 1;
    std::vector<T> history;  ///< the last taps-1 inputs
    std::size_t next = 0;    ///< position of the next output's first input, counted from the start of history
};

/// Make a decimator with empty (zero) history.
/// @param taps the lowpass taps.
/// @param decimation keep one output in this many inputs, at least 1.
template <class T>
FirDecimator<T> make_decimator(Taps taps, int decimation);

/// Filter and decimate one block.
/// @param state the decimator as it was after the previous block.
/// @param input the new samples.
/// @return the decimator after this block, and the outputs.
template <class T>
std::pair<FirDecimator<T>, std::vector<T>> decimate(FirDecimator<T> state, std::span<const T> input);

/// A numerically controlled oscillator that shifts a signal in frequency.
struct Nco {
    double phase = 0.0;  ///< radians, kept in [0, 2 pi)
};

/// Multiply a block by e^(j 2 pi f n), which moves every frequency up by f.
/// @param state oscillator phase before the block.
/// @param input the samples to shift.
/// @param freq_norm the shift as a fraction of the sample rate (negative moves down).
std::pair<Nco, std::vector<Cf>> mix(Nco state, std::span<const Cf> input, double freq_norm);

/// Shift a block in frequency and return only the real part (used to bring SSB and CW to audio).
/// @param state oscillator phase before the block.
/// @param input the complex samples.
/// @param freq_norm the shift as a fraction of the sample rate.
std::pair<Nco, std::vector<float>> mix_to_real(Nco state, std::span<const Cf> input, double freq_norm);

/// A one-pole high-pass that removes the Dongle's DC spike (spec: DC Removal).
struct DcBlocker {
    Cf x1{};
    Cf y1{};
};

/// Remove DC from a block.
/// @param state previous input and output.
/// @param input the samples.
/// @param pole how close to 1 the pole is; closer cuts a narrower notch (0.9999 is about 40 Hz at 2.4 MS/s).
std::pair<DcBlocker, std::vector<Cf>> block_dc(DcBlocker state, std::span<const Cf> input, float pole);

/// Real-valued DC remover for audio (AM's carrier becomes DC after detection).
struct DcBlockerReal {
    float x1 = 0.0f;
    float y1 = 0.0f;
};

/// Remove DC from a real block.
/// @param state previous input and output.
/// @param input the samples.
/// @param pole how close to 1 the pole is.
std::pair<DcBlockerReal, std::vector<float>> block_dc_real(DcBlockerReal state, std::span<const float> input, float pole);

/// A one-pole lowpass that undoes the station's treble boost (spec: De-emphasis).
struct Deemphasis {
    float y = 0.0f;
};

/// Return the one-pole coefficient for a time constant.
/// @param sample_rate audio rate in samples per second.
/// @param tau_us the time constant in microseconds (50 or 75).
float deemphasis_alpha(double sample_rate, double tau_us);

/// Apply De-emphasis to a block.
/// @param state the filter's last output.
/// @param input the audio samples.
/// @param alpha the coefficient from deemphasis_alpha.
std::pair<Deemphasis, std::vector<float>> deemphasize(Deemphasis state, std::span<const float> input, float alpha);

/// A fractional resampler using cubic (Hermite) interpolation, for the last hop to exactly 48 kHz.
struct Resampler {
    double ratio = 1.0;               ///< input rate divided by output rate
    double pos = 1.0;                 ///< where the next output falls, counted from the start of tail
    std::vector<float> tail{0, 0, 0};  ///< the last three inputs
};

/// Make a resampler.
/// @param in_rate input samples per second.
/// @param out_rate output samples per second.
Resampler make_resampler(double in_rate, double out_rate);

/// Resample one block.
/// @param state where the previous block left off.
/// @param input the samples at the input rate.
std::pair<Resampler, std::vector<float>> resample(Resampler state, std::span<const float> input);

/// A slow automatic gain control for AM, SSB and CW so quiet and loud stations play at a similar level.
struct Agc {
    float envelope = 0.0f;
};

/// Scale a block toward a target level.
/// @param state the tracked envelope.
/// @param input audio samples.
/// @param sample_rate samples per second, sets attack and release times.
std::pair<Agc, std::vector<float>> agc(Agc state, std::span<const float> input, double sample_rate);

}  // namespace aerial
