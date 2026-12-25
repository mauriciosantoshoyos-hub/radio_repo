/// @file fft.hpp
/// @brief A small radix-2 FFT. Pure: a plan is an immutable table, a transform returns a new vector.
#pragma once

#include <cstdint>
#include <memory>
#include <span>
#include <vector>

#include "types.hpp"

namespace aerial {

/// Precomputed tables for one FFT Size. Immutable once made; share it freely.
struct FftPlan {
    std::size_t size;
    std::vector<Cf> twiddles;          ///< e^(-j 2 pi k / size) for k < size / 2
    std::vector<std::uint32_t> bitrev;  ///< bit-reversed index of each position
};

/// Return whether a number is a power of two and at least 2.
/// @param n the candidate FFT Size.
bool is_power_of_two(std::size_t n);

/// Make the tables for one FFT Size.
/// @param size the FFT Size, a power of two of at least 2.
/// @return the plan, or an Error of kind "bad_fft_size".
Result<std::shared_ptr<const FftPlan>> make_fft_plan(std::size_t size);

/// Return the forward DFT of the input, unnormalized (a full-scale tone gives magnitude size).
/// @param plan tables for this size.
/// @param input exactly plan.size samples.
std::vector<Cf> fft(const FftPlan& plan, std::span<const Cf> input);

/// Return a Blackman-Harris window, which keeps strong signals from smearing over weak ones.
/// @param n the window length.
std::vector<float> blackman_harris(std::size_t n);

}  // namespace aerial
