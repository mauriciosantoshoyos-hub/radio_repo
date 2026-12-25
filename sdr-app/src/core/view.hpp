/// @file view.hpp
/// @brief The View (zoom and pan) and axis ticks (see spec: Spectrum).
#pragma once

#include <vector>

#include "types.hpp"

namespace aerial {

/// The shown part of the Spectrum as fractions of the full Sample Rate, 0 = left edge, 1 = right edge.
struct View {
    double lo = 0.0;
    double hi = 1.0;
};

/// Return the frequency at a horizontal position in the plot.
/// @param view the View.
/// @param center the Center Frequency.
/// @param sample_rate the Sample Rate.
/// @param x01 position across the plot, 0 = left, 1 = right.
double view_freq_at(const View& view, Hz center, Hz sample_rate, double x01);

/// Return the horizontal position (0 to 1 across the plot) of a frequency; outside 0..1 when off screen.
/// @param view the View.
/// @param center the Center Frequency.
/// @param sample_rate the Sample Rate.
/// @param hz the frequency.
double view_x_of(const View& view, Hz center, Hz sample_rate, double hz);

/// Zoom around a point so that point stays under the mouse.
/// @param view the View.
/// @param anchor01 the mouse position across the plot, 0 to 1.
/// @param factor above 1 zooms in, below 1 zooms out.
/// @param min_width the narrowest allowed View as a fraction of the full Sample Rate.
View view_zoom(const View& view, double anchor01, double factor, double min_width);

/// Pan the View, stopping at the edges.
/// @param view the View.
/// @param delta01 how far to move, as a fraction of the plot width (positive moves to higher frequencies).
View view_pan(const View& view, double delta01);

/// Center the View on a frequency without changing its width, stopping at the edges.
/// @param view the View.
/// @param center the Center Frequency.
/// @param sample_rate the Sample Rate.
/// @param hz the frequency to center.
View view_center_on(const View& view, Hz center, Hz sample_rate, double hz);

/// Return round tick values between lo and hi using steps of 1, 2 or 5 times a power of ten.
/// @param lo lowest value shown.
/// @param hi highest value shown.
/// @param max_ticks the most ticks that fit without labels overlapping.
std::vector<double> nice_ticks(double lo, double hi, int max_ticks);

}  // namespace aerial
