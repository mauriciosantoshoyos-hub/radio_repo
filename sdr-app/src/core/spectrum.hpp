/// @file spectrum.hpp
/// @brief Spectrum math: power in dBFS, Averaging, Peak Hold, Noise Floor, Signal Level, SNR, plot columns.
#pragma once

#include <span>
#include <vector>

#include "fft.hpp"
#include "types.hpp"

namespace aerial {

/// The lowest level Aerial ever reports, in dBFS, so log10(0) never appears.
inline constexpr float kFloorDb = -160.0f;

/// Return the power of each bin in dBFS, lowest frequency first (DC in the middle).
/// A full-scale tone reads about 0 dBFS.
/// @param plan FFT tables.
/// @param window window of plan.size values.
/// @param samples the newest plan.size samples.
std::vector<float> power_spectrum_db(const FftPlan& plan, std::span<const float> window, std::span<const Cf> samples);

/// Blend a new frame into the running average (spec: Spectrum, Averaging).
/// @param previous the last averaged frame; empty or a different size starts over.
/// @param frame the new frame.
/// @param alpha how much of the previous frame to keep, 0 (none) to 0.95.
std::vector<float> average_frames(std::span<const float> previous, std::span<const float> frame, float alpha);

/// Keep the highest level seen per bin (spec: Spectrum, Peak Hold).
/// @param previous the held peaks; empty or a different size starts over.
/// @param frame the new frame.
std::vector<float> peak_hold(std::span<const float> previous, std::span<const float> frame);

/// Return the Noise Floor: a low percentile of all bins, in dBFS per bin.
/// @param frame the Spectrum frame.
/// @param percentile which fraction of bins lies below the result, 0 to 1 (spec uses 0.2).
float noise_floor_db(std::span<const float> frame, float percentile);

/// Levels the Signal meter shows (spec: Meters).
struct Meter {
    float signal_dbfs = kFloorDb;  ///< power inside the Passband
    float noise_dbfs = kFloorDb;   ///< Noise Floor spread over the Passband's bins
    float floor_db = kFloorDb;     ///< Noise Floor per bin
    float snr_db = 0.0f;           ///< signal_dbfs minus noise_dbfs
};

/// Measure the Passband from a Spectrum frame.
/// @param frame the Spectrum frame covering the whole Sample Rate.
/// @param sample_rate the Sample Rate, which is the frame's span in hertz.
/// @param lo_offset low Passband edge relative to the Center Frequency, in hertz.
/// @param hi_offset high Passband edge relative to the Center Frequency, in hertz.
/// @param enbw_bins the window's equivalent noise bandwidth in bins (Blackman-Harris is about 2), so summed bins give true power.
Meter measure_passband(std::span<const float> frame, double sample_rate, double lo_offset, double hi_offset, double enbw_bins);

/// Equivalent noise bandwidth of the 4-term Blackman-Harris window, in bins.
inline constexpr double kBlackmanHarrisEnbw = 2.0044;

/// Smooth a Meter toward a new reading so the needle doesn't jitter.
/// @param previous the shown Meter.
/// @param next the new reading.
/// @param alpha how much of previous to keep, 0 to 1.
Meter smooth_meter(const Meter& previous, const Meter& next, float alpha);

/// Reduce bins to plot columns, keeping the highest bin in each so narrow peaks never vanish.
/// @param frame the Spectrum frame.
/// @param first_bin fractional bin index at the left edge of the plot.
/// @param last_bin fractional bin index at the right edge of the plot.
/// @param columns how many columns the plot has.
std::vector<float> reduce_to_columns(std::span<const float> frame, double first_bin, double last_bin, int columns);

/// Return the newest samples for the next FFT: previous tail followed by the block, keeping the last n.
/// @param tail samples kept from before.
/// @param block the new Sample Block.
/// @param n how many to keep.
std::vector<Cf> keep_newest(std::span<const Cf> tail, std::span<const Cf> block, std::size_t n);

}  // namespace aerial
