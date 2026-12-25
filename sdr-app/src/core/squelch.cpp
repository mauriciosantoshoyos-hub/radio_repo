#include "squelch.hpp"

#include <algorithm>

namespace aerial {

bool squelch_off(float threshold_db) { return threshold_db <= kSquelchOffDb; }

bool squelch_open(bool was_open, float level_db, float threshold_db) {
    if (squelch_off(threshold_db)) return true;
    if (was_open) return level_db >= threshold_db - kSquelchHysteresisDb;
    return level_db >= threshold_db;
}

float squelch_auto(float passband_noise_db) {
    return std::clamp(passband_noise_db + kSquelchAutoMarginDb, kSquelchOffDb + 1.0f, 0.0f);
}

}  // namespace aerial
