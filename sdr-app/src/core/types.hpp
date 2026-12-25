/// @file types.hpp
/// @brief Shared value types of Aerial's pure core (see spec: Glossary).
#pragma once

#include <complex>
#include <cstdint>
#include <expected>
#include <string>

namespace aerial {

/// A complex baseband sample, I in real and Q in imaginary, full scale is magnitude 1.
using Cf = std::complex<float>;

/// A frequency in hertz. Signed so offsets (VFO minus Center Frequency) fit the same type.
using Hz = std::int64_t;

/// Milliseconds on a monotonic clock, used by the Scanner and Squelch timing.
using Millis = std::int64_t;

/// An expected failure with a short machine-readable kind (such as "out_of_range") and a message for people.
struct Error {
    std::string kind;
    std::string message;
};

/// The value or the Error that explains why there is none.
template <class T>
using Result = std::expected<T, Error>;

/// Build an unexpected Error in one call.
/// @param kind machine-readable error kind.
/// @param message short sentence a person can read.
/// @return an unexpected value usable as any Result.
inline std::unexpected<Error> fail(std::string kind, std::string message) {
    return std::unexpected(Error{std::move(kind), std::move(message)});
}

/// How the signal is turned into sound (see spec: Modes and demodulation).
enum class Mode : std::uint8_t { WFM, NFM, AM, USB, LSB, CW };

/// Which ADC branch Direct Sampling uses, or Off for the normal tuner path.
enum class DirectSampling : std::uint8_t { Off, I, Q };

}  // namespace aerial
